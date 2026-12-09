// Piecewise LM5013 COT model. Component values arrive from the native XML screen.
// Type-3 feedback, GNSS, excitation input and switched reservoir have separate states.
#include <algorithm>
#include <array>
#include <fstream>
#include <cstdlib>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <limits>
#include <stdexcept>

struct Interval {
    double lo = std::numeric_limits<double>::infinity(), hi = 0;
    double vin_lo = std::numeric_limits<double>::infinity(), vin_hi = 0;
    double peak_current=0;
    unsigned long outside = 0;
    void sample(double v, double vin, double il) {
        peak_current=std::max(peak_current,il);
        lo = std::min(lo, v);
        hi = std::max(hi, v);
        vin_lo = std::min(vin_lo, vin);
        vin_hi = std::max(vin_hi, vin);
        outside += v < 4.90 || v > 5.10;
    }
};

int main(int argc, char **argv) {
    if (argc != 44) return 2;
    auto arg = [&](int n) { return std::stod(argv[n]); };
    const double source=arg(1), vref=arg(2), bank=arg(3), dt=arg(4)*1e-9;
    const double rt=arg(5), rb=arg(6), ra=arg(7), ca=arg(8), cb=arg(9);
    const double cout=arg(10), coil=arg(11), ron=arg(12), rsource=arg(13);
    const double excitation=arg(14), cin=arg(15), gps_cap=arg(16);
    const int mode=std::stoi(argv[17]);
    const double initial=arg(18), loaded=arg(19);
    // Optional circuit studies add a series-ESR reservoir and VIN-to-FB feed.
    const double extra_cap = argc >= 23 ? arg(20) : 0;
    const double extra_esr = argc >= 23 ? arg(21) : 0;
    const double feed_resistance = argc >= 23 ? arg(22) : 0;
    const double dcr = argc >= 29 ? arg(23) : .09;
    const double diode = argc >= 29 ? arg(24) : .65;
    const double switch_r = argc >= 29 ? arg(25) : .25;
    const int bank_model = argc >= 29 ? int(arg(26)) : 0;
    const bool discharged = bank_model != 0;
    const double slew_s = argc >= 29 ? arg(27) * 1e-6 : 0;
    const double ron_scale = argc >= 29 ? arg(28) : 1;
    // Pin 4 (cathode) on 5V_SOURCE, pin 5 (anode) on R122's upper terminal.
    // Integrate the parallel shunt capacitor exactly in each linear region.
    const double vz=arg(29), bypass=arg(30), rd=arg(31), cz=arg(32);
    const double turn_delay=arg(33)*1e-6, knee_current=arg(34);
    const double open_g=1/rt+1/bypass, closed_g=open_g+1/rd;
    const double open_fraction=-std::expm1(-dt*open_g/cz);
    const double closed_fraction=-std::expm1(-dt*closed_g/cz);
    double shunt_v=0, knee_time=-1, start_peak=0, min_iz=1, max_iz=0;
    const double arg_soft_start=arg(35)*1e-3;
    double all_peak_current=0;
    const double reservoir_l=arg(36)*1e-9;
    const double rl_fraction=-std::expm1(-dt*extra_esr/reservoir_l);
    double reservoir_i=0;
    double extra_voltage = 0;
    std::array<Interval,3> intervals;
    double out=0, vin=0, il=0, vca=0, vcb=0, gps=0, aux=0, bulk=0;
    const double en_top=arg(37), en_bottom=arg(38), en_cap=arg(39)*1e-9;
    const double ratio=1.+en_top/en_bottom;
    const double en_bias=arg(42)*1e-9*en_top;
    const double en_rise=arg(40)*ratio+en_bias, en_fall=arg(41)*ratio+en_bias;
    const double en_tau=en_top*en_bottom/(en_top+en_bottom)*en_cap;
    const double en_alpha=en_tau>0 ? -std::expm1(-dt/en_tau) : 1.;
    double filtered_vin=0;
    unsigned enables=0, resets=0;
    double on_until=0, off_until=0, start=-1;
    struct Window {
        unsigned count=0, zero=0;
        double first=0,last=0,prev_ton=0,shortest=1,longest=0,ton_min=1,ton_max=0,off_min=1,slack=1;
        void pulse(double t, double ton, bool skipped) {
            if(count) {
                double period=t-last, off=period-prev_ton;
                shortest=std::min(shortest,period); longest=std::max(longest,period);
                off_min=std::min(off_min,off); slack=std::min(slack,off-(prev_ton<.3e-6?.25e-6:.05e-6));
            } else first=t;
            count++; zero+=skipped; last=t; prev_ton=ton;
            ton_min=std::min(ton_min,ton); ton_max=std::max(ton_max,ton);
        }
        void emit() const {
            std::cerr<<count<<' '<<(count>1?(count-1)/(last-first):0)<<' '
                <<(count>1?shortest*1e9:0)<<' '<<longest*1e9<<' '<<(count?ton_min*1e9:0)<<' '<<ton_max*1e9
                <<' '<<(count>1?off_min*1e9:0)<<' '<<(count>1?slack*1e9:0)<<' '<<zero<<'\n';
        }
    };
    std::array<Window,9> windows;
    const char *sag_text=std::getenv("U121_SAG");
    const double floor_v=sag_text?std::stod(sag_text):source;
    const double ramp_s=sag_text?std::stod(std::getenv("U121_RAMP_MS"))*.001:0;
    const double sag_load=sag_text?std::stod(std::getenv("U121_SAG_LOAD")):initial;
    double hold_min=100,hold_max=-100,local_min=100,local_max=-100;
    double recovered_min=100,recovered_max=-100,fb_min=100,fb_max=-100,irms=0;
    double cycle_lo=1e6,cycle_hi=-1e6,min_pp=1e6,max_pp=0;
    unsigned complete_cycles=0;
    bool seen_edge=false;
    std::ofstream wave;
    if(const char *file=std::getenv("U121_WAVE")) {
        wave.open(file);
        wave<<"t_s,VIN_V,SW_V,FB_V,TP122_V,IL_A,EN_V\n"<<std::setprecision(12);
    }
    for (long tick=0; tick<std::lround((sag_text ? .042 : bank_model>=2 ? .130 : .009)/dt); ++tick) {
        double t=tick*dt, drive=source*std::min(1.,t/.001);
        if(sag_text && t>=.010) {
            if(t<.024) drive=source+(floor_v-source)*(ramp_s>0?std::min(1.,(t-.010)/ramp_s):1.);
            else drive=floor_v+(source-floor_v)*std::min(1.,(t-.024)/.001);
        }
        filtered_vin+=en_alpha*(vin-filtered_vin);
        if (start<0 && filtered_vin>=en_rise) {start=t; ++enables;}
        if (filtered_vin<en_fall) {if (start>=0) ++resets; start=-1; on_until=t;}
        double ref=start<0 ? 0 : vref*std::min(1.,(t-start)/(arg_soft_start));
        double fb=out+vca-vcb;
        const bool fb_window=sag_text ? (t>=.021 && t<.024) : (t>=.007 && t<.008);
        if (start>=0 && (!sag_text || vin>=6.) && fb<ref && t>=std::max(on_until,off_until)) {
            if(fb_window) {
                if(seen_edge) {
                    min_pp=std::min(min_pp,cycle_hi-cycle_lo);
                    max_pp=std::max(max_pp,cycle_hi-cycle_lo);
                    ++complete_cycles;
                }
                seen_edge=true; cycle_lo=1e6; cycle_hi=-1e6;
            }
            double ton=ron*ron_scale/(2.5e9*vin);
            if(t<.006) windows[0].pulse(t,ton,il==0);
            if(t>=.00585 && t<.006) windows[1].pulse(t,ton,il==0);
            if(t>=.007 && t<.008) windows[2].pulse(t,ton,il==0);
            if(t>=.00875 && t<.009) windows[3].pulse(t,ton,il==0);
            if(t>=.006) windows[4].pulse(t,ton,il==0);
            if(t>=.129 && t<.130) windows[5].pulse(t,ton,il==0);
            if(sag_text && t>=.021 && t<.024) windows[6].pulse(t,ton,il==0);
            if(sag_text && t>=.038 && t<.042) windows[7].pulse(t,ton,il==0);
            if(sag_text && t>=.010 && t<.021 && out>=4.9 && out<=5.1) windows[8].pulse(t,ton,il==0);
            on_until=t+ton;
            off_until=on_until+(ton<.3e-6 ? .25e-6 : .05e-6);
        }
        if(fb_window && seen_edge){cycle_lo=std::min(cycle_lo,fb); cycle_hi=std::max(cycle_hi,fb);}
        bool on=t<on_until;
        double target=t<.006 || t>=.008 ? initial : loaded;
        if (slew_s>0 && t>=.006 && t<.006+slew_s) target=initial+(loaded-initial)*(t-.006)/slew_s;
        if (slew_s>0 && t>=.008 && t<.008+slew_s) target=loaded+(initial-loaded)*(t-.008)/slew_s;
        // A resistive load starts the supply. Constant-current sensitivity begins
        // on the preconditioned rail before the active interval.
        if(sag_text && t>=.009) target=sag_load;
        double load=mode==1 && t>=.0058 ? target : out/(5./target);
        if(sag_text && t>=.010 && mode==1) load=target*std::clamp(out/4.5,0.,1.);
        if(sag_text && t>=.021 && t<.024) {
            hold_min=std::min(hold_min,out); hold_max=std::max(hold_max,out);
            local_min=std::min(local_min,vin); local_max=std::max(local_max,vin);
        }
        if(sag_text && t>=.038){recovered_min=std::min(recovered_min,out);recovered_max=std::max(recovered_max,out);}
        double sw=on ? vin-switch_r*il : (il>0 ? -diode : out);
        if(t>=.007 && t<.008){fb_min=std::min(fb_min,fb);fb_max=std::max(fb_max,fb);irms+=il*il*dt;}
        if(wave.is_open() && (tick%std::max(1L,std::lround(40e-6/dt))==0 ||
                 (t>=.0075 && t<.007506 && tick%std::max(1L,std::lround(5e-9/dt))==0) ||
                 (sag_text && t>=.022 && t<.022006)))
            wave<<t<<','<<vin<<','<<sw<<','<<fb<<','<<out<<','<<il<<','<<filtered_vin/ratio<<'\n';
        double current=(drive-vin)/rsource;
        vin+=dt*(current-(on ? il : 0)-vin/(en_top+en_bottom))/cin;
        double igps=(out-gps)/.10;
        gps+=dt*igps/gps_cap;
        double ibulk=0;
        if (bank && t>=(discharged ? .0061 : .0058)) {
            double available=out;
            if (bank_model>=2) {
                // U152 CT-controlled turn-on, using the candidate downstream envelope.
                // Half/double the modeled 11.57 ms/V ramp, after the 0.5 ms switch delay.
                const double seconds_per_volt=.01157*(bank_model==2 ? .5 : 2);
                available=std::min(out,std::max(0.,(t-.0061-.0005)/seconds_per_volt));
            }
            ibulk=(available-bulk)/bank;
            bulk+=dt*ibulk/(arg(43)*.8+22e-6*.5);
        } else bulk=discharged ? 0 : out;
        double iaux=0;
        if (excitation>0) { iaux=(out-aux)/.10; aux+=dt*iaux/excitation; }
        double extra_current = 0;
        if (extra_cap > 0) {
            reservoir_i+=rl_fraction*((out-extra_voltage)/extra_esr-reservoir_i);
            extra_current=reservoir_i;
            extra_voltage+=dt*extra_current/extra_cap;
        }
        const double drive_z=(out-fb)/rt;
        const double open_eq=drive_z/open_g;
        if (knee_time<0 && shunt_v>=vz) knee_time=t;
        // A deliberately delayed knee and leakage bracket startup sensitivity.
        const bool regulating=knee_time>=0 && t>=knee_time+turn_delay &&
                              shunt_v>=vz && drive_z-open_g*vz>=knee_current;
        const double eq=regulating ? (drive_z+vz/rd)/closed_g : open_eq;
        shunt_v+=(eq-shunt_v)*(regulating ? closed_fraction : open_fraction);
        const double upper=(out-fb-shunt_v)/rt;
        const double iz=regulating ? (shunt_v-vz)/rd : 0;
        if (t>=.006) { min_iz=std::min(min_iz,iz); max_iz=std::max(max_iz,iz); }
        out+=dt*(il-load-igps-ibulk-iaux-extra_current-upper)/cout;
        if (t<.006) start_peak=std::max(start_peak,out);
        il=std::max(0.,il+dt*(sw-out-dcr*il)/coil);
        all_peak_current=std::max(all_peak_current,il);
        double iq=fb/rb-upper;
        if (feed_resistance>0) iq+=(fb-vin)/feed_resistance;
        vca+=dt*((sw-out-vca)/ra-iq)/ca;
        vcb+=dt*iq/cb;
        if (!std::isfinite(out) || !std::isfinite(fb)) return 3;
        if (t>=.006) intervals[t<.007 ? 0 : (t<.008 ? 1 : 2)].sample(out,vin,il);
    }
    std::cerr<<std::setprecision(12);
    for(auto &w:windows) w.emit();
    std::cerr<<fb_min<<' '<<fb_max<<' '<<std::sqrt(irms/.001)<<' '<<complete_cycles<<' '<<(complete_cycles?min_pp*1000:0)<<' '<<max_pp*1000<<'\n';
    std::cerr<<hold_min<<' '<<hold_max<<' '<<local_min<<' '<<local_max<<' '<<recovered_min<<' '<<recovered_max<<'\n';
    std::cout<<std::setprecision(12);
    for (auto &a:intervals)
        std::cout<<a.lo<<' '<<a.hi<<' '<<a.outside*dt<<' '<<a.vin_lo<<' '<<a.vin_hi<<' '<<a.peak_current<<' '<<start_peak<<' '<<min_iz<<' '<<max_iz<<' '<<all_peak_current<<' '<<enables<<' '<<resets<<'\n';
}

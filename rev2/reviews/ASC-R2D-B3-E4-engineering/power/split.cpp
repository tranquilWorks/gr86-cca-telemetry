// LM5164-Q1 synchronous COT sensitivity model. Component values arrive from the native XML screen.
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
    if (argc != 51) return 2;
    auto arg = [&](int n) { return std::stod(argv[n]); };
    const double source=arg(1), vref=arg(2), bank=arg(3), dt=arg(4)*1e-9;
    const double rt=arg(5), rb=arg(6), ra=arg(7), ca=arg(8), cb=arg(9);
    const double cout=arg(10), coil=arg(11), ron=arg(12), rsource=arg(13);
    const double excitation=arg(14), cin=arg(15), gps_cap=arg(16);
    const int mode=std::stoi(argv[17]);
    const double initial=arg(18), loaded=arg(19);
    // Optional circuit studies add a series-ESR reservoir and VIN-to-FB feed.
    const double extra_cap = argc >= 23 ? arg(20) : 0;
    const double legs=std::stod(std::getenv("LEGS"));
    const double extra_esr = arg(21)/legs;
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
    const double bank_cap=arg(43)*.8+22e-6*.5;
    const double reservoir_l=arg(36)*1e-9/legs;
    const double rl_fraction=-std::expm1(-dt*extra_esr/reservoir_l);
    double reservoir_i=0;
    double extra_voltage = 0;
    double i2=0,v2=0;
    const double c2=std::stod(std::getenv("C2"))*1e-6,r2=std::stod(std::getenv("R2"));
    const double a2=-std::expm1(-dt*r2/(std::stod(std::getenv("L2"))*1e-9));
    std::array<Interval,3> intervals;
    double out=0, vin=0, il=0, vca=0, vcb=0, gps=0, aux=0, bulk=0;
    const double en_top=arg(37), en_bottom=arg(38), en_cap=arg(39)*1e-9;
    const double ratio=1.+en_top/en_bottom;
    const double en_bias=arg(42)*1e-9*en_top;
    const double en_rise=arg(40)*ratio+en_bias, en_fall=arg(41)*ratio+en_bias;
    const double en_tau=en_top*en_bottom/(en_top+en_bottom)*en_cap;
    const double en_alpha=en_tau>0 ? -std::expm1(-dt/en_tau) : 1.;
    double filtered_vin=0;
    auto setting=[](const char* n,double d){const char* s=std::getenv(n);return s?std::stod(s):d;};
    // TPS3701 OUTA open drain. Solve the pullup/feedback node algebraically
    // and integrate the physical SENSE and EN capacitors at the switching timestep.
    const double up=setting("R132_OHM",arg(44)), hi=setting("R133_OHM",arg(45));
    const double lo=setting("R134_OHM",arg(46)), pos=setting("R135_OHM",arg(47));
    const double cs=setting("C134_PF",arg(49)*1e12)*1e-12, cc=setting("C133_NF",arg(48)*1e9)*1e-9;
    const double vr=setting("CMP_RISE",.4055),vf=setting("CMP_FALL",.4);
    const double ta=setting("CMP_ASSERT_US",10)*1e-6,tr=setting("CMP_RELEASE_US",28.1)*1e-6;
    const double por=setting("CMP_POR_US",155)*1e-6,vol=setting("CMP_VOL",.02);
    const double ib=setting("CMP_BIAS_NA",0)*1e-9,iqsup=setting("CMP_IQ_UA",7)*1e-6;
    const double g=1/up+1/en_top+1/pos, gs=1/hi+1/lo+1/pos, ge=1/en_top+1/en_bottom;
    const double asense=-std::expm1(-dt*gs/cs), aen=-std::expm1(-dt*ge/en_cap);
    const double fall_time=.010+setting("U121_SAG_SHIFT_NS",0)*1e-9;
    const double input_extra=cc;
    const double cp=setting("C135_PF",arg(50)*1e12)*1e-12;
    const double ac=(cs+cp)/dt+gs, coupled=1/pos+cp/dt;
    const double aq=g+cp/dt, sink=.05;
    const double det_on=ac*aq-coupled*coupled,det_off=ac*(aq+sink)-coupled*coupled;
    double sense=0,release=0,pending=-1,powered=-1;
    bool enabled=false;
    unsigned enables=0, resets=0;
    double pulse_start=-1; bool limit_latched=false;
    auto knob=[](const char *k,double d){const char* v=std::getenv(k);return v?std::stod(v):d;};
    const double ls_r=knob("LS_R",.33), ipeak=knob("I_PEAK",1.25), ivalley=knob("I_VALLEY",.95);
    const double blank=knob("BLANK_NS",100)*1e-9, propagation=knob("PROP_NS",100)*1e-9; double detected=-1;
    const double knob_ls_peak=setting("I_LS_PEAK",ipeak);
    double on_until=0, off_until=0, start=-1;
    // Order: startup, pre-step settled, loaded settled, post-release settled, all regulated.
    const bool sag=std::getenv("U121_SAG")!=nullptr;
    const double floor_v=sag?std::stod(std::getenv("U121_SAG")):source;
    const double ramp_s=sag?std::stod(std::getenv("U121_RAMP_MS"))*.001:0;
    const double sag_load=sag && std::getenv("U121_SAG_LOAD") ? std::stod(std::getenv("U121_SAG_LOAD")) : initial;
    // Fall at 10 ms, hold until 24 ms, restore over 1 ms. The regulated
    // plateau and the transitioning rail have independent observations.
    const double stop_time=sag?.042:(bank_model>=2?.130:.009);
    double sag_vmin=100,sag_vmax=-100,recovery_min=100,recovery_max=-100;
    double plateau_ref_min=100,plateau_ref_max=-100;
    struct Edges {
        long n=0, dcm=0;
        double first=0,last=0,previous_ton=0,shortest=1,longest=0,min_ton=1,max_ton=0,min_off=1,min_guard=1;
        void pulse(double t,double ton,bool zero,double previous_start,double previous_end) {
            if(n){ if (std::abs(last-previous_start)<1e-15) previous_ton=std::min(previous_ton,previous_end-previous_start);
                double period=t-last, off=period-previous_ton;
                shortest=std::min(shortest,period);longest=std::max(longest,period);
                min_off=std::min(min_off,off);
                min_guard=std::min(min_guard,off-(previous_ton<.3e-6 ? .25e-6 : .05e-6));
            } else first=t;
            ++n; dcm+=zero; last=t; previous_ton=ton;min_ton=std::min(min_ton,ton);max_ton=std::max(max_ton,ton);
        }
    };
    std::array<Edges,6> edges;
    Edges plateau, recovery, slewing;
    std::ofstream wave;
    if(const char *path=std::getenv("U121_WAVE")) {
        wave.open(path);wave<<"t_s,VIN_V,SW_V,FB_V,TP122_V,IL_A,EN_V,FB_above_typical_PG_rise\n"<<std::setprecision(12);
    }
    // Measure actual switching edges in every predeclared settled interval.
    struct Run {
        double period=1, ton=1, high=0, ripple=1;
        int n=0;
        void add(double p,double w,double r){
            ++n; period=std::min(period,p); ton=std::min(ton,w);
            high=std::max(high,w); ripple=std::min(ripple,r);
        }
    } eligible, current;
    double preMin=100,preMax=-100;
    long clipped=0;
    int window=-1, state=-1;
    double rise=-1,fall=-1,rip_lo=10,rip_hi=-10;
    double fb_lo=1e3,fb_hi=0,irms2=0;
        const double shift=std::stod(std::getenv("LOAD_DELAY_NS"))*1e-9;
        const double t_apply=.006+shift,t_release=.008+shift;
    for (long tick=0; tick<std::lround(stop_time/dt); ++tick) {
        double t=tick*dt, drive=source*std::min(1.,t/.001);
        if(sag && t>=fall_time){
            if(t<.024) drive=source+(floor_v-source)*(ramp_s>0?std::min(1.,(t-fall_time)/ramp_s):1.);
            else drive=floor_v+(source-floor_v)*std::min(1.,(t-.024)/.001);
        }
        if(vin<1.8){powered=-1;enabled=false;pending=-1;}
        else if(powered<0)powered=t;
        bool crossed=enabled ? sense<vf : sense>=vr;
        if(!crossed || powered<0 || t-powered<por)pending=-1;
        else if(pending<0)pending=t;
        if(pending>=0 && t-pending>=(enabled?ta:tr)){enabled=!enabled;pending=-1;}
        const double en=filtered_vin/ratio;
        const double inj=(cp/dt)*(release-sense);
        const double rhs_s=vin/hi-ib+(cs/dt)*sense-inj;
        const double rhs_q=vin/up+en/en_top+inj+(enabled?0.:sink*vol);
        const double den=enabled?det_on:det_off;
        sense=((enabled?aq:aq+sink)*rhs_s+coupled*rhs_q)/den;
        release=(ac*rhs_q+coupled*rhs_s)/den;
        filtered_vin+=aen*((release/en_top/ ge)*ratio-filtered_vin);
        if (start<0 && filtered_vin>=en_rise) {start=t; ++enables;}
        if (filtered_vin<en_fall) {if (start>=0) ++resets; start=-1; on_until=t;}
        double ref=start<0 ? 0 : vref*std::min(1.,(t-start)/(arg_soft_start));
        double fb=out+vca-vcb;
        if(limit_latched && il<=ivalley)limit_latched=false;
        if(t>=on_until && il>=knob_ls_peak)limit_latched=true;
        if(t<on_until && t>=pulse_start+blank && il>=ipeak) {
            if(detected<0)detected=t;
            if(t>=detected+propagation) {
                if(t>=.00585) ++clipped; on_until=t; off_until=t+250e-9; limit_latched=true; detected=-1;
            }
        } else detected=-1;
        if (!limit_latched && start>=0 && (!sag || vin>=6.) && fb<ref && t>=std::max(on_until,off_until)) {
            double ton=ron*ron_scale/(2.5e9*vin);
            if(t<.006) edges[0].pulse(t,ton,il==0,pulse_start,on_until);
            if(t>=.00585 && t<.006) edges[1].pulse(t,ton,il==0,pulse_start,on_until);
            if(t>=.007 && t<.008) edges[2].pulse(t,ton,il==0,pulse_start,on_until);
            if(t>=.00875 && t<.009) edges[3].pulse(t,ton,il==0,pulse_start,on_until);
            if(t>=.129 && t<.130) edges[5].pulse(t,ton,il==0,pulse_start,on_until);
            if(t>=.006) edges[4].pulse(t,ton,il==0,pulse_start,on_until);
            if(sag && t>=.021 && t<.024)plateau.pulse(t,ton,il==0,pulse_start,on_until);
            if(sag && t>=.038 && t<.042)recovery.pulse(t,ton,il==0,pulse_start,on_until);
            if(sag && t>=.010 && t<.021 && out>=4.9 && out<=5.1)slewing.pulse(t,ton,il==0,pulse_start,on_until);
            pulse_start=t; detected=-1; on_until=t+ton;
            off_until=on_until+(ton<.3e-6 ? .25e-6 : .05e-6);
        }
        bool on=t<on_until;
        double target=t<t_apply || t>=t_release ? initial : loaded;
        if (slew_s>0 && t>=t_apply && t<t_apply+slew_s) target=initial+(loaded-initial)*(t-t_apply)/slew_s;
        if (slew_s>0 && t>=t_release && t<t_release+slew_s) target=loaded+(initial-loaded)*(t-t_release)/slew_s;
        // A resistive load starts the supply. Constant-current sensitivity begins
        // on the preconditioned rail before the active interval.
        if(sag && t>=.009) target=sag_load;
        double load=mode==1 && t>=.0058 ? target : out/(5./target);
        // Below 4.5 V the load is outside its regulation envelope. Taper to zero
        // on a discharged output. Switching below the 6 V device rating is unspecified.
        if(sag && t>=.010 && mode==1) load=target*std::clamp(out/4.5,0.,1.);
        if(sag && t>=.021 && t<.024){sag_vmin=std::min(sag_vmin,out);sag_vmax=std::max(sag_vmax,out);plateau_ref_min=std::min(plateau_ref_min,vin);plateau_ref_max=std::max(plateau_ref_max,vin);}
        if(sag && t>=.038){recovery_min=std::min(recovery_min,out);recovery_max=std::max(recovery_max,out);}
        double sw=on ? vin-switch_r*il : (il>0 ? -std::min(diode,il*ls_r) : out);
        int which=t>=.00585 && t<.006?0:t>=.007 && t<.008?1:t>=.00875 && t<.009?2:t>=.129 && t<.130?3:-1;
        if(which==0){preMin=std::min(preMin,out);preMax=std::max(preMax,out);}
        if(which<0 || il<=.010 || window!=which){
            current=Run{};rise=-1;state=-1;window=which;
        }
        if(which>=0 && il>.010){
            if(sw>=6.0 && state!=1){
                if(state==0){
                    if(rise>=0 && fall>rise){
                        current.add(t-rise,fall-rise,rip_hi-rip_lo);
                        if(current.n==3) {
                            eligible.add(current.period,current.ton,current.ripple);
                            eligible.high=std::max(eligible.high,current.high);
                            eligible.n+=2;
                        } else if(current.n>3) eligible.add(t-rise,fall-rise,rip_hi-rip_lo);
                    }
                    rise=t;rip_lo=10;rip_hi=-10;
                }
                state=1;
            }else if(sw<=3. && state!=0){fall=t;state=0;}
            rip_lo=std::min(rip_lo,fb);rip_hi=std::max(rip_hi,fb);
        }
        if(t>=.007 && t<.008){fb_lo=std::min(fb_lo,fb);fb_hi=std::max(fb_hi,fb);irms2+=il*il*dt;}
        if(wave.is_open() && (tick%std::max(1L,std::lround(40e-6/dt))==0 || (t>=.0075 && t<.007506 && tick%std::max(1L,std::lround(5e-9/dt))==0) || (sag && t>=.022 && t<.022006)))
            wave<<t<<','<<vin<<','<<sw<<','<<fb<<','<<out<<','<<il<<','<<filtered_vin/ratio<<','<<(start>=0 && fb>=1.14)<<'\n';
        double current=(drive-vin)/rsource;
        vin+=dt*(current-(on ? il : 0)-((vin-release)/up+(vin-sense)/hi+iqsup))/(cin+input_extra);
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
            bulk+=dt*ibulk/bank_cap;
        } else bulk=discharged ? 0 : out;
        double iaux=0;
        if (excitation>0) { iaux=(out-aux)/.10; aux+=dt*iaux/excitation; }
        double extra_current = 0;
        if (extra_cap > 0) {
            reservoir_i+=rl_fraction*((out-extra_voltage)/extra_esr-reservoir_i);
            extra_current=reservoir_i;
            extra_voltage+=dt*extra_current/extra_cap;
            if(c2>0){
               i2+=a2*((out-v2)/r2-i2);
               v2+=dt*i2/c2;
               extra_current+=i2;
            }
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
    for(const auto &e:edges) std::cerr<<e.n<<' '<<(e.n>1?(e.n-1)/(e.last-e.first):0)<<' '<<e.shortest*1e9<<' '<<e.longest*1e9<<' '<<e.min_ton*1e9<<' '<<e.max_ton*1e9<<' '<<e.min_off*1e9<<' '<<e.min_guard*1e9<<' '<<e.dcm<<'\n';
    std::cerr<<fb_lo<<' '<<fb_hi<<' '<<std::sqrt(irms2/.001)<<'\n';
    if(sag){
        for(const auto &e:{plateau,recovery,slewing})std::cerr<<e.n<<' '<<(e.n>1?(e.n-1)/(e.last-e.first):0)<<' '<<e.max_ton*1e9<<'\n';
        std::cerr<<sag_vmin<<' '<<sag_vmax<<' '<<plateau_ref_min<<' '<<plateau_ref_max<<' '<<recovery_min<<' '<<recovery_max<<'\n';
    }
    std::cout<<std::setprecision(12)<<eligible.n<<" "<<eligible.period*1e9<<" "<<eligible.ton*1e9<<" "<<eligible.high*1e9<<" "<<eligible.ripple*1e3<<" "<<preMin<<" "<<preMax<<" "<<clipped<<"\n";
    for (auto &a:intervals)
        std::cout<<a.lo<<' '<<a.hi<<' '<<a.outside*dt<<' '<<a.vin_lo<<' '<<a.vin_hi<<' '<<a.peak_current<<' '<<start_peak<<' '<<min_iz<<' '<<max_iz<<' '<<all_peak_current<<' '<<enables<<' '<<resets<<'\n';
}

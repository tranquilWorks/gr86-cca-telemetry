// Piecewise LM5013 COT model. Component values arrive from the native XML screen.
// Type-3 feedback, GNSS, excitation input and switched reservoir have separate states.
#include <algorithm>
#include <array>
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
    if (argc != 20 && argc != 23 && argc != 29) return 2;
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
    const double dcr = argc == 29 ? arg(23) : .09;
    const double diode = argc == 29 ? arg(24) : .65;
    const double switch_r = argc == 29 ? arg(25) : .25;
    const int bank_model = argc == 29 ? int(arg(26)) : 0;
    const bool discharged = bank_model != 0;
    const double slew_s = argc == 29 ? arg(27) * 1e-6 : 0;
    const double ron_scale = argc == 29 ? arg(28) : 1;
    double extra_voltage = 0;
    std::array<Interval,3> intervals;
    double out=0, vin=0, il=0, vca=0, vcb=0, gps=0, aux=0, bulk=0;
    double on_until=0, off_until=0, start=-1;
    for (long tick=0; tick<std::lround((bank_model>=2 ? .130 : .009)/dt); ++tick) {
        double t=tick*dt, drive=source*std::min(1.,t/.001);
        if (start<0 && vin>=1.5*(1.+100./26.1)) start=t;
        if (vin<1.4*(1.+100./26.1)) {start=-1; on_until=t;}
        double ref=start<0 ? 0 : vref*std::min(1.,(t-start)/.00475);
        double fb=out+vca-vcb;
        if (start>=0 && fb<ref && t>=std::max(on_until,off_until)) {
            double ton=ron*ron_scale/(2.5e9*vin);
            on_until=t+ton;
            off_until=on_until+(ton<.3e-6 ? .25e-6 : .05e-6);
        }
        bool on=t<on_until;
        double target=t<.006 || t>=.008 ? initial : loaded;
        if (slew_s>0 && t>=.006 && t<.006+slew_s) target=initial+(loaded-initial)*(t-.006)/slew_s;
        if (slew_s>0 && t>=.008 && t<.008+slew_s) target=loaded+(initial-loaded)*(t-.008)/slew_s;
        // A resistive load starts the supply. Constant-current sensitivity begins
        // on the preconditioned rail before the active interval.
        double load=mode==1 && t>=.0058 ? target : out/(5./target);
        double sw=on ? vin-switch_r*il : (il>0 ? -diode : out);
        double current=(drive-vin)/rsource;
        vin+=dt*(current-(on ? il : 0)-vin/126100.)/cin;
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
            bulk+=dt*ibulk/(470e-6*.8+22e-6*.5);
        } else bulk=discharged ? 0 : out;
        double iaux=0;
        if (excitation>0) { iaux=(out-aux)/.10; aux+=dt*iaux/excitation; }
        double extra_current = 0;
        if (extra_cap > 0) {
            extra_current=(out-extra_voltage)/extra_esr;
            extra_voltage+=dt*extra_current/extra_cap;
        }
        out+=dt*(il-load-igps-ibulk-iaux-extra_current)/cout;
        il=std::max(0.,il+dt*(sw-out-dcr*il)/coil);
        double iq=(fb-out)/rt+fb/rb;
        if (feed_resistance>0) iq+=(fb-vin)/feed_resistance;
        vca+=dt*((sw-out-vca)/ra-iq)/ca;
        vcb+=dt*iq/cb;
        if (!std::isfinite(out) || !std::isfinite(fb)) return 3;
        if (t>=.006) intervals[t<.007 ? 0 : (t<.008 ? 1 : 2)].sample(out,vin,il);
    }
    std::cout<<std::setprecision(12);
    for (auto &a:intervals)
        std::cout<<a.lo<<' '<<a.hi<<' '<<a.outside*dt<<' '<<a.vin_lo<<' '<<a.vin_hi<<' '<<a.peak_current<<'\n';
}

// Volts, amperes, microseconds. No changes to the regulator state.
struct Probe {
    double onCharge=0., offCharge=0., onTime=0., offTime=0., onPeak=0., offPeak=0.;
    double onGate=0., offGate=0., limit=0., sum=0.;
    double lowCap=99., lateCap=99., peakDischarge=0., lateDischarge=0.;
    double rows[2][9]{};
    double tap[2]={99.,99.}, floor[2]={99.,99.},finalV[2]={99.,99.};
    double draw[2]{},gain[2]{}, route=0.,lift=0.;
    void read(const std::string& folder){
        std::ifstream f(folder+"/taps");
        for(auto& line:rows)for(double& value:line)f>>value;
        if(!f)throw std::runtime_error("READ_R164");
        f>>std::ws;if(!f.eof())throw std::runtime_error("EXTRA_R164");
    }
    void sample(const Bridge& b,double pad,double feed,double h,double idle,bool enabled){
        const auto& j=b.current;
        const double back=std::max(-feed,0.);
        if(enabled) {
            onTime+=h*(back>1.e-6);
            onPeak=std::max(onPeak,back);
            onCharge+=h*back;
            onGate+=h;
        } else {
            offTime+=h*(back>1.e-6);
            offPeak=std::max(offPeak,back);
            offCharge+=h*back;
            offGate+=h;
        }
        sum+=h;
        if(idle>=4190.)lateCap=std::min(lateCap,pad);
        lowCap=std::min(lowCap,pad);
        peakDischarge=std::max(peakDischarge,-j[0]);
        if(idle>=4190.)lateDischarge=std::max(lateDischarge,-j[0]);
        for(int i=0;i<2;++i){
            const auto& r=rows[i];
            // Source C162.1. R164.1 is the reciprocal potential probe.
            // Terms are C175,C151,(C184),C152,R415,U151,U152, and two
            // independent burdens for R164 and R160. Preserve the actual
            // output-side sign at the GPS input resistor.
            const double v[7]={j[1],j[2],j[3],j[4],j[5]+j[6]+j[7]+j[9]+j[10],j[8],-feed};
            double d=0.,a=0.;
            for(int k=0;k<7;++k){d+=r[k]*v[k];a+=r[k]*std::abs(v[k]);}
            const double extra=.0012*r[7]+.001*r[8];
            draw[i]=std::max(draw[i],d);
            gain[i]=std::max(gain[i],-d);
            route=std::max(route,a+extra);
            tap[i]=std::min(tap[i],pad-d);
            floor[i]=std::min(floor[i],pad-a-extra);
            if(idle>=4190.)finalV[i]=std::min(finalV[i],pad-a-extra);
        }
    }
};

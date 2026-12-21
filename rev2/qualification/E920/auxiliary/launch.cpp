    // This method is compiled into the same electrically extracted
    // eight-branch model as the steady-state solver. Reference and gain
    // interpolation are hypotheses constrained at the data-sheet points.
    // In startup mode the normal phase field carries the minimum on time.
    void run(ostream &out,ostream &waves) {
        State x;
        for(int i=0;i<n;++i)x.v[i]=prebias;
        x.feed=(prebias-bias)*(1.-feedback_scale);
        const double endref=ref,ss_slew=iss/(1000.*css);
        const double offset0=.85*fbset;
        auto fraction=[&](double ss) {
            if(ss<=offset0)return max(0.,ss-offset)/fbset;
            if(ss<=handoff){
                double w=(ss-offset0)/(handoff-offset0);
                return (.85-offset/fbset)*(1.-w)+.98*w;
            }
            return min(1.,.98+(ss-handoff)/fbset);
        };
        const double t_full=(handoff+.02*fbset-resid)/ss_slew;
        const double start=defer?max(0.,(offset+prebias*fbset/endref-resid)/ss_slew):0.;
        double max_v=0,min_v=1.e9,last_hi=-1.e9,last_lo=1.e9,minbus=1.e9;
        double max_fb=-1.e9,min_good=1.e9,max_i=-1.e9,min_i=1.e9;
        double t_90=-1,t_good=-1,t_75=-1,t_100=-1,t_95=-1,burst=0;
        double ratio=0,t=start,take=0,vmean=0,imean=0,vout=prebias;
        double t_worst=0,t_maxi=0,t_mini=0,lsrev=0;
        int cycles=0,sat=0,limits=0,early=0,late=0;
        double command=0,relref=0,peak_after=-1.e9,min_after=1.e9;
        while(t<t_full+750.){
            ++cycles;
            double origin=t;
            double level=vout*fbset/endref;
            if(cycles==1 || hysteresis==0.)ratio=level<fold1?.25:(level<fold2?.5:1.);
            else if(level>=fold2)ratio=1.;
            else if(level<fold1-hysteresis)ratio=.25;
            else if((level>=fold1 && ratio==.25)||(level<fold2-hysteresis && ratio==1.))ratio=.5;
            if(ratio>=.5 && t_75<0)t_75=t;
            if(ratio>=1. && t_100<0)t_100=t;
            period=1000./(hz*ratio);
            double ramp=slope*(tracking?ratio:1.);
            command=x.integ+kp*x.lowpass;
            bool on=true;
            double a=0.;
            while(t<origin+period-1.e-11) {
                const double age=t-origin;
                double h=min(dt,period-age);
                relref=fraction(resid+(t+h*.5)*ss_slew);
                ref=endref*relref;
                // Preserve compensation state when gm changes. The sense
                // amplifier is current limited independently of its gm.
                gain_ratio=79./245.+(1.-79./245.)*(handoff_gm?
                         (relref>.98?1.:0.):clamp((relref-.85)/.15,0.,1.));
                a=clamp(x.v[2]/vload,0.,1.);
                if(on) {
                    if(age<shift-1.e-10)h=min(h,shift-age);
                    if(age>=period-.100-1.e-10 || x.i[0]>=limitHS ||
                       (age>=shift-1.e-10 && x.i[0]+ramp*age>=command-1.e-10)){
                        on=false;
                        if(x.i[0]>=limitHS-1.e-9)++limits;
                        if(age<shift+.00001 || age>period-.10001) {
                            ++sat;
                            if(t>t_full)++late; else ++early;
                        }
                    } else h=min(h,period-.100-age);
                }
                if(h<=1.e-12)throw runtime_error("startup time step");
                Sample b,e;
                State z=rates(x,a,0.,on,b);
                State next=rk(x,h,a,0.,on,z,e);
                if(on && age>=shift-1.e-10 && next.i[0]+ramp*(age+h)>=command) {
                    const double k=x.i[0]+ramp*age;
                    h*=clamp((command-k)/(next.i[0]+ramp*(age+h)-k),1.e-6,1.);
                    next=rk(x,h,a,0.,on,z,e);
                }
                if(!isfinite(next.i[0]) || !isfinite(e.u[0]))throw runtime_error("diverging startup");
                if(next.i[0]>max_i){max_i=next.i[0];t_maxi=t;}
                if(next.i[0]<min_i){min_i=next.i[0];t_mini=t;}
                if(next.i[0]<-.75)lsrev+=h;
                vout=e.pick;
                double feedback=(ref-e.controller)/endref;
                if(t_90<0 && feedback>=.90)t_90=t;
                if(t_95<0 && feedback>=.95)t_95=t;
                if(t_good<0 && feedback>=.93)t_good=t;
                if(t_good>=0)min_good=min(min_good,feedback);
                const double src=max({e.pre,e.post,e.u[0],e.u[5],e.u[6],e.u[7]});
                const double bottom=min({e.pre,e.post,e.u[0],e.u[5],e.u[6],e.u[7]});
                const double bus=min({e.u[1],e.u[2],e.u[3]});
                if(src>max_v){max_v=src;t_worst=t;}
                max_fb=max(feedback,max_fb);
                min_v=min({min_v,bottom,bus});
                if(t>t_full+200.){
                    peak_after=max(peak_after,next.i[0]);
                    min_after=min(min_after,next.i[0]);
                    last_lo=min(last_lo,bottom);
                    last_hi=max(last_hi,src);
                    minbus=min(minbus,bus);
                    take+=h;
                    vmean+=h*e.u[0];
                    imean+=h*x.i[0];
                }
                if(trace && (t>=burst || (t_90<0&&feedback>.895))){
                    waves<<name<<','<<t<<','<<ref<<','<<resid+t*ss_slew<<','<<feedback<<','<<ratio*hz
                      <<','<<command<<','<<x.i[0]<<','<<on<<','<<e.u[0]<<','<<e.u[2]<<'\n';
                    burst=t+.5;
                }
                t+=h;
                x=next;
            }
        }
        if(take<490. || t_good<0. || t_100<0.)throw runtime_error("incomplete startup");
        out<<name<<','<<cycles<<','<<limits<<','<<sat<<','<<early<<','<<late<<','<<min_i<<','<<max_i<<','<<t_mini<<','<<t_maxi
           <<','<<min_after<<','<<peak_after<<','<<lsrev<<','<<min_v<<','<<max_v<<','<<t_worst<<','<<max_fb<<','<<min_good
           <<','<<last_lo<<','<<last_hi<<','<<minbus<<','<<vmean/take<<','<<imean/take<<','<<start<<','<<t_75<<','<<t_100
           <<','<<t_90<<','<<t_95<<','<<t_good<<','<<t_full<<'\n';
    }
};
int main(int argc,char**argv){
    if(argc!=4)return 2;
    ifstream in(argv[1]); ofstream out(argv[2]),trace(argv[3]);
    if(!in||!out||!trace)return 3;
    out<<setprecision(11)<<"id,cycles,limit_hits,duty_clamps,early_clamps,late_clamps,valley_A,peak_A,valley_us,peak_us,steady_valley_A,steady_peak_A,below_old_reverse_us,min_all_V,max_all_V,at_max_us,FB_max_ratio,FB_min_after93,steady_min_V,steady_max_V,bus_min_V,mean_V,mean_A,begin_us,second_rate_us,full_rate_us,ninety_us,ninetyfive_us,PG93_us,complete_us\n";
    trace<<setprecision(10)<<"id,time_us,setpoint_V,SS_V,VSENSE_ratio,clock_kHz,command_A,IL_A,HS,source_V,bus_V\n";
    try {
        for(;;){Model m;if(!m.read(in))break;m.run(out,trace);}
    }catch(const exception& e){cerr<<e.what()<<'\n';return 4;}
    return out&&trace?0:5;
}

// An illustrative last complete packet, no reinitialization across the
// externally timed transition. This does not model undocumented TI logic.
    double wrap=zero+shift*1000./final_clock;
    double error=0,limit_lo=9,limit_hi=-9,max_post=-9,min_remote=9;
    double min_IL=10,max_IL=-10,peak_fb=0,least_fb=9,post_min=9,post_max=-9;
    int clamps=0,sat=0;
    // Finish the portion of the interval before the next available
    // synchronization edge with diode emulation. Preserve capacitor and
    // compensator state, including local current redistribution.
    while(t<wrap-1.e-10){
        double h=min(dt,wrap-t);
        Sample a,b;
        hold_zero=true;
        x.i[0]=0;
        State k=rates(x,0.,0.,false,a);
        x=rk(x,h,0.,0.,false,k,b);
        t+=h;
    }
    double precommand=x.integ+kp*x.lowpass;
    hold_zero=false;
    period=1000./final_clock;
    while(t<wrap+300.){
        const double origin=t;
        const double cmd=x.integ+kp*x.lowpass;
        bool hs=true;
        while(t<origin+period-1.e-10){
            double u=t-origin;
            double h=min(dt,origin+period-t);
            if(hs){
                if(u<.075-1e-10)h=min(h,.075-u);
                bool trip=u>=.075-1.e-10 && x.i[0]+slope*u>=cmd-1.e-10;
                if(u>=period-.100-1e-10 || x.i[0]>=3.18 || trip){
                    hs=false;
                    if(u<=.07500001 || u>=period-.10000001)clamps++;
                    if(x.i[0]>=3.18)sat++;
                }else if(u<period-.100-1.e-10)h=min(h,period-.100-u);
            }
            Sample a,b;
            State k=rates(x,0.,0.,hs,a);
            State next=rk(x,h,0.,0.,hs,k,b);
            if(hs && u>=.075-1e-10 && next.i[0]+slope*(u+h)>=cmd){
                double entry=x.i[0]+slope*u;
                h*=clamp((cmd-entry)/(next.i[0]+slope*(u+h)-entry),1.e-6,1.);
                next=rk(x,h,0.,0.,hs,k,b);
            }
            min_IL=min({min_IL,x.i[0],next.i[0]});
            max_IL=max({max_IL,x.i[0],next.i[0]});
            limit_lo=min({limit_lo,a.pre,a.post,a.pick,a.u[0],a.u[5],a.u[6],
                       b.pre,b.post,b.pick,b.u[0],b.u[5],b.u[6]});
            limit_hi=max({limit_hi,a.pre,a.post,a.pick,a.u[0],a.u[5],a.u[6],
                       b.pre,b.post,b.pick,b.u[0],b.u[5],b.u[6]});
            max_post=max({max_post,a.u[1],a.u[2],a.u[3],b.u[1],b.u[2],b.u[3]});
            min_remote=min({min_remote,a.u[1],a.u[2],a.u[3],b.u[1],b.u[2],b.u[3]});
            double sensed=(a.pick-2.3547*(ref-a.pick-x.feed))/ref;
            peak_fb=max(peak_fb,sensed);
            least_fb=min(least_fb,sensed);
            if(t>wrap+215.){
                error=max(error,abs(a.pick-ref));
                post_min=min(post_min,a.pick);
                post_max=max(post_max,a.pick);
            }
            if(!isfinite(next.i[0])||abs(next.i[0])>8.||t+h==t)
                throw runtime_error("invalid takeover");
            t+=h;x=next;
        }
        t=origin+period;
    }
    out<<name<<','<<top<<','<<maximum<<','<<zero<<','<<wrap<<','<<precommand
       <<','<<limit_lo<<','<<limit_hi<<','<<max_post<<','<<min_remote
       <<','<<min_IL<<','<<max_IL<<','<<error<<','<<clamps<<','<<sat
       <<','<<least_fb<<','<<peak_fb<<','<<post_min<<','<<post_max<<'\n';
}
};
int main(){
    cout<<setprecision(12)<<"id,packet_peak,remote_packet,zero_us,turn_us,precommand_A,local_min_V,local_max_V,remote_max_V,remote_min_V,min_A,max_A,error_V,clamps,saturated,min_FB,max_FB,steady_min_V,steady_max_V\n";
    double load,target,trigger,clock,memory;
    while(cin>>load>>target>>trigger>>clock>>memory){
        Model m;
        if(!m.read(cin))throw runtime_error("takeover decode");
        m.packet(load,target,trigger,clock,memory,cout);
    }
}

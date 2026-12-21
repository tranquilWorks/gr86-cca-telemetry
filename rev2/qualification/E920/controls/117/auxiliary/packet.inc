// One minimum-current packet at the PFM threshold. No extra pulses
// drawn after reaching the target. Solve diode emulation exactly at
// the winding-current zero, preserving all local branch currents.
void packet(double load,double threshold,double trigger,ostream& out){
    if(base[4] || delta[4] || old)throw runtime_error("card should be off");
    State x;
    double net=0;
    base.fill(0);delta.fill(0);
    base[0]=.0005;
    base[1]=.50*(load-.004);
    base[2]=base[1];
    base[3]=.0035;
    double total=0;
    for(int j:{0,1,2,3,5,6})total+=c[j];
    // Initial constant load is supplied by all six capacitors at equal
    // slew. Initialize voltages for the corresponding DC copper losses.
    for(int j:{1,2,3,5,6})x.i[j]=base[j]-load*c[j]/total;
    for(int j:{0,1,2,3,5,6}){
        x.v[j]=trigger+r[j]*load*c[j]/total;
        if(j)for(int k=0;k<n;++k)x.v[j]-=R[j][k]*x.i[k];
    }
    double t=0,on=0,peak_time=0,zero=0,top=-10,top_time=0,maximum=-1.,vreal=0.;
    double cap_peak=-1,peak_i=0,used=0;
    bool met=false;
    int cycles=0;
    double initial=.0;
    while(t<80.){
        if(cycles++>150)throw runtime_error("packet timeout");
        double origin=t;
        while(t<origin+period-1e-10){
            double u=t-origin;
            bool hs=(!met && u<period-.100-1e-10);
            double h=min(dt,origin+period-t);
            if(hs)h=min(h,origin+period-.100-t);
            hold_zero=(!hs && x.i[0]<=1.e-10);
            if(hold_zero)x.i[0]=0.;
            Sample a,b;
            State k=rates(x,0.,0.,hs,a);
            State next=rk(x,h,0.,0.,hs,k,b);
            if((hs && next.i[0]>threshold) || (!hs && !hold_zero && next.i[0]<0.)){
                h*=clamp(((hs?threshold:0.)-x.i[0])/(next.i[0]-x.i[0]),1.e-6,1.);
                next=rk(x,h,0.,0.,hs,k,b);
            }
            if(t==0.)initial=a.pick;
            double hottest=max({a.pre,a.post,a.pick,a.u[0],a.u[5],a.u[6],
                        b.pre,b.post,b.pick,b.u[0],b.u[5],b.u[6]});
            if(hottest>top){top=hottest;top_time=t;}
            maximum=max(maximum,max({a.u[1],a.u[2],a.u[3],b.u[1],b.u[2],b.u[3]}));
            cap_peak=max(cap_peak,max({x.v[0],x.v[5],x.v[6]}));
            peak_i=max(peak_i,next.i[0]);
            if(hs){used+=vin*h*.5*(x.i[0]+next.i[0]);on+=h;}
            t+=h;x=next;
            if(hs && x.i[0]>=threshold-1.e-9){met=true;peak_time=t;}
            if(met && !hs && x.i[0]<=1.e-9 && !zero)zero=t;
            if(!isfinite(x.i[0])||abs(x.i[0])>3.18||t+h==t)
                throw runtime_error("invalid packet");
        }
        if(zero>0 && t>zero+12.)break;
    }
    if(!zero)throw runtime_error("incomplete minimum packet "+name);
    out<<name<<','<<initial<<','<<peak_i<<','<<on<<','<<peak_time<<','<<zero
        <<','<<used<<','<<cap_peak<<','<<top<<','<<top_time<<','<<maximum<<'\n';
}
};
int main(){
    cout<<setprecision(12)<<"id,initial_pick,peak_A,on_us,peak_us,zero_us,input_uJ,cap_peak_V,local_peak_V,local_time_us,remote_peak_V\n";
    Model m;
    double load,target,trigger;
    while(cin>>load>>target>>trigger){
        if(!m.read(cin))throw runtime_error("packet decode");
        m.packet(load,target,trigger,cout);
        m=Model{};
    }
}

// Units V, A, ohm, us, uC. Positive current enters Y across U152.
struct Exposure {
    int mode=0;
    double rSense=0., ground=0., enR=0., code=0., rail=0., cdelay=0.;
    double enLo=0., enHi=0., snsLo=0., snsHi=0., trip=0., delay=0.;
    double tFault=0., tBlock=0., hold=0., closed=0., reclose=0., tExtra=0.;
    double dx=0., dy=0., duration=0., iGps=0., xoff=0., input=0., capRatio=0.;
    double PG=-1., RUN=-1., gate=-1., EN=-1., SNS=-1., disable=-1., join=-1., rel=-1.;
    double cold=-1., disp=-1., startX=0., startY=0., fX=0., fY=0.;
    double act=0., neg=0., posi=0., attached=0., block=0., xq=0., yq=0., qL=0.;
    double aX=99., aY=99., aB=99., aDeb=99., aPin=99., aEN=99., lastFB=99.;
    double kx=0., ky=0., stress=0., ext=0., X0=0., Y0=0., B0=0., FB0=0.;
    double enLow=0., snsLow=0., snsReady=0., fresh=0., relT=-1., blocked=-1.;
    double qpg=0., qpgmax=0., qfull=0., high=0., isoleak=0., fault=0., pins=0.;
    double rise=0., runrise=0., tR=0., pR=0., aW=0., aX_r=0., aY_r=0.;
    int openCount=0, rejoinCount=0; bool armed=false, faulted=false, released=false;
    std::ofstream file;
    void load(const string& where){
        ifstream f(where+"/study");
        if(!(f>>mode>>rSense>>ground>>enR>>cdelay>>enLo>>enHi>>snsLo>>snsHi>>trip>>delay
             >>tFault>>tBlock>>hold>>closed>>reclose>>tExtra>>dx>>dy>>duration>>iGps>>xoff>>input>>capRatio))
            throw runtime_error("bad study");
        f>>ws;if(!f.eof())throw runtime_error("extra study");
        file.open(where+"/terms.csv"); file<<setprecision(15);
        file<<"us,X,Y,BIAS,EN,joined,SNS_low,cycle_open,off_age,gpst,shunt_A,three,draw_A,digital_A,forward,reverse,on_charge,off_charge,from_X,from_Y,load_X,load_Y,inductor,KCL_X,KCL_Y,reserve_R164,gate_Q152,triggered\n";
    }
    static double Qx(const Network& w){
        return (w.va+w.vb)*w.cc*.5+(w.vr+w.vu)*w.poly*.5+w.vp*w.c1401+w.vx*w.cin
               +w.vGPS*w.cGPS+w.vAna*w.cAna;
    }
    static double Qy(const Network& w){
        double q=0.;
        for(int j=0;j<8;j++)q+=w.bridge.c[j]*w.bridge.voltage[j];
        return q;
    }
    double supply(const Network& w)const{
        return w.X-rSense*w.ycurrent+ground;
    }
    void start(const Network& w,double en){
        if(act==0.) {
            startX=Qx(w);startY=Qy(w);
            X0=w.X;Y0=w.Y;B0=supply(w);FB0=en;
        }
    }
    void save(const Network& w,double il,double ix,double iy,double en,double h,bool iso,bool primary){
        act+=h;
        auto q=w.ycurrent;
        neg+=h*max(0.,-q);posi+=h*max(0.,q);
        attached+=h*iso*max(0.,-q);block+=h*(!iso)*max(0.,-q);
        pR=max(pR,-q);tR+=h*(q<-.100);
        stress+=h*(q<-.10)*(-q-.10);ext+=h*max(0.,-w.physical128);
        xq+=h*(ix+w.dividerCurrent);yq+=h*iy;qL+=h*il;
        aX=min(aX,w.X);aY=min(aY,w.Y);aB=min(aB,supply(w));aEN=min(aEN,en);
        fX=startX-Qx(w); fY=startY-Qy(w);
        kx=max(kx,abs(fX+neg+qL-xq-posi));
        ky=max(ky,abs(fY+posi-yq-neg));
        if(iso) {
            aPin=min(aPin,supply(w));
            aDeb=min(aDeb,w.Y);
            high=max(high,w.Y-supply(w));
        }else isoleak=max(isoleak,-q);
        if(primary)aW+=h;
    }
    void state(const Network& w,const Probe& taps,double en,bool iso,double off,
               double age,double shunt,double three,double a,double b){
        const double floor=min(taps.floor[0],taps.floor[1]);
        file<<act<<','<<w.X<<','<<w.Y<<','<<supply(w)<<','<<en<<','<<iso<<','<<snsLow<<','
            <<faulted<<','<<off<<','<<age<<','<<shunt<<','<<three<<','<<a<<','<<b<<','<<posi<<','
            <<neg<<','<<attached<<','<<block<<','<<fX<<','<<fY<<','<<xq<<','<<yq<<','<<qL<<','
            <<kx<<','<<ky<<','<<floor<<','<<(floor-.048619)/(1.+4420*.00002025)<<','<<openCount<<'\n';
        if(!file)throw runtime_error("state");
    }
    void report(const string& dir) {
        ofstream g(dir+"/limits.csv");g<<setprecision(15);
        g<<"us,warning_us,pwm_us,run_us,first_EN,first_SNS,first_off,first_rejoin,first_release,end_resume,off_count,rejoin_count,X0,Y0,B0,EN0,min_X,min_Y,min_B,min_EN,min_join_B,min_join_Y,max_diff,max_block_A,max_rev_A,over100_us,over100_uC,early_reverse_uC,early_reverse_A,total_reverse_uC,forward_uC,reverse_uC,joined_uC,blocked_uC,reverse128_uC,draw_X,draw_Y,qL,qX,qY,errX,errY,pwm_on_us,loss_gt42_uC,rejoin_rev_A,rejoin_initial_delta_V,first42_X,first42_Y\n";
        g<<act<<','<<gate<<','<<PG<<','<<RUN<<','<<EN<<','<<SNS<<','<<disable<<','<<join<<','<<rel
         <<','<<runrise<<','<<openCount<<','<<rejoinCount<<','<<X0<<','<<Y0<<','<<B0<<','<<FB0
         <<','<<aX<<','<<aY<<','<<aB<<','<<aEN<<','<<aPin<<','<<aDeb<<','<<high<<','<<isoleak
         <<','<<pR<<','<<tR<<','<<stress<<','<<qpg<<','<<qpgmax<<','<<qfull<<','<<posi<<','<<neg
         <<','<<attached<<','<<block<<','<<ext<<','<<xq<<','<<yq<<','<<qL<<','<<fX<<','<<fY
         <<','<<kx<<','<<ky<<','<<aW<<','<<code<<','<<rise<<','<<cold<<','<<aX_r<<','<<aY_r<<'\n';
        if(!g)throw runtime_error("limits");
    }
};

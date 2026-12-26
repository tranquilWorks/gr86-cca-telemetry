// Two local supply banks. The ideal source command is on the protected side.
// Positive source current sees Rfeed. A falling command cannot sink if the
// reverse-blocking option is set. No modeled protection against a short applied
// to the protected node itself. Units are V, A, ohm, microfarad and microsecond.
struct Island {
    int source=0,rule=0;
    double bank=1.,r=0.,rs=0.,isl=0.,vf=.35,slope=.06,fault=0.;
    double a=0.,b=0.,origin=0.,oldView=0.,lastView=0.,old=0.,sampleStep=.025,begin=0.;
    double qpos=0.,qneg=0.,qmac=0.,qaux=0.,qdiode=0.,qInput=0.,qSink=0.,qFet=0.;
    double peak=0.,front=0.,dump=0.,extreme=0.,most=0.,firstCross=-1.,firstBody=-1.,
           minimum=1.e6,lo=1.e6,high=0.,firstActive=-1.,nadir=1.e6,err=0.,
           tEnd=0.,endQ=0.,startQ=0.,dropped=0.,startVolts=0.,beforeRec=1.e6,
           atStart=-1.,atStop=-1.,assertion=-1.,preload=0.,glitch=0.,opened=0.;
    double arm=0.,floor=0.,dv=1.,dr=1.,depth=0.,recgap=0.,reference=0.;
    bool powered=false,measuring=false;
    double ca()const{return 2.2*bank;}
    double cb()const{return 22.3*bank;}
    double cap()const{return ca()*a+cb()*b;}
    double line(double now)const{
        double t=now-arm;
        if(t<0.)return reference;
        const double tr=(reference-floor)/dv;
        if(t<tr)return reference-t*dv;
        const double down=t-tr;
        if(down<depth)return floor;
        if(recgap>0.&&down>=depth+recgap) {
            const double z=down-depth-recgap;
            const double top=min(reference,floor+recgap*dr);
            const double dt=(top-floor)/dv;
            if(z<dt)return top-z*dv;
            return min(reference,floor+max(0.,z-dt-depth)*dr);
        }
        return min(reference,floor+(down-depth)*dr);
    }
    void tick(double z,double v,double T) {
        if(!powered&&z>=-500.&&source) {
            powered=true; a=b=origin=oldView=lastView=reference;
            startQ=cap();begin=z;
        }
        if(!powered)return;
        if(z>=0.&&!measuring) {
            measuring=true;startVolts=b;
        }
        old=oldView; oldView=lastView; lastView=b;
        if(measuring){
            if(b<6.78010997951&&atStart<0.)atStart=z;
            if(b<5.35&&firstCross<0.)firstCross=z;
            if(z<arm+depth)beforeRec=min(beforeRec,b);
            if(z>arm+depth&&b>=7.&&atStop<0.)atStop=z;
            // This extremum is per-controller sample, not per-switch edge.
            dropped=max(dropped,(oldView-b)/T);
        }
        (void)v;
    }
    void step(double h,double u,double current,bool upper,bool off,bool body,double winding,double x) {
        if(!powered)return;
        double src=line(u+h);
        // A fixed upper allowance for ancillary drains tapers only below 1 V.
        const double aux=isl*min(max(b,0.),1.);
        const double draw=aux+current;
        double ga=ca()/h,gb=cb()/h,g=1./r;
        const double rhsA=a*ga,rhsB=b*gb-draw;
        const double thru=g/(gb+g);
        const double ke=ga+g*(1.-thru),be=rhsA+rhsB*thru;
        double an=be/ke;
        // 1 = open to reverse, 2 = low-impedance local fault taking either sign.
        double drive=0.;
        if(src>an||source==2) {
            drive=(src-an)/(rs+1./ke);
            if(fault>0.)drive=min(drive,fault);
            an+=drive/ke;
        }
        const double bn=(rhsB+g*an)/(gb+g);
        const double dQ=ca()*(an-a)+cb()*(bn-b);
        err=max(err,abs(dQ-(drive-draw)*h));
        if(measuring) {
            if(body&&current<0.&&firstBody<0.)firstBody=u;
            if(off&&assertion<0.)assertion=u;
            if(upper&&firstActive<0.)firstActive=u;
            if(body){qdiode+=-current*h;peak=max(peak,-current);}
            if(upper&&current<0.)qFet-=current*h;
            if(u<arm+depth)preload=max(preload,drive);
            else front=max(front,drive);
            dump=max(dump,-drive);
            minimum=min(minimum,bn);
            nadir=min(nadir,x);
            lo=min(lo,winding);
            high=max(high,winding);
            most=max(most,(b-bn)/h);
            extreme=max(extreme,(bn-b)/h);
            if(bn<3.5&&winding<0.)glitch+=h;
            if(off&&bn<3.5)opened+=h;
        }
        qpos+=max(0.,current)*h;
        qneg+=max(0.,-current)*h;
        qmac+=current*h;
        qaux+=aux*h;
        qInput+=max(0.,drive)*h;
        qSink+=max(0.,-drive)*h;
        a=an;b=bn;
        tEnd=u+h;
        endQ=cap();
    }
    void report(const string &dir)const {
        ofstream os(dir+"/island.csv");
        os<<"start_V,min_bank_V,min_bus_V,IL_nadir_A,IL_crest_A,peak_body_A,diode_uC,negative_PWM_uC,"
            "source_uC,source_sunk_uC,auxiliary_uC,switch_uC,posSW_uC,negSW_uC,Qstart_uC,Qend_uC,"
            "imbalance_uC,step_error_uC,source_A,restore_A,sink_A,begin_us,end_us,dv_min_Vus,dv_max_Vus,"
            "mean_fall_Vus,first_watch_us,below535_us,shut_us,first_body_us,restore7_us,negative_under35_us,off35_us,prior_min_V\n";
        os<<setprecision(15)<<startVolts<<','<<minimum<<','<<nadir<<','<<lo<<','<<high<<','<<peak<<','<<qdiode<<','
          <<qFet<<','<<qInput<<','<<qSink<<','<<qaux<<','<<qmac<<','<<qpos<<','<<qneg<<','<<startQ<<','<<endQ<<','
          <<(endQ-startQ-qInput+qSink+qaux+qmac)<<','<<err<<','<<preload<<','<<front<<','<<dump<<','<<begin<<','
          <<tEnd<<','<<most<<','<<extreme<<','<<dropped<<','<<atStart<<','<<firstCross<<','<<assertion<<','
          <<firstBody<<','<<atStop<<','<<glitch<<','<<opened<<','<<beforeRec<<'\n';
        if(!os)throw runtime_error("input KCL");
    }
};


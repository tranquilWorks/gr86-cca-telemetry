// E919 engineering witness. Units in the integrator are V, A, ohm, us and uF.
// Periodic peak-current controller with externally rising SS, diode start,
// and separate UV, sequencer and physical charge states. See README for limits.
#include <array>
#include <cmath>
#include <algorithm>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>
#include <sstream>
using namespace std;
static double pos(double a) { return max(0.,a); }
static double norm(double a) { return clamp(a,0.,1.); }

struct Source {
    // Norton companion of a capacitor in series with loss.
    double g=0,b=0;
    void cap(double v,double c,double r,double h) {
        double k=1/(r+h/c);
        b+=k*v; g+=k;
    }
    void join(const Source& child,double r) {
        double a=1/(1+r*child.g);
        b+=a*child.b; g+=a*child.g;
    }
    double node(double parent,double r) const {
        return (parent+r*b)/(1+g*r);
    }
};
struct Network {
    double cc,poly,rpoly,c1401,cin,cy,rwire,cerY=0,rY=.003,vyC=0,dividerR=12505.;
    double va=0,vb=0,vp=0,vr=0,vu=0,vx=0,vy=0;
    double P=0,A=0,S=0,T=0,X=0,Y=0;
    double ycurrent=0,err=0;
    void prebias(double v) {va=vb=vp=vr=vu=vx=P=A=S=T=X=v;}
    // A and S are the two capacitor arms, P is L121.2, T the incoming tee.
    // X represents +5V near the R128 exit. Y is the switched U151 reservoir.
    void step(double il,double ix,double iy,double h,double imax,double imin) {
        constexpr double rPT=.0013,rTS=.0016,rSA=.0032;
        double rTX=.023+.002,rXY=.055+.159+.025+.020;
        Source a,s,p,t,x,y;
        a.cap(va,cc/2,.004,h);
        a.cap(vr,poly/2,rpoly,h);
        a.cap(vu,poly/2,rpoly+.004,h);
        s.cap(vb,cc/2,.004,h);
        s.g+=1/dividerR;
        s.join(a,rwire*rSA);
        p.cap(vp,c1401,.005,h); p.b+=il;
        t.join(p,rPT*rwire); t.join(s,rTS*rwire);
        x.cap(vx,cin,.010,h); x.b-=ix;
        y.cap(vy,cy,.040,h);
        if(cerY>0)y.cap(vyC,cerY,rY,h);
        y.b-=iy;
        // Solve with conducting U152, then re-solve if CT or reverse clamps.
        Source q=x; q.join(y,rXY);
        Source z=t; z.join(q,rTX);
        T=z.b/z.g; X=q.node(T,rTX); Y=y.node(X,rXY);
        double test=(X-Y)/rXY;
        ycurrent=clamp(test,imin,imax);
        if(test!=ycurrent) {
            x.b-=ycurrent;
            t.join(x,rTX); T=t.b/t.g; X=x.node(T,rTX); Y=(y.b+ycurrent)/y.g;
        }
        S=s.node(T,rTS*rwire); P=p.node(T,rPT*rwire); A=a.node(S,rSA*rwire);
        double residual=il-ix-iy-S/dividerR;
        auto advance=[&](double& v,double pin,double c,double r) {
            double i=(pin-v)/(r+h/c); v+=i*h/c; residual-=i;
        };
        advance(va,A,cc/2,.004); advance(vb,S,cc/2,.004);
        advance(vr,A,poly/2,rpoly); advance(vu,A,poly/2,rpoly+.004);
        advance(vp,P,c1401,.005); advance(vx,X,cin,.010); advance(vy,Y,cy,.040);
        if(cerY>0)advance(vyC,Y,cerY,rY);
        err=max(err,abs(residual));
    }
};

struct Supervisor {
    double sense=0,release=0,en=0,vdd=0,age=0,filter=0;
    bool out=false;
    void step(double v,double h,bool late) {
        // R139/D122/C133 and R132 drive the open-drain release. C135
        // contributes the previous differential charge when OUTA changes.
        double high=late?.413:.400, low=late?.401:.397;
        age=vdd>=1.8?age+h:0.;
        filter=(out?sense<=low:sense>=high)?filter+h:0.;
        if(age<155 || (out&&filter>=9.9)) out=false;
        else if(!out&&filter>=28.1) out=true;
        double j=.000011;
        Source p,b,q;
        p.g=1/4700.+.1/h; p.b=v/4700.+vdd*.1/h-j;
        b.g=1/180000.+1/11000.+.001/h; b.b=v/180000.+sense*.001/h;

        double g=1/1500000.+.000022/h;
        double k=(release-sense)*.000022/h;
        b.b-=k; q.b+=k;
        q.join(b,1/g); q.g+=1/18000.+.001/h; q.b+=release*.001/h; // C141
        if(!out && vdd>=.8)q.g+=1/50.;
        Source t=q; t.join(p,10000);
        release=t.b/t.g;
        vdd=pos(p.node(release,10000));
        if(vdd>25.6) {
            vdd=25.6; release=(q.b+vdd/10000.)/(q.g+1/10000.);
        }
        // Reduced-order follower for the millisecond ramp and crank.
        // Off-source resistance is R126. The conducting channel is a
        // source limiter. Use protection.py for collapse and pin stress.
        double vgs=late?2.:.8;
        double drive=min(v,pos(release-vgs));
        double floor=v*2200./682200.; // R140, R126, C132
        en=max(drive,floor+(en-floor)*exp(-h/(.0015/(1/2200.+1/680000.))));
        if(release>v+vgs)en=min(en,v);
        sense=b.node(release,1/g);
    }
};
struct Range {
    double lo=1e6,hi=-1e6;
    void take(double v) {lo=min(lo,v);hi=max(hi,v);}
};
const array<string,9> names={"start","charge","idle","step","write","release","reload","dip","return"};
struct Log {
    Range P,A,S,T,X,Y,fb,il,vin,ss;
    long pulses=0,cuts=0,blocked=0,steps=0;
    double minPair=1e9,off=1e9,minOn=1e9,imax=0,rise=0;
    double lin=0,charge=0,total=0,mean=0,peakCycle=0,peakMean=0,peak25=0;
    void save(Network &w,double i,double f,double v,double tr,double demand,double h,double ic) {
        P.take(w.P); A.take(w.A); S.take(w.S); T.take(w.T); X.take(w.X); Y.take(w.Y);
        fb.take(f); il.take(i); vin.take(v); ss.take(tr);
        imax=max(imax,demand); rise=max(rise,ic);
        lin+=i*i*h; mean+=i*h; charge+=demand*h; total+=h; ++steps;
    }
};
struct Case {
    string name;
    double line=14, dip=0, load=.821142148, fs=.5, L=18, ref=1.006, cn=39.6, poly=200, esr=.057;
    double tr=11000,gain=1,slope=.18,prebias=0,edge=50, ff=100;
    int side=0; bool late=false,glitch=false, chatter=false;
    double pwm=0,phase=0; bool causal=false,extra=false; int route=0; double backupUs=0.; int yBank=0; double duty=.70,trim=15.; bool discharge=true;
    double leg=.00135, trimError=.007125, cap3=161.945, rise3=3.46, delay3=-1., capP=0, wire=1.;
    string study;
    double sd=.0036;
    double rpulse(double t,double h) const {
        // Exact average of periodic trapezoid over h, with 2 ns command edges.
        double F=pwm*.001, d=duty, rise=.002*F;
        auto prim=[&](double u){
            double j=floor(u),x=u-j;
            return d*j+(x<rise?x*x/(2*rise):x<d?x-rise/2:
                         x<d+rise?d-(d+rise-x)*(d+rise-x)/(2*rise):d);
        };
        double a=fmod(t*F+phase,1.);
        return .655*((prim(a+h*F)-prim(a))/(h*F)-d);
    }
    double divider() const {
        // Two independently signed legs at the specified post-assembly error.
        return 1+10000*(1+leg*side)/(2490*(1-leg*side)+trim*(1-trimError*side));
    }
    double period() const {return 1/fs;}
    double objective() const {return ref*divider()+side*.0006*(1+leg*side);}
};
struct Files {
    ofstream phases,results,events,edges;
    explicit Files(const string& dir):phases(dir+"/phases-HOLD.csv"),results(dir+"/runs-HOLD.csv"),
         events(dir+"/transitions-HOLD.csv"),edges(dir+"/edges-HOLD.csv") {
        if(!phases||!results||!events||!edges)throw runtime_error("output directory");
        for(auto s:{&phases,&results,&events,&edges})*s<<fixed<<setprecision(8);
        results<<"case,VIN,dip_V,external_A,f_kHz,L_uH,Vref,divider,Vset,ceramic_uF,poly_uF,Rleg,ss_ms,loop_scale,slope_A_per_us,prebias_V,edge_us,Cff_pF,corner,late,dt_max_ns,cycles,pulses,limit_hits,blocked,min_pair_ns,short_pairs,min_off_ns,peak_A,negative_A,avg25_fall_mV,raw_fall_mV,PG5_ms,first_guard_ms,RUN_ms,CORE_ms,traffic_ms,traffic_after_return_ms,disables,reset_count,pre_CORE_violations,max_resid_nA,reverse152_A,EN_above_VIN_V,peak3charge_mA,Y_peak_V,backup_peak_mA,U405_route,U405_rise_us,U405_line_floor_V,U405_interrupted_min_V,minimum_effective_off_spare_ns,polyY_uF,cerY_uF,cerY_ohm,pwm_duty,HS_off_floor,first_floor_us,first_floor_S,first_floor_CORE,core_spare_mV,write3charge_mA,write_lead_ms,strict_misses,strict_eligible_samples,dwell_ms,write_us,write_valid_us,write_fault_us,recording,Three_at_RUN_return_V,max_shutdown3V3_V,fitted_P_uF,leg_ppm,trim_ppm,study,return_valid_us,return_fault_us,SD_A,termination\n";
        phases<<"case,phase,us,HS,premature,blocked,minimum_on_ns,minimum_off_ns,minimum_pair_ns,P_min,P_max,A_min,A_max,S_min,S_max,T_min,T_max,X_min,X_max,Y_min,Y_max,FB_min,FB_max,iL_min_A,iL_max_A,iL_RMS_A,rail_spare_mV,FBpp_mV,HS_to_24V_mA,load_avg_mA,load_peak_mA,load_spare_mA,C162_charge_peak_mA,IL_mean_plus_error_mA,IL_spare_mA,cycle_load_peak_mA,cycle_IL_peak_plus_error_mA,avg25_load_peak_mA,P_low_mV,P_high_mV,A_low_mV,A_high_mV,S_low_mV,S_high_mV,T_low_mV,T_high_mV\n";
        events<<"case,us,event,state,VIN,VDD_U123,EN,SS,IL,P,A,S,T,X,Y,RUN,CORE,CPU,traffic,3V3_V,valid_dwell_us\n";
        edges<<"case,phase,start_us,on_ns,off_ns,elapsed_from_previous_start_ns,HS_limit,IL_start_A,IL_linear_end_A,FB_V,S_V,EN,PG5,CORE\n";
    }
};
static void run(Case c,double maxstep,Files& file) {
    Network w{c.cn,c.poly,c.esr,c.side<0?7.7:c.side>0?34.32:18.,c.side<0?7:18.,c.late?598.66:504.66,c.side?1.:.65};
    // The 1 uF U405 input bypass follows the LDO. X and Y have separate charge.
    double c408=c.side<0?.35:1.56;
    if(c.route==0 || c.route==3) w.cin-=c408;
    // Separate the polymer and the local lower-impedance HF branches. Retain a
    // pessimistic lumped comparison. The third trial doubles the HF bank.
    w.cy=c.late?564.:c.side<0?376.:470.;
    w.cerY=(c.side<0?7.777:34.6632)+(c.route==0 || c.route==3?c408:0.);
    if(c.yBank==1){w.cy+=w.cerY;w.cerY=0;}
    if(c.yBank==2){w.cerY+=c.side<0?7.7:34.32;}
    if(c.yBank==3){w.rY=.020;}
    w.dividerR=12490.+c.trim;
    w.prebias(c.prebias);
    // C140 is a second parallel P capacitor with the C1401 part identity.
    // A crossed low-bank case breaks the inherited leg/cap correlation.
    w.c1401=c.capP>0?c.capP:2*w.c1401;
    w.rwire*=c.wire;
    Supervisor uv;
    double T=c.period(),L=c.L,K=2*acos(-1.)*15.46*c.gain;
    double tau=c.side<0?21.:20.;
    double div=c.divider(), top=10000*(1+c.leg*c.side);
    double ib=c.side*60e-9, ratio=1/div;
    double taud=top*ratio*c.ff*1e-6;
    // Evaluate the lead filter with the exponential form of its pole.
    double lag=w.S, fb=(w.S-top*ib)*ratio;
    double t=0,il=0,control=0,integral=0,ss=0,internal=0;
    double firstGuard=-1,pgtime=-1,runtime=-1,coretime=-1,readytime=-1,recover=-1;
    bool on=false,pg=false,iso=false,run=false,core=false,cpu=false,ready=false;
    double pgwait=0,isoin=0,xage=0,offage=1e6,isoPG=0,cpuage=0,runtime3=0,three=0;
    double oilAge=0,gps=0,activity=0,charge=0,snswait=0,runWait=0,gpsAge=0;
    double peakCharge=0,maxOnY=0,maxStartY=0,minLdo=99,dipLdo=99;
    double offSpare=1e9,priorOn=0,avgSum=0,avgTime=0;
    double gpsRamp=c.backupUs>0?c.backupUs:(c.late?1500.:(c.side<0?100.:500.));
    double idle3=0,restart3=-1,late3=-1;
    double recoveryLegal=0,recoveryDenied=0,dwell=0,writeUs=0,legal=0,denied=0,requestLead=-1;
    long misses=0,qualified=0;
    long floors=0;int floorCore=-1;
    double floorAt=-1,floorS=-1,coreSpare=99,writeCharge=0,minimumLead=1e9;
    double trough=0,partial=0,window=0,greatest=0,raw=0,drop=0,prevStart=-1,lastEnd=-1;
    double minpair=1e9,minoff=1e9,high=0,low=0,rev=0,excess=0;
    long pulses=0,cuts=0,skips=0,shorts=0,disables=0,reset=0,early=0,tick=0;
    bool ramp=true;
    array<Log,9> logs{};
    array<int,9> keep{};
    double regage=0,recent=0,filterY=0,filterX=0;
    auto event=[&](const string& label,bool state,double v){
        file.events<<c.name<<','<<t<<','<<label<<','<<state<<','<<v<<','<<uv.vdd<<','<<uv.en<<','<<ss<<','<<il<<','<<w.P<<','<<w.A<<','<<w.S<<','<<w.T<<','<<w.X<<','<<w.Y<<','<<run<<','<<core<<','<<cpu<<','<<ready<<','<<three<<','<<dwell<<'\n';
    };
    for(; t<2900000.;t=++tick*T) {
        double elapsed=readytime<0?-1:t-readytime;
        if(elapsed>=10000 && c.dip==0)break;
        if(recover>=0 && t>recover+6000)break;
        double v=c.line*(c.prebias>0?1:norm(t/1000.));
        if(c.dip>0 && elapsed>=10000) {
            double z=elapsed-10000;
            v=c.line-(c.line-c.dip)*min(norm(z/1000.),norm((15000-z)/1000.));
            if(c.chatter && z>15100 && z<18800)
                v=c.line-(c.line-c.dip)*min(norm((z-15100)/1000.),norm((18800-z)/1000.));
        }
        // Resolve the new sub-nF network separately during supply movement.
        if(t<5000 || (elapsed>=9900 && elapsed<30000)) {
            int n=int(ceil(T/.1));
            for(int i=0;i<n;++i)uv.step(v,T/n,c.late);
        } else uv.step(v,T,c.late);
        excess=max(excess,uv.en-v);
        bool allowed=uv.en>=(on?1.10:1.25)&&v>=3.5;
        bool forced=c.glitch && ((!c.dip && t>3650 && t<3665)||
                                 (c.dip && elapsed>=25070 && elapsed<25087));
        if(forced)allowed=false;
        if(on!=allowed) {
            on=allowed; event("PWM_ENABLE",on,v);
            if(!on){++disables;internal=integral=control=0;}
        }
        if(on) {ss=min(1.23,ss+T/c.tr);internal=min(1.23,internal+T/(c.late?6300:3500));}
        else ss*=exp(-T/44.);
        const double target=min({ss, internal, c.ref});
        const bool emulating=target<c.ref;
        bool ok=on && fb>=c.ref*((c.late?.93:.86)+(pg?0:.025)) && fb<=c.ref*((c.late?1.06:1.13)-(pg?0:.025));
        pgwait=pg!=ok?pgwait+T:0.;
        if(pgwait>=(c.late?220:80) || (!on&&pg)) {
            pg=ok;pgwait=0;event("PG5",pg,v);
            if(pg && pgtime<0)pgtime=t;
        }
        double dt168=(4990./5990.)*(c.late?3432:440);
        isoin+=T/dt168*(w.X/5.99-isoin);
        snswait=(isoin<(c.late?.64:.56)||w.X<2.5)?snswait+T:0.;
        if(iso && snswait>=5){iso=false;offage=xage=0;event("ISO",0,v);}
        if(!iso && isoin>(c.late?.75:.65)&&w.X>2.5){iso=true;event("ISO",1,v);}
        if(iso)xage+=T;else offage+=T;
        bool goodX=iso && w.Y>=(c.late?4.46642:3.58798);
        isoPG=(goodX&&w.X>=(c.late?4.5:4.38))?isoPG+T:0.;
        runWait=(!iso ||w.Y<(c.late?3.953:3.164)||w.X<(c.late?4.50:4.38))?runWait+T:0.;
        bool nextRun=run?runWait<5:isoPG>=(c.late?560000:140000);
        if(run!=nextRun) {
            run=nextRun;
            if(run && runtime<0)runtime=t;
            else if(run)restart3=three;
            if(!run)++reset;
            event("RUN",run,v);
        }
        double old3=three;
        runtime3=run?runtime3+T:0.;
        double ramp3=c.late?2200.:1000.;
        double delay3=c.delay3>=0?c.delay3:c.late?1000.:0.;
        idle3=run?0:idle3+T;
        if(run&&runtime3>delay3)three=min(c.rise3,three+T*c.rise3/ramp3);
        else {
            bool dump=c.discharge && idle3>=150. && w.Y>=2.7;
            three*=exp(-T/((dump?5.15:1000.)*c.cap3));
            if(reset&&idle3>=4200)late3=max(late3,three);
        }
        double stretch=c.late?31411.25:16883.25;
        // C206, its feed, bypass, monitor and dump are absent. Transfer
        // the startup and settling tests to local U151 and remote capacitance.
        charge=c.cap3*pos(three-old3)/T;
        peakCharge=max(peakCharge,charge);
        // U151 RESET clears after 2 to 5 ms following the FB threshold.
        bool nextCore=run && runtime3>delay3+.93*ramp3+(c.late?5000.:2000.) && three>3.19 && pg;
        if(core!=nextCore) {
            core=nextCore; event("CORE",core,v);
            if(core && coretime<0)coretime=t;
            if(core && (w.P<4.9005||w.A<4.9005||w.S<4.9005||w.T<4.9005))++early;
        }
        cpuage=three>3.11605?cpuage+T:0.;
        bool nextCpu=cpuage>=(c.late?420000:180000);
        if(cpu!=nextCpu){cpu=nextCpu;event("CPU",cpu,v);}
        // No secondary reservoir exists. Every high-side period must qualify
        // locally and remain in the guarded domain for a continuous 20 ms.
        bool rails=three-old3>=-1e-9 && run && pg && core && cpu && on && iso && w.X>=4.65 && w.Y>=4.60
                  && three>=3.11605 && three<=3.46 && charge<=.0005 && regage>=T;
        dwell=rails?dwell+T:0.;
        bool strict=rails && dwell>=20000;
        if(strict!=ready) {
            ready=strict;event("TRAFFIC",ready,v);
            if(ready && readytime<0)readytime=t;
        }
        if(ready && c.dip>0 && elapsed>= (c.chatter?28800:25000) && recover<0){recover=t;event("RETURN_TRAFFIC",1,v);}
        bool request=elapsed>=6000 && (elapsed<8000||elapsed>=9000);
        bool writing=elapsed>=7000 && elapsed<8000;
        bool resumed=recover>=0 && t>=recover+2000 && t<recover+3000;
        if(writing) {
            if(strict)++qualified;else ++misses;
            writeCharge=max(writeCharge,charge);
            minimumLead=min(minimumLead,dwell);
            if(requestLead<0)requestLead=dwell;
        }
        // Never mask an adverse step by unilaterally removing the load.
        // Keep it through the start of the dropout until RUN actually falls.
        bool traffic=request && (ready || (run && elapsed>=10000 && reset==0)
                                   || (elapsed>=6000 && elapsed<10000));
        double dir=traffic?1.:-1.;
        filterY+=T/25*(w.Y-filterY);filterX+=T/25*(w.X-filterX);
        gps=clamp(gps+(w.Y>1.2&&w.X>2?T/100:-T/10),0.,1.);
        gpsAge=(c.route==1 ? (w.Y>.9&&w.X>2):c.route==3?core:run)?gpsAge+T:0.;
        double backup=gpsAge>0?.022606+(gpsAge<=gpsRamp?27.72/gpsRamp:0.):0;
        // 8 mA local includes the real, separately modeled sense networks.
        // Retain the stricter stacked allowance as an independent control.
        double xLoss=pos(w.Y)/7271.+.00077*norm(w.Y/.1);
        double local=c.extra?.008:pos(.008-xLoss-pos(w.S)/w.dividerR);
        // E912/stages.py 400 us excitation cap and sensor peak, intentionally
        // held for 1.5 ms. Avoid adding the full sensor increment during writes.
        oilAge=core?oilAge+T:0.;
        double oil=.42870*min(norm(oilAge/400.),norm((2300-oilAge)/400.));
        double sensor=(.085*5.1/(.8*4.65))*(c.load-.15)/(.821142148-.15);
        double digital=c.load-.15-sensor;
        if(c.causal) {
            sensor=.085*5.10/(.80*max(3.5,filterX-.030));
            digital=.655*3.46/(.80*max(3.5,filterY-.030))-.068;
        }
        // Put the +10 mA error into the physical transfer and winding once.
        double ix=(.010+.026+local+.000005+.054995*gps+((c.route==1||c.route==2)?backup:0.)+.001*core
                    +oil)*norm(w.X/4.5);
        // R809 budget retained throughout CPU operation, including idle.
        double iy=xLoss+(cpu?c.sd*3.46/(.8*4.55):0.)+((c.route==1||c.route==2)?0.:backup);
        if(run) {
            // Include the full 250 mA startup allocation plus capacitor charging.
            // Retain the inherited 3.46 V / 4.55 V loss bound.
            double digitalStart=.250*3.46/(.8*4.55);
            double prior=cpu?.068:digitalStart;
            iy+=prior*norm(w.Y/3.5)+3.46/(.8*4.55)*charge;
        }
        const bool slew=iso && xage<500+5.1*stretch;
        double imax=!iso?0:slew?(xage<500?0:(w.cy+w.cerY)/stretch+iy):1e6;
        double imin=(iso&&!slew)||(!iso&&offage<=10)?-1e6:0.;
        int idx=firstGuard<0?0:elapsed<0?1:elapsed<6000?2:elapsed<7000?3:elapsed<8000?4:elapsed<9000?5:elapsed<10000?6:elapsed<25000?7:8;
        auto& m=logs[idx];
        double i0=il, f0=fb, s0=w.S, q0=m.charge, z0=m.mean;
        double dcr=c.side?.037:.022, rh=c.side?.15:.095, rl=c.side?.085:.045;
        double m1=(v-w.P-(rh+dcr)*il)/L;
        // Comparator uses the filtered compensation output sampled at the clock.
        // Slope compensation, valley inhibition and time limits remain distinct.
        double requested=control-il;
        bool fire=on && !(emulating && (fb>=target || requested<=0));
        bool blocked=on&&il>2.3;
        if(blocked) {fire=false; ++skips;++m.blocked;}
        double trial=requested/max(.02,m1+c.slope);
        double limit=(3.2-il)/max(.02,m1);
        bool cut=fire && limit<min(T-.130,trial);
        double ontime=fire?clamp(min(trial,limit),.095,T-.130):0.;
        if(fire) {
            if(ontime>=T-.130-1e-10) {
                if(floors++==0){floorAt=t;floorS=w.S;floorCore=core;}
            }
            if(prevStart>=0) {
                minpair=min(minpair,t-prevStart);m.minPair=min(m.minPair,t-prevStart);
                minoff=min(minoff,t-lastEnd);m.off=min(m.off,t-lastEnd);
                if(t-prevStart<1.001+2*maxstep)++shorts;
                offSpare=min(offSpare,t-lastEnd-(priorOn<.300?.250:.130));
            }
            ++pulses;++m.pulses;
            if(cut){++m.cuts;++cuts;}
            if(keep[idx]<4) {
                ++keep[idx];
                file.edges<<c.name<<','<<names[idx]<<','<<t<<','<<ontime*1e3<<','<<(T-ontime)*1e3<<','<<(prevStart<0?0:(t-prevStart)*1e3)<<','<<cut<<','<<i0<<','<<i0+m1*ontime<<','<<f0<<','<<s0<<','<<uv.en<<','<<pg<<','<<core<<'\n';
            }
            priorOn=ontime;lastEnd=t+ontime;prevStart=t;m.minOn=min(m.minOn,ontime);
        }
        double meanfb=0,subtime=0;
        auto integrate=[&](double duration,bool hs) {
            if(duration<1e-12)return;
            // Resolve 10 ns activity edges separately from each switching period.
            bool slewEdge=(dir>0 ? activity<1 : activity>0);
            double requestedStep=slewEdge?min(maxstep,c.edge/10):maxstep;
            if(c.pwm>0 && (idx==3||idx==4||idx==5||idx==6))
                requestedStep=min(.025,requestedStep);
            int n=max(1,int(ceil(duration/requestedStep)));double h=duration/n;
            double a=taud>0?exp(-h/taud):0;
            for(int j=0;j<n;++j) {
                double gate=hs?v:0.;
                if(!on)gate=il<0?v+.35:-.35;
                double next=il+h*(gate-w.P-((hs?rh:rl)+dcr)*il)/L;
                if((emulating || !on)&&!hs) {
                    if(il>=0)next=pos(next);
                    else if(!on)next=min(0.,next);
                }
                double before=activity;
                activity=norm(activity+dir*h/c.edge);
                double active=(before+activity)/2;
                double sensorLoad=ix+active*sensor*core*norm(w.X/4.5);
                double dc=active*run*norm(w.Y/3.5);
                double digitalLoad=iy+dc*(digital+(c.pwm&&dc?c.rpulse(t+subtime,h):0));
                w.step((il+next)/2,sensorLoad,digitalLoad,h,imax,imin);
                subtime+=h; il=next;
                maxOnY=max(maxOnY,w.Y);
                maxStartY=max(maxStartY,backup);
                if(backup>0) {
                    double pin=(c.route==1||c.route==2)?w.X:w.Y;
                    if(elapsed<10000)minLdo=min(minLdo,pin);
                    else dipLdo=min(dipLdo,pin);
                }
                if(!isfinite(w.P)||abs(w.P)>30)throw runtime_error("diverged");
                lag=a*lag+(1-a)*w.S;
                fb=w.S-(1-ratio)*lag-ib*top*ratio;
                meanfb+=h*fb;
                high=max(high,il); low=min(low,il);
                rev=min(rev,w.ycurrent);
                double load=sensorLoad+w.ycurrent+w.S/w.dividerR;
                m.save(w,il,fb,v,ss,load,h,pos(w.ycurrent-digitalLoad));
                double da=min(25-avgTime,h);
                avgSum+=load*da;avgTime+=da;
                if(avgTime>=25-1e-9) {
                    m.peak25=max(m.peak25,avgSum/25.);
                    avgTime=h-da;avgSum=load*avgTime;
                }
                if(ramp && on && c.prebias==0) {
                    raw=max(raw,w.S); drop=max(drop,raw-w.S);
                    double part=min(25-window,h);
                    partial+=part*w.S; window+=part;
                    if(window>=25-1e-10) {
                        greatest=max(greatest,partial/25.);
                        trough=max(trough,greatest-partial/25.);
                        window=h-part;partial=window*w.S;
                    }
                    if(w.S>=4.9005)ramp=false;
                }
                double spare=min(min({w.P,w.A,w.S,w.T})-4.9005,5.0995-max({w.P,w.A,w.S,w.T}));
                bool inrange=spare>=0;
                if(writing||resumed) {
                    if(writing)writeUs+=h;
                    bool okLoad=load<=.930 && il<=1.25 && !cut && !blocked;
                    bool valid=strict && inrange && w.X>=4.65 && w.Y>=4.60 && okLoad;
                    if(writing)(valid?legal:denied)+=h;
                    if(resumed)(valid?recoveryLegal:recoveryDenied)+=h;
                }
                if(core)coreSpare=min(coreSpare,spare);
                regage=inrange?regage+h:0;
                if(firstGuard<0 && regage>=100)firstGuard=t+subtime-regage;
            }
        };
        integrate(ontime,true);integrate(T-ontime,false);
        m.peakCycle=max(m.peakCycle,(m.charge-q0)/T);
        m.peakMean=max(m.peakMean,(m.mean-z0)/T);
        if(on) {
            double err=target-meanfb/T;
            if(!(emulating&&err<0&&integral<=0))integral=clamp(integral+K*T/tau*err,emulating?0.:-2.,3.2);
            control=clamp(integral+K*err,emulating?0.:-2.,3.2);
        }
        recent=T;
    }
    if(pulses<100 || w.err>1e-8 || recent<=0)throw runtime_error("current balance or startup");
    for(int j=0;j<9;++j) {
        auto&m=logs[j];if(!m.steps)continue;
        double lowv=min({m.P.lo,m.A.lo,m.S.lo,m.T.lo}),highv=max({m.P.hi,m.A.hi,m.S.hi,m.T.hi});
        auto ns=[](double a){return (a>=1e9?-1:a*1000.);};
        file.phases<<c.name<<','<<names[j]<<','<<m.total<<','<<m.pulses<<','<<m.cuts<<','<<m.blocked<<','<<ns(m.minOn)<<','<<ns(m.off)<<','<<ns(m.minPair);
        for(auto x:{m.P,m.A,m.S,m.T,m.X,m.Y,m.fb,m.il})file.phases<<','<<x.lo<<','<<x.hi;
        file.phases<<','<<sqrt(m.lin/m.total)<<','<<min(lowv-4.9005,5.0995-highv)*1e3<<','<<(m.fb.hi-m.fb.lo)*1e3<<','<<(3.2-m.il.hi)*1e3<<','<<m.charge/m.total*1e3<<','<<m.imax*1e3<<','<<930-m.imax*1e3<<','<<m.rise*1e3<<','<<m.mean/m.total*1e3<<','<<930-m.mean/m.total*1e3<<','<<m.peakCycle*1e3<<','<<m.peakMean*1e3<<','<<m.peak25*1e3;
        for(auto x:{m.P,m.A,m.S,m.T})file.phases<<','<<(x.lo-4.9005)*1e3<<','<<(5.0995-x.hi)*1e3;
        file.phases<<'\n';
    }
    file.results<<c.name<<','<<c.line<<','<<c.dip<<','<<c.load<<','<<c.fs*1000<<','<<L<<','<<c.ref<<','<<div<<','<<c.objective()<<','<<c.cn<<','<<c.poly<<','<<c.esr<<','<<c.tr/1000<<','<<c.gain<<','<<c.slope<<','<<c.prebias<<','<<c.edge<<','<<c.ff<<','<<c.side<<','<<c.late<<','<<maxstep*1000<<','<<tick<<','<<pulses<<','<<cuts<<','<<skips<<','<<minpair*1e3<<','<<shorts<<','<<minoff*1e3<<','<<high<<','<<low<<','<<trough*1000<<','<<drop*1000;
    for(auto z:{pgtime,firstGuard,runtime,coretime,readytime,recover<0?-1:recover-readytime-25000})file.results<<','<<(z<0?-1:z/1000.);
    file.results<<','<<disables<<','<<reset<<','<<early<<','<<w.err*1e9<<','<<rev<<','<<excess<<','<<peakCharge*1000<<','<<maxOnY<<','<<maxStartY*1000<<','<<c.route<<','<<gpsRamp<<','<<minLdo<<','<<(dipLdo<99?dipLdo:-1)<<','<<offSpare*1e3<<','<<w.cy<<','<<w.cerY<<','<<w.rY<<','<<c.duty<<','<<floors<<','<<floorAt<<','<<floorS<<','<<floorCore<<','<<coreSpare*1000<<','<<writeCharge*1000<<','<<minimumLead/1000<<','<<misses<<','<<qualified<<','<<requestLead/1000<<','<<writeUs<<','<<legal<<','<<denied<<','<<(denied==0&&legal>=999.9999&&qualified>0?"eligible":"refused")<<','<<restart3<<','<<late3<<','<<w.c1401<<','<<c.leg*1e6<<','<<c.trimError*1e6<<','<<c.study<<','<<recoveryLegal<<','<<recoveryDenied<<','<<c.sd<<','<<(t<2900000?"completed":"timeout")<<'\n';
}
int main(int argc,char **argv) {
    if(argc!=3)throw runtime_error("usage: switched cases.csv outdir");
    Files logs(argv[2]);
    ifstream list(argv[1]); string line;getline(list,line);
    while(getline(list,line)) {
        replace(line.begin(),line.end(),',',' ');
        istringstream row(line);
        Case c;double dt;
        if(!(row>>c.name>>c.line>>c.dip>>c.load>>c.fs>>c.L>>c.ref>>c.cn>>c.poly>>c.esr>>c.tr>>c.gain>>c.slope>>c.prebias>>c.edge>>c.ff>>c.side>>c.late>>c.glitch>>c.chatter>>dt>>c.pwm>>c.phase>>c.causal>>c.extra>>c.route>>c.backupUs>>c.yBank>>c.duty>>c.trim>>c.discharge>>c.leg>>c.trimError>>c.cap3>>c.rise3>>c.delay3>>c.capP>>c.wire>>c.study>>c.sd))throw runtime_error("bad case");
        run(c,dt,logs);cerr<<c.name<<"\n";
    }
}

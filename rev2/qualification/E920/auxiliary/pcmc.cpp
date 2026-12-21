// TPS57112C-Q1 candidate. Eight-port extracted board model.
// Time in us. The current loop and peak-hold law require hardware confirmation.
#include <sstream>
// E9.20 conditional current-mode SW model, microseconds / A / V / uF / uH.
// No host I/O beyond one stimulus stream and two result files.
// The proprietary error amplifier and slope ramp are NOT manufacturer models.
// Recorded failures (including clipping) invalidate the affected operating point.
#include <algorithm>
#include <array>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>
using namespace std;
constexpr int N=8;
// Current indices: L151, C201, C204, C801, U801 and C803, C156, C157, C179.
// K maps series branch current to current into each capacitor including ESR/ESL.
// 0 --- [R,L] --- 1,2,3,5,6,7.   3 --- [RON,Lcard] --- 4.
using Vec=array<double,N>;
using Mat=array<Vec,N>;
constexpr double twopi=6.283185307179586;
struct State {
    Vec i={},v={};
    double lowpass=0,integ=0,bank=0,feed=0;
    State advance(double h,const State &y)const {
        State next=*this;
        for(int j=0;j<N;++j){next.i[j]+=h*y.i[j];next.v[j]+=h*y.v[j];}
        next.lowpass+=h*y.lowpass;
        next.integ+=h*y.integ;
        next.bank+=h*y.bank;
        next.feed+=h*y.feed;
        return next;
    }
};
struct Sample{Vec u={};double ib=0,charging=0,pre=0,post=0,pick=0,tap=0,controller=0;};
struct Model{
    string name;
    int old=0,trace=0,pulses=0,n=0;
    double ref=0,vin=0,hz=0,coil=0,rs=0,es=0,el=0,slope=0,kp=0,zero=0,pole=0;
    double edge=0,shift=0,dt=0,hot=0,ct=0,leak=0,period=0;
    Vec pre{},preL{},post{},postL{},pick{},pickL{};Vec feedR{},feedL{};double bias=0,hsR=.03,lsR=.03,emax=1.,limitHS=2.9;double feedback_scale=0,feedback_top=0;
    double r158=0,r171=0,rb=0,rc=0,hold=0,cff=0,extra=0;
    Vec c={},l={},r={},base={},delta={};
    Mat R={},H={},inv={},K={};
    bool read(istream &in){
        if(!(in>>name))return false;
        in>>old>>trace>>pulses>>ref>>vin>>hz>>coil>>rs>>es>>el>>slope>>kp>>zero>>pole
          >>edge>>shift>>dt>>hot>>ct>>leak>>r158>>r171>>rb>>rc>>hold>>cff>>extra;
        for(auto *arr:{&c,&base,&delta})for(double &a:*arr)in>>a;
        for(Mat *arr:{&R,&H})for(auto &row:*arr)for(double &a:row)in>>a;
        // Installed feedback and tap set required.
        string tail;
        getline(in,tail);
        if(tail.empty())throw runtime_error("missing feedback network");
        {
            istringstream extra_columns(tail);
            if(!(extra_columns>>feedback_scale>>feedback_top) ||
               feedback_scale<2.0 || feedback_top<1000.)
                throw runtime_error("invalid divider");
            for(auto *v:{&pre,&preL,&post,&postL,&pick,&pickL})for(auto &a:*v) extra_columns>>a;
            for(auto *v:{&feedR,&feedL})for(auto &a:*v)extra_columns>>a;
            if(!(extra_columns>>bias>>hsR>>lsR>>emax>>limitHS))throw runtime_error("missing tap");
        }
        if(!in || hz<360 || dt<=0 || edge<=0 || kp<=0)throw runtime_error("bad stimulus");
        // A disconnected switch removes the complete downstream branch.
        if(old)throw runtime_error("unexpected legacy model");
        n=N;
        if(n==4 && (delta[4]!=0 || base[4]!=0))
            throw runtime_error("load commanded into disabled socket");
        period=1000/hz;
        // Positive-definite coupled series inductance H plus K' ESL K.
        H[0][0]+=coil;
        H[4][4]=.005;
        R[4][4]=rc;
        for(int j=0;j<n;++j){
            if(j==4 && !c[j]){
                if(base[j] || delta[j])throw runtime_error("off-state load");
                c[j]=1;inv[j][j]=1;
                continue;
            }
            if(c[j]<=0)throw runtime_error("nonpositive bank");
            K[j][j]=1;
            if(j>0)K[j==4?3:0][j]=-1;
            r[j]=es*((j==0 || j>=5)?1.2:1.);
            l[j]=el*((j==0 || j>=5)?1.2:1.);
            inv[j][j]=1;
        }
        Mat M=H;
        for(int j=0;j<n;++j)for(int k=0;k<n;++k)for(int p=0;p<n;++p)
            M[j][k]+=K[p][j]*K[p][k]*l[p];
        for(int j=0;j<n;++j){
            double d=M[j][j];
            if(d<1e-8)throw runtime_error("indefinite partial inductances");
            for(int k=0;k<n;++k){M[j][k]/=d;inv[j][k]/=d;}
            for(int p=0;p<n;++p)if(j!=p){
                d=M[p][j];
                for(int k=0;k<n;++k){M[p][k]-=d*M[j][k]; inv[p][k]-=d*inv[j][k];}
            }
        }
        return true;
    }

    State rates(const State &x,double a,double da,bool hs,Sample &m)const {
        // Piecewise-linear commanded load plus the very slow E917 shunt.
        // Only E917 senses the auxiliary CT tap. Its load uses the local
        // 1.1 uF core potential, neglecting its own package ripple.
        State z;
        if(old){
            double g=rb/(rb+r158);
            double total=(g*x.v[5]-x.bank)/(r171+.018+g*r158);
            m.charging=total-leak;
            m.ib=(x.v[5]+rb*total)/(rb+r158);
            z.bank=m.charging/ct;
        }
        Vec u={},w={};
        for(int j=0;j<n;++j){
            double ic=-base[j]-delta[j]*a-(j==5?m.ib:0.);
            for(int k=0;k<n;++k)ic+=K[j][k]*x.i[k];
            z.v[j]=ic/c[j];
            u[j]=x.v[j]+r[j]*ic-l[j]*delta[j]*da;
        }
        w[0]=(hs?vin:0.)-(rs+(hs?hsR:lsR))*x.i[0];
        for(int j=0;j<n;++j)for(int k=0;k<n;++k)
            w[j]-=R[j][k]*x.i[k]+K[k][j]*u[k];
        for(int j=0;j<n;++j)for(int k=0;k<n;++k)z.i[j]+=inv[j][k]*w[k];
        for(int j=0;j<n;++j){
            m.u[j]=u[j];
            for(int k=0;k<n;++k)m.u[j]+=l[j]*K[j][k]*z.i[k];
        }
        m.pre=m.u[0];
        m.post=m.u[0];
        m.pick=m.u[0]-bias;
        for (int k=0;k<n;++k) {
            m.pre+=pre[k]*x.i[k]+preL[k]*z.i[k];
            m.post+=post[k]*x.i[k]+postL[k]*z.i[k];
            m.pick+=pick[k]*x.i[k]+pickL[k]*z.i[k];
        }
        m.tap=m.u[0]-bias;
        for(int j=0;j<n;++j)m.tap+=feedR[j]*x.i[j]+feedL[j]*z.i[j];
        double e=ref-m.pick;
        if(cff>0){
            // Normalized beta(s) including optional Cff in pF across the
            // parallel top resistors.
            double beta=1./feedback_scale;
            // C170 has its own top pad. Preserve its voltage, separately
            // from the parallel R155 and R157 DC-weighted pickup.
            double errorC=(ref-m.tap)/beta;
            z.feed=(errorC-e-x.feed)/(beta*feedback_top*cff*1e-6);
            e=errorC-x.feed;
        }
        m.controller=e;
        z.lowpass=twopi*pole*.001*(clamp(e,-emax,emax)-x.lowpass);
        z.integ=twopi*zero*.001*kp*x.lowpass;
        return z;
    }
    State rk(const State& x,double h,double a,double da,bool hs,const State &k1, Sample &end)const{
        Sample s;
        State k2=rates(x.advance(h*.5,k1),a+da*h*.5,da,hs,s);
        State k3=rates(x.advance(h*.5,k2),a+da*h*.5,da,hs,s);
        State k4=rates(x.advance(h,k3),a+da*h,da,hs,end);
        return x.advance(h/6,k1).advance(h/3,k2).advance(h/3,k3).advance(h/6,k4);
    }
    void run(ostream &out,ostream &waves){
        State x;
        double ib=0;
        // Iterate the initial DC solution to remove C206 startup
        // transients from the comparison. U153 is already metered.
        for(int rep=0;rep<8;++rep){
            x.i=base;
            x.i[3]+=base[4];
            x.i[5]=ib;
            for(int j:{1,2,3,5})x.i[0]+=x.i[j];
            double initial=ref+bias;
            for(int k=0;k<n;++k)initial-=pick[k]*x.i[k];
            x.v.fill(initial);
            for(int j=1;j<n;++j){
                if(j==4)x.v[j]=x.v[3];
                for(int k=0;k<n;++k)x.v[j]-=R[j][k]*x.i[k];
            }
            if(old){
                ib=(x.v[5]+rb*leak)/(rb+r158);
                x.bank=x.v[5]-ib*r158-(r171+.018)*leak;
            }
        }
        double to=period*(ref+(rs+lsR)*x.i[0])/(vin-(hsR-lsR)*x.i[0]);
        double half=.5*to*(vin-ref-(rs+hsR)*x.i[0])/coil;
        x.integ=x.i[0]+half+to*slope;
        if(cff>0)for(int j=0;j<n;++j)x.feed+=(pick[j]-feedR[j])*x.i[j]*feedback_scale;
        x.i[0]-=half;
        Vec lo{},hi{};
        lo.fill(1000);hi.fill(-1000);
        if(n==4){lo[4]=hi[4]=0.;}
        double prelo=9,prehi=-9,postlo=9,posthi=-9,picklo=9,pickhi=-9;double hhi=0,hlo=1000,dc=0,peak=-10,valley=10,ton=10,toff=10;
        double branch=0,charge=0,gap=0,recovery=0,neg=0,fb_low=99,fb_high=-99;
        double plateau_low=10,plateau_high=-10,run_min=1e6,run_max=-1e6,idle_min=1e6,idle_max=-1e6,volts=0,now=0;
        double t=0;
        int limits=0,shorts=0,cycles=0;
        const int before=int(ceil(250./period));
        const double first=before*period+shift*period;
        const double interval=hold+45.;
        const double until=first+(pulses-1)*interval+hold+300.;
        double nextSample=first-10;
        while(t<until){
            double origin=t;
            const double cmd=x.integ+kp*x.lowpass;
            bool on=true;
            double ontime=0;
            double forced=0;
            bool extend=(origin<=first+hold-edge && origin+period>first+hold-edge && extra>0.);
            double cycle_sum=0;
            while(t<origin+period-1e-10){
                double u=t-origin;
                double rel=t-first;
                double stop=origin+period;
                double a=0,da=0;
                // Two writes per ordinary trace. Extra pulses exercise retry
                // and chatter without resetting regulator state.
                if(rel< -1e-9)stop=min(stop,first);
                else if(rel<interval*pulses-1e-9){
                    int attempt=int(floor((rel+1e-9)/interval));
                    const double start=first+interval*attempt;
                    double s=t-start;
                    if(s<edge-1e-9){a=max(0.,s/edge);da=1/edge;stop=min(stop,start+edge);}
                    else if(s<hold-edge-1e-9){a=1;stop=min(stop,start+hold-edge);}
                    else if(s<hold-1e-9){a=(hold-s)/edge;da=-1/edge;stop=min(stop,start+hold);}
                    else stop=min(stop,start+interval);
                }
                double h=min(dt,stop-t);
                if(h<=1e-11)throw runtime_error("no progress");
                if(on){
                    if(u<.135-1e-10)h=min(h,.135-u);
                    bool hit=u>=.135-1e-10 && x.i[0]+slope*u>=cmd-1e-10;
                    if(hit && extend){forced=u+extra;extend=false;}
                    if(forced>0 && u+1e-10<forced)h=min(h,forced-u);
                    if(u>=period-.100-1e-10 || x.i[0]>=limitHS ||
                       (forced>0 ? u>=forced-1e-10 : hit)){
                        on=false;ontime=u;
                        if(t>=first && (u<=.13500001 || u>=period-.10000001))++shorts;
                        if(t>=first && x.i[0]>=limitHS-1e-10)++limits;
                    }else if(u<period-.100-1e-10)h=min(h,period-.100-u);
                }
                Sample startv,endv;
                State k=rates(x,a,da,on,startv);
                State next=rk(x,h,a,da,on,k,endv);
                if(on && forced==0 && u>=.135-1e-10 && next.i[0]+slope*(u+h)>=cmd){
                    double start=x.i[0]+slope*u,finish=next.i[0]+slope*(u+h);
                    double frac=clamp((cmd-start)/(finish-start),1.e-6,1.);
                    h*=frac;
                    next=rk(x,h,a,da,on,k,endv);
                }
                if(t>=first-25.){
                    prelo=min({prelo,startv.pre,endv.pre});
                    prehi=max({prehi,startv.pre,endv.pre});
                    postlo=min({postlo,startv.post,endv.post});
                    posthi=max({posthi,startv.post,endv.post});
                    picklo=min({picklo,startv.pick,endv.pick});
                    pickhi=max({pickhi,startv.pick,endv.pick});
                    for(int j=0;j<n;++j){
                        lo[j]=min({lo[j],startv.u[j],endv.u[j]});
                        hi[j]=max({hi[j],startv.u[j],endv.u[j]});
                    }
                    if(rel>=interval*(pulses-1)+hold-20 && rel+h<=interval*(pulses-1)+hold-edge+1e-8){
                        plateau_low=min({plateau_low,startv.u[0],endv.u[0]});
                        plateau_high=max({plateau_high,startv.u[0],endv.u[0]});
                    }
                    peak=max(peak,x.i[0]);valley=min(valley,x.i[0]);
                    // U151 RESET and U202 supervisory limits are separate.
                    double fb=1.-startv.controller/ref;
                    
                    fb_low=min(fb_low,fb);
                    fb_high=max(fb_high,fb);
                    branch=max(branch,startv.ib);
                    charge=max(charge,startv.charging);
                    if(old) gap=max(gap,abs(startv.u[5]-x.bank));
                    neg=min(neg,x.i[4]);
                    if(rel>interval*(pulses-1)+hold+215){
                        recovery=max(recovery,abs(startv.u[0]-ref));
                    }
                    if(trace && t>=nextSample){
                        waves<<name<<','<<rel<<','<<a<<','<<on<<','<<x.i[0]<<','<<cmd
                             <<','<<startv.u[0]<<','<<startv.u[1]<<','<<startv.u[2]<<','<<startv.u[3]
                             <<','<<startv.u[4]<<','<<x.i[4]<<','<<startv.ib<<','<<startv.charging<<','<<x.bank<<'\n';
                        nextSample+=.5;
                    }
                }
                cycle_sum+=h*.5*(startv.u[0]+endv.u[0]);
                if(t>=first-25. && t<first){
                    hhi=max(hhi,startv.u[0]);hlo=min(hlo,startv.u[0]);
                }
                if(!isfinite(next.i[0]) || abs(next.i[0])>30)throw runtime_error("unstable integration "+name);
                t+=h;
                x=next;
            }
            t=origin+period;
            if(t>=first-25 && t<=first+1e-10){volts+=cycle_sum;now+=period;}
            if(t>=first){
                ++cycles;
                ton=min(ton,ontime);toff=min(toff,period-ontime);
                if(t-first>interval*(pulses-1)+hold+200){
                    idle_min=min(idle_min,cycle_sum/period);
                    idle_max=max(idle_max,cycle_sum/period);
                }
                // Averages as separate, observable values. Do not infer the
                // lower regulation limit from the input setpoint alone.
                double prior=t-first;
                if(prior>interval*(pulses-1)+hold-20 && prior<interval*(pulses-1)+hold-edge){
                    run_min=min(run_min,cycle_sum/period);
                    run_max=max(run_max,cycle_sum/period);
                }
            }
        }
        dc=volts/now;
        out<<name<<','<<cycles<<','<<limits<<','<<shorts<<','<<ton<<','<<toff<<','<<valley<<','<<peak<<','
           <<dc<<','<<dc-hlo<<','<<hhi-dc<<','<<run_min<<','<<run_max<<','<<idle_min<<','<<idle_max
           <<','<<fb_low<<','<<fb_high<<','<<recovery<<','<<neg;
        for(int j=0;j<5;++j)out<<','<<lo[j]<<','<<hi[j];
        out<<','<<branch<<','<<charge<<','<<gap<<','<<plateau_low<<','<<plateau_high<<','<<prelo<<','<<prehi<<','<<postlo<<','<<posthi<<','<<picklo<<','<<pickhi
        <<','<<lo[5]<<','<<hi[5]<<','<<lo[6]<<','<<hi[6]<<','<<lo[7]<<','<<hi[7]<<'\n';
    }
};
int main(int argc,char** argv){
    if(argc!=4)return 2;
    ifstream in(argv[1]);
    ofstream out(argv[2]),trace(argv[3]);
    if(!in || !out || !trace)return 3;
    out<<setprecision(11)<<"id,cycles,limit_hits,duty_clamps,min_on_us,min_off_us,valley_A,peak_A,initial_mean_V,initial_down_V,initial_up_V,last_plateau_min_V,last_plateau_max_V,recovered_min_V,recovered_max_V,fb_min_ratio,fb_max_ratio,recovery_error_V,min_U801_A,source_lo,source_hi,C201_lo,C201_hi,C204_lo,C204_hi,C801_lo,C801_hi,J801_lo,J801_hi,legacy_R158_A,legacy_charge_A,legacy_gap_V,plateau_low_V,plateau_high_V,prelo,prehi,postlo,posthi,picklo,pickhi,c156lo,c156hi,c157lo,c157hi,c179lo,c179hi\n";
    trace<<setprecision(10)<<"id,relative_us,load_fraction,HS,IL_A,threshold_A,source_V,C201_V,C204_V,C801_V,J801_V,U801_A,legacy_R158_A,legacy_charge_A,legacy_C206_V\n";
    try{
        for(;;){Model m;if(!m.read(in))break;m.run(out,trace);}
    }catch(const exception& e){cerr<<e.what()<<'\n';return 4;}
    return out&&trace?0:5;
}

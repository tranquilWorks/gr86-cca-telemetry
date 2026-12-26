// Experimental attachment to the issued U121 time solver. Units A, ohm,
// V, microsecond, microhenry and microfarad. Positive load enters VIN.
#include <cstdlib>
#include <sys/wait.h>
#include <unistd.h>
struct Forcing {
    // Equal-time knots are rejected by the loader. The two primitives permit
    // exact charge bins for the PWL signal and for causal rectangular averages.
    struct Knot {double t,amp,slope,charge,twice;};
    vector<Knot> points;
    string out;
    vector<string> branches;
    double offset,step,window,first,second,stop,scale;
    double lastQ=0, delivered=0, rawMax=0, rawMin=0, observed=0, mismatch=0;
    double branchMax=-99,branchMin=99,nearPeak=0,farPeak=0;
    double raw128=-99,pinLoAt=0,pinHiAt=0,minBefore=99,maxBefore=-99;
    double startupMax=0,shuntMax=0,shuntMin=99,shuntAt=0,one=0,ten=0;
    double low=99,high=-99,below=0,above=0,lowX=99,lowY=99,lowGPS=99,lowAna=99;
    double lowP=99,highP=-99,winding=0,excited=0;
    double feedQ=0,loadQ=0,storage=0,initial=0,maxKCL=0;
    int count=0;
    // Three-port companion referred to the already modeled common node.
    double R[3][3],L[3][3],C[2],V[2]{},I[3]{};
    double a1,a2,b1,b2,pin,iprev,feed=0,localKCL=0;
    bool split;
    void load(const string& d) {
        points.clear();
        out=d+"/reply";
        ifstream f(d+"/forcing");
        f>>split>>offset>>step>>window>>first>>second>>stop>>scale;
        for(double& x:C) f>>x;
        for(auto& row:R) for(double& x:row) f>>x;
        for(auto& row:L) for(double& x:row) f>>x;
        if(!f||step<=0||first<=0||second<=first||second>=stop)
            throw runtime_error("invalid pulse parameters");
        string path;
        if(!(f>>path))throw runtime_error("missing signal path");
        f.close();
        f.open(d+"/"+path);
        if(!f)throw runtime_error("missing signal file");
        double t,x;
        while(f>>t>>x) {
            double q=0,z=0;
            if(!points.empty()) {
                auto& k=points.back();
                double h=t-k.t;
                if(h<=0||abs(x)>20) throw runtime_error("waveform");
                k.slope=(x-k.amp)/h;
                q=k.charge+(x+k.amp)*h/2.;
                z=k.twice+h*(k.charge+h*(2*k.amp+x)/6.);
            }
            points.push_back({t,x,0.,q,z});
        }
        if(!f.eof()||points.size()<32||points.front().t!=0||abs(points.back().t-stop)>1.e-8)
            throw runtime_error("truncated pulse");
    }
    // Use one process per alternative, run in strict sequence. The fork
    // occurs before the first forced substep, after the whole powered prelude.
    // Only variants sharing an identical prelude are eligible for batching.
    void plan(const string& d) {
        ifstream f(d+"/branches");
        string name;
        while(f>>name)branches.push_back(d+"/"+name);
        if(branches.empty())throw runtime_error("empty branch set");
        load(branches.front());
    }
    void fan() {
        if(count||lastQ||delivered)throw runtime_error("late branch");
        if(branches.size()==1)return;
        for(const auto& d:branches) {
            pid_t pid=fork();
            if(pid<0)throw runtime_error("fork");
            if(!pid) {
                auto prior=*this;
                load(d);
                if(prior.split!=split)throw runtime_error("changed injection node");
                for(int i=0;i<3;i++)for(int j=0;j<3;j++)
                    if(prior.R[i][j]!=R[i][j]||prior.L[i][j]!=L[i][j])
                        throw runtime_error("changed matrix");
                if(C[0]!=prior.C[0]||C[1]!=prior.C[1])throw runtime_error("changed bank");
                return;
            }
            int status;
            if(waitpid(pid,&status,0)!=pid||!WIFEXITED(status)||WEXITSTATUS(status)!=0)
                throw runtime_error("coupled replay failed in "+d);
        }
        std::_Exit(0);
    }
    double primitive(double t,bool twice)const {
        if(t<=0.)return 0.;
        auto& u=points.back();
        if(t>=u.t)return twice?u.twice+(t-u.t)*u.charge:u.charge;
        auto& k=*(upper_bound(points.begin(),points.end(),t,
            [](double a,const Knot& b){return a<b.t;})-1);
        double h=t-k.t;
        return twice?k.twice+h*(k.charge+h*(.5*k.amp+h*k.slope/6.)):
                     k.charge+h*(k.amp+.5*h*k.slope);
    }
    double charge(double t)const {
        if(t>=stop+window)return scale*points.back().charge;
        return scale*(window==0?primitive(t,false):
                     (primitive(t,true)-primitive(t-window,true))/window);
    }
    double average(double t,double h) {
        double q=charge(t+h),v=(q-lastQ)/h;
        if(abs(v)>25.)throw runtime_error("forcing jump");
        delivered+=v*h;
        lastQ=q;
        return v;
    }
    // At each step use the full reciprocal cap-cap and cap-IC entries
    // of the series line. Derive two capacitor currents a*Vcommon+b.
    void stamp(Source& oil,double i,double h) {
        double z[3][3],hist[3]{};
        for(int j=0;j<3;j++)for(int k=0;k<3;k++){
            z[j][k]=R[j][k]+L[j][k]/h;
            hist[j]+=L[j][k]*I[k]/h;
        }
        double x=z[1][1]+h/C[0],y=z[1][2],u=z[2][2]+h/C[1],det=x*u-y*y;
        double rhs1=hist[1]-V[0]-z[1][0]*i,rhs2=hist[2]-V[1]-z[2][0]*i;
        if(det<=0.)throw runtime_error("nonpassive");
        a1=(u-y)/det;a2=(x-y)/det;
        b1=(u*rhs1-y*rhs2)/det;b2=(x*rhs2-y*rhs1)/det;
        oil.g=a1+a2;oil.b=-(i+b1+b2);
        pin=hist[0]-z[0][0]*i;iprev=i;
    }
    double recover(double common,double h,double& residual) {
        I[0]=iprev;I[1]=a1*common+b1;I[2]=a2*common+b2;
        feed=I[0]+I[1]+I[2];
        localKCL=max(localKCL,abs(feed-(common*(a1+a2)+iprev+b1+b2)));
        V[0]+=h*I[1]/C[0];V[1]+=h*I[2]/C[1];
        residual-=I[1]+I[2];
        return common+pin-(R[0][1]+L[0][1]/h)*I[1]-(R[0][2]+L[0][2]/h)*I[2];
    }
    double stored(double vx,double c)const{return split?C[0]*V[0]+C[1]*V[1]:c*vx;}
    template<class Net> void record(const Net& w,double elapsed,double h,double imposed,
                                    double guard,double il,double supply,double active) {
        double t=elapsed+h;
        ++count;
        if(count==1)excited=active;
        double local=split?feed:supply;
        loadQ+=h*w.iSense;
        feedQ+=h*local;
        storage=stored(w.vx,w.cin)-initial;
        mismatch=max(mismatch,abs(feedQ-loadQ-storage));
        maxKCL=max(maxKCL,w.err);
        if(t<=first){minBefore=min(minBefore,w.u1401);maxBefore=max(maxBefore,w.u1401);return;}
        raw128=max(raw128,w.physical128);
        double a=t-first;
        observed+=h;
        rawMax=max(rawMax,imposed);rawMin=min(rawMin,imposed);
        branchMax=max(branchMax,local);branchMin=min(branchMin,local);
        nearPeak=max(nearPeak,abs(I[1]));farPeak=max(farPeak,abs(I[2]));
        if(shuntMax<guard){shuntMax=guard;shuntAt=a;}
        shuntMin=min(shuntMin,w.physical128);
        if(a-h<1.)one=max(one,guard);
        if(a-h<10.)ten=max(ten,guard);
        if(low>w.u1401)pinLoAt=a;
        if(high<w.u1401)pinHiAt=a;
        low=min(low,w.u1401);high=max(high,w.u1401);
        if(w.u1401<4.68)below+=h;
        if(w.u1401>5.10)above+=h;
        lowX=min(lowX,w.X);lowY=min(lowY,w.Y);
        lowGPS=min(lowGPS,w.vg);lowAna=min(lowAna,w.va2);
        lowP=min(lowP,w.P);highP=max(highP,w.P);
        winding=max(winding,abs(il));
        if(t<stop+window)return;
        if(abs(delivered-scale*points.back().charge)>1e-7||mismatch>1e-7||
           maxKCL>1e-8||localKCL>1e-8||!isfinite(low)||!isfinite(high)||count<1000)
            throw runtime_error("co-simulation closure");
        ofstream file(out);
        file<<setprecision(17);
        for(double v:{excited,observed,delivered,rawMin,rawMax,branchMin,branchMax,nearPeak,
                farPeak,shuntMin,one,ten,shuntMax,shuntAt,startupMax,low,high,below,above,
                lowX,lowY,lowGPS,lowAna,lowP,highP,winding,maxKCL,localKCL,loadQ,feedQ,
                storage,mismatch,raw128,pinLoAt,pinHiAt,minBefore,maxBefore})file<<v<<' ';
        file<<count<<'\n';file.close();
        if(!file)throw runtime_error("pulse output");
        // The replay ends at the last imposed charge bin. Continuing with
        // zero demand would fabricate a regulator turn-off edge.
        std::exit(0);
    }
};
static Forcing pulse;

// Linear passive MNA in volts, amperes, microseconds, uF and uH.
// The active stage is a bandwidth probe with a source-only limiter, not a
// device macromodel. Only the original regression permits negative drive.
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <iomanip>
#include <iostream>
using std::min;
using std::max;

constexpr int N=29;
using Vec=std::array<double,N>;
using Mat=std::array<Vec,N>;
constexpr int REG=0, DEV=1, OIL=2, WIRE=3, CIN=4, A4=5, A5=6, A6=7, A7=8,
    EA=9, OUT=10, SENSE=11, X=12, Y=13, FIRST=14, ICOL=21, STEP=22;
constexpr int P=7; // six loaded caps, one active port

struct Matrix {
    Mat a{},e{};
    Vec b{};
    void r(int i,int j,double z){
        assert(z>0);
        double g=1/z;
        a[i][i]+=g; a[j][j]+=g; a[i][j]-=g; a[j][i]-=g;
    }
    void c(int i,double u){ e[i][i]+=u; }
    void l(int i,int j,int k,double R,double L){
        a[i][k]+=1; a[j][k]-=1;
        a[k][i]-=1; a[k][j]+=1; a[k][k]+=R;
        e[k][k]+=L;
    }
    void rc(int i,int j,double R,double u){r(i,j,R);c(j,u);}
};

// Pivoted Gauss-Jordan solves M X = Y with all right-hand sides at once.
Mat solve(Mat m,Mat y) {
    for(int i=0;i<N;i++){
        int p=i;
        for(int j=i+1;j<N;j++) if(std::abs(m[j][i])>std::abs(m[p][i]))p=j;
        assert(std::abs(m[p][i])>1e-14);
        std::swap(m[i],m[p]);std::swap(y[i],y[p]);
        double g=1/m[i][i];
        for(int k=0;k<N;k++){ m[i][k]*=g; y[i][k]*=g; }
        for(int j=0;j<N;j++) if(j!=i){
            double h=m[j][i];
            for(int k=0;k<N;k++){m[j][k]-=h*m[i][k];y[j][k]-=h*y[i][k];}
        }
    }
    return y;
}

int main(){
    std::ios_base::sync_with_stdio(false);
    std::cin.tie(nullptr);
    std::cout<<std::setprecision(13);
    int tag,model,dir,div;
    // RC branches and loading are read in the order used in response.py.
    while(std::cin>>tag>>model>>dir>>div){
        double set,freq,zeta,limit,edge,branch,branchR,polyR,regC,regR;
        std::cin>>set>>freq>>zeta>>limit>>edge>>branch>>branchR>>polyR>>regC>>regR;
        double leadR,leadL,rs,ls,rf,cin,c504,extra,portC,portR;
        std::cin>>leadR>>leadL>>rs>>ls>>rf>>cin>>c504>>extra>>portC>>portR;
        Matrix h;
        // E y' + A y = b. Include the 850 uA branch close to the eFuse.
        // Sensor idle & standing loads stay at the regulator.
        double pre=branch+(dir>0?.075:0),ix=std::min(branchR,.00085);
        h.b[REG]-=branchR-ix;
        h.b[DEV]-=ix;
        h.l(REG,DEV,X,leadR,leadL);
        h.rc(DEV,CIN,.003,cin);
        h.r(DEV,OIL,rf);
        h.rc(OIL,Y,.003,c504);
        h.l(OIL,WIRE,ICOL,rs,ls);
        for(int i=0;i<P;i++) {
            for(int j=0;j<P;j++){
                double r,l;
                std::cin>>r>>l;
                h.a[FIRST+i][FIRST+j]=r;
                h.e[FIRST+i][FIRST+j]=l;
            }
            if(i<P-1){
                double ci=i==0?.94:i==1?64.:portC;
                double ri=i==0?.003:i==1?polyR:portR;
                h.l(WIRE,STEP+i,FIRST+i,ri,extra);
                h.c(STEP+i,ci);
            }else{
                h.l(WIRE,STEP+i,FIRST+i,0.,0.);
            }
        }
        double ext;
        std::cin>>ext;
        assert(std::cin);
        h.c(STEP+P-1,ext);
        h.b[STEP+P-1]-=pre;
        double d4,d5,d6,d7;
        std::cin>>d4>>d5>>d6>>d7;
        h.rc(REG,A4,d4+(model==2?regR:.21),model==2?regC/2:47*.512);
        h.rc(REG,A5,d5+.21,model>=2?0:47*.512);
        h.rc(REG,A6,d6+(model?regR:0),model==0?.44:model==2?regC/2:regC);
        h.rc(REG,A7,d7,model==0?.94:0.);
        double stage=model?regC+(model==1?94*.512:model==3?47*.512:0):94*.512+1.38;
        double omega=2*std::acos(-1.)*freq/1e6;
        double ap=2*zeta*omega*stage,ai=omega*omega*stage;
        double beta=1;
        int ref=REG;
        if(model==0){
            double top=5350*(1+.0015*dir),bot=1014.3*(1-.0011*dir);
            if(dir<0)top=1/(1/top+1/40.e6);
            beta=bot/(top+bot); ref=SENSE;
            h.r(REG,SENSE,top);h.a[SENSE][SENSE]+=1/bot;
            h.e[REG][REG]+=.2068;h.e[SENSE][SENSE]+=.2068;
            h.e[REG][SENSE]-=.2068;h.e[SENSE][REG]-=.2068;
        }else h.a[SENSE][SENSE]=1;
        h.a[REG][OUT]-=1;
        h.c(EA,1.); h.a[EA][ref]+=ai/beta; h.b[EA]=ai*set;
        h.c(OUT,1/(5*omega));h.a[OUT][OUT]=1;h.a[OUT][EA]=-1;
        h.a[OUT][ref]+=ap/beta;h.b[OUT]=ap*set;
        // Unused slots are identities.
        for(int i=0;i<N;i++){
            if(std::all_of(h.a[i].begin(),h.a[i].end(),[](double x){return x==0;})
             &&h.e[i][i]==0)h.a[i][i]=1.;
        }
        Mat dc{};
        for(int i=0;i<N;i++)dc[i][0]=h.b[i];
        auto init=solve(h.a,dc);
        Vec base{},x{};
        for(int i=0;i<N;i++)base[i]=init[i][0];
        assert(std::abs(base[REG]-set)<1e-8&&base[OUT]>0&&base[OUT]<limit);
        constexpr int last=STEP+P-1;
        double floor=base[last],ceil=floor,srcmin=set,srcmax=set,peak=pre,reverse=-pre,hi=base[OUT],lo=hi,tc=0,t=0;
        constexpr double gamma=.292893218813452476,alpha=(1-gamma)/gamma;
        // Two-stage, stiffly accurate, L-stable SDIRK of order 2. The
        // constant equilibrium cancels, so impulses are in delta coordinates.
        auto block=[&](double end,double dt){
            int count=static_cast<int>(std::ceil((end-t)/dt))*div;
            if(count<=0)return;
            double step=(end-t)/count;
            Mat m{},n{};
            for(int i=0;i<N;i++)for(int j=0;j<N;j++){
                m[i][j]=h.e[i][j]/(gamma*step)+h.a[i][j];
                n[i][j]=h.e[i][j]/(gamma*step);
            }
            Mat p=solve(m,n),in{};
            in[last][0]=-1;in[REG][1]=1;in=solve(m,in);
            assert(1+in[OUT][1]>.05);
            auto stage=[&](const Vec &orig,double now,bool finish){
                double load=-dir*.075*std::min(now/edge,1.);
                Vec y{};
                for(int i=0;i<N;i++){
                    double v=in[i][0]*load;
                    for(int j=0;j<N;j++)v+=p[i][j]*orig[j];
                    y[i]=v;
                }
                // Rank-one solve at a saturated output. Leave the error
                // integrator active so windup can prevent successful recovery.
                double raw=base[OUT]+y[OUT],clamp=max(model?0.:-limit,min(limit,raw));
                double amend=(clamp-raw)/(1+in[OUT][1]);
                if(amend){
                    if(finish)tc+=step;
                    for(int i=0;i<N;i++)y[i]+=amend*in[i][1];
                    assert(std::abs(base[OUT]+y[OUT]+amend-clamp)<1e-10);
                }
                assert(std::isfinite(y[REG])&&std::abs(y[REG])<10);
                return y;
            };
            for(int k=1;k<=count;k++){
                auto a=stage(x,t+(k-1+gamma)*step,false);
                for(int i=0;i<N;i++)a[i]=x[i]+alpha*(a[i]-x[i]);
                auto y=stage(a,t+k*step,true);
                double clamp=max(model?0.:-limit,min(limit,base[OUT]+y[OUT]));
                x=y;
                double port=base[last]+y[last],r=base[REG]+y[REG];
                double fet=(y[DEV]-y[OIL])/rf+pre;
                floor=min(floor,port);ceil=max(ceil,port);
                peak=max(peak,fet);reverse=max(reverse,-fet);
                hi=max(hi,clamp);lo=min(lo,clamp);
                srcmin=min(srcmin,r);srcmax=max(srcmax,r);
            }
            t=end;
        };
        block(edge,.005);block(3.,.008);block(12.,.020);block(80.,.080);block(995.,.40);
        std::cout<<tag<<' '<<floor<<' '<<ceil<<' '<<base[last]+x[last]<<' '<<srcmin<<' '<<srcmax<<' '
                 <<peak<<' '<<reverse<<' '<<hi<<' '<<lo<<' '<<tc<<'\n';
    }
}

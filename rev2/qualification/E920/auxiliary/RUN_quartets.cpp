// High-impedance supervisor handoff. Independent dynamic screening of
// two signed cases of RUN-buffer.cir. Units are mA, mS, nF, us and V.
// The initial state is the settled high plateau, so replay the closest
// corners including actual pickup and previous history with ngspice too.
#include <algorithm>
#include <array>
#include <cmath>
#include <iomanip>
#include <iostream>
using namespace std;
struct State {double raw,gate,en,drain,wire,in;};

// 41 is the overlap witness and 51 is the opposing RUN300 witness.
// These are necessary tests only, all conditions of each witness coexist.
template<bool overlap>
double screen(double r159,double r166,double r167,double r164,double h){
    constexpr double lo=.9875,hi=1.0125;
    constexpr double src=overlap?3.001:5.10;
    constexpr int sign=overlap?-1:1;
    constexpr double vt=overlap?1.:.4, gnd=-sign*.05;
    constexpr double ien=sign*.010,igate=sign*.002;
    const double a=r159*(overlap?lo:hi),b=r166*(overlap?lo:hi),c=r167*hi,d=r164*(overlap?lo:hi);
    // Comparator corner -1, the low 1.60 V rail, 5% R831 pressure.
    const double wire=1.0*hi,top=68.1*hi,low=19.6*lo,bias=470.*1.05;
    const double ri=1./(1./low+1./bias),vref=.08+ri*(1.60/bias-.001);
    const double ga=1./a,gb=1./b,gc=1./c,gd=1./d;
    const double gw=1./wire,gt=1./top,gi=1./ri;
    const double dc=5.1*gd-sign*.011;
    auto mos=[&](double gate){
        const double u=gate-gnd-vt;
        return u>.33?2000.00002:.00002+min(2000.,.25/vt*exp(u/.035));
    };
    const double supply=1./.040, sum=a+b+c;
    const double div=1./(wire+top+ri);
    const double zero=ien*c+igate*(b+c);
    State x{};
    x.raw=(src*supply+zero/sum+vref*div)/(supply+1./sum+div);
    x.gate=x.raw-(x.raw-zero)*a/sum;
    x.en=((x.raw-zero)/sum+ien+igate)*c;
    const double f=mos(x.gate);
    x.drain=(dc+f*gnd)/(gd+f);
    x.wire=x.raw-(x.raw-vref)*wire*div;
    x.in=vref+(x.raw-vref)*ri*div;

    // Trapezoidal endpoint update via the midpoint linear equations.
    // Eliminate input, sense wire, RAW and EN in that order. The only
    // nonlinear term left is channel current between the two FETs.
    const double ce=.100*2./h,cr=.050*2./h,cw=.060*2./h,ci=.05254*2./h;
    const double cm=.100*2./h,cg=2.800*2./h,cd=1.300*2./h;
    const double ai=1./(ci+gt+gi), aw=1./(cw+gw+gt-gt*gt*ai);
    const double ar=1./(cr+gw+ga-gw*gw*aw), ae=1./(ce+gb+gc);
    const double fg=cg+cm+ga+gb-ga*ga*ar-gb*gb*ae;
    double gate_mid=x.gate,te=-1.,td=-1.;
    const int nt=int((overlap?23.:65.)/h);
    for(int k=0;k<nt;++k){
        const double u=min(1.,(k+.5)*h/.020);
        // 20ns falling source and matching open-circuit injection.
        const double raw_drive=.050*u+max(-.050,min(2.,supply*(src+u*(.30-src)-x.raw)))*(1.-.999999*u);
        const double bi=ci*x.in+gi*vref, bw=cw*x.wire+gt*ai*bi;
        const double br=cr*x.raw+raw_drive+gw*aw*bw, be=ce*x.en+ien;
        const double bg=cg*x.gate+cm*(x.gate-x.drain)+igate+ga*ar*br+gb*ae*be;
        const double bd=cd*x.drain+cm*(x.drain-x.gate)+dc;
        double g=2.*x.gate-gate_mid,dr=0.;
        for(int j=0;j<6;++j){
            double conduct=mos(g);
            dr=(bd+conduct*gnd+cm*bg/fg)/(cd+cm+gd+conduct-cm*cm/fg);
            const double next=(bg+cm*dr)/fg;
            const double err=abs(next-g);
            g=next;
            if(err<1.e-10)break;
        }
        gate_mid=g;
        const double r=ar*(br+ga*g),e=ae*(be+gb*g);
        const double w=aw*(bw+gw*r),i=ai*(bi+gt*w);
        State y{2.*r-x.raw,2.*g-x.gate,2.*e-x.en,2.*dr-x.drain,2.*w-x.wire,2.*i-x.in};
        if constexpr(overlap){
            if(te<0. && y.en<=.90)te=h*(k+(x.en-.90)/(x.en-y.en));
            if(td<0. && y.drain>=.30+gnd)td=h*(k+(.30+gnd-x.drain)/(y.drain-x.drain));
            if(te>=0. && td>=0.)return te-td;
        }else if(y.raw<=.30){
            return h*(k+(x.raw-.30)/(x.raw-y.raw));
        }
        x=y;
    }
    return 99.; // explicitly failed timeout, far outside either limit
}

int main(){
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    cout<<setprecision(12);
    double a,b,c,d,step;
    while(cin>>a>>b>>c>>d>>step){
        if(!(a>0&&b>0&&c>0&&d>0&&step>.00009&&step<=.020))return 1;
        cout<<screen<true>(a*.001,b*.001,c*.001,d*.001,step)<<' '
            <<screen<false>(a*.001,b*.001,c*.001,d*.001,step)<<'\n';
    }
    return cin.eof()?0:1;
}

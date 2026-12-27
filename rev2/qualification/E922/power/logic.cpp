// TPS62903 load-side sensitivity in V, A, uH, uF, us. No proprietary loop.
// Five nodes with diagonal capacitor ESR/ESL and four feeder impedances.
// Columns are source, module, SD input, peripherals, socket. No credit for
// auxiliary bypass beyond 3 uF in the low-storage case. See README for bounds.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <string>
using namespace std;
using A=array<double,5>; using I=array<double,4>;
struct State {A v; I i;};
struct Case {int event,corner,sign,phase;double latency,dt;bool old;};
constexpr int from[]={0,1,0,2},to[]={1,2,3,4};
inline double sum(A x){return x[0]+x[1]+x[2]+x[3]+x[4];}
double nominal(int s){
 const double tol=s*(.001+25.e-6*80+.001),a=18000*(1+tol)+s*.05,b=3920*(1-tol)-s*.05;
 return .600*(1+s*.009)*(1+a/b)+s*a*70.e-9;
}
struct Range{double lo=100,hi=-100;void add(double x){lo=min(x,lo);hi=max(x,hi);}};
void transient(Case c,char* out){
 const int m=c.event,k=c.corner;
 const bool hot=k&1,low=k&2,highL=k&4,slow=k&8,starting=m==3||m==4;
 const double v=nominal(c.sign),vin=hot?6.45:8.25,fs=slow?1.85:2.5;
 const double l=highL?1.2:.75,duty=v/vin,pp=v*(1-duty)/(l*fs);
 // C158 and C207 are 10u / 10V KEMET. Cross the two switch
 // capacitor banks independently of upstream C and ESR.
 A C=low?A{39.4,27.6,.35,3.,11.8}:A{87.4,62.2,1.35,10.,40.};
 if(k&32)C[4]=low?40.:11.8;
 if(k&64)C[2]=low?1.35:.35;
 const double e=(hot != bool(k&16))?.010:.002,esl=highL?.002:.00025;
 const A es={e/2.,e/1.5,e,e,e},z={esl/2.,esl/1.5,esl,esl,esl};
 // Three port reduction in branch currents. R[1] includes R827.
 // The near and far cases lump the auxiliary step at U301 or U905.
 // Apply 17 mOhm to the common element only for the previous R153.
 const bool far=k&128;
 const double add=c.old?.017:0.;
 I R={ (hot?.055:.025)+add,hot?.257:.195,
       (far?(hot?.116:.060):(hot?.034:.019))+add,hot?.160:.072};
 const double rm=(far?(hot?.029:.017):(hot?.024:.015))+add;
 const double rs=hot?-.003:-.001;
 const double rx=far?.0004:-.0001;
 auto ir=[&](int j,const I &a) {
  double coupled=j==0?rs*a[1]+rm*a[2] :
                 j==1?rs*a[0]+rx*a[2] :
                 j==2?rm*a[0]+rx*a[1] : 0.;
  return R[j]*a[j]+coupled;
 };
 I H={.008,.007,.012,.006};for(auto& x:H)x*=highL?1.8:.65;
 A a={.0005,.010,.0035,.00915,.011};
 A b={.0005,.240,.0035,.23715,.191};
 if(m==1)b[1]+=.120;
 if(m==2)a={.0005,.240,.0035,.237,.011};
 if(starting){a[1]=b[1]=m==3?.240:.295;a[3]=b[3]=.23715;a[4]=b[4]=0.;b[2]+=.440;}
 if(m==5)a[4]=b[4]=.011;
 // Busy-card host release. Keep the card loaded across both edges,
 // including 7 mOhm near-short, old 206.5 mOhm stress (11)
 // and 135 mOhm DBV upper value (12).
 if(m>=6){
  a[4]=b[4]=.196;b[1]=.360;
  if(m>=7)R[3]=m==7?.144:m==8?.090:m==9?.050:m==10?.007:m==11?.2065:.135;
 }
 const double contact=R[3];
 // Include change of the logic bleed from 1k to 330 ohm.
 a[3]+=.008; b[3]+=.008;
 const double hi=sum(b),lo=sum(a),d=hi-lo;
 // During cold start the socket is initially uncharged. Force U801 input
 // current directly. Do not let its output bank support the source.
 if(starting)H[3]=1e12;
 // B is the reduced incidence matrix. Solve M di/dt = -Ri - B' (Vc + ES*y + Z*dsource/dt).
 double B[5][4]={},W[4][8]={};
 for(int j=0;j<4;++j){B[from[j]][j]=-1;B[to[j]][j]=1;W[j][j]=H[j];W[j][j+4]=1;}
 for(int j=0;j<4;++j)for(int u=0;u<4;++u)for(int h=0;h<5;++h)W[j][u]+=B[h][j]*z[h]*B[h][u];
 for(int j=0;j<4;++j){
  double p=W[j][j];for(auto& x:W[j])x/=p;
  for(int u=0;u<4;++u)if(j!=u){p=W[u][j];for(int h=0;h<8;++h)W[u][h]-=p*W[j][h];}
 }
 State q={{v,v,v,v,v},{a[1]+a[2]+a[4],a[2]+a[4],a[3],a[4]}};
 for(int j=0;j<4;++j)q.v[to[j]]=q.v[from[j]]-ir(j,q.i);
 const double dt=c.dt,on=20.,off=105.,edge=m==3?1.:.09;
 // Unknown control law replaced by explicit delay to current adjustment,
 // then a 65%-available-slope ramp and area-neutral 20us triangular recovery.
 const double up=d*l/(.65*(vin-v)),down=d*l/(.65*v);
 // Account for DC change in stored charge due to feeder IR (C * -R*dI).
 const I stepI={b[1]-a[1]+b[2]-a[2]+b[4]-a[4],b[2]-a[2]+b[4]-a[4],b[3]-a[3],b[4]-a[4]};
 const double dc1=ir(0,stepI);
 const double dc2=dc1+ir(1,stepI);
 const double dc3=ir(2,stepI),dc4=dc2+(b[4]-a[4])*R[3];
 const double dqLoss=C[1]*dc1+C[2]*dc2+C[3]*dc3+(starting?0:C[4]*dc4);
 const double phase=c.phase*.25,lat=c.latency;
 auto ramp=[](double t,double len){return clamp(t/len,0.,1.);};
 auto deriv=[](double t,double len){return (t>=0&&t<len)?1./len:0.;};
 auto rhs=[&](const State& s,double t,State& dq,A& tap,double& i){
  const double y=t*fs+phase,p=y-floor(y);
  i=lo+pp*((p<duty?p/duty:(1-p)/(1-duty))-.5);
  double di=pp*fs*(p<duty?1/duty:-1/(1-duty)),f=0,df=0;
  for(int sign:{1,-1}){
   const double len=sign>0?up:down,t0=t-(sign>0?on:off),u=t0-lat,r=u-len;
   const double fix=(lat+(len-edge)/2.-dqLoss/d)/10.;
   i+=sign*d*(ramp(u,len)+fix*(ramp(r,10.)-ramp(r-10,10.)));
   di+=sign*d*(deriv(u,len)+fix*(deriv(r,10.)-deriv(r-10,10.)));
   f+=sign*ramp(t0,edge);df+=sign*deriv(t0,edge);
  }
  A y0={},acc={};
  for(int h=0;h<5;++h){
   y0[h]=(h==0?i:0)-a[h]-f*(b[h]-a[h]);
   acc[h]=(h==0?di:0)-df*(b[h]-a[h]);
   for(int j=0;j<4;++j)y0[h]+=B[h][j]*s.i[j];
   dq.v[h]=y0[h]/C[h];tap[h]=s.v[h]+es[h]*y0[h]+z[h]*acc[h];
  }
  for(int j=0;j<4;++j){
   dq.i[j]=0.;
   for(int u=0;u<4;++u)dq.i[j]+=W[j][4+u]*(tap[from[u]]-tap[to[u]]-ir(u,s.i));
  }
  for(int j=0;j<4;++j){tap[from[j]]-=z[from[j]]*dq.i[j];tap[to[j]]+=z[to[j]]*dq.i[j];}
 };
 auto step=[](State& r,const State& x,const State& f,double t){
  for(int j=0;j<5;++j)r.v[j]=x.v[j]+t*f.v[j];
  for(int j=0;j<4;++j)r.i[j]=x.i[j]+t*f.i[j];
 };
 Range skew,pins;array<Range,5> volts;Range amps,turn,ss,feed;double plateau=0,restore=0;int count=0,countp=0;
 for(int j=0;j*dt<180.;++j){
  const double t=dt*j;State f,tmp;A tap; double i;
  rhs(q,t,f,tap,i);step(tmp,q,f,dt*.5);rhs(tmp,t+.5*dt,f,tap,i);step(q,q,f,dt);
  if(t<14.)continue;
  if(!isfinite(sum(tap)+i))abort();
  for(int h=0;h<5;++h)volts[h].add(tap[h]);
  amps.add(i);feed.add(abs(tmp.i[0]+tmp.i[2]));
  if(!starting){
   skew.add(tap[1]-tap[4]); // host supply minus socket supply
   pins.add(tap[2]-tap[4]); // C801 to socket, both local grounds
  }
  turn.add(q.i[3]);
  if(t<19.|| (t>90&&t<100))ss.add(tap[0]);
  if(t>170.){restore+=tap[0]-v;++count;}
  if(t>80.&&t<100.){plateau+=tap[0]-v;++countp;}
 }
 int n=sprintf(out,"%d,%d,%d,%d,%.3f,%.4f,%.6f,%.5f,%.5f,%.5f,%.5f",m,k,c.sign,c.phase,c.latency,c.dt,v,lo,hi,amps.lo,amps.hi);
 for(int j=0;j<5;++j)n+=sprintf(out+n,",%.6f,%.6f",volts[j].lo,volts[j].hi);
 sprintf(out+n,",%.5f,%.5f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f\n",turn.lo,turn.hi,ss.lo,ss.hi,restore/count,plateau/countp,starting?0.:skew.lo,starting?0.:skew.hi,starting?0.:pins.lo,starting?0.:pins.hi,contact,feed.hi);
}
int main(int argc,char** argv){
 vector<Case> rows;
 const bool old=argc==3;
 if(argc>3 || (old && string(argv[2])!="27m"))return 2;
 double dt=argc>1?atof(argv[1]):.004;
 if(!(dt>=.001 && dt<=.004))return 2;
 for(double l:{.10,.25,.5,1.,1.5,2.,3.,5.})for(int m=0;m<13;++m)for(int k=0;k<256;++k)
  for(int s:{-1,1})for(int p=0;p<4;++p)rows.push_back({m,k,s,p,l,dt,old});
 vector<char> data(rows.size()*512);
 #pragma omp parallel for schedule(dynamic,4)
 for(int i=0;i<(int)rows.size();++i)transient(rows[i],&data[i*512]);
 puts("event,corner,sign,phase,delay_us,dt_us,set,low_A,high_A,il_min,il_max,source_low,source_high,esp_low,esp_high,in_low,in_high,aux_low,aux_high,card_low,card_high,sd_min_A,sd_max_A,steady_low,steady_high,recover,plateau,skew_lo,skew_hi,pins_lo,pins_hi,contact_ohm,feed_A");
 for(size_t i=0;i<rows.size();++i)fputs(&data[i*512],stdout);
}

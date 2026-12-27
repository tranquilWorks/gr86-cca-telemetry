// Supply break while the host unloads. V, A, uF, uH, us. No switch
// avalanche, IC delay guarantee or actual media model. See LINK.md.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>
using namespace std;
using V=array<double,4>;
struct X {V cap,amp;};
struct Trial {int k;bool filter;double shift,after,bank,lag,dt;};
struct Result {
 double delivery=-1,I=-1,service=10,first=1e6,low=10,peak=0,fixed=0,margin=1e6;
 int recross=0,fail_old=0,early=0;
};
Result solve(Trial c){
 int k=c.k;
 bool hot=k&1,big=k&2,high=k&4;
 const double set=high?3.40878:3.30185;
 // Logic source -> module C201, C204, C207 -> switch IN -> socket.
 // Local card bank is independent. Fixture banks replace installed ones.
 V C={big?87.4:39.4,big?62.2:27.6,k&8?1.35:.35,c.bank};
 // Use the same common processor and SD port reduction as logic.cpp.
 const double rs=hot?-.003:-.001;
 V R={hot?.055:.025,hot?.257:.195,hot?.160:(k&16?.007:.072),0};
 V L={.008,.007,.006,0}; for(double& l:L)l*=hot?1.8:.65;
 const double es=k&16?.010:.002;
 const double low=.016,highA=.47393*1.01,ip=.18367;
 // -100 and +100 designate stationary controls.
 const double pre=c.shift==-100?low:highA,d=abs(c.shift)>=100?0:pre-low;
 const double end=20.,edge=hot?.11:.09,cut=abs(c.shift)>=100?end:end+c.shift;
 double dt=c.dt,di=(hot?1.85:2.5),vin=hot?6.45:8.25;
 double pp=set*(1-set/vin)/((hot?1.2:.75)*di);
 X x={{set,set,set,set},{pre+ip+.0035,ip+.0035,ip,0}};
 auto drop=[&](const V& v,int i){
  return R[i]*v[i]+(i<2?rs*v[1-i]:0.);
 };
 for(int i=0;i<3;++i)x.cap[i+1]=x.cap[i]-drop(x.amp,i);
 auto ramp=[](double x){return clamp(x,0.,1.);};
 auto change=[&](double t,double size,double ir,double width){
  double span=size*(hot?1.2:.75)/(.65*set),v=t-c.lag,u=v-span;
  double tail=(c.lag+.5*(span-width)-ir)*.1;
  return size*(ramp(v/max(span,1.e-6))+tail*(ramp(u*.1)-ramp(u*.1-1.)));
 };
 // Charge correction follows upstream C*dV for the two independent releases.
 double a=R[0]*(C[1]+C[2]+C[3])+rs*(C[2]+C[3]);
 double b=(R[0]+rs)*(C[1]+C[2])+(R[1]+rs)*C[2];
 auto rhs=[&](const X& x,double t,bool open,X& f,V& v){
  double ph=t*di+.25*(k%4);ph-=floor(ph);
  double supply=pre+ip+.0035+pp*(min(ph/(set/vin),(1.-ph)/(1.-set/vin))-.5);
  supply-=change(t-end+edge,d,a,edge)+change(t-cut,ip,b,0.);
  double host=pre-d*ramp((t-end+edge)/edge);
  V y={supply-x.amp[0],x.amp[0]-x.amp[1]-host,x.amp[1]-x.amp[2]-.0035,x.amp[2]-(open?c.after:ip)};
  for(int i=0;i<4;++i){
   f.cap[i]=y[i]/C[i];
   v[i]=x.cap[i]+es*y[i]*(i==0?.5:1.);
  }
  f.amp[3]=0;
  for(int i=0;i<3;++i)f.amp[i]=(i==2&&open)?0.:(v[i]-v[i+1]-drop(x.amp,i))/L[i];
 };
 // R828 over R814+R815 and R816 over R817. Oppose every error.
 const double f=1.010125/.989875;
 const double refLo=1/(1+4.64*f/33),refHi=1/(1+4.64/f/33);
 const double sigLo=1/(1+f/12),sigHi=1/(1+1/f/12);
 double track=x.cap[1],mon=x.cap[3],prior=10,edgeOld=1e6;
 // C812 adds 100 pF at R828. Also replay the unfiltered input.
 const double tr=c.filter?(k&32?.99:.365):(k&32?.540:.025),tm=(k&32)?.022:.300;
 Result r;
 for(int j=0;j*dt<cut+160;++j){
  double t=j*dt;bool op=t>=cut-1.e-9;
  if(op)x.amp[2]=0;
  X g,y;V v;
  rhs(x,t,op,g,v);
  for(int h=0;h<4;++h){
   y.cap[h]=x.cap[h]+.5*dt*g.cap[h];
   y.amp[h]=x.amp[h]+.5*dt*g.amp[h];
  }
  rhs(y,t+.5*dt,op,g,v);
  for(int h=0;h<4;++h){x.cap[h]+=dt*g.cap[h];x.amp[h]+=dt*g.amp[h];}
  track+=(v[1]-track)*dt/(tr+.5*dt);mon+=(v[3]-mon)*dt/(tm+.5*dt);
  if(!isfinite(mon+track+v[2]))abort();
  if(t<4)continue;
  if(!op){
   r.I=max(r.I,abs(y.amp[2]));
   r.delivery=max(r.delivery,v[2]-v[3]);
   r.service=min(r.service,sigLo*mon-refHi*track-.005);
  }
  double z=0;
  switch (k/64) {
   case 0:z=sigHi*mon-refLo*track+.005;break;
   case 1:z=mon*12/13-track*33/37.64+.005;break;
   case 2:z=sigLo*mon-refHi*track+.005;break;
  }
  if(z<=0&&prior>0&&r.first>1e5)r.first=t;
  if(z>0&&prior<=0&&t<=r.first+.82)++r.recross;
  if(mon/2.47<=1.24-.005&&edgeOld>1e5)edgeOld=t;
  prior=z;
  double sep=max(abs(v[1]-v[3]),abs(v[2]-v[3]));
  if(t<=r.first+.8200001){
   r.peak=max(r.peak,sep);r.low=min(r.low,v[3]);
  }
  if(t<=edgeOld+.8200001)r.fixed=max(r.fixed,sep);
  if(sep>=.298)r.margin=min(r.margin,t-r.first-.82);
  if(t>max({edgeOld+.83,r.first+.83,cut+.83})&&sep>.30)break;
 }
 r.early=r.first<cut-1.e-6;
 r.first-=cut;
 r.fail_old=r.fixed>.298;
 return r;
}
int main(int argc,char**argv){
 double dt=argc>=2?atof(argv[1]):.004;
 bool filter=argc<3;
 if(dt<.001||dt>.004)return 2;
 printf("dt_us,C812_pF,bank_uF,lag_us,n,above244,above50at206,peak_A,delivery_mV,armed_mV,latest_us,residual_us,sep_mV,card_min_V,recross,old_max_mV,old_fails,voltage_or_timing_fails\n");
 for(double bank:{8.,8.16,12.,40.})for(double lag:{.1,.5,3.,5.}){
  vector<Trial> p;
  for(int k=0;k<(filter?192:64);++k)for(double draw:{.088,.18367,.244,.248})
   for(double off:{-100.,-15.,-10.,-7.,-5.,-4.,-3.,-2.,-1.5,-1.,-.75,-.5,-.25,-.1,0.,.1,.25,.5,.75,1.,1.5,2.,4.,8.,15.,25.,100.})
    p.push_back({k,filter,off,draw,bank,lag,dt});
  vector<Result> v(p.size());
  #pragma omp parallel for schedule(dynamic,8)
  for(int i=0;i<int(p.size());++i)v[i]=solve(p[i]);
  Result w;w.first=0;int bad=0,old244=0,old206=0;
  for(auto& r:v){
   w.I=max(w.I,r.I);w.delivery=max(w.delivery,r.delivery);w.service=min(w.service,r.service);
   w.first=max(w.first,r.first);w.margin=min(w.margin,r.margin);w.low=min(w.low,r.low);
   w.peak=max(w.peak,r.peak);w.fixed=max(w.fixed,r.fixed);w.fail_old+=r.fail_old;w.recross+=r.recross;
   old244+=r.I>.244;
   old206+=r.I*.2065>.05;
   bad+=r.early||r.recross||r.delivery>.048||r.service<0||r.peak>.298||r.low<2.70||r.margin<0||r.first>150;
  }
  printf("%.3f,%d,%.2f,%.1f,%zu,%d,%d,%.6f,%.4f,%.4f,%.3f,%.3f,%.4f,%.5f,%d,%.4f,%d,%d\n",dt,filter?100:0,bank,lag,v.size(),old244,old206,w.I,w.delivery*1000,w.service*1000,w.first,w.margin,w.peak*1000,w.low,w.recross,w.fixed*1000,w.fail_old,bad);
  fflush(stdout);
 }
}

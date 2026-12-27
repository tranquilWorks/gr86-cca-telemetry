// LM5013-Q1 type-3 COT, nominal transfer and sensitivity. SI in A, V, us, uF, uH.
// The proprietary control and thermal behavior require measurements.
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <algorithm>
#include <vector>
using namespace std;
struct Stats {
 double lo=1e8,hi=-1e8,sum=0,n=0;
 void add(double y){lo=min(lo,y);hi=max(hi,y);sum+=y;++n;}
 double avg(){return sum/max(1.,n);}
};
struct Row{int old,cnr,kind; double v,dt,ra,ron,ref1,ref2,l,cb,rf,r401,vf;};
void test(Row r,char *text) {
 // 13 repeats cold launch and 14/15 repeat the two GPS overlaps
 // with the high-charge logic rail. Keep the original lighter starts.
 const bool loaded=r.kind>=13;
 const int k=r.cnr,m=loaded?(r.kind==13?0:r.kind-7):r.kind;
 const bool old=r.old,hot=k==2||k>=4,high=k==1||k==4||k==5||k==8,fast=k==2||k==3||k==5||k==6||k==8,lg=k==1||k==2||k==5||k==7;
 const double s=k?(high?1:-1):0;
 const double dt=r.dt,ln=r.l*((k==6||k==7||k==8||k==1)?1.20:hot?.75:1),dcr=old?.032:hot?.054:.0325;
 const double R1=r.ref1*(1+s*.003), R2=r.ref2*(1-s*.003);
 const double alpha=R2/(R1+R2),rb=R1*alpha,ref=1.2+(s<0?-.019:.018*s);
 const double ra=r.ra*(1+.003*s),ca=(old?.010:.001)*(1+.05*s),cb=(old?.001:r.cb*1e-6)*(1-.05*s);
 const double tss=fast?1750.:k==1?4750.:3500.;
 const double Ron=r.ron*(1+(k?(fast?-.05:.05):0));
 const double cap=lg?24.8:k?6.85:9.35,rc=hot?.004:.0018;
 // R128 and shared copper, R151 and inlet, GPS, sensor. Includes ESR.
 const double feed=hot?.037:.016,rs=(hot?.101:.040)+(old?0:r.rf)*(hot?1.05:.97), rg=(hot?.150:.073)+(old?0:r.r401)*(hot?1.05:.95),rl=hot?.22:.095;
 const double vf=hot?r.vf:.38, vd=hot?.80:.54,hs=hot?.46:.25;
 const double cap5=lg?42.:k?9.9:18.;
 const double C0=2*cap,C1=cap+(old?.22:.68);
 const double fs=old?(fast?.44:high?.36:.40):fast?2.95:high?1.85:2.44;
 const double wmax=loaded?1.:m==3?.973:m==2?.795:m==5?.795:m==6?.950:.68; // startup current limit, TX, concurrent record
 const double eta=hot?.80:.88,vc=high?3.45:3.333;
 const double rgain=1/rg,sgain=1/rs;
 const double ss=1/(rc+feed),gg=1/(rgain+sgain+ss),ggd=1/(rgain+sgain+ss+1/rl);
 double c=0,d=0,g=0,h=0,u=0,IL=0,x=0,z=0,on=0,off=0,phase=0,ton=0;
 double vin=r.v,prev=0,last=.0,hiFb=0,lf=0;
 Stats L,R,O,S,I,D,A,B,Pk,Hz,Tp,Fb,J,Start,Rboot,wd,cycle,G,ssHz;
 int clusters=0,pulses=0;
 const bool start=m==0;
 const double tail=start?tss+1500:600,edge=tail+120,until=edge+(start?620:390);
 if(!start){c=ref/alpha+.1;d=g=c;h=c-vf;u=5;z=c-ref;}
 double icharge=0,istart=0,icnt=0,tcyc=0;
 auto capeff=[&](double vv){return lg?cap:(cap+(k?6.7:9.3)*max(0.,1.-vv/7.7));};
 for(int j=0; j<until/dt; ++j){
  const double t=j*dt;
  if(m==4||m==11)vin=r.v+4*clamp((t-edge)/(m==11?20.:200.),0.,1.);
  if(m==12)vin=r.v-5.7*clamp((t-edge)/22.8,0.,1.);
  const double buck=(start?.0:(m==1?1.:.020));
  double want=buck;
  if(t>=edge){
   if(start)want=(loaded?.39:.14)*min(1.,(t-edge)/250.);
   else if(m==1)want=.026;
   else if(m==7 || m==8)want=(loaded?.39:.30)*clamp((t-edge)/(loaded?250.:2600.),0.,1.);
   else if(m==6)want=clamp((t-edge)/100.,0.,1.);
   else want=min(1.,.020+(t-edge)/(m==3?3.:1.));
  }
  if(!start)want*=wmax;
  if(m>=9)want=m==9?.240:m>=11?.795:.655;
  if(!old && (!start || t>=edge))want+=.00815; // R154 plus the tracking monitor
  const double ref0=start?ref*min(1.,t/tss):ref;
  // Gate GNSS and the logic buck after U152. Cold start stresses
  // downstream overlap without taking the normal 12 ms delay credit.
  // Hard simultaneous charger outputs each source 27.72 uC.
  // Pulses are separate from the actual EN delay and cold GPS fix.
  const double demand=m==7?1.:.525;
  const double gps=m>=11?.085:m>=9?(t<edge?.055:t-edge<27.72/demand?demand+.055:.085):m>=7?(t<edge?.0002:(t-edge<55.44/demand?demand:.085)):start?(t<tail?.0002:.085):m==6&&t<edge?.0002:m==6&&t<edge+80?.200:.085;
  double ldo=start?(t>tail?.135:.046):.135; // includes one 10 mA allowance
  ldo*=clamp(u/3.,0.,1.);
  const double iLD=clamp((min(5.,max(0.,h-.55))-u)/.31,0.,1.0);
  // At the input node draw pulsed PWM current or its mean plus converter bias.
  double cons=.0;
  if(want>0){
   phase+=dt*fs;
   if(phase>=1)phase-=1.;
   const double duty=clamp(vc/max(5.,d),.1,.84);
   const double ramp=m==5?vc/((old?5.1:.75)*fs)*(1-duty)*(phase/duty-.5):0.;
   cons=(phase<duty?want/eta+ramp:0.)+(old?.004:.010);
  }
  const double tval=ss*(c+rc*IL)+d*sgain+g*rgain;
  double b=tval*gg;
  if(b>h+vf)b=(tval+(h+vf)/rl)*ggd;
  const double id=max(0.,(b-h-vf)/rl),i1=(b-d)/rs,i2=(b-g)/rg;
  const double i28=i1+i2+id;
  const double o=c+rc*(IL-i28);
  const double fb=o+x-z;
  if(on<=0 && off<=0 && fb<ref0 && IL<3.7){
    on=Ron/(vin*2.5);ton=on;
    if(t>tail+20)Tp.add(on);
    if(tcyc>0 && t>tail+20)cycle.add(icnt/tcyc);
    icnt=tcyc=0;
    if(prev>0 && t>tail+30){
      const double p=t-prev;
      if(last>tail+10){
        if(p<1.0)clusters++;
        Pk.add(1/p);
        if(t<edge || t>edge+180)ssHz.add(1/p);
        if(p<2.2 && t<edge){
          Fb.add(hiFb-lf);
          Hz.add(1/p);
        }
      }
    }
    prev=t;last=t;lf=fb;hiFb=fb;
    ++pulses;
  }
  double sw=o;
  if(on>0) {sw=vin-hs*IL;on-=dt;if(on<=0)off=ton<.300?.250:.050;}
  else {if(IL>0)sw=-vd;off-=dt;}
  hiFb=max(hiFb,fb);
  double df=(fb-alpha*o)/rb,ira=(sw-o-x)/ra;
  double ILp=IL;
  IL=max(0.,IL+(sw-o-dcr*IL)*dt/ln);
  x+=(ira-df)*dt/ca;
  z+=df*dt/cb;
  const double ic=.5*(IL+ILp)-i28-o/(R1+R2)+ira-df;
  c+=ic*dt/(start?2*capeff(c):C0);
  d+=(i1-cons)*dt/(start?capeff(d)+(old?.22:.68):C1);
  g+=(i2-gps)*dt/((old?1:2)*(start?capeff(g):cap));
  h+=(id-iLD)*dt/(start?capeff(h):cap);
  u+=(iLD-ldo)*dt/cap5;
  if(start){
    Rboot.add(i28);
    Start.add(IL);
    if(t<tss+20)icharge+=i28*dt;
    if(o>7.15 && !istart)istart=t;
  }
  if(t>tail+10){
    L.add(IL);R.add(i28);G.add(g);O.add(o);D.add(d);S.add(h);I.add(u);B.add(b);
    icnt+=i28*dt;tcyc+=dt;
    if(t>tail+35 && t<edge)A.add(o);
    if(t>edge+250)J.add(o);
    if(t>edge+250)wd.add(i28);
  }

 }
 sprintf(text,"%d,%d,%d,%.4f,%.4f,%.3f,%.3f,%.0f,%.0f,%.5f,%.5f,%.5f,%.5f,%.5f,%.5f,%.5f,%.5f,%.5f,%.5f,%.5f,%.5f,%.5f,%.5f,%.5f,%.4f,%.1f,%.3f,%.1f,%.1f,%.1f,%d,%d,%.6f,%.5f,%.3f\n",
 r.old,k,r.kind,r.v,dt,r.ra,r.ron,R1,R2, A.avg(),J.avg(),O.lo,O.hi,B.lo,D.lo,S.lo,I.lo,L.hi,R.lo,R.hi,wd.avg(),start?Start.hi:0.,start?Rboot.hi:0.,icharge,istart,Tp.hi*1e3, Fb.n?Fb.lo*1e3:0.,Hz.hi*1e3,Pk.hi*1e3, Hz.avg()*1e3,clusters,pulses,cycle.hi,G.lo,ssHz.hi*1e3);
}
int main(int argc,char **argv){
 vector<Row> rows;
 double a=argc>1?atof(argv[1]):47000,ron=argc>2?atof(argv[2]):23.2;
 double dt=argc>3?atof(argv[3]):.002;
 double rt=argc>4?atof(argv[4]):150000,rb=argc>5?atof(argv[5]):29400;
 double l=argc>6?atof(argv[6]):22.,cb=argc>7?atof(argv[7]):1000,rf=argc>8?atof(argv[8]):.75,rg=argc>9?atof(argv[9]):4.7;
 for(int old=argc<=1;old>=0;--old)
 for(int k=0;k<(old?5:9);k++)for(int m=0;m<=(old?12:15);m++)for(double vin:{9.24,9.51,9.81135,9.9411,10.,10.5,10.75,11.,13.,15.7,16.,18.5}){
  if((m==4||m==11) && vin!=10.)continue;
  if(m==12 && vin!=15.7)continue;
  if((m==0 || m==13) && vin<10.)continue;
  rows.push_back({old,k,m,vin,dt,old?10000:a,old?33:ron,old?5360:rt,old?1000:rb,old?10:l,cb,rf,rg,argc>10?atof(argv[10]):.55});
 }
 vector<char> s(rows.size()*768);
 #pragma omp parallel for schedule(dynamic,1) num_threads(6)
 for(int i=0;i<int(rows.size());++i)test(rows[i],s.data()+768*i);
 puts("control,corner,event,Vin,step_us,RA,RON,RF1,RF2,old_V,end_V,min_V,max_V,bus_min,logic_in_min,analog_in_min,ldo_min,winding_peak_A,bus_min_A,bus_peak_A,bus_mean_A,boot_peak_A,boot_bus_A,charge_uC,ready_us,ton_ns,ripple_mV,ccm_kHz,max_kHz,mean_kHz,clusters,pulses,cycle_A,GPS_IN_min,peak_settled_kHz");
 for(int i=0;i<int(rows.size());++i)fputs(s.data()+768*i,stdout);
}

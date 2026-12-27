// Coupled charge-loss sensitivity in V, A, uF, us. Passive responses post-veto.
// Veto 0 = older p26 without D151. 1 = E922 pilot. 2 = spontaneous U121 stop with input still valid.
// 3 = U121 ceases energy transfer at the crossing, before U122 asserts.
// Maximum output capacitance, minimum load after reset. No reverse diode
// clipping on U151. D1402 model at U1401 is a leakage sensitivity.
#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <cstdio>
#include <vector>
using namespace std;
struct Load {double logic,gnss,sensor;};
struct Case {int i,k,inhibit,drive;double dt,leak,clampv;};
void test(Case c,char *str){
 static Load row[]={{.795,.085,.135},{.680,.085,.135},{.240,.052,.070},{.100,.025,.045},{.045,.012,.032},{.020,0,.025},{.973,.105,.140}};
 auto [logic,gnss,sensor]=row[c.i];
 double dt=c.dt;
 bool high=c.k&1,full=c.k&2,fast=c.k&4;
 // C127/8, C151+3, C401/8, C1401, 5V output, logic, card
 double cap=high?25.2:6.8,cv=high?12.2:2.6,cs=full?42.:9.9;
 double cl=full?193.:68.,ck=full?40.:12.;
 double v=fast?10.8:15.95,x=fast?7.06:8.05;
 double Ilogic=3.46*logic/(.82*x)+.006;
 double y=x-Ilogic*.88,z=x-gnss*5.2,h=x-.55,s=5.05,o=3.46,card=3.46;
 double vstop=fast?10.28:9.80, release=1.e8, off=1.e8, loss=1.e8, fail=1.e8;
 double vtrip=fast?6.45:6.15;
 double minhead=9,lowh=9,dump=0,E=0,logic42=0,socket42=0,gmin=10;
 double linew=Ilogic*x+gnss*x+sensor*x+.35;
 double reserve=100,tab=-1,lastgate=0,cross=1.e8;
 // Sudden U121 stop is independent of F1 opening.
 double Rdis=c.inhibit==0?5.60:4.04; // 3R3 + 8%, 0.476 ohm for hot FET and interconnect
 for(int m=0;m<int(14200/dt);m++){
  double t=m*dt;
  if((v<vstop||c.inhibit==2)&&release>1e7)release=t;
  if(release<1.e7 && loss>1.e7)loss=release+(c.inhibit==2?0.:22.);
  if(y<vtrip*.95 && fail>1e7)fail=t+51.;
  off=min(fail,(c.inhibit==1||c.inhibit==3)?loss+7.:1e8);
  const double stop=c.inhibit==3?release:loss;
  bool live=t<off;
  v=max(0.,v-dt*(t<stop?linew/max(7.,v):.001)/cv);
  // The early=3 stress gives no converter credit during detector delay.
  // In all cases retain downstream loads until the actual veto.
  double I1=(x-y)/.88,I2=(x-z)/5.2,I3=max(0.,(x-h-.55)/.22);
  double g=live?gnss*clamp(z/3.4,0.,1.):.00001;
  double u=live?(logic*3.46/(.82*max(y,3.3))+.006):.00050;
  u+=y/(live?4100.:20000.);
  // Same device for D1401 (series from x to h) and D1402 (s to h).
  // Return reverse leakage to the bus. Use conservative shunt threshold.
  I3-=c.leak*clamp((h-x)*10.,0.,1.);
  double sh=max(0.,(s-h-c.clampv)/1.);
  double ldo=clamp((min(5.05,h-.12)-s)/.25,0.,1.);
  double sout=(s/228.+max(0.,sensor-5.05/228.)*(s>4.25?1.:.12)*clamp(s/3.,0.,1.));
  // Force all but bleeder off as soon as VIN falls, for reverse test.
  if(!live && c.drive==2)sout=s/228.;
  if(t>=stop)x=max(0.,x-(I1+I2+I3+.0001)*dt/(2*cap));
  y=max(0.,y+dt*(I1-u)/(cap+.68));
  z=max(0.,z+dt*(I2-g)/(2*cap));
  h=max(0.,h+dt*(I3-ldo-.00010+sh)/cap);
  s=max(0.,s+dt*(ldo-sout-sh)/cs);
  lowh=min(lowh,h-s);
  minhead=min(minhead,y-o);
  if(live)reserve=min(reserve,y-3.46);
  if(!live){
   // In the stuck-channel stress assume U801 still connects all C to 4.2ms.
   bool stuck=c.drive==1;
   double qback=stuck?(card-o)/.410:max(0.,(card-o)/2417.);
   double iext=13.e-6;
   bool shunt=y>2.5 && t>off+295.;
   if(shunt){if(!dump)dump=t;lastgate=t;}
   double q=shunt?o/Rdis:0.;
   E+=q*q*dt*Rdis;
   double internal=c.drive==0 && y>2.2?o/20.:0.;
   o=max(0.,o+dt*(iext+qback-o/(c.inhibit==0?1035.:350.)-q-internal)/cl);
   card=max(0.,card+dt*(-card/350.-qback)/ck);
   if(o<=.30 && cross>1.e7)cross=t;
   if(o>.3)gmin=min(gmin,y);
  }
  if(t>=4200.){logic42=max(logic42,o);socket42=max(socket42,card);}
  if(t>=off+4200.)tab=max(tab,o);
 }
 snprintf(str,600,"%d,%d,%d,%d,%.3f,%.2f,%.2f,%.2f,%.3f,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%.2f,%.2f,%.2f,%.1f\n",
 c.i,c.k,c.inhibit,c.drive,c.dt,c.inhibit==3?release:loss,off,cross,logic42,tab,socket42,minhead,lowh,reserve,gmin,dump,lastgate,lastgate-dump,E);
}
int main(int argc,char **argv){
 vector<Case> rows;
 for(int m=0;m<4;m++)for(int i=0;i<7;i++)for(int k=0;k<8;k++)for(int drive=0;drive<3;drive++)
  rows.push_back({i,k,m,drive,argc>1?atof(argv[1]):.04,argc>2?atof(argv[2]):.010,argc>3?atof(argv[3]):.26});
 vector<char> out(rows.size()*600);
 #pragma omp parallel for num_threads(6)
 for(int i=0;i<int(rows.size());++i)test(rows[i],&out[i*600]);
 puts("load,corner,early,clamp,dt_us,stop_us,inhibit_us,cross_us,logic42_F1,logic42_EN,card42,vin_vs_vos,ldo_head,vin_live,gate_min,dump_us,dump_end_us,duration_us,uJ");
 for(int i=0;i<int(rows.size());i++)fputs(&out[i*600],stdout);
}

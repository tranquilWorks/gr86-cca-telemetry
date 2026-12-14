// Finite-volume solution of div(epsilon grad V)=0 on a closed transverse box.
// Dimensions in mm. Conductor charge in pC/m for a one volt excitation.
#include <array>
#include <vector>
#include <algorithm>
#include <cmath>
#include <iostream>
#include <iomanip>
#include <cassert>
using namespace std;
using Metals=array<vector<pair<double,double>>,6>;
struct Result {double C,imbalance;array<double,6> ground;int steps;};
Result solve(int layer, double width,const Metals& planes,int r,bool plates=false){
 const int w=200*r+1,h=108*r+1;double dx=.034/r;
 int a[]={30*r,38*r,44*r,62*r,68*r,75*r},b[]={32*r,39*r,45*r,63*r,69*r,77*r};
 vector<double> V(w*h,0),dy(h,dx),ep(h,1),up(h),dn(h),side(h);
 vector<int> role(w*h,0);
 for(int j=0;j<h;j++){
  if(j>=a[0]&&j<b[5]) ep[j]=((j>=b[1]&&j<a[2])||(j>=b[3]&&j<a[4]))?4.6:4.4;
  if((j>=b[1]&&j<a[2])||(j>=b[3]&&j<a[4]))dy[j]=.160/(5*r);
  if(j>=b[2]&&j<a[3])dy[j]=.574/(17*r);
  for(int m=0;m<6;m++)if(j>=a[m]&&j<b[m])dy[j]=.035/r;
  if((j>=b[0]&&j<a[1])||(j>=b[4]&&j<a[5]))dy[j]=.203/(6*r);
  for(int i=0;i<w;i++){
   double x=(i-w/2)*dx;
   for(int m=0;m<6;m++)if(j>=a[m]&&j<=b[m]){
    for(auto [p,q]:planes[m])if(x>=p-1e-10&&x<=q+1e-10)role[j*w+i]=-1-m;
    if(layer==m && abs(x)<=width/2+1e-9){assert(!role[j*w+i]);role[j*w+i]=1;V[j*w+i]=1;}
   }
  }
 }
 for(int j=0;j<h;j++){
  up[j]=j?ep[j-1]*dx/dy[j-1]:0;
  dn[j]=j<h-1?ep[j]*dx/dy[j]:0;
  side[j]=.5*((j?ep[j-1]*dy[j-1]:0)+(j<h-1?ep[j]*dy[j]:0))/dx;
 }
 // Zero normal flux at the box. Half control volumes on boundaries.
 double omega=2/(1+5./max(w,h));int step;
 for(step=0;step<18000;step++){
  double err=0;
  for(int color=0;color<2;color++)for(int j=0;j<h;j++){
   double norm=omega/(2*side[j]+up[j]+dn[j]);
   for(int i=(j+color)&1;i<w;i+=2){
    int k=j*w+i;if(role[k])continue;
    double e=norm*(side[j]*(V[i?k-1:k+1]+V[i<w-1?k+1:k-1]-2*V[k])
      +up[j]*(V[j?k-w:k]-V[k])+dn[j]*(V[j<h-1?k+w:k]-V[k]));
    err=max(err,abs(e));V[k]+=e;
   }
  }
  if(err<3e-8)break;
 }
 assert(step<18000);
 Result res{};res.steps=step;
 for(int j=0;j<h;j++)for(int i=0;i<w;i++){
  int k=j*w+i;if(!role[k])continue;
  double charge=8.8541878128*(side[j]*(2*V[k]-V[i?k-1:k]-V[i<w-1?k+1:k])+
     (i==0||i==w-1?.5:1.)*(up[j]*(V[k]-V[j?k-w:k])+dn[j]*(V[k]-V[j<h-1?k+w:k])));
  if(role[k]==1)res.C+=charge;else res.ground[-1-role[k]]-=charge;
  res.imbalance+=charge;
 }
 assert(res.C>0 && abs(res.imbalance/res.C)<.001);
 return res;
}
int main(){
 cout<<setprecision(10);
 Metals plane;plane[1]={{-4.,4.}};
 for(int r:{1,2}){
  // 6.8 mm parallel plates on opposite sides of a 0.203 mm dielectric.
  double expected=8.8541878128*4.4*6.8/.203;
  auto p=solve(0,7,plane,r,true);
  cerr<<r<<" plate pF/m "<<p.C<<" theory "<<expected<<"\n";
  assert(abs(p.C/expected-1)<.0001);
 }
 int k,l;double width;
 cout<<"section,layer,mesh_factor,C_pF_m,restored_pF_m,ratio,front_fraction,in1_fraction,in2_fraction,in3_fraction,in4_fraction,back_fraction,charge_residual,iterations\n";
 while(cin>>k>>l>>width){
  Metals metal;
  for(auto& intervals:metal){int n;cin>>n;while(n--){double x,y;cin>>x>>y;intervals.emplace_back(x,y);}}
  for(int r=1;r<=(k<10?2:1);r++){
   auto z=solve(l,width,metal,r);
   auto restored=metal;restored[l<3?1:4]={{-4.,4.}};
   auto full=solve(l,width,restored,r);
   cout<<k<<","<<l<<","<<r<<","<<z.C<<","<<full.C<<","<<z.C/full.C;
   for(double c:z.ground)cout<<","<<c/z.C;
   cout<<","<<z.imbalance/z.C<<","<<z.steps<<endl;
  }
 }
}

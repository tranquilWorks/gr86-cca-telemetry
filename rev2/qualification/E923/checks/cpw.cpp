// Symmetric coupled rectangular traces. Quasi-TEM extraction from the charge
// at unit potential in the dielectric and in vacuum. Dimensions in mm.
#include <algorithm>
#include <cmath>
#include <iostream>
#include <vector>
#include <stdexcept>
#include <iomanip>
using namespace std;
struct Job {int id,inner,res; double w,g,h,t,er,side,back,mask,coat,dkm,er2;};
struct Node {double left,right,down,up,inv; int fixed;};
vector<double> mesh(const vector<double>& breaks,double step){
 vector<double> p{0};
 for(double v:breaks){
  double a=p.back();
  if(v<=a+1e-9)continue;
  int n=ceil((v-a)/step);
  for(int i=1;i<=n;i++)p.push_back(a+(v-a)*i/n);
 }
 return p;
}
double capacitance(Job j,bool odd,bool vacuum){
 const double a=j.g/2,b=a+j.w,top=j.h+j.t;
 double dx=.02/j.res;
 auto x=mesh({a,b,b+j.side,1.8},dx);
 auto y=mesh({j.h,j.h+j.coat,top,top+j.mask,top+j.back},dx);
 int nx=x.size(),ny=y.size(),N=nx*ny;
 vector<double> u(N);
 vector<Node> p(N);
 auto die=[&](int i,int r){
   if (i<0 || i>=nx-1 || r<0 || r>=ny-1) return 0.;
   if (vacuum)return 1.;
   double z=(y[r]+y[r+1])/2,xx=(x[i]+x[i+1])/2;
   if(z<j.h)return j.er;
   if(j.inner)return j.er2;
   bool over=(xx>a && xx<b)||(j.side<1.0&&xx>b+j.side);
   return (over?z<top+j.mask:z<j.h+j.coat)?j.dkm:1.;
 };
 for(int r=0;r<ny;r++)for(int i=0;i<nx;i++){
  auto& q=p[r*nx+i];
  auto l=i?x[i]-x[i-1]:0.,rt=i+1<nx?x[i+1]-x[i]:0.;
  auto d=r?y[r]-y[r-1]:0.,v=r+1<ny?y[r+1]-y[r]:0.;
  double ll=die(i-1,r-1),lr=die(i,r-1),ul=die(i-1,r),ur=die(i,r);
  q.left=l?.5*(d*ll+v*ul)/l:0; q.right=rt?.5*(d*lr+v*ur)/rt:0;
  q.down=d?.5*(l*ll+rt*lr)/d:0; q.up=v?.5*(l*ul+rt*ur)/v:0;
  q.inv=1/(q.left+q.right+q.down+q.up);
  bool metal=y[r]>=j.h-1e-8 && y[r]<=top+1e-8;
  if(metal && x[i]>=a-1e-8 && x[i]<=b+1e-8){q.fixed=1;u[r*nx+i]=1;}
  else if(!r || (odd&&!i) || (j.inner && r==ny-1 && j.back<1)
       || (metal && x[i]>=b+j.side-1e-8 && j.side<1.0))q.fixed=-1;
 }
 double omega=2./(1+3.8/max(nx,ny));
 auto flux=[&](int k){
  auto& q=p[k];
  return (q.left?q.left*u[k-1]:0)+(q.right?q.right*u[k+1]:0)
    +(q.up?q.up*u[k+nx]:0)+(q.down?q.down*u[k-nx]:0);
 };
 for(int n=0;;n++){
  if(n>15000)throw runtime_error("No convergence");
  double err=0;
  for(int k=nx;k<N;k++)if(!p[k].fixed){
   double delta=omega*(p[k].inv*flux(k)-u[k]);
   err=max(err,abs(delta));u[k]+=delta;
  }
  if(err<1e-8)break;
 }
 double charge=0,net=0;
 for(int k=0;k<N;k++)if(p[k].fixed){
  double c=u[k]/p[k].inv-flux(k);net+=c;if(p[k].fixed==1)charge+=c;
 }
 if(!(charge>0 && abs(net)<.0002*charge))throw runtime_error("Charge mismatch");
 return charge*8.8541878128;
}
int main(){
 vector<Job> jobs;
 Job j;
 while(cin>>j.id>>j.inner>>j.res>>j.w>>j.g>>j.h>>j.t>>j.er>>j.side>>j.back>>j.mask>>j.coat>>j.dkm>>j.er2)jobs.push_back(j);
 cout<<"id,odd_ohm,odd_ps_mm,odd_pF_m\n";
 #pragma omp parallel for schedule(dynamic)
 for(int i=0;i<(int)jobs.size();i++){
  Job z=jobs[i]; double v[3];
  for(int m=0;m<1;m++){
   double c=capacitance(z,!m,false),c0=capacitance(z,!m,true);
   v[3*m]=1e12/(299792458.*sqrt(c*c0));v[3*m+1]=1e9/299792458.*sqrt(c/c0);v[3*m+2]=c;
  }
  #pragma omp critical
  {cout<<setprecision(10)<<z.id; for(double x:v)cout<<","<<x;cout<<endl;}
 }
}

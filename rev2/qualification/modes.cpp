// Symmetric coupled rectangular traces. Quasi-TEM extraction from the charge
// at unit potential in the dielectric and in vacuum. Dimensions in mm.
#include <algorithm>
#include <cmath>
#include <iostream>
#include <vector>
#include <stdexcept>
#include <iomanip>
using namespace std;
struct Job {int id,inner,res; double w,g,h,t,er,side,back;};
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
 auto y=mesh({j.h,top,top+.01,top+j.back},dx);
 int nx=x.size(),ny=y.size(),N=nx*ny;
 vector<double> u(N),eps(ny);
 vector<Node> p(N);
 for(int r=0;r<ny-1;r++){
  double z=(y[r]+y[r+1])/2;
  eps[r]=vacuum?1.:(z<j.h?j.er:(j.inner?4.4:(z<top+.01?3.5:1.)));
 }
 // Conductances integrated over the control-volume interfaces.
 for(int r=0;r<ny;r++)for(int i=0;i<nx;i++){
  auto& q=p[r*nx+i];
  auto l=i?x[i]-x[i-1]:0.,rt=i+1<nx?x[i+1]-x[i]:0.;
  auto d=r?y[r]-y[r-1]:0.,v=r+1<ny?y[r+1]-y[r]:0.;
  double s=.5*(v*eps[r]+(r?d*eps[r-1]:0));
  q.left=l?s/l:0; q.right=rt?s/rt:0;
  q.down=d?.5*(l+rt)*eps[r-1]/d:0; q.up=v?.5*(l+rt)*eps[r]/v:0;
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
 while(cin>>j.id>>j.inner>>j.res>>j.w>>j.g>>j.h>>j.t>>j.er>>j.side>>j.back)jobs.push_back(j);
 cout<<"id,odd_ohm,odd_ps_mm,odd_pF_m,even_ohm,even_ps_mm,even_pF_m\n";
 #pragma omp parallel for schedule(dynamic)
 for(int i=0;i<(int)jobs.size();i++){
  Job z=jobs[i]; double v[6];
  for(int m=0;m<2;m++){
   double c=capacitance(z,!m,false),c0=capacitance(z,!m,true);
   v[3*m]=1e12/(299792458.*sqrt(c*c0));v[3*m+1]=1e9/299792458.*sqrt(c/c0);v[3*m+2]=c;
  }
  #pragma omp critical
  {cout<<setprecision(10)<<z.id; for(double x:v)cout<<","<<x;cout<<endl;}
 }
}

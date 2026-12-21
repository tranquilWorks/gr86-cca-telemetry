// Electrostatic transmission-line slice of two SOIC lands above a plane.
// Solve div(eps grad(phi))=0 by finite volumes on an edge-aligned grid.
// No guard or pin shielding credit unless explicitly swept.
#include <algorithm>
#include <array>
#include <cmath>
#include <iostream>
#include <iomanip>
#include <vector>
#include <stdexcept>
using namespace std;
using V=vector<double>;
static void test(bool b){ if(!b) throw logic_error("electrostatic solver"); }
static V mesh(V edges,double fine,double coarse,double lo,double hi){
    V x;
    sort(edges.begin(),edges.end());
    edges.erase(unique(edges.begin(),edges.end(),[](double a,double b){return abs(a-b)<1.e-9;}),edges.end());
    x.push_back(edges[0]);
    for(size_t i=1;i<edges.size();++i){
        double a=edges[i-1],b=edges[i],step=(b<=lo||a>=hi)?coarse:fine;
        int n=int(ceil((b-a)/step));
        for(int j=1;j<=n;++j)x.push_back(a+(b-a)*j/n);
    }
    return x;
}
struct Pt {
    int code=0;
    array<int,4> idx{};
    array<double,4> g{};
    double d=0.;
    void add(int k,int i,double value){idx[k]=i; g[k]=value; d+=value;}
};
static double dot(const V& a,const V& b){
    double q=0;
    for(size_t i=0;i<a.size();++i) q+=a[i]*b[i];
    return q;
}
// Driven metal on the left, victim at zero on the right. An isolated,
// centered guard is grounded. Mirror symmetry makes the transfer reciprocal.
static void solve(double pitch,double w,double length,double h,double etch,double padadd,
                  double guard,double mask,double er,double step,double extent){
    const double p=pitch/2, m=.5*w, g=.5*guard;
    V x=mesh({-extent,-1.4,-p-m,-p+m,-g,g,p-m,p+m,1.4,extent},step,4*step,-1.4,1.4);
    V y=mesh({0.,h,h+etch,h+etch+mask,h+etch+padadd,.8,extent},step,4*step,0.,.8);
    int n=x.size(),k=y.size(),N=n*k;
    vector<Pt> a(N);
    vector<int> active;
    auto dielectric=[&](double z){return z<h?er:z<h+etch+mask?3.8:1.;};
    for(int j=0;j<k;++j)for(int i=0;i<n;++i){
        int u=i+n*j;
        double X=x[i],Y=y[j];
        if(j==0)a[u].code=3;
        if(Y>=h-1.e-10){
            if(abs(abs(X)-p)<=m+1.e-10 && Y<h+etch+padadd+1.e-10)a[u].code=X<0?1:2;
            if(g>0&&abs(X)<=g+1.e-10&&Y<h+etch+1.e-10)a[u].code=3;
        }
        if(!a[u].code)active.push_back(u);
        double gx=0.,gy=0.;
        if(j)gx+=.5*(Y-y[j-1])*dielectric(.5*(Y+y[j-1]));
        if(j+1<k)gx+=.5*(y[j+1]-Y)*dielectric(.5*(Y+y[j+1]));
        if(i)gy+=.5*(X-x[i-1]);
        if(i+1<n)gy+=.5*(x[i+1]-X);
        if(i)a[u].add(0,u-1,gx/(X-x[i-1]));
        if(i+1<n)a[u].add(1,u+1,gx/(x[i+1]-X));
        if(j)a[u].add(2,u-n,gy*dielectric(.5*(Y+y[j-1]))/(Y-y[j-1]));
        if(j+1<k)a[u].add(3,u+n,gy*dielectric(.5*(Y+y[j+1]))/(y[j+1]-Y));
    }
    auto apply=[&](const V& v,int i){
        double b=a[i].d*v[i];
        for(int j=0;j<4;++j)b-=a[i].g[j]*v[a[i].idx[j]];
        return b;
    };
    V v(N),r(N),pdir(N),z(N),t(N);
    for(int i=0;i<N;++i)v[i]=a[i].code==1;
    for(int i:active){
        r[i]=-apply(v,i);
        z[i]=pdir[i]=r[i]/a[i].d;
    }
    int count=0;
    for(double norm=dot(r,z);norm>1.e-21;){
        for(int i:active)t[i]=apply(pdir,i);
        double q=norm/dot(pdir,t);
        for(int i:active){
            v[i]+=q*pdir[i]; r[i]-=q*t[i]; z[i]=r[i]/a[i].d;
        }
        double next=dot(r,z);
        for(int i:active)pdir[i]=z[i]+next/norm*pdir[i];
        norm=next;
        test(++count<5000);
    }
    double c[4]={};
    for(int i=0;i<N;++i){
        test(v[i]>-1.e-7 && v[i]<1.0000001);
        c[a[i].code]+=apply(v,i)*8.8541878128*length;
    }
    test(c[1]>0&&c[2]<0&&c[3]<0&&abs(c[0])<1.e-5);
    cout<<setprecision(11)<<N<<" "<<count<<" "<<c[1]<<" "<<-c[2]<<" "<<abs(c[0])<<endl;
}
int main(){
    double p,w,l,h,t,s,g,m,er,q,e;
    while(cin>>p>>w>>l>>h>>t>>s>>g>>m>>er>>q>>e)solve(p,w,l,h,t,s,g,m,er,q,e);
}

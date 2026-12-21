// Longitudinal slices of assembled resistor lands and dielectric.
// Solve div(eps grad(phi))=0 by finite volumes on an edge-aligned grid.
// Only an underlying plane shields the terminals in this model.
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
};
static double dot(const V& a,const V& b){
    double q=0;
    for(size_t i=0;i<a.size();++i) q+=a[i]*b[i];
    return q;
}

// Longitudinal section. Distances in mm. Left terminal at 1 V.
// Top-film variants use a linear sheet or a split at the midpoint.
static void solve(double pitch,double width,double length,double h,double etch,
                  double size,double edge,double dip,double thick,double lift,
                  double er,double substrate,double mode,double step,double extent){
    double p=pitch/2, m=width/2, a=.5*size;
    double top=h+etch, bottom=top+lift, roof=bottom+thick;
    double j=a-edge,k=a-dip;
    V x=mesh({-extent,-1.5,-p-m,-a,-p+m,-j,-k,0.,k,j,p-m,a,p+m,1.5,extent},step,4*step,-1.5,1.5);
    V y=mesh({0.,h,top,bottom,roof,1.4,extent},step,4*step,0.,1.4);
    int n=x.size(),ny=y.size(),N=n*ny;
    vector<Pt> cells(N);
    vector<int> active;
    V bias(N),weight(N);
    auto dielectric=[&](double u,double v){
       if(v<h)return er;
       if(v<top+.016)return 3.8;
       if(v>bottom&&v<roof&&abs(u)<a)return substrate;
       return 1.;
    };
    for(int b=0;b<ny;++b)for(int i=0;i<n;++i){
        int u=i+n*b;
        double X=x[i],Y=y[b],ax=abs(X),e=1e-10;
        auto& metal=cells[u].code;
        bool land=ax>=p-m-e&&ax<=p+m+e&&Y>=h-e&&Y<=top+e;
        // Solder below each termination. End metal and upper wrap are
        // zero-thickness conductors. The copper overlap remains constant.
        bool cap=ax>=k-e&&ax<=a+e&&Y>=top-e&&Y<=bottom+e;
        bool side=abs(ax-a)<e&&Y>=bottom-e&&Y<=roof+e;
        bool end=abs(Y-roof)<e&&ax>=j-e&&ax<=a+e;
        if(b==0)metal=3;
        if(land||cap||side||end){
            metal=X<0?1:2;
            bias[u]=X<0?1.:0.;
            weight[u]=1.-bias[u];
        } else if(mode&&abs(Y-roof)<e&&ax<j-e){
            metal=2;
            bias[u]=.5-X/(2*j);
            if(mode==2)bias[u]=clamp(.5-X/(.5*j),0.,1.);
            weight[u]=1.-bias[u];
        }
        if(!metal)active.push_back(u);
        for(int dx:{-1,1})for(int dy:{-1,1}){
            if(i+dx<0||i+dx>=n||b+dy<0||b+dy>=ny)continue;
            double nx=x[i+dx],ny=y[b+dy],k=.5*dielectric(.5*(X+nx),.5*(Y+ny));
            double w=abs(nx-X),v=abs(ny-Y);
            int sx=dx<0?0:1,sy=dy<0?2:3;
            cells[u].idx[sx]=u+dx;
            cells[u].idx[sy]=u+n*dy;
            cells[u].g[sx]+=k*v/w;
            cells[u].g[sy]+=k*w/v;
            cells[u].d+=k*(v/w+w/v);
        }
    }
    auto& a0=cells;
    auto apply=[&](const V& v,int i){
        double b=a0[i].d*v[i];
        for(int j=0;j<4;++j)b-=a0[i].g[j]*v[a0[i].idx[j]];
        return b;
    };
    V v(N),r(N),pdir(N),z(N),t(N);
    for(int i=0;i<N;++i)v[i]=bias[i];
    for(int i:active){
        r[i]=-apply(v,i);
        z[i]=pdir[i]=r[i]/a0[i].d;
    }
    int count=0;
    for(double norm=dot(r,z);norm>1.e-21;){
        for(int i:active)t[i]=apply(pdir,i);
        double q=norm/dot(pdir,t);
        for(int i:active){
            v[i]+=q*pdir[i]; r[i]-=q*t[i]; z[i]=r[i]/a0[i].d;
        }
        double next=dot(r,z);
        for(int i:active)pdir[i]=z[i]+next/norm*pdir[i];
        norm=next;
        test(++count<5000);
    }

    double self=0.,cross=0.,ground=0.;
    for(int i=0;i<N;++i){
        test(v[i]>-1.e-7 && v[i]<1.0000001);
        double q=apply(v,i)*8.8541878128*length;
        self+=bias[i]*q;
        cross+=weight[i]*q;
        if(cells[i].code==3)ground+=q;
    }
    test(self>0.&&abs(self+cross+ground)<1.e-5);
    cout<<setprecision(11)<<N<<" "<<count<<" "<<self<<" "<<-cross<<" "<<-ground<<endl;
}
int main(){
    double p,w,l,h,t,b,j,k,y,f,g,d,m,s,a;
    while(cin>>p>>w>>l>>h>>t>>b>>j>>k>>y>>f>>g>>d>>m>>s>>a)
        solve(p,w,l,h,t,b,j,k,y,f,g,d,m,s,a);
}

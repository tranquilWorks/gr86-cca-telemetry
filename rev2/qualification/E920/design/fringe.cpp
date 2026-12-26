// Local electrostatic extraction for a divided reset input.
// Uniform x/y raster, layered z discretization, SI values in fF and mm.
// Unit potential on label 1, zero on the other conductors. Exterior
// side/top faces have no flux. The bottom boundary is a reference plane.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <stdexcept>
#include <vector>
using namespace std;
using V=vector<double>;
static void demand(bool p) { if (!p) throw runtime_error("invalid field solve"); }
template<class T> void take(vector<T>&x) {
    demand(fread(x.data(),sizeof(T),x.size(),stdin)==x.size());
}
int main() try {
    vector<int32_t> h(4);
    take(h);
    int nx=h[0],ny=h[1],nz=h[2],m=h[3],s=nx*ny,n=s*nz;
    demand(nx>2&&ny>2&&nz>2&&m>=2&&m<255&&n<5000000);
    V lateral(nz),vertical(nz);
    take(lateral); take(vertical);
    vector<unsigned char> metal(n);
    take(metal);demand(getchar()==EOF);
    demand(*max_element(metal.begin(),metal.end())<=m);
    vector<int> live;
    V diag(n),x(n),p(n),r(n),y(n);
    for(int i=0;i<n;i++) {
        if (metal[i]) { x[i]=metal[i]==1; continue; }
        int z=i/s,u=i%nx,v=(i%s)/nx;
        demand(z>0);
        diag[i]=(4-(u==0)-(u==nx-1)-(v==0)-(v==ny-1))*lateral[z]+vertical[z-1]+vertical[z];
        live.push_back(i);
    }
    auto op=[&](const V&a,int i) {
        int z=i/s,u=i%nx,v=(i%s)/nx;
        double b=(u?a[i-1]:0.)+(u<nx-1?a[i+1]:0.)+
            (v?a[i-nx]:0.)+(v<ny-1?a[i+nx]:0.);
        return diag[i]*a[i]-lateral[z]*b-vertical[z-1]*a[i-s]-
               (z<nz-1?vertical[z]*a[i+s]:0.);
    };
    double rho=0.;
    for (int i:live) { r[i]=-op(x,i);p[i]=r[i]/diag[i];rho+=r[i]*p[i]; }
    int it=0;
    const double initial=rho;
    demand(initial>0.);
    for (;rho>initial*1.e-20&&it<2400;it++) {
        double energy=0.;
        for(int i:live) { y[i]=op(p,i);energy+=p[i]*y[i]; }
        demand(energy>0.);
        double a=rho/energy,next=0.;
        for(int i:live) {
            x[i]+=p[i]*a; r[i]-=a*y[i]; next+=r[i]*r[i]/diag[i];
        }
        for(int i:live)p[i]=r[i]/diag[i]+next/rho*p[i];
        rho=next;
    }
    double residual=0.,energy=0.,balance=0.;
    V charges(m+1);
    auto flux=[&](int i,int j,double weight) {
        double d=x[i]-x[j];
        charges[metal[i]]+=weight*d;
        charges[metal[j]]-=weight*d;
        energy+=weight*d*d;
    };
    for(int i:live) { double err=op(x,i);residual+=err*err/diag[i]; }
    for(int i=0;i<n;i++) {
        int z=i/s;
        if(i%nx)flux(i,i-1,lateral[z]);
        if(i%s>=nx)flux(i,i-nx,lateral[z]);
        if(z)flux(i,i-s,vertical[z-1]);
    }
    demand(residual<initial*2.e-20 && energy>0.);
    for(int k=1;k<=m;k++)balance+=charges[k];
    demand(abs(balance)<energy*1.e-6&&abs(charges[1]-energy)<energy*1.e-6);
    printf("%d %.10g %.10g %.10g",it,sqrt(residual/initial),energy,balance);
    for(int k=1;k<=m;k++)printf(" %.10g",charges[k]);
    puts("");
    return 0;
} catch (exception &e) {
    fprintf(stderr,"%s\n",e.what()); return 2;
}

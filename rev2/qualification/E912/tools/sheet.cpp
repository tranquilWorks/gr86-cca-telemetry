// Finite-volume DC resistance of one unit sheet on a uniform square grid.
// 4-neighbor face flux, open edges and Dirichlet electrodes. Amps for a
// 1 V stimulus give the reciprocal resistance in squares. No IPC rating.
#include <array>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <iostream>
#include <stdexcept>
#include <vector>
using std::vector;
using Tile=std::array<int,4>;
static void check(bool ok,const char* why){if(!ok)throw std::runtime_error(why);}
static double dot(const vector<double>& a,const vector<double>& b){
    double s=0;for(size_t i=1;i<a.size();++i)s+=a[i]*b[i];return s;
}
int main(int argc,char**argv)try{
    check(argc==3,"width height");
    int w=std::stoi(argv[1]),h=std::stoi(argv[2]);
    check(3<w&&w<5000&&3<h&&h<5000,"mesh size");
    vector<unsigned char> m(w*h);
    check(std::fread(m.data(),1,m.size(),stdin)==m.size(),"mesh input");
    const Tile delta{-w,-1,1,w};
    vector<int> bin(w*h),cells;
    for(int j=0;j<w*h;j++)if(m[j]){
        check(j>=w&&j<(h-1)*w&&j%w&&j%w!=w-1&&m[j]<=3,"padded boundary");
        if(m[j]==2){bin[j]=1;cells.push_back(j);}
    }
    size_t sources=cells.size();
    int ends=0;
    for(size_t i=0;i<cells.size();i++){
        if(m[cells[i]]==3)ends++;
        for(int d:delta){
            int v=cells[i]+d;
            if(m[v]&&!bin[v]){bin[v]=1;cells.push_back(v);}
        }
    }
    check(sources&&ends&&ends==std::count(m.begin(),m.end(),3),"open electrode");
    // Index 0 is the zero perturbation on a boundary or a missing face.
    int n=1;
    for(size_t j=0;j<m.size();j++)bin[j]=bin[j]&&m[j]==1?n++:0;
    vector<Tile> edge(n);
    vector<double> diag(n),b(n),z(n),u(n),r(n),p(n),v(n);
    for(int j:cells)if(int i=bin[j]){
        for(int k=0;k<4;k++){
            int l=j+delta[k];
            edge[i][k]=bin[l];diag[i]+=(m[l]!=0);b[i]+=(m[l]==2);
        }
        check(diag[i]>0,"empty node");
    }
    // SSOR preconditioned conjugate gradients. Forward and reverse
    // substitutions give a symmetric positive definite preconditioner.
    auto norm=[&](){
        constexpr double w0=1.78;
        for(int i=1;i<n;i++){
            auto a=edge[i];
            z[i]=(r[i]+w0*(z[a[0]]+z[a[1]]))/diag[i];
        }
        for(int i=n-1;i>0;i--){
            auto a=edge[i];
            z[i]+=w0*(z[a[2]]+z[a[3]])/diag[i];
        }
        return dot(r,z);
    };
    r=b;
    double rho=norm();p=z;
    int iter=0;
    while(dot(r,r)>1e-20){
        check(++iter<=5000&&rho>0,"PCG did not converge");
        for(int i=1;i<n;i++){
            auto a=edge[i];
            v[i]=diag[i]*p[i]-p[a[0]]-p[a[1]]-p[a[2]]-p[a[3]];
        }
        double alpha=rho/dot(v,p);
        for(int i=1;i<n;i++){u[i]+=alpha*p[i];r[i]-=alpha*v[i];}
        double next=norm(),beta=next/rho;
        for(int i=1;i<n;i++)p[i]=z[i]+beta*p[i];
        rho=next;
    }
    auto phi=[&](int k){return m[k]==2?1.:u[bin[k]];};
    double in=0,out=0,loss=0,largest=0;
    for(int j:cells)for(int d:delta)if(m[j+d]){
        double dv=phi(j)-phi(j+d);
        if(m[j]==2)in+=dv;
        if(m[j]==3)out-=dv;
        largest=std::max(largest,std::abs(dv));
        if(d>0)loss+=dv*dv;
    }
    check(in>0&&std::abs(in-out)<2e-7*in&&std::abs(loss-in)<2e-7*in,"charge or energy mismatch");
    std::printf("%.11g %.9g %d %d\n",1/in,largest/in,n-1,iter);
    return 0;
}catch(const std::exception& e){
    std::cerr<<e.what()<<"\n"; return 2;
}

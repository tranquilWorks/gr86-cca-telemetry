// DC sheet and barrel graph. PCG preconditioner is a symmetric V-cycle with
// injection onto local connected aggregates. Each coarse edge is the sum of
// conductances between aggregates. Resistance is measured in milliohms.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <memory>
#include <numeric>
#include <stdexcept>
#include <vector>
#include <queue>
using namespace std;
using Vec=vector<double>;
void need(bool yes,const char*what){if(!yes)throw runtime_error(what);}
struct Edge { int32_t a,b; double g; };
static_assert(sizeof(Edge)==16,"input layout");
template <class T> void readall(vector<T>&v){
    need(fread(v.data(),sizeof(T),v.size(),stdin)==v.size(),"truncated network");
}
double dot(const Vec&a,const Vec&b) {
    double sum=0;
    for(size_t i=0;i<a.size();i++)sum+=a[i]*b[i];
    return sum;
}
struct Level {
    struct Arc {int k;double g;};
    int n;
    Vec d;
    vector<int> off,owner;
    vector<Arc> adj;
    unique_ptr<Level> coarse;
    Vec rhs,xc;
    Level(int size,vector<Edge> edges):n(size),d(n,0.),off(n+1,0) {
        for(auto e:edges) {
            need(e.a>=0&&e.a<n&&e.b>=-1&&e.b<n&&e.b!=e.a&&e.g>0&&isfinite(e.g),"invalid edge");
            d[e.a]+=e.g;
            if(e.b<0)continue;
            d[e.b]+=e.g;
            off[e.a+1]++;off[e.b+1]++;
        }
        partial_sum(off.begin(),off.end(),off.begin());
        adj.resize(off.back());
        auto write=off;
        for(auto e:edges)if(e.b>=0) {
            adj[write[e.a]++]={e.b,e.g};
            adj[write[e.b]++]={e.a,e.g};
        }
        for(double x:d)need(x>0,"unconnected vertex");
        if(n<=20)return;
        // Use a connected star with a preference for adjacent copper over
        // resistive via transitions. Leave real gaps intact.
        owner.assign(n,-1);
        int nc=0;
        for(int i=0;i<n;i++)if(owner[i]<0){
            owner[i]=nc++;
            double maxg=0.;
            for(int p=off[i];p<off[i+1];p++)if(owner[adj[p].k]<0)maxg=max(maxg,adj[p].g);
            int count=0;
            for(int p=off[i];p<off[i+1]&&count<6;p++){
                const auto a=adj[p];
                if(owner[a.k]<0&&a.g>=.20*maxg){owner[a.k]=owner[i];count++;}
            }
        }
        if(nc>=n)return;
        vector<Edge> next;
        next.reserve(nc*3);
        vector<int> first(nc,-1),sibling(n,-1),index(nc,-1);
        for(int i=0;i<n;i++){
            int a=owner[i];sibling[i]=first[a];first[a]=i;
        }
        Vec ground(nc,0.);
        for(auto e:edges)if(e.b<0)ground[owner[e.a]]+=e.g;
        for(int i=0;i<nc;i++){
            int start=next.size();
            if(ground[i]>0)next.push_back({i,-1,ground[i]});
            for(int k=first[i];k>=0;k=sibling[k])for(int p=off[k];p<off[k+1];p++){
                const auto a=adj[p];int j=owner[a.k];
                if(j<=i)continue;
                if(index[j]<start){index[j]=next.size();next.push_back({i,j,a.g});}
                else next[index[j]].g+=a.g;
            }
        }
        rhs.resize(nc);xc.resize(nc);
        coarse=make_unique<Level>(nc,move(next));
    }
    double around(const Vec&x,int i) const {
        double s=0.;
        for(int p=off[i];p<off[i+1];p++)s+=adj[p].g*x[adj[p].k];
        return s;
    }
    void mul(const Vec&x,Vec&y)const{
        for(int i=0;i<n;i++)y[i]=d[i]*x[i]-around(x,i);
    }
    void cycle(const Vec&b,Vec&x) {
        fill(x.begin(),x.end(),0.);
        int reps=coarse?1:18;
        for(int t=0;t<reps;t++)for(int i=0;i<n;i++)x[i]=(b[i]+around(x,i))/d[i];
        if(coarse) {
            fill(rhs.begin(),rhs.end(),0.);
            for(int i=0;i<n;i++)rhs[owner[i]]+=b[i]-d[i]*x[i]+around(x,i);
            coarse->cycle(rhs,xc);
            for(int i=0;i<n;i++)x[i]+=xc[owner[i]];
        }
        for(int t=0;t<reps;t++)for(int i=n-1;i>=0;i--)x[i]=(b[i]+around(x,i))/d[i];
    }
    void solve(int load,int probes){
        Vec b(n),x(n),r(n),p(n),z(n),ap(n);
        r[load]=b[load]=1.;
        double rho=0.;
        int steps=0;
        while(dot(r,r)>1e-18){
            need(steps<1200,"no convergence");
            cycle(r,z);
            double s=dot(r,z);
            need(s>0,"not positive definite");
            if(steps==0)p=z;
            else for(int i=0;i<n;i++)p[i]=z[i]+s/rho*p[i];
            mul(p,ap);
            double alpha=s/dot(p,ap);
            for(int i=0;i<n;i++){x[i]+=alpha*p[i];r[i]-=alpha*ap[i];}
            rho=s;steps++;
        }
        mul(x,ap);
        double energy=dot(x,ap);ap[load]-=1.;
        double residual=sqrt(dot(ap,ap));
        need(residual<5e-8&&abs(energy-x[load])<2e-7*x[load]&&x[load]>0,"charge or energy check");
        printf("%d %d %.9g %.9g",load,steps,residual,energy);
        for(int i=0;i<probes;i++)printf(" %.11g",x[i]);
        putchar('\n');
    }
};
int main()try{
    vector<int32_t> header(4);readall(header);
    int n=header[0],m=header[1],probes=header[2],runs=header[3];
    need(n>1&&m>1&&probes>0&&probes<=n&&runs>0,"invalid header");
    vector<Edge> e(m);readall(e);
    vector<int32_t> load(runs);readall(load);
    // Keep only the connected component of the pinned source. Probe an
    // island and the solve must fail instead of reporting a zero drop.
    vector<int> parent(n+1,-1);
    auto root=[&](int v){
        int a=v;
        while(parent[a]>=0)a=parent[a];
        while(v!=a){int old=parent[v];parent[v]=a;v=old;}
        return a;
    };
    for(auto q:e){
        need(q.a>=0&&q.a<n&&q.b>=-1&&q.b<n,"bad vertex");
        int i=root(q.a),j=root(q.b<0?n:q.b);
        if(i!=j){
            if(parent[i]>parent[j])swap(i,j);
            parent[i]+=parent[j];parent[j]=i;
        }
    }
    int source=root(n),count=0;
    vector<int> keep(n,-1);
    for(int i=0;i<n;i++)if(root(i)==source)keep[i]=count++;
    for(int i=0;i<probes;i++)need(keep[i]==i,"open electrode");
    int k=0;
    for(auto q:e)if(keep[q.a]>=0)e[k++]={keep[q.a],q.b<0?-1:keep[q.b],q.g};
    e.resize(k);
    need(getchar()==EOF,"trailing input");
    Level net(count,move(e));
    for(int a:load){need(a>=0&&a<probes,"load index");net.solve(a,probes);}
    return 0;
}catch(const exception&e){
    fprintf(stderr,"%s\n",e.what());return 2;
}

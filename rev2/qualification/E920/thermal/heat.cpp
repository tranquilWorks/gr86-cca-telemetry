// Reuse the verified PCG graph preconditioner. Conductances in W/K,
// components of b in W, x in K above the environment.
#define main foil_resistance_program
#include "../design/foil.cpp"
#undef main

static void solve_thermal(Level& net,const Vec& b,const Vec& sink){
    Vec x(net.n),r=b,p(net.n),z(net.n),ap(net.n);
    int steps=0;
    double rho=0.;
    while(dot(r,r)>1.e-19) {
        need(steps<1600,"thermal convergence");
        net.cycle(r,z);
        double s=dot(r,z);
        need(s>0,"positive preconditioner");
        if(steps==0)p=z;
        else for(int i=0;i<net.n;i++)p[i]=z[i]+s/rho*p[i];
        net.mul(p,ap);
        double alpha=s/dot(p,ap);
        for(int i=0;i<net.n;i++){x[i]+=alpha*p[i];r[i]-=alpha*ap[i];}
        rho=s;
        ++steps;
    }
    net.mul(x,ap);
    for(int i=0;i<net.n;i++)ap[i]-=b[i];
    double residual=sqrt(dot(ap,ap));
    double balance=dot(x,sink)-accumulate(b.begin(),b.end(),0.);
    need(residual<1.e-8&&abs(balance)<1.e-6,"thermal residual or energy");
    need(*min_element(x.begin(),x.end())>=0.,"negative thermal rise");
    Vec report{double(steps),residual,balance};
    need(fwrite(report.data(),sizeof(double),report.size(),stdout)==report.size(),"metadata");
    need(fwrite(x.data(),sizeof(double),x.size(),stdout)==x.size(),"result");
}

int main()try{
    vector<int32_t> header(3);readall(header);
    int n=header[0],m=header[1],runs=header[2];
    need(n>=2&&m>=1&&runs>0,"header");
    vector<Edge> edges(m);readall(edges);
    Vec sink(n),load(n);
    for(auto e:edges)if(e.b==-1)sink.at(e.a)+=e.g;
    Level net(n,move(edges));
    while(runs--) {
        readall(load);
        for(double v:load)need(isfinite(v)&&v>=0.,"heat source");
        solve_thermal(net,load,sink);
    }
    need(getchar()==EOF,"trailing thermal data");
    return 0;
}catch(const exception&e){fprintf(stderr,"%s\n",e.what());return 2;}

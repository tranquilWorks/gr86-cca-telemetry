// Piecewise-linear differential capacitance. Integrate current in uC,
// then solve Q(V)=q exactly on the current segment. Preserve charge on
// every branch and across segment boundaries, even around zero volts.
// Used only by the additional nonlinear test in tdk_dynamic.py.
struct DifferentialC {
    static constexpr int N=8;
    const double x[N]={0,1.2,2,2.5,3.2,4,5,6.3};
    const double y[N]={0,.02,0,-.02,-.05,-.09,-.15,-.23};
    double c[N], q[N], m[N-1];
    double charge=0;
    int k=0;
    DifferentialC(double scale, double offset){
        q[0]=0;
        for(int j=0;j<N;j++){
            c[j]=33*scale*(1+offset+y[j]);
            if(!(c[j]>0))throw std::runtime_error("nonpositive C");
            if(j){
                const double dx=x[j]-x[j-1];
                m[j-1]=(c[j]-c[j-1])/dx;
                q[j]=q[j-1]+.5*(c[j]+c[j-1])*dx;
            }
        }
    }
    double step(double uC){
        charge+=uC;
        const double a=std::abs(charge);
        if(!(a<=q[N-1]))throw std::runtime_error("TDK curve range");
        while(k<N-2 && a>q[k+1])++k;
        while(k>0 && a<q[k])--k;
        const double h=a-q[k];
        const double v=2*h/(c[k]+std::sqrt(c[k]*c[k]+2*m[k]*h));
        if(!(v>=0 && x[k]+v<=x[k+1]+1.e-12 &&
              std::abs(h-v*(c[k]+.5*m[k]*v))<1.e-10))
            throw std::runtime_error("inverse charge error");
        return std::copysign(x[k]+v,charge);
    }
};

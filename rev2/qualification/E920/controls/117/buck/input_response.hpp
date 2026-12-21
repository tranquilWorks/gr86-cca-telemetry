// Integrated periodic input response. Inject high-side volt-seconds, not
// a point sample of the fastest edge. Units V, A, us.
#include <vector>
struct Ripple {
    struct Entry { double b,c; };
    std::vector<Entry> kernel;
    double period=0, residual=0, shift=0, peakDelta=0, maxCorrection=0;
    double i0=0, m=0, ton=0, origin=0, prior=0;
    int n=0;
    bool comparator=false;
    long commands=0, outliers=0;
    void read(const std::string& dir) {
        std::ifstream f(dir+"/kernel.bin",std::ios::binary);
        double header[3];
        f.read(reinterpret_cast<char*>(header),sizeof(header));
        if (!f || header[0]<0 || header[0]>65536)
            throw std::runtime_error("missing or invalid input kernel");
        n=int(header[0]); period=header[1]; comparator=bool(header[2]);
        kernel.resize(n+1);
        f.read(reinterpret_cast<char*>(kernel.data()),n*sizeof(Entry));
        if(!f || f.peek()!=EOF || period<=0)throw std::runtime_error("input kernel size");
        kernel[n]=kernel[0];
    }
    Entry at(double t) const {
        double x=t*(n/period);
        if(x<0)x+=n;
        if(x>=n)x-=n;
        int j=int(x);
        const auto &a=kernel[j], &b=kernel[j+1];
        return {a.b+(x-j)*(b.b-a.b),a.c+(x-j)*(b.c-a.c)};
    }
    double sum(double t,double h)const {
        const auto a=at(t),b=at(t-h);
        return i0*(a.b-b.b)+m*(a.c-b.c-h*b.b);
    }
    void start(double i,double slope,double& on,double request,double added,double L) {
        if(!n || on<=0)return;
        i0=i; m=slope;
        const double before=on;
        if(comparator) {
            // Keep the original ramp, minimum pulse and high/low limits.
            // Correct the integrated HS current in both comparator tests.
            auto iterate=[&](double h) {
                double delta=(sum(h,h)-sum(0.,h))/L;
                double t1=(request-delta)/std::max(.02,m+added);
                double t2=(3.2-i0-delta)/std::max(.02,m);
                return std::clamp(std::min(t1,t2),.095,period-.130);
            };
            for(int k=0;k<12;k++){
                double a=iterate(on);
                if(std::abs(on-a)<1.e-10){on=a;break;}
                on=a;
            }
            double e=std::abs(on-iterate(on));
            residual=std::max(residual,e);
            if(e>1.e-5)outliers++;
        }
        commands++;
        shift=std::max(shift,std::abs(on-before));
        ton=on;
        origin=prior=sum(0.,ton);
        maxCorrection=std::max(maxCorrection,std::abs((sum(ton,ton)-origin)/L));
    }
    double step(double end,double h){
        if(!n)return 0.;
        double next=sum(end,ton);
        double avg=(next-prior)/h;
        prior=next;
        peakDelta=std::max(peakDelta,std::abs(avg));
        return avg;
    }
    void save(const std::string& dir)const{
        std::ofstream out(dir+"/response");
        out<<std::setprecision(14)<<commands<<" "<<outliers<<" "<<residual*1e3<<" "
           <<shift*1e3<<" "<<peakDelta*1e3<<" "<<maxCorrection*1e3<<"\n";
        if(!out)throw std::runtime_error("response record");
    }
};
static Ripple ripple;

// Coupled pad matrix. Units are V, A, ohm, microsecond, microhenry, microfarad.
// The last three ports are U151, the standing U405 load and C409 recharge.
// Positive current flows away from U152.9 and into each load or capacitor.
struct Bridge {
    static constexpr int n=8, m=n+3;
    double z[m][m]{}, c[n]{}, r[n]{}, l[n]{}, voltage[n]{}, current[m]{};
    double last=-1., inv[n][n]{}, weight[n]{}, b[n]{}, g=0.;
    double local=0., gps=0., shifted=0., sink=0.;
    void read(const std::string& dir){
        std::ifstream f(dir+"/paths");
        for(auto& row:z)for(double& x:row) f>>x;
        for(auto a:{c,r,l})for(int i=0;i<n;++i) f>>a[i];
        f>>sink;
        if(!f || sink<=0.)throw std::runtime_error("path input");
        f>>std::ws;
        if(!f.eof())throw std::runtime_error("extra path input");
    }
    // The step is fixed between the two edges of each switching interval.
    // Compute the inverse by a triangular solve. Fail on a nonpositive pivot.
    void factor(double h) {
        double w[n][n]{};
        for(int i=0;i<n;++i){
            for(int j=0;j<=i;++j){
                double a=z[i][j];
                if(i==j)a+=r[i]+h/c[i]+l[i]/h;
                for(int k=0;k<j;++k)a-=w[i][k]*w[j][k];
                if(i==j) {
                    if(!(a>0.))throw std::runtime_error("passive pivot");
                    w[i][i]=1./std::sqrt(a);
                } else w[i][j]=a*w[j][j];
            }
        }
        for(int col=0;col<n;++col){
            for(int i=0;i<n;++i){
                double v=(col==i);
                for(int k=0;k<i;++k)v-=w[i][k]*inv[k][col];
                inv[i][col]=v*w[i][i];
            }
            for(int i=n-1;i>=0;--i){
                double v=inv[i][col];
                for(int k=i+1;k<n;++k)v-=w[k][i]*inv[k][col];
                inv[i][col]=v*w[i][i];
            }
        }
        g=0.;
        for(int j=0;j<n;++j){
            weight[j]=0.;
            for(int i=0;i<n;++i)weight[j]+=inv[i][j];
            g+=weight[j];
        }
        last=h;
    }
    Source form(double h,double total,double charger) {
        if(last!=h)factor(h);
        current[8]=total-charger;
        current[9]=std::min(charger,sink);
        current[10]=charger-current[9];
        Source y{g,-total};
        for(int i=0;i<n;++i){
            double u=voltage[i]-l[i]*current[i]/h;
            for(int j=n;j<m;++j)u+=z[i][j]*current[j];
            b[i]=u;
            y.b+=weight[i]*u;
        }
        return y;
    }
    double observed(double drive,int row)const{
        for(int j=0;j<m;++j)drive-=z[row][j]*current[j];
        return drive;
    }
    double advance(double h,double drive){
        for(double& x:b)x=drive-x;
        double sum=0.;
        for(int i=0;i<n;++i){
            double v=0.;
            for(int j=0;j<n;++j)v+=inv[i][j]*b[j];
            current[i]=v;
            voltage[i]+=v*h/c[i];
            sum+=v;
        }
        local=observed(drive,8);
        gps=observed(drive,9);
        shifted=observed(drive,10);
        return sum;
    }
};

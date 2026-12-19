// Stamped RL network for the split C127/C128 experiment. The generated
// kernel maps previous capacitor voltages, previous terminal currents,
// impressed currents, their history and the source inductor current to the
// present capacitor currents and eleven voltage probes in a single solve.
// N=7 before U152 is active and N=10 after precharge.
template<int N> struct Kernel {
    static constexpr int inputs=2*N+13, outputs=N+11;
    double matrix[outputs][inputs];
    explicit Kernel(std::ifstream &in){
        for(auto &row:matrix)for(double &e:row)
            if(!(in>>e) || !std::isfinite(e))throw std::runtime_error("invalid network");
    }
    void advance(double *v,double *i,double *meas,const double *load,double *prev,double il,
                 const double *gain,double &error) const{
        double x[inputs],y[outputs];
        for(int k=0;k<N;k++){x[k]=v[k];x[N+k]=i[k];}
        double residual=il;
        for(int k=0;k<6;k++){
            residual-=load[k];x[2*N+k]=load[k];x[2*N+6+k]=prev[k];prev[k]=load[k];
        }
        x[inputs-1]=il;
        for(int a=0;a<outputs;a++){
            double val=0;
            for(int k=0;k<inputs;k++)val+=matrix[a][k]*x[k];
            y[a]=val;
        }
        for(int k=0;k<N;k++){
            residual-=y[k];
            i[k]=y[k];
            v[k]+=y[k]*gain[k];
        }
        error=std::max(error,std::abs(residual));
        for(int k=0;k<11;k++)meas[k]=y[N+k];
    }
};

// Test fixture fault imposed on the measured eight-branch circuit. This is
// a screening calculation. All switch transfer times must be measured.
    struct Reading {
        double t,v3,card,fast,slow;
    };
    // A scalar ramp constrains the series branch current only. The other
    // seven currents and all capacitor charges remain free state variables.
    void isolate(double slope4) {
        const Mat p=inv;
        for(int j=0;j<n;++j){
            imposed[j]=slope4*p[j][4]/p[4][4];
            for(int k=0;k<n;++k){
                inv[j][k]= j==4||k==4? 0. : p[j][k]-p[j][4]*p[4][k]/p[4][4];
            }
        }
        // Directly check the reduced inverse and the forced derivative.
        for(int i=0;i<n;++i)if(i!=4){
            double forced=0.;
            for(int j=0;j<n;++j){
                double f=0.;
                for(int k=0;k<n;++k){
                    double z=H[i][k];
                    for(int h=0;h<n;++h)z+=K[h][i]*K[h][k]*l[h];
                    f+=z*inv[k][j];
                    if(!j)forced+=z*imposed[k];
                }
                if(abs(f-(i==j?1.:0.))>1e-7)throw runtime_error("reduced inverse");
            }
            if(abs(forced)>1e-8)throw runtime_error("forced branch KVL");
        }
    }
    static double lp(double q,double a,double b,double x) {
        double g=-expm1(-x);
        return q+(a-q)*g+(b-a)*(1.-g/x);
    }
    void evaluate(ostream &out,const vector<Reading> &samples,double offset,double taper,
                  double before,double end4,double initial_gap) const {
        // Reverse the divider legs for the latest falling crossing. Include
        // the 25 pF and zero-feedthrough corner. Earlier pickup is checked
        // separately in the fully connected tracking sweeps.
        struct Part {const char *family; double R,T,cost,age,ohm;};
        const Part parts[]={
            {"254",40200,25,125,2000,.15},{"254",40200,25,125,3500,.25},
            {"254",40200,25,125,4500,.30},
            {"A05",40700,5,125,2000,.15},{"A05",40700,5,125,3500,.25},
            {"A05",40700,5,125,4500,.30},{"A10",40700,10,80,4500,.30},
            {"A10",40700,10,125,4500,.30},
            {"PV",40700,5,125,4500,.30},{"TNPW",40700,5,125,4500,.30}};
        const double load0=.18367;
        for(double current:{.088,.18367,.244,.248}){
            // Apply the alternate sink after current removal. With I4
            // constrained to zero the change has no upstream effect.
            double t300=1.e6,t298=1.e6,t2700=1.e6;
            double minV=10.,maxV=0.,firstJ=9.,initialDrop=-99.,lastGap=0.,lastJ=9.,lastT=0.;
            auto socket=[&](const Reading &r){
                return r.card-(r.t>end4+1.e-8?(current-load0)*(this->r[4]+(r.t-end4)/c[4]):0.);
            };
            auto cross=[](double ta,double ua,double tb,double ub,double target){
                return ta+(tb-ta)*(target-ua)/(ub-ua);
            };
            for(auto &r:samples) {
                double j=socket(r),gap=r.v3-j;
                minV=min(minV,r.v3);maxV=max(maxV,r.v3);
                if(lastGap<.300 && gap>=.300)t300=min(t300,cross(lastT,lastGap,r.t,gap,.300));
                if(lastGap<.298 && gap>=.298)t298=min(t298,cross(lastT,lastGap,r.t,gap,.298));
                if(lastJ>2.70 && j<=2.70)t2700=min(t2700,cross(lastT,lastJ,r.t,j,2.70));
                if(r.t>end4+1.e-8 && firstJ>8.){firstJ=j;initialDrop=gap;}
                lastT=r.t;lastGap=gap;lastJ=j;
            }
            if(t300>999 || t298>t300 || minV<2.5 || maxV>4.)throw runtime_error("fault horizon");
            for(int p:{0,1})for(auto &m:parts){
                double betaK=m.R==40200?5.:m.T;
                double fixed=500.+betaK*m.cost;
                double a=33200*(1.+(fixed+m.age)*1.e-6)+m.ohm;
                double b=10000*(1.+(100.+2.*m.cost+2000.)*1.e-6)+.05;
                double d=10000*(1.-(100.+2.*m.cost+2000.)*1.e-6)-.05;
                double beta=d/(a+b+d);
                double top=m.R==40200?40200*.989875-.14:40700*(1.-(fixed+m.age)*1.e-6)-m.ohm;
                double bottom=b;
                if(string(m.family)=="PV")bottom=10000*(1.+.002730);
                if(string(m.family)=="TNPW")bottom=10000*(1.+.010139);
                double gain=bottom/(top+bottom),tau=25.e-6/(1./top+1./bottom);
                double edge=1.e6,prev=9.,triggerJ=9.,triggerU=9.,triggerRef=9.,trigGap=9.;
                double gmax=0.,jmin=99.,od=0.;
                double sense=samples[0].card;
                int markers=0;
                Reading old=samples[0];
                lastJ=old.card;
                for(auto &r:samples){
                    double j=socket(r),gap=r.v3-j,ref=p?r.slow:r.fast;
                    if(r.t>old.t){
                        double from=lastJ;
                        if(old.t<=end4+1.e-8 && r.t>end4+1.e-8)
                            from-=(current-load0)*this->r[4];
                        sense=lp(sense,from,j,(r.t-old.t)/tau);
                    }
                    double comp=sense*gain-ref*beta+.005;
                    if(prev>0. && comp<=0.){
                        ++markers;
                        if(edge>999.){
                            edge=cross(old.t,prev,r.t,comp,0.);
                            triggerJ=cross(lastJ,prev,j,comp,0.);
                            triggerU=cross(old.v3,prev,r.v3,comp,0.);
                            triggerRef=cross(p?old.slow:old.fast,prev,ref,comp,0.);
                            trigGap=triggerU-triggerJ;
                        }
                    }
                    if(r.t<=edge+.8){
                        gmax=max(gmax,gap);jmin=min(jmin,j);
                    }else if(old.t<edge+.8){
                        gmax=max(gmax,cross(old.v3-lastJ,old.t,gap,r.t,edge+.8));
                        jmin=min(jmin,cross(lastJ,old.t,j,r.t,edge+.8));
                        od=.005-cross(prev,old.t,comp,r.t,edge+.8);
                    }
                    if(edge<999 && r.t>edge+.85)break;
                    prev=comp;lastJ=j;old=r;
                }
                if(markers!=1||edge<end4||od<.005)throw runtime_error("edge not resolved");
                out<<name<<','<<offset<<','<<taper<<','<<dt<<','<<c[4]<<','<<current<<','
                   <<1000.*current/c[4]<<','<<before<<','<<(p?4.25:3.60)<<','<<m.family
                   <<','<<m.T<<','<<m.cost<<','<<m.age<<','<<top<<','<<gain<<','<<beta<<','<<tau
                   <<','<<minV<<','<<maxV<<','<<initial_gap<<','<<initialDrop<<','<<firstJ
                   <<','<<edge<<','<<triggerU<<','<<triggerJ<<','<<triggerRef<<','<<trigGap
                   <<','<<od*1e3<<','<<1000*(t300-edge)<<','<<1000*(t298-edge)
                   <<','<<1000*(.30-gmax)<<','<<1000*(jmin-2.7)<<'\n';
            }
        }
    }

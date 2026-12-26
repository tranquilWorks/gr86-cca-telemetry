    // During a fault the switch sets the sum of the currents, not each
    // current separately. The two downstream ceramics may exchange charge.
    Vec normal{};
    bool isolated=false;
    double imposed=0.,den=0.;
    void constrain(State &x,double taper){
        isolated=true;
        for(int j=0;j<n;++j)normal[j]=inv[j][4]+inv[j][16];
        den=normal[4]+normal[16];
        if(!(den>0.))throw runtime_error("singular switch projection");
        double initial=x.i[4]+x.i[16];
        if(taper>0.)imposed=-initial/taper;
        else for(int j=0;j<n;++j)x.i[j]-=normal[j]*initial/den;
        // Independent inverse product, including each package ESL.
        for(int j=0;j<n;++j){
            double residual=0.;
            for(int k=0;k<n;++k){
                double d=H[j][k];
                for(int p=0;p<n;++p)d+=K[p][k]*l[p]*K[p][j];
                residual+=d*normal[k];
            }
            if(abs(residual-(on_card(j)?1.:0.))>1e-8)throw runtime_error("constraint residual");
        }
    }
    void keep_card(){
        double amount=delta[4];
        base[4]+=amount;
        delta[4]=0.;
        auto apply=[&](Five &w){
            w[0]+=w[3]*amount;
            w[1]-=w[3]*amount;
            w[2]-=w[4]*amount;
        };
        for(auto &v:force)apply(v);
        for(auto &v:obs)apply(v);
    }
    static double lp(double q,double a,double b,double x) {
        if(x<=1.e-10)return q;
        const double g=-expm1(-x);
        return q+(a-q)*g+(b-a)*(1.-g/x);
    }
    struct Memory{
        double u[2]{},g[2]{},ground810[2]{};
        void update(const Sample &a,const Sample &b,double step){
            for(int i=0;i<2;++i){
                const double k=step/(i?4.25:3.60);
                u[i]=lp(u[i],a.v[K_ref],b.v[K_ref],k);
                ground810[i]=lp(ground810[i],a.v[K_ga]-a.v[K_g810],b.v[K_ga]-b.v[K_g810],k);
                g[i]=lp(g[i],a.v[K_ga]-a.v[K_gr],b.v[K_ga]-b.v[K_gr],k);
            }
        }
    };
    struct Reading{
        double t,v3,cpu,card,mon,ref,gr,gc,g810;
        Memory q;
        Reading(const Sample &s,const Memory &p,double rel):
            t(rel),v3(s.u[3]),cpu(s.v[K_cpu]),card(s.v[K_card]),
            mon(s.v[K_mon]),ref(s.v[K_ref]),gr(s.v[K_ga]-s.v[K_gr]),gc(s.v[K_ga]-s.v[K_gc]),g810(s.v[K_ga]-s.v[K_g810]),q(p){}
    };
    struct Part{const char* name; double ppm,dT,age,ohm;};
    void evaluate(ostream &out,const vector<Reading> &trace,double offset,double taper,
                  double before,double gap0,double target,double slew,double fraction)const{
        const Part parts[]={{"A05",5.,125.,2000.,.15},{"A05",5.,125.,3500.,.25},
            {"A05",5.,125.,4500.,.30},{"A10",10.,80.,4500.,.30},{"A10",10.,125.,4500.,.30}};
        if(trace.size()<20)throw runtime_error("short interruption");
        for(auto &p:parts){
            double fixed=500.+p.ppm*p.dT;
            double hi=33200.*(1.+(fixed+p.age)*1.e-6)+p.ohm;
            double b=10000.*(1.+(100.+2.*p.dT+2000.)*1.e-6)+.05;
            double d=10000.*(1.-(100.+2.*p.dT+2000.)*1.e-6)-.05;
            double beta=d/(hi+b+d);
            double top=40700.*(1.-(fixed+p.age)*1.e-6)-p.ohm;
            double gain=b/(top+b),tau=25.e-6/(1./top+1./b);
            // Both plausible monitor return locations. Retain the
            // active reference history from the same converter run.
            for(int pole:{0,1})for(int local:{0,1,2}){
                const Reading *prev=&trace.front();
                double pin=prev->mon,ground=prev->gc;
                double edge=1e6,t298=1e6,t300=1e6,delta=99.,od=0.,fallback=0.;
                double peak=0.,raw=0.,other=0.,low=9.,high=-9.,minCard=9.,v0=0.;
                vector<double> margin;
                double oldGap=0.,highest=0.,highestg=0.,crit=0.;
                int triggers=0;
                for(const auto &q:trace){
                    double h=q.t-prev->t;
                    pin=lp(pin,prev->mon,q.mon,h/tau);
                    ground=lp(ground,prev->gc,q.gc,h/tau);
                    // For a pole tied to moving ground g, add g - LP(g)
                    // to LP of the complete Thevenin voltage. The DC
                    // bottom-leg gain multiplies the filtered return once.
                    double sensor=gain*pin+(1.-gain)*ground;
                    double ref=beta*q.q.u[pole]+(1.-beta)*q.q.g[pole];
                    if(local==1){
                        sensor+=q.gc-ground;
                        ref+=q.gr-q.q.g[pole];
                    }
                    if(local==2)ref+=q.g810-q.q.ground810[pole];
                    double u=sensor-ref+.005;
                    margin.push_back(-u);
                    auto interp=[&](double a,double b,double k){return a+k*(b-a);};
                    if(delta>0. && u<=0.){
                        ++triggers;
                        if(edge>999.){
                            double k=delta/(delta-u);
                            edge=interp(prev->t,q.t,k);
                            v0=interp(prev->card,q.card,k);
                            crit=interp(prev->v3,q.v3,k)-v0;
                        }
                    }
                    double gap=abs(q.v3-q.card);
                    if(oldGap<.298 && gap>=.298)
                        t298=min(t298,interp(prev->t,q.t,(.298-oldGap)/(gap-oldGap)));
                    if(oldGap<.300 && gap>=.300)
                        t300=min(t300,interp(prev->t,q.t,(.300-oldGap)/(gap-oldGap)));
                    const double deadline=edge+.8;
                    if(prev->t<=deadline){
                        const double scale=q.t<=deadline || h<=1e-12?1.:(deadline-prev->t)/h;
                        const double vc=interp(prev->card,q.card,scale);
                        const double vh=interp(prev->v3,q.v3,scale);
                        peak=max(peak,abs(vh-vc));
                        raw=max(raw,abs(interp(prev->ref,q.ref,scale)-vc));
                        other=max(other,abs(interp(prev->cpu,q.cpu,scale)-vc));
                        low=min(low,vh);high=max(high,vh);minCard=min(minCard,vc);
                        highest=max(highest,abs(q.gr));highestg=max(highestg,abs(q.gc));
                        od=.005-interp(delta,u,scale);
                        if(q.t>edge)fallback=max(fallback,u);
                    }
                    if(q.t>deadline+1. && t300<999.)break;
                    oldGap=gap;
                    delta=u;
                    prev=&q;
                }
                if(edge>999. || t298>999. || t300>999.)
                    throw runtime_error("unresolved observation");
                // Additional bounded wrong-way comparator movement.
                // Demand overdrive throughout the final interval before
                // the 298 mV boundary. The extra 20 ns is independent.
                auto guard=[&](double wait){
                    double t0=t298-wait,avail=9.;
                    for(size_t j=1;j<margin.size();++j){
                        double a=trace[j-1].t,b=trace[j].t;
                        if(a>t298 || b<t0)continue;
                        if(b-a<1.e-12){
                            avail=min({avail,margin[j-1],margin[j]});
                            continue;
                        }
                        double du=(margin[j]-margin[j-1])/(b-a);
                        avail=min({avail,margin[j-1]+du*(max(a,t0)-a),
                                      margin[j-1]+du*(min(b,t298)-a)});
                    }
                    if(avail>8.)throw runtime_error("empty deadline");
                    return avail*1.e6;
                };
                out<<name<<','<<offset<<','<<taper<<','<<dt<<','<<c[4]+c[16]<<','<<target
                   <<','<<1000.*target/(c[4]+c[16])<<','<<slew<<','<<before<<','<<(pole?4.25:3.60)
                   <<','<<local<<','<<p.name<<','<<p.ppm<<','<<p.dT<<','<<p.age
                   <<','<<top<<','<<gain<<','<<beta<<','<<tau<<','<<low<<','<<high
                   <<','<<gap0<<','<<edge<<','<<v0<<','<<crit<<','<<od*1e3
                   <<','<<1000.*(t300-edge)<<','<<1000.*(t298-edge)
                   <<','<<1000.*(.30-peak)<<','<<1000.*(minCard-2.7)
                   <<','<<1000.*(.30-raw)<<','<<1000.*(.30-other)
                   <<','<<highest*1e6<<','<<highestg*1e6<<','<<triggers<<','<<fallback*1e3
                   <<','<<fraction<<','<<guard(.800)<<','<<guard(.820)<<'\n';
            }
        }
    }


        // Same accepted time grid as the continuous feeder solve.
        // Linear interpolation locates each threshold crossing between accepted states.
        struct Run{
            double first=0.,last=0.,width=0.,longest=0.,on=0.;
            int episodes=0;
            void segment(double x,double y,double a,double b){
                if(y<=x||max(a,b)<=0.)return;
                double lo=a>0.?x:x-a*(y-x)/(b-a);
                double hi=b>0.?y:x-a*(y-x)/(b-a);
                if(!episodes)first=lo;
                if(!episodes||lo>last+1.e-8){on=lo;++episodes;}
                last=hi;
                width+=hi-lo;
                longest=max(longest,hi-on);
            }
            void emit(ostream &o){
                o<<','<<episodes<<','<<first<<','<<last<<','<<width<<','<<longest;
            }
        };
        struct Trace{
            Run amp,drop,negAmp,negDrop;
            double top=-1.e9,bottom=1.e9,itop=-1.e9,ibottom=1.e9;
            double hostV=0.,socketV=0.,ampAtV=0.,dropAtI=0.;
            double initial=0.,deltaCharge=0.,integral=0.,pathStep=0.;
            double u10=0.,d10=0.;
            int samples=0;
            void observe(double v,double i,double host,double card){
                bottom=min(bottom,v);ibottom=min(ibottom,i);
                if(v>top){top=v;ampAtV=i;hostV=host;socketV=card;}
                if(i>itop){itop=i;dropAtI=v;}
            }
            void sample(double t0,double t1,double v0,double v1,double i0,double i1,
                        double h0,double h1,double vq0,double vq1,
                        double q0,double q1){
                if(!samples++)initial=q0;
                pathStep=max(pathStep,t1-t0);
                observe(v0,i0,h0,vq0);observe(v1,i1,h1,vq1);
                amp.segment(t0,t1,i0-244.,i1-244.);
                drop.segment(t0,t1,v0-50.,v1-50.);
                negAmp.segment(t0,t1,-i0-244.,-i1-244.);
                negDrop.segment(t0,t1,-v0-50.,-v1-50.);
                if(t1<=10.){u10=t1;d10=q1-initial;}
                deltaCharge=q1-initial;
                integral+=(t1-t0)*(.0005*(i0+i1)-.18367);
            }
            void emit(ostream &o){
                o<<samples<<','<<pathStep<<','<<top<<','<<bottom<<','<<itop<<','<<ibottom
                 <<','<<hostV<<','<<socketV<<','<<ampAtV<<','<<dropAtI
                 <<','<<u10<<','<<d10<<','<<deltaCharge<<','<<integral;
                amp.emit(o);drop.emit(o);negAmp.emit(o);negDrop.emit(o);o<<'\n';
            }
        } telemetry;


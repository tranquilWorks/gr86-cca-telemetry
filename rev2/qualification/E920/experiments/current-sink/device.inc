        if(gbw<=0.){
            // Reference command uses the predecessor's original shunt.
            z.sink=(clamp(gain*(x.sense-offset),0.,limit)-x.sink)/tau;
        }else{
            const double ic=max(0.,x.sink);
            // A positive output and base current draw power from +5V.
            const double drive=clamp(x.amp,.020,rail);
            const double junction=vbe + vt*log((ic+.0001)/.4001);
            const double ib=clamp((drive-junction-re*ic)/(rbx+re),-source,source);
            const double ie=ic+max(ib,-ic);
            // Lead return from the output to the error input via 4.02k and C.
            const double inv=offset+ie*re/nf;
            double correction=0.;
            if(clead>0.) {
                const double rpar=18./nf;
                const double d=drive-inv-x.lead;
                z.lead=d/((4.02+rpar)*.001*clead);
                correction=d*rpar/(4.02+rpar);
            }
            const double uerr=x.sense-inv-correction;
            z.amp=clamp(twopi*gbw*uerr,-sr,sr);
            z.amp=clamp(z.amp,(-recovery-x.amp)/.020,(rail+recovery-x.amp)/.020);
            const double lim=max(0.,(x.bh-vterm-re*ib)/(rbk+re));
            // Charge control with finite forward transit time, ballast saturation
            // and a base-charge reservoir for saturation recovery.
            const double available=ib-ic/beta;
            const double invG=vt/(ic+.0001)+re+rbx/beta;
            const double teff=tf+tb*invG/rbx;
            const double rate=(lim-ic)/tb;
            double delta=available/teff;
            const double extra=available-min(max(rate,0.),max(delta,0.))*teff;
            z.store=(extra>0. && (delta>rate || ic>=lim) ? extra:0.) - x.store/ts;
            if(available<0.){
                const double release=min(-available,max(0.,x.store)/.02);
                z.store-=release;
                delta+=release/teff;
            }
            z.sink=max(-ic/tb,min(rate,delta));
            z.iqx=max(ib,0.);
            z.er=ic*ic*rbk;
            z.eq=ic*max(0.,x.bh-ic*rbk-ie*re)+max(0.,ib)*junction;
        }

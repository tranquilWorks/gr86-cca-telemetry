        // C168, U152 EN/SNS deglitch, CT-limited forward current, retained X/Y.
        ena+=dt/tau168*(tap[2]/5.99-ena);
        xmean+=dt/2e-6*(tap[8]-xmean);
        iso_wait=std::max(0.,iso_wait-dt);
        baden=(ena<minen || tap[10]<2.5)?baden+dt:0.;
        badsns=(sns && xmean<(late16?3.952658611:3.163518006))?badsns+dt:0.;
        if(iso && (baden>=5e-6 || badsns>=5e-6)){
            if(badsns>=5e-6)iso_wait=.002;
            iso=sns=false;iso_age=iso_off=0;
        }
        if(!iso && iso_wait<=0 && ena>=maxen && tap[10]>=2.5){
            iso=true;iso_age=0;
        }
        if(iso)iso_age+=dt;else iso_off+=dt;
        if(iso && xmean>=pickup)sns=true;
        const bool ramp=iso && iso_age<.0005+5.1*secV;
        // Reverse possible while ON and during RCB response. Once isolated no
        // discharge to the source except the nominated leakage sensitivity.
        const double lbound=(iso && !ramp) || (!iso && iso_off<10e-6)?-1e6:
                            (!iso && late16 && xmean>tap[10] && xmean>.2?-11e-6:0.);
        const bool was3=running;
        // VCC threshold and propagation are sensitivities, not guaranteed
        // simultaneous edges. MR derives from ISO_PG, independent of CORE.
        bad154=(tap[9]<(late16?4.50:4.38))?bad154+dt:0.;
        pgwait=sns && bad154<5e-6?pgwait+dt:0.;
        running=pgwait>=resetwait;
        power3=running && xmean>=3.5;
        if(!power3)t3=0;
        else t3+=dt;
        if(was3 && !running){joule=0;rst16++;}
        const double before3=v3;
        if(power3)v3=std::min(3.36,v3+dt*3.36/.001);
        else if(xmean>=1.5){
            double watts=v3*v3/4.8;
            v3=std::max(0.,v3-dt*v3/(4.8*localcap));
            joule+=dt*watts; maxjoule=std::max(maxjoule,joule);
        }else v3=std::max(0.,v3-dt*v3/(1000*localcap));
        // U153, R158, R168. Preserve the stored charge, flag any hot
        // reconnection while C206 is higher than the switched supply.
        if(v3>=(late16?3.03428:2.58337))bulk_on=true;
        if(v3<(late16?2.58930:2.22563))bulk_on=false;
        bulk_age=bulk_on?bulk_age+dt:0.;
        double ib16=0;
        if(bulk_on && bulk_age>=.0005)
            ib16=std::min(ct206/secV+v206/bleed+11e-6,(v3-v206)/.33);
        reverse206=std::min(reverse206,ib16);
        double old206=v206;
        const double drain206=v206/bleed+11e-6*scale16(v206/.1);
        v206+=dt*(ib16-drain206)/ct206;
        err206=std::max(err206,std::abs((v206-old206)*ct206/dt-ib16+drain206));
        if(ib16<0)v3-=dt*ib16/localcap;
        retained16=v206;
        if(t>=lag16+.007 && t<lag16+.008){
            writecharge=std::max(writecharge,ib16-drain206);
            writebulk=std::max(writebulk,ib16);
        }
        pg3wait=power3 && v3>3.19?pg3wait+dt:0.;
        pg3=pg3wait>=50e-6;
        core=output_high[1] && pg3 && v3>3.1;
        cpu_wait=v3>3.11605?cpu_wait+dt:0.;
        esp=cpu_wait>=resetcpu;
        gps_on=xmean>=(gps_on?.4:1.2) && tap[5]>2.;
        blink=gps_on?std::min(1.,blink+dt/.0001):std::max(0.,blink-dt/.00001);
        // U1401 excitation then U501 UVLO and port turn-on. No negative load.
        double oldexc=vexc;
        vexc=core?std::min(5.02,vexc+dt*5.02/.001):std::max(0.,vexc-dt*vexc/.005);
        oil_on=core && vexc>4.29431;
        oil_age=oil_on?oil_age+dt:0.;
        ready=esp && core && oil_age>=.001 && bulk_on &&
              std::abs(ib16-drain206)<=.0005 && ib16>=0 && ib16<=.005;
        if(t>=lag16+.006 && t<lag16+.008 && !ready)miss16++;
        // For the second challenge restore the commanded demand only after
        // real state transitions. No simulated write is inferred from release.
        if(sag && live16 && t>=lag16+.009)
            target=initial+(loaded-initial)*scale16((t-lag16-.009)/50e-6);
        const double request=scale16((target-initial)/(loaded-initial));
        lt=std::clamp(lt+(ready?1.:-1.)*dt/50e-6,0.,1.);
        const double activity=lt*request;
        const double scale5=scale16(tap[2]/4.5);
        const double scaleX=scale16(xmean/3.5);
        const double scaleG=scale16(tap[5]/4.5);
        // T auxiliary envelope includes the divider, leakage and shutdown
        // load. A late sensitivity replaces the 26 mA auxiliary with 1 mA
        // until CORE is good. The other branch leakage is below this bound.
        demand[1]=(late16 && !core?.001:.026)*scale5;
        const double dOil=(1.-share)*(loaded-initial);
        const double dBuck=share*(loaded-initial);
        demand[2]=.000005*scale5;
        if(core)demand[2]=(.001+activity*dOil+44e-6*std::max(0.,vexc-oldexc)/dt*scale16(vexc/5.02)/.8)*scale5;
        // Include the permanent SNS divider, input leakage and the
        // conservative charge of 3V3 local capacitors and the switched bank.
        const double xloss=std::max(xmean,0.)/7271.+.00030*scaleX;
        const double conversion=std::max(0.,v3)/(.80*std::max(3.5,xmean));
        const double pcharge=conversion*(localcap*std::max(0.,before3<v3 && power3?std::min(3.36/.001,(v3-before3)/dt):0.)
                                      +std::max(0.,ib16-drain206));
        double digital16=(power3?.068*scaleX:0.)+activity*dBuck;
        if(dynamic){
            digital_v+=alpha*(tap[4]-digital_v);
            sensor_v+=alpha*(tap[3]-sensor_v);
            const double digital=.655*3.46/(.8*std::max(3.5,digital_v-.030));
            const double oil=.085*5.10/(.8*std::max(3.5,sensor_v-.030));
            demand[2]+=activity*(oil-dOil);
            digital16+=activity*(digital-.068-dBuck);
        }
        if(rate>0 && activity>0){
            const double a=(t-t_apply)*rate+phase;
            const double y=a-std::floor(a),edge=rate*step;
            const double sample=y<edge ? first*y/edge :
                 y<duty ? first+pp*(y-edge)/(duty-edge):
                 y<duty+edge ? last*(duty+edge-y)/edge:0.;
            digital16+=activity*(sample-duty*io);
        }
        // The steady .068 allocation already contains static input loss.
        demand[3]=std::max(xloss,digital16)+pcharge;
        demand[4]=(.000005+.054995*blink)*scaleG;
        const double limit=iso?(ramp?(iso_age<.0005?0.:cbank/secV+demand[3]):1e6):0.;
        active.advance(volt,amps,tap,demand,prev,il,gain,balance,lbound,limit);
        const double isw=demand[3]+amps[7]+amps[8]+amps[9];
        reverse152=std::min(reverse152,isw);
        err152=std::max({err152,isw-limit,lbound-isw});
        maxloss=std::max(maxloss,xloss);
        if(t>=.00585 && t<lag16+.00585)for(int k:{0,1,6,7}){
            startupfloor=std::min(startupfloor,tap[k]);startupceil=std::max(startupceil,tap[k]);}
        int mask=iso+2*sns+4*running+8*pg3+16*core+32*esp+64*bulk_on+128*gps_on+256*oil_on+512*ready
                +1024*output_high[1]+2048*(start>=0)+4096*ramp+8192*(activity>.5);
        if(mask!=state16 || tick%ms16==0){
            states<<tick<<','<<mask<<','<<output_high[1]<<','<<ena<<','<<tap[4]<<','<<tap[8]<<','<<isw
                  <<','<<v3<<','<<v206<<','<<ib16<<','<<vexc<<','<<pgwait*1000<<','<<cpu_wait*1000;
            for(int j=1;j<=4;j++)states<<','<<demand[j];
            states<<','<<tap[6]<<','<<fb<<','<<vin<<'\n';
        }
        state16=mask;

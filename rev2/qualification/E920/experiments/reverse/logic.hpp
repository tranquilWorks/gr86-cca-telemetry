        const bool recovering=elapsed>=10000.;
        // All cases retain the measured-input profile as an external forcing.
        if(recovering&&v<6.78010997951&&r.gate<0)r.gate=t;
        if(recovering&&!on&&r.PG<0)r.PG=t;
        const double inhibitTime=(!on&&r.PG>=0.)?t-r.PG:-1.;
        const double bias=r.supply(w);
        const double enDivider=r.enR>0?r.enR:5.99;
        double dt168=(r.enR>0?1.-1./enDivider:4990./5990.)*(r.cdelay>0?r.cdelay:c.late?3432:440);
        const double targetIso=(inhibitTime>=r.xoff&&r.xoff>=0.?0.:w.X/enDivider);
        isoin+=T/dt168*(targetIso-isoin);
        if(r.input>0.&&inhibitTime>=r.input)isoin=0.;
        const bool lowIso=isoin<(r.enLo>0?r.enLo:c.late?.64:.56);
        const bool highIso=isoin>(r.enHi>0?r.enHi:c.late?.75:.65);
        const bool lostSNS=w.Y<(r.snsLo>0?r.snsLo:c.late?3.953:3.164);
        const bool liveSNS=w.Y>=(r.snsHi>0?r.snsHi:c.late?4.46642:3.58798);
        if(liveSNS&&iso)r.snsReady+=T; else r.snsReady=0.;
        if(r.snsReady>=100.)r.armed=true;
        if(recovering){
            if(lowIso&&r.EN<0)r.EN=t;
            if(lostSNS&&r.SNS<0)r.SNS=t;
            if((r.snsReady>=100.&&r.rejoinCount)&&r.rel<0)r.rel=t;
        }
        snswait=(lowIso||bias<2.5)?snswait+T:0.;
        r.snsLow=(iso&&r.armed&&lostSNS)?r.snsLow+T:0.;
        const bool triggered=r.mode>=1&&r.snsLow>=r.tFault;
        if(iso && (snswait>=5.||triggered)){
            iso=false;offage=xage=0;
            r.armed=false;r.snsLow=0.;r.snsReady=0.;
            if(recovering){
                r.openCount++;
                if(r.disable<0.)r.disable=t;
                if(triggered){r.faulted=true;r.relT=t+r.hold;}
            }
            event("ISO",0,v);
        }
        const bool permit=!r.faulted||t>=r.relT;
        if(!iso && (highIso||(r.closed>0&&r.faulted&&!lowIso))&&bias>2.5&&permit) {
            iso=true;r.faulted=false;event("ISO",1,v);
            if(recovering){
                r.rejoinCount++;
                if(r.join<0.){r.join=t;r.cold=w.Y-w.X;}
            }
        }
        if(iso)xage+=T;else offage+=T;
        bool goodX=iso&&liveSNS;
        isoPG=(goodX&&bias>=(c.late?4.5:4.38))?isoPG+T:0.;
        runWait=(!iso || lostSNS||bias<(runTrip>0.?runTrip:c.late?4.50:4.38))?runWait+T:0.;

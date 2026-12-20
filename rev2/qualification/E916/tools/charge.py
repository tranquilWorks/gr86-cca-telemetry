"""E9.16 additional DCL and switch opening challenge. No candidate changes."""
import sys
import replay

TAGS=("issued","slow","slowFine","step","stepFine","idle5","ride5","workFine","work8","late5")


def modify(s, replace):
    # Anchor every edit in the same generated physical model as the first pass.
    s=replace(s,"const double bleed=1000.", "const double bleed=997.5")
    s=replace(s,"    std::ofstream states(",'''    // Fixed DCL screens. Keep switch leakage separate.
    constexpr double cap162=470e-6,cap206=428.4e-6,extra206=11e-6;
    double low_en=0,off3=-1,fall3=0,firstcold=-1,firsthot=-1;
    double qreverse=0,qfall=0,bad_traffic=0,flowpeak=0,chargepeak=0,twrite=0,thot=0;
    double err3=0,tcon=0,topen=0,postbulk=0,postcharge=0,dcpeak=0;
    long discharges=0,zeroes=0,rebound=0,nconduct=0;
    bool settled_low16=false,latched=false;
    std::ofstream states(''')
    s=replace(s,"S_V,FB_V,VIN_V\\n", "S_V,FB_V,VIN_V,conduct,U151_on,drain_A,net_charge_A,traffic,X_floor_A\\n")
    s=replace(s,"        const bool was3=running;", """        const bool was_power3=power3;
        const bool was3=running;""")
    s=replace(s,"        const double before3=v3;", """        const double before3=v3;
        if(was_power3 && !power3){
            off3=t;settled_low16=false;discharges++;
        }
        if(power3)off3=-1;
        double localdraw=0;""")
    s=replace(s,"        else if(xmean>=1.5){","""        else if(off3>=0 && t-off3<78.1e-6){
            // No early discharge credit in the freewheel/overlap allowance.
        }else if(xmean>=1.5){
            localdraw=v3/4.8;""")
    s=replace(s,"        }else v3=std::max(0.,v3-dt*v3/(1000*localcap));",
              """        }else {localdraw=v3/1000;v3=std::max(0.,v3-dt*localdraw/localcap);}""")
    s=replace(s,"        if(v3<(late16?2.58930:2.22563))bulk_on=false;",
              """        low_en=v3<(late16?2.58930:2.22563)?low_en+dt:0.;
        if(low_en>=15e-6)bulk_on=false; // 5 us deglitch + 10 us RCB sensitivity""")
    s=replace(s,"        if(bulk_on && bulk_age>=.0005)\n"
              "            ib16=std::min(ct206/secV+v206/bleed+11e-6,(v3-v206)/.33);",
              """        const double drain206=v206/bleed+(cap206+extra206)*scale16(v206/.1);
        const bool conduct=bulk_on && bulk_age>=.0005;
        if(conduct){
            ib16=(v3-v206)/.33;
            if(bulk_age<.0005+3.46*secV)ib16=std::min(ct206/secV+drain206,ib16);
            if(!latched){tcon=t;nconduct++;}
        }else if(latched)topen=t;
        latched=conduct;
        qreverse-=std::min(0.,ib16)*dt;
        if(off3>=0)qfall-=std::min(0.,ib16)*dt;""")
    s=replace(s,"        const double drain206=v206/bleed+11e-6*scale16(v206/.1);","")
    s=replace(s,"        if(ib16<0)v3-=dt*ib16/localcap;", """        // Enforce signed branch transfer on both capacitors during power loss.
        if(!power3 || ib16<0)v3-=dt*ib16/localcap;
        if(!power3){
            err3=std::max(err3,std::abs((v3-before3)*localcap/dt+localdraw+ib16));
            if(off3>=0){
                if(!settled_low16 && v3<=.30){settled_low16=true;zeroes++;fall3=std::max(fall3,t-off3);}
                if(settled_low16 && v3>.30)rebound++;
            }
        }""")
    s=replace(s,"oil_age>=.001 && bulk_on &&","oil_age>=.001 && conduct && std::abs(v3-v206)<.002 &&")
    s=replace(s,"        const double scale5=scale16(tap[2]/4.5);", """        const bool traffic=activity>0 && esp && power3;
        if(ready){
            if(off3<0 && discharges==0 && firstcold<0)firstcold=t;
            if(discharges>0 && firsthot<0)firsthot=t;
        }
        if(traffic){
            twrite+=dt;
            chargepeak=std::max(chargepeak,ib16-drain206);
            flowpeak=std::max(flowpeak,ib16);
            if(!conduct || ib16<0 || ib16>.005 || std::abs(ib16-drain206)>.0005)bad_traffic+=dt;
            if(discharges>0){
                thot+=dt;
                postbulk=std::max(postbulk,ib16);
                postcharge=std::max(postcharge,ib16-drain206);
            }
        }
        const double scale5=scale16(tap[2]/4.5);""")
    s=replace(s,"/7271.+.00030*scaleX;", """/7271.+.00030*scaleX+cap162*scale16(xmean/.1);
        dcpeak=std::max(dcpeak,drain206);""")
    # Taper a passive sink at zero voltage. The commanded steady digital
    # current already reserves the switch bank and static loss. Charge is extra.
    s=replace(s,"        if(mask!=state16 || tick%ms16==0){","""        mask+=16384*conduct+32768*power3+65536*traffic+131072*settled_low16;
        if(mask!=state16 || tick%ms16==0){""")
    s=replace(s,"<<tap[6]<<','<<fb<<','<<vin<<'\\n';",
              """<<tap[6]<<','<<fb<<','<<vin<<','<<conduct<<','<<power3<<','<<drain206
                  <<','<<ib16-drain206<<','<<traffic<<','<<xloss<<'\\n';""")
    return replace(s,'    check16<<"C206_reverse_A,"',r'''    check16<<"C206_DCL_A,"<<cap206<<"\nC162_DCL_A,"<<cap162<<"\nbleed_ohm,"<<bleed
           <<"\noff_KCL_A,"<<err3<<"\nfalls,"<<discharges<<"\nreached_300mV,"<<zeroes
           <<"\nfall_to_300_ms,"<<fall3*1e3<<"\nrebound_ticks,"<<rebound
           <<"\ncold_s,"<<firstcold<<"\nrestart_s,"<<firsthot
           <<"\nlast_connect_s,"<<tcon<<"\nlast_open_s,"<<topen<<"\nconnections,"<<nconduct
           <<"\nC206_reverse_uC,"<<qreverse*1e6<<"\nC206_fall_uC,"<<qfall*1e6
           <<"\ntraffic_ms,"<<twrite*1e3<<"\ninvalid_traffic_ms,"<<bad_traffic*1e3
           <<"\ntraffic_A,"<<flowpeak<<"\ncharge_A,"<<chargepeak<<"\npost_ms,"<<thot*1e3
           <<"\npost_A,"<<postbulk<<"\npost_charge_A,"<<postcharge<<"\ndrain_A,"<<dcpeak<<"\n";
    check16<<"C206_reverse_A,"''')


if __name__=="__main__":
    if len(sys.argv)!=4 or sys.argv[3] not in TAGS:
        sys.exit("usage: charge.py SCRATCH BOARD "+"|".join(TAGS))
    replay.main(modify)

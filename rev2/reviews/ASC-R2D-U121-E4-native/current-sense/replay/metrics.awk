BEGIN { lo=elo=hold=rec=sh=100; hi=ehi=hhi=rhi=-100; high=0 }
NR>1 {
    t=$1; v=$2; state=($4>0.5); if(state&&!high) starts++; if(!state&&high) stops++; high=state
    if(t<.006 && v>startpk) startpk=v
    if(v>peak) { peak=v; peakt=t }
    if(NR>2 && state && $9-$10>.001) {
        limited+=t-prev
        if(limited>max_limited)max_limited=limited
    } else limited=0
    prev=t
    if($8>imax) imax=$8
    if(t>=.006 && t<.010) {
        if(v<lo)lo=v; if(v>hi)hi=v
        z=1000*($11-vz)/.275
        if(z<sh)sh=z
    }
    if(t>=.020 && t<.024) {
        if(v<hold)hold=v; if(v>hhi)hhi=v; any_on+=state; any_off+=!state
    }
    if(t>=.038) { if(v<rec)rec=v; if(v>rhi)rhi=v }
}
END {
    if(t<.041999)exit 2
    printf "%.7f,%.7f,%.7f,%.7f,%.7f,%.7f,%.7f,%.7f,%.7f,%.7f,%.7f,%d,%d,%d,%d,%.3f\n",startpk,lo,hi,peak,1000*peakt,imax,sh,hold,hhi,rec,rhi,starts,stops,(any_on>0),(any_off>0),max_limited*847500
}

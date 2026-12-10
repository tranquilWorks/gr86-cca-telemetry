"""Sweep EN divider value and tolerance through a loaded, continuous brownout and restart."""
import argparse,csv,itertools,json,re,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from native import read,verify,value
from averaged import deck


def attempt(job,parts,a):
    resistance,bottom,profile,ratio,bank,rate=job
    q=dict(parts)
    for ref,n in [('R125',resistance*(1+.004125*ratio)),('R126',bottom*(1-.004125*ratio))]:
        q[ref]=(str(n)+'R',*parts[ref][1:])
    src=deck(q,8,6,.99,.15,bank,profile)
    # 470 milliohms represents the issued wiring. Start from 8 V, load at 6 ms,
    # then sweep down to 6 V and back up. Report core brownout only after the bank finishes settling.
    up=.022+rate
    src=re.sub(r'(?m)^Vsrc .*',f'Vsrc ext 0 PWL(0 0 1m 8 15m 8 {0.015+rate} 6 {up} 6 {up+rate} 8 56m 8)\nRexternal ext src .47',src).replace('42m 0 .75u','56m 0 .75u')
    src=src.replace('v(duty) v(act) v(rail,za)','v(duty) v(act) v(rail,za) v(sensed) v(ext)')
    dest=a.out/('-'.join(map(str,job)));dest.mkdir(parents=True,exist_ok=True)
    (dest/'test.cir').write_text(src)
    proc=subprocess.run([a.spice,'-b','test.cir'],cwd=dest,capture_output=True,timeout=200)
    if proc.returncode or re.search(rb'aborted|timestep too small|^Error:',proc.stderr+proc.stdout,re.M|re.I):return [*job,'incomplete']
    awk='''BEGIN{mn=99;rest=99} NR>1 {en=($4>.5);
        if(en&&!prev){st++;if($1>.020){rise=$12;rs=$1}}
        if(!en&&prev){sp++;if(!fall&&$1>.014){fall=$12;fs=$1;vf=$2}}
        if($1>=.014&&!fall&&en&&$2<mn){mn=$2;tm=$1}
        if($1>.052&&$2<rest)rest=$2;
        if($2>peak)peak=$2;prev=en}
        END{if($1<.05599)exit 2;print st+0,sp+0,fall+0,rise+0,mn,vf+0,rest,peak}'''
    m=subprocess.check_output(['awk',awk,'wave.dat'],cwd=dest,text=True).split()
    (dest/'wave.dat').unlink()
    return [*job,'complete',*m]


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('xml','contract','out'):p.add_argument(k,type=Path)
    p.add_argument('--spice',default='ngspice');p.add_argument('--jobs',type=int,default=6);p.add_argument('--pairs',nargs='+',help='Top/bottom resistor pairs in ohms, for example 47500/8870');p.add_argument('--values',type=int,nargs='+',default=[27400,28700,29400,30100])
    a=p.parse_args();parts=read(a.xml);verify(parts,json.loads(a.contract.read_text()))
    pairs=[tuple(map(int,pair.split('/'))) for pair in a.pairs] if a.pairs else [(r,value(parts,'R126')) for r in a.values]
    cases=[(rt,rb,*c) for rt,rb in pairs for c in itertools.product(['cold','hot'],[-1,1],[0,1],[.008])]
    with ThreadPoolExecutor(a.jobs) as pool:rs=list(pool.map(lambda c:attempt(c,parts,a),cases))
    fields='R125_ohm R126_ohm reference_profile divider_ratio_corner bank ramp_s solve starts stops fall_pin_supply_V rise_pin_supply_V min_enabled_before_fall_V rail_at_fall_V restored_min_V whole_peak_V'.split()
    with (a.out/'enable-window.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(fields);w.writerows(r+['']*(len(fields)-len(r)) for r in rs)

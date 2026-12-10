"""Run the TI controller in a feedback-connected, cold, full-length issued timing case."""
import argparse
import csv
import gzip
import hashlib
import json
import re
import subprocess
from pathlib import Path
from native import read, value, verify
from issued import fixture, HASHES
from channel_loss import ACTIVE, CHANNELS, resistance
from vendor import SHA


def generate(parts, row, library_variant):
    deck,stop,clock,reference=fixture(parts,row)
    # The issued external power network, capacitor population, feedback, input ramp and loads survive.
    # The TI subcircuit supplies the PWM, EA, gate, soft-start and current-limit behavior.
    deck=deck.replace('Closed-loop LM5146-Q1 averaged CCM sensitivity. Timing and gate drive are tested separately.',
                      'TI LM5146-Q1 cold switching replay of an issued operating point.\n.include vendor.lib')
    a=deck.index('Bss 0 ss');b=deck.index('Rcomp comp integ',a)
    css=next(s for s in deck[a:b].splitlines() if s.startswith('Css ss 0'))
    deck=deck[:a]+css+'\n'+deck[b:]
    a=deck.index('* Duty uses');b=deck.index('Dfree 0 sw',a)
    active=tuple(parts[k][1] for k in ('Q121','Q122'))==ACTIVE
    axis=float(row['switch_ohm'])
    if active:
        hi,lo=CHANNELS[axis]
        gates=f'''Supper vin sw gh sw upper_channel
Slower sw ls gl ls lower_channel
.model upper_channel SW(Ron={hi} Roff=1e10 Vt=2.4 Vh=.1)
.model lower_channel SW(Ron={lo} Roff=1e10 Vt=2.4 Vh=.1)
Rgh ho gh 1.7
Cgh gh sw 2214p
Cgdhi gh vin 95p
Cdshi vin sw 38p
Rgl lo gl 1.7
Cgl gl ls 834p
Cgdlo gl sw 48p
Cdslo sw ls 15p'''
    else:
        ron=resistance(parts,axis)
        if deck[a:b].splitlines().count(f'Rloss drive sw {ron}')!=1:raise ValueError('unexpected channel resistance')
        gates=f'''Supper vin sw ho sw gates
Slower sw ls lo ls gates
.model gates SW(Ron={ron} Roff=1e10 Vt=2.4 Vh=.1)
Cgatehigh ho sw 1n
Cgatelow lo ls 1n'''
    hz=value(parts,'R121')
    deck=deck[:a]+f"""Vsync sync 0 PULSE(0 3.3 1u 2n 2n {.5/clock-2e-9:g} {1/clock:g})
Rrt rt 0 {hz}
Cbootstrap bst sw {value(parts,'C124')}
Cbias vcc 0 {value(parts,'C133')}
Rilim ilimpin ls {value(parts,'R130')}
Rshunt ls 0 {value(parts,'R131')}
Rpg clock pg 47k
Xmain 0 bst comp en 0 0 fb ho ilimpin lo nc1 nc2 0 pg rt ss sw sync syncout vcc vin LM5146-Q1_TRANS
{gates}
"""+deck[b:]
    # In the switching circuit the real controller drives its SYNCOUT pin.
    deck=re.sub(r'(?m)^Bsyncavg .*\n','',deck)
    deck=deck.replace('Dfree 0 sw','Dfree ls sw')
    # The TI behavioral model uses typical FB reference. Preserve the specified refererence offset
    # in the feedback measurement presented to the macro, without disturbing the external EA network.
    vref=.792 if float(row['reference_V'])<1.2 else .808
    deck=deck.replace('0 0 fb ho ilimpin','0 0 fbpin ho ilimpin')
    deck+='';pos=deck.index('Rrt rt 0');deck=deck[:pos]+f'Vfboffset fbpin fb {0.8-vref}\n'+deck[pos:]
    deck=deck[:deck.index('.options')]+""".options method=trap maxord=2 reltol=.003 abstol=1n gmin=1e-9 itl4=300
.tran 20n 8.001m 0 20n uic
.save v(rail) v(vin) v(en) v(fb) v(ho) v(sw) v(bst) v(pg) i(Lpower) v(xmain.hiccuptimeout)
.control
set wr_singlescale
set wr_vecnames
run
wrdata wave.dat v(rail) v(vin) v(en) v(fb) v(ho,sw) v(bst,sw) v(pg) i(Lpower) v(xmain.hiccuptimeout)
quit
.endc
.end
"""
    return deck

def measure(path,out):
    prev=None;up=[];down=[];startpeak=0;lo=9;hi=0;fblo=9;fbhi=0;bst=99;imax=0;history=[];lines=[]
    with path.open() as f:
        next(f)
        for line in f:
            r=list(map(float,line.split()));t,rail,vin,en,fb,gate,boot,pg,current,hiccup=r
            if t<.006:startpeak=max(startpeak,rail)
            if t>=.006:lo=min(lo,rail);hi=max(hi,rail)
            imax=max(imax,abs(current))
            if prev and (prev[5]>=2.4)!=(gate>=2.4):
                x=prev[0]+(t-prev[0])*(2.4-prev[5])/(gate-prev[5])
                if .007<=x<.008:(up if gate>=2.4 else down).append(x)
            if .007<=t<.008:fblo=min(fblo,fb);fbhi=max(fbhi,fb);bst=min(bst,boot);lines.append(','.join(line.split()))
            prev=r
    if t<.008:raise ValueError('truncated waveform')
    out.write_bytes(gzip.compress(('time_s,TP122_V,VIN_V,EN_V,FB_V,HO_SW_V,BST_SW_V,PG_V,winding_A,hiccup\n'+'\n'.join(lines)+'\n').encode(),mtime=0))
    return dict(complete_to_s=t,starts_7_to_8_ms=len(up),frequency_Hz=(len(up)-1)/(up[-1]-up[0]) if len(up)>1 else None,
                shortest_period_ns=min((b-a)*1e9 for a,b in zip(up,up[1:])) if len(up)>1 else None,
                startup_peak_V=startpeak,regulated_min_V=lo,regulated_max_V=hi,peak_magnitude_A=imax,
                FB_mVpp=(fbhi-fblo)*1000,min_bootstrap_V=bst)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('xml','contract','timing','model','out'):p.add_argument(name,type=Path)
    p.add_argument('--row',type=int,required=True);p.add_argument('--spice',default='ngspice')
    p.add_argument('--modules',type=Path);p.add_argument('--timeout',type=int,default=1200)
    p.add_argument('--dropout',action='store_true')
    a=p.parse_args();parts=read(a.xml);verify(parts,json.loads(a.contract.read_text()))
    if hashlib.sha256(a.timing.read_bytes()).hexdigest()!=HASHES['timing']:raise ValueError('unexpected issued CSV')
    raw=a.model.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=SHA:raise ValueError('unexpected TI library')
    if a.dropout:
        old=b'IF(V(U3_N16802890)>0.5, 7.5,0)';assert raw.count(old)==1
        raw=raw.replace(old,b'IF(V(U3_N16802890)>0.5, MAX(0,MIN(7.5,V(VIN_INT)-0.72)),0)')
    a.out.mkdir(parents=True,exist_ok=True);(a.out/'vendor.lib').write_bytes(raw)
    commands=['set ngbehavior=ps']
    if a.modules:commands+=['codemodel '+str((a.modules/(k+'.cm')).resolve()) for k in ('analog','spice2poly','digital','xtradev','xtraevt','table')]
    (a.out/'.spiceinit').write_text('\n'.join(commands)+'\n')
    row=list(csv.DictReader(a.timing.open()))[a.row-1];deck=generate(parts,row,a.dropout)
    (a.out/'issued.cir').write_text(deck)
    with (a.out/'run.log').open('wb') as log:
        try:rc=subprocess.run([a.spice,'-b','issued.cir'],cwd=a.out,stdout=log,stderr=subprocess.STDOUT,timeout=a.timeout).returncode
        except subprocess.TimeoutExpired:rc=None
    log=(a.out/'run.log').read_bytes();progress=re.findall(rb'Reference value\s*:\s*([+\d.eE-]+)',log)
    status='timeout' if rc is None else 'incomplete'
    result={'row':a.row,'status':status,'source_V':row['source_V'],'dropout_sensitivity':a.dropout,'last_reported_s':float(progress[-1]) if progress else None}
    if rc==0 and not re.search(rb'aborted|timestep too small|^Error:',log,re.M|re.I):
        try:result.update(measure(a.out/'wave.dat',a.out/'regulated.csv.gz'));result['status']='complete'
        except (OSError,ValueError) as e:result['error']=str(e)
    (a.out/'switch-result.json').write_text(json.dumps(result,indent=2)+'\n');print(result)

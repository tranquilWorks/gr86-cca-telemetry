"""Bracket the first 5 V window exit under a continuous falling local VIN."""
from concurrent.futures import ThreadPoolExecutor
import csv
from itertools import product
import os
from pathlib import Path
import subprocess
import sys
from inlet import HERE,require,write
import recorder
from physical import network


def instrument(s):
    def edit(a,b):
        nonlocal s
        require(s.count(a)==1,'anchor '+a)
        s=s.replace(a,b)
    edit('double worker=-1;','''double worker=-1,firstPAST=-1,firstXY=-1,firstCurrent=-1,firstCore=-1,firstX=-1;
    const double origin=7200.+c.glitch*.75,fall=c.dip;
    c.dip=0;c.glitch=false;''')
    edit('        // Resolve the new sub-nF', '''        const double ageLoss=elapsed-origin;
        if(ageLoss>c.line/fall+1800)break;
        v=max(0.,v-fall*pos(ageLoss));
        if(ageLoss>=0&&!core&&firstCore<0)firstCore=ageLoss;
        // Resolve the new sub-nF''')
    edit('double gate=hs?v:0.;','''double gate=hs?(ageLoss+subtime+.5*h>0?
                     max(0.,c.line-fall*(ageLoss+subtime+.5*h)):v):0.;''')
    edit('                if(writing||resumed) {','''                if(ageLoss+subtime>=0) {
                    if(firstPAST<0&&!inrange)firstPAST=ageLoss+subtime;
                    if(firstXY<0&&(w.X<4.65||w.Y<4.60))firstXY=ageLoss+subtime;
                    if(firstCurrent<0&&(measured>.930||load>.930||il>1.25))firstCurrent=ageLoss+subtime;
                    if(firstX<0&&(w.X<4.87||w.Y<4.70))firstX=ageLoss+subtime;
                }
                if(writing||resumed) {''')
    edit('    for(int j=0;j<9;++j) {','''    cout<<setprecision(12)<<firstPAST<<' '<<firstXY<<' '<<firstCore<<' '<<firstCurrent<<' '<<firstX<<'\\n';
    for(int j=0;j<9;++j) {''')
    return s


def trials():
    for source,initial,rate,offset in product(('hot16','upperLowC16','lowerDuty','upper16'),
                                 (8,10,12,16),(.02,.10,.20225,.25),(0,1)):
        yield source,initial,rate,offset


def run(dest,folder):
    old=recorder.harness
    try:
        recorder.harness=lambda:instrument(old())
        binary=recorder.compile_sim(folder)
    finally:
        recorder.harness=old
    with (HERE/'stimuli.csv').open()as f:
        cases={q['case']:q for q in csv.DictReader(f)}
    def trial(job):
        i,(name,initial,rate,offset)=job
        d=folder/str(i)
        d.mkdir(exist_ok=True)
        q=dict(cases[name],study='1X',local_V=initial,dip_V=rate,glitch=offset,
             forced_P_uF=28,Rpoly_plus_link_ohm=.098,poly_uF=128,cap3_uF=173.206,maxstep_us=.025,
             sd_edge=7068.8,settle=110000,defer=0,fast=1,card=34.632,
             **network(powerModel=6,xv=4.65,xe=.110,xu=6.65,gpsC=3.5,anaC=2.135,rtx=.04534,rxy=.23,gpsR=.1055,anaR=1.10))
        write(d/'test.csv',[q])
        result=subprocess.run([binary,d/'test.csv',d],check=True,capture_output=True,text=True)
        r=dict(source=name,initial=initial,fall_V_us=rate,offset_us=offset*.75)
        v=list(map(float,result.stdout.split()))
        for k,num in zip(('PAST','XY','CORE','overcurrent','guardedXY'),v,strict=True):
            r[k+'_us']=num
            r[k+'_VIN']=max(0.,initial-num*rate) if num>=0 else None
        require(v[0]>0 and v[1]>0,('loss',job,r))
        for threshold in (6.228700,6.479249,6.644724,6.67,7.953674,8.37,8.75,9.,9.5):
            warning=max(0.,(initial-threshold)/rate)
            r[f'PAST_spare_at_{threshold}_us']=v[0]-warning-1.3-.025
            r[f'XY_spare_at_{threshold}_us']=v[1]-warning-1.3-.025
        for delay in (1.3,3,10,20):
            for level in (6.479249,6.389511,6.342664,6.278,6.228700,6.195,6.140946,6.095929,7.741367):
                trigger=max(0.,(initial-level)/rate)
                r[f'first_spare_{level}_{delay}_us']=min(x for x in v[:3] if x>0)-trigger-delay-.025
                r[f'PAST_spare_{level}_{delay}_us']=v[0]-trigger-delay-.025
                r[f'guarded_first_{level}_{delay}_us']=min(x for x in v if x>0)-trigger-delay-.025-1/.44
        print(i,name,initial,rate,round(r['PAST_VIN'],4),round(r['PAST_spare_at_8.37_us'],3),flush=True)
        return r
    with ThreadPoolExecutor(max_workers=int(os.environ.get('SD_JOBS','2'))) as pool:
        rows=list(pool.map(trial,enumerate(trials())))
    write(dest/'collapse-HOLD.csv',rows)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))

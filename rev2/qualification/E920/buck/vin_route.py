"""Replay the nonlinear input with distributed VIN copper and R812 sensing."""
from concurrent.futures import ProcessPoolExecutor
import csv
from itertools import product
import os
from pathlib import Path
import subprocess
import sys
import inlet
from inlet import HERE,write,require
from protection import follower


# Root R110.2. Branch names are terminals or interior junctions. Values
# in mOhm. The star from B to U121 differs from the extracted matrix by
# less than 0.00032 mOhm, checked against the exported entries below.
TREE=[
    ('drive','p',4.32976),('p','v121',.00232),('p','b',2.70583),
    ('b','c',.39777),('c','v123',.00873),('c','vin5',.56902),
    ('b','d',.59547),('d','tap',366.32711),('d','e',1.41065),
    ('e','qvin',5.53340),('e','v122',1.30847),('v122','v129',4.68948),
    ('v129','uvdiv',55.26430)]
PORT=dict(zip('C121.1 C122.1 C123.1 C129.1 U121.21 R812.1 R133.1 Q121.3'.split(),
              'v121 v122 v123 v129 vin5 tap uvdiv qvin'.split(),strict=True))


def deviation():
    path={'drive':set()}
    val={}
    for prior,node,r in TREE:
        path[node]=path[prior]|{node}
        val[node]=r
    with (HERE/'vin-copper-HOLD.csv').open()as f:
        data=list(csv.DictReader(f))
    require(len(data)==64,'VIN mesh size')
    errors=[]
    for row in data:
        a,b=PORT[row['port1']],PORT[row['port2']]
        common=sum(val[k]for k in sorted(path[a]&path[b]))
        errors.append(abs(float(row['mOhm'])-common))
    require(max(errors)<.00032,'VIN tree')
    return max(errors)


def build(case,scale,cold,shape):
    # Apply the same R110 and display loads as in the original model.
    code=inlet.build(case)
    f=follower(*( (20,1.05,'junction',2.4,0.,.04,.010) if cold else
                  (9.9,.95,'junction',.8,0.,.10,.003)))
    f=f.replace('VIN5','qvin').replace('vin5','qvin')
    f=f.replace('R133 qvin','R133 uvdiv')
    f=f.replace('Ben EN 0 I={200n*clip(v(qvin)','Ben EN 0 I={200n*clip(v(VIN5)')
    require(code.count(inlet.supervisor())==1,'supervisor topology')
    code=code.replace(inlet.supervisor(),f).replace('time>0.055,5.8,','time>0.055,6.02875,')
    if shape:
        # Bound the *load envelope only*. Keep the discontinuous version in
        # its own cases. Do not filter measured VIN or EN. The original net
        # drops 1.15 W when ramp hits unity and adds 4.879 W at 55 ms.
        code=code.replace('Bpower watts 0',f'Rrate command watts 1k\nCrate watts 0 {shape}p\nBpower command 0')
    tree='\n'.join(f'Rmesh{i} {n} {m} {scale*r*.001:.12g}'for i,(n,m,r)in enumerate(TREE))
    code=code.replace('R110 BUCK_FEED VIN5 0.033','R110 BUCK_FEED drive 0.033\n'+tree+'\nRsignal tap 0 192k')
    for n in (121,122,123,129):
        code=code.replace(f'C{n} VIN5 0',f'C{n} v{n} 0')
    k=code.index('wrdata front')
    e=code.index('\n',k)
    return code[:k]+'wrdata front.txt v(raw_12v) v(vin5) v(tap) v(en) v(active) v(qvin) v(uvdiv)'+code[e:]


WATCH=(6.389511,6.140946)


def sample(case,scale,cold,folder,shape):
    vin,_,_,bank,key,dt=case
    path=folder/'mesh.cir'
    path.write_text(build(case,scale,cold,shape))
    front=folder/'front.txt'
    front.unlink(missing_ok=True)
    run=subprocess.run([os.environ.get('NGSPICE','ngspice'),'-n','-b',path.name],
              cwd=folder,text=True,capture_output=True,timeout=600)
    require(run.returncode==0 and front.exists() and 'aborted'not in run.stdout,run.stdout[-500:])
    rise_at=fall_at=rise_mV=fall_mV=0.
    old=None
    stamps={}
    low=abs_spare=on_spare=1e9
    peak=maxrise=maxfall=warning_delta=0.
    drop=min_pin=1e9
    with front.open()as file:
        next(file)
        for line in file:
            t,raw,p,tap,en,state,qvin,uv=map(float,line.split())
            t=t*1e6-64000
            low=min(low,en)
            abs_spare=min(abs_spare,.3+en,p+.3-en)
            if p>=3.5:
                on_spare=min(on_spare,en,p-en)
                if old and t>old[0]:
                    slew=(p-old[1])/(t-old[0])
                    if -slew>maxfall:maxfall=-slew;fall_at=t;fall_mV=(old[1]-p)*1e3
                    if slew>maxrise:maxrise=slew;rise_at=t;rise_mV=(p-old[1])*1e3
            peak=max(peak,p)
            if t>=0 and old and old[0]>=0:
                for col,label,level in ((1,'floor',6.),(2,'monitor',WATCH[0]),(2,'adverse',WATCH[1])):
                    present=p if col==1 else tap
                    if label not in stamps and old[col]>=level>present:
                        stamps[label]=old[0],t
                if 6.<=p<=8.:
                    warning_delta=max(warning_delta,tap-p)
                    drop=min(drop,tap-p)
                    min_pin=min(min_pin,qvin-p)
            old=t,p,tap
    require(len(stamps)==3,'missing VIN fall')
    return dict(load_tau_ns=shape,source_V=vin,bank=bank,key_off=key,dt_us=dt,copper=scale,cold=cold,
            EN_low_V=low,absolute_mV=abs_spare*1000,powered_mV=on_spare*1000,
            rise_at_us=rise_at,fall_at_us=fall_at,rise_step_mV=rise_mV,fall_step_mV=fall_mV,
            max_local_V=peak,max_rise_V_us=maxrise,max_fall_V_us=maxfall,
            Q121_min_offset_mV=min_pin*1000,R812_lag_mV=warning_delta*1000,
            R812_lead_mV=-drop*1000,first_6V_us=stamps['floor'][0],
            R812_latest_us=stamps['monitor'][1],R812_low_latest_us=stamps['adverse'][1],
            warning_spare_us=stamps['floor'][0]-stamps['monitor'][1]-3,
            low_logic_spare_us=stamps['floor'][0]-stamps['adverse'][1]-3)


def single(job):
    i,(scale,cold,case,shape),base=job
    folder=base/str(i)
    folder.mkdir(parents=True,exist_ok=True)
    r=sample(case,scale,cold,folder,shape)
    print(i,r['warning_spare_us'],r['max_rise_V_us'],r['max_fall_V_us'],flush=True)
    (folder/'front.txt').unlink()
    return r


def run(dest,folder):
    folder.mkdir(parents=True,exist_ok=True)
    deviation()
    cases=product((.5,1.,1.1),(False,True),(
            (12.6,'cold',6.3,.35,1,.125),(12.6,'cold',7.3,1.56,1,.5),
            (12.6,'cold',6.3,.35,0,.125),(15.9,'low',6.3,.35,0,.125)),(0,95))
    with ProcessPoolExecutor(max_workers=int(os.environ.get('EN_JOBS','1'))) as pool:
        data=list(pool.map(single,[(i,q,folder)for i,q in enumerate(cases)]))
    write(dest/'vin-route-HOLD.csv',data)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))

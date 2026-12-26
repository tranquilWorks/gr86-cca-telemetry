"""Direct, hot finite-volume multiport probes for the two unissued layouts."""
from pathlib import Path
import csv
import json
from hashlib import sha256
import os
import subprocess
import sys
import tempfile
import numpy as np
from shapely.geometry import box
from ten_stage import E,HERE
sys.path.insert(0,str(E/'design'))
import foil

PORTS=[
 ('+5V','R128.2','R151.1 R401.1 U1401.12 R906.1',.04),
 ('GPS_5V_IN','R401.2','U403.1',.04),
 ('3V3_VIN','U152.9','C162.1 C175.1 U151.1 U151.2 U151.16 C151.1 C152.1 R160.1 R415.1 C184.1',.05),
 ('C175_RETURN','C175.2','R176.1',.04),
 ('GPS_VIN','R415.2','C408.1 C411.1 U405.1 C412.1',.04),
 ('GPS_CHARGE_3V6','U405.5','C409.1',.04),
 ('GND','U151.17','C151.2 C162.2 R176.2 U152.5 C152.2 U151.3 U151.4 '
                  'C408.2 C411.2 U405.2 C409.2 C184.2 C412.2',.12)]
RUNS=[('hot',1.,0.),('fine',.8,.25),('shift',1.,.5)]


def sense(b,label):
    # Top probe C184.2 shares an already filled and capped barrel over
    # U151.17. The usual electrode collapses that via into the terminal.
    # Retain the complete pad, ring, barrel and via-to-plane network.
    # Excite one strictly interior patch on the unchanged exposed copper.
    # Test centre, then 675 µm away from the shared barrel in the fine run.
    pad,=[p for p in b['p'] if p['ref']=='C184' and p['num']=='2']
    assert pad['n']=='GND' and pad['xy']==[34.436,12.875] and pad['l']==[0]
    via,=[v for v in b['v'] if v['xy']==[34.68,12.08]]
    assert via['d']==.2 and via['w']==.6 and via['n']=='GND'
    x,y=pad['xy']
    if label=='fine':
        y+=.675
    area=box(x-.28,y-.25,x+.28,y+.25)
    assert foil.shape(pad['poly']).buffer(-.015).contains(area)
    assert area.distance(foil.Point(via['xy']))>.30
    overlay=dict(pad,ref='SENSE_C184',xy=[x,y],size=[.56,.50],poly=[list(area.exterior.coords)])
    assert not any(p['ref']==overlay['ref'] for p in b['p'])
    return dict(b,p=b['p']+[overlay])


def measure(data,solver,out,tag):
    b=json.loads(data)
    with out.open('w') as f:
        t=csv.writer(f,lineterminator='\n')
        t.writerow('trial width case net drive pitch_mm offset port1 port2 mOhm between_mOhm'.split())
        for net,src,ports,base in PORTS:
            ground=net=='GND'
            clip=box(25,-10,57,26) if ground else None
            pins=[p for p in ports.split() if p.split('.')[0] in b['fp']]
            for width in (.80,.90):
                for label,mul,delta in (RUNS[:2] if ground else RUNS):
                    h=(.10 if ground else round(mul*base,6)) if label=='fine' else base
                    board=b
                    contact=pins
                    if ground and 'C184.2' in pins:
                        board=sense(b,label)
                        contact=['SENSE_C184.2' if k=='C184.2' else k for k in pins]
                    r,info=foil.resistance(solver,board,net,src,contact,h=h,temp=125,corner=True,
                                stack='7628B',offset=delta,clip=clip,track_width=width)
                    print(tag,net,width,label,np.diag(r).round(5),flush=True)
                    for i,a in enumerate(pins):
                        for j,c in enumerate(pins):
                            t.writerow([tag,width,label,net,src,h,delta,a,c,format(r[i,j],'.9g'),
                                  format(r[i,i]+r[j,j]-2*r[i,j],'.9g')])
                    f.flush()


def solve(path,tag,out):
    with tempfile.TemporaryDirectory() as d:
        solver=Path(d)/'sheet'
        subprocess.run([os.environ.get('CXX','g++'),'-O3','-std=c++17','-ffp-contract=off',
                    E/'design/foil.cpp','-o',solver],check=True)
        measure(path.read_bytes(),solver,out,tag)


if __name__=='__main__':
    from ten_stage import GEO
    from pair_native import IDENTITY as PAIR
    from precision_native import IDENTITY as PRECISION
    expect={'mixed':GEO,'paired':PAIR,'precision':PRECISION}
    if not __debug__ or sys.argv[1:2] not in ([t] for t in expect) or len(sys.argv)!=3:
        raise SystemExit('Use a single named trial and its scratch directory')
    label=sys.argv[1]
    work=Path(sys.argv[2]).resolve()
    assert not work.is_relative_to(E) and (work/'unfitted-scratch').is_file()
    target=work/'sorted.json'
    assert sha256(target.read_bytes()).hexdigest()==expect[label]
    with tempfile.TemporaryDirectory() as tmp:
        out=Path(tmp)/'captured.csv'
        solve(target,label,out)
        assert out.read_bytes()==(HERE/(label+'-paths-HOLD.csv')).read_bytes(),label

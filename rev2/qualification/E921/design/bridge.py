"""Compare the issued 3V3 feed with two actual, rejected KiCad fills.

Drive R177.2 and observe C801.1 at 125 °C with only that port loaded.
This isolates the copper term. The auxiliary calculation applies the
supply, loads, return, contacts and guard to the final full matrix.
"""
from pathlib import Path
import json
import lzma
import subprocess
import sys
import tempfile
import numpy as np
from foil import mesh, solve
from plotted import E, authority, check, sha

REJECTED={
    '226':'d9420bef7d2a0c233c546257faabbe00ff00e4d6d5bd547546b52f4438c550e2',
    '236':'00bb80c55074022bf68ea06575b41bbd11187116be808e4f69f7cdd262ebba91',
}
PORTS=('C201.1 C204.1 C801.1 U201.2 U202.1 U202.4 U801.1 R814.1 U804.8 U803.5 '
       'U805.5 U1402.5 U1402.6 U1403.5 U807.5 U808.5 U809.5 R508.1').split()


def topology(b):
    assert all(any(p['ref']+'.'+p['num']==r and p['n']=='+3V3' for p in b['p'])
               for r in PORTS+['R177.2'])
    sites={tuple(v['xy']):v['n'] for v in b['v']}
    return (sites.get((71.775,36.788)),sites.get((77.575,29.)),
            sites.get((72.6,28.2)),sites.get((77.215,25.548)))

def measure(b,solver,offset):
    probes=len(PORTS)
    n,edges=mesh(b,'+3V3','R177.2',PORTS,h=.05,offset=offset,temp=125,track_width=.80)
    volt,stats=solve(solver,n,edges,probes,runs=[PORTS.index('C801.1')])
    steps,residual,energy=stats[0]
    r=float(volt[0,2])
    assert np.isfinite(volt).all() and min(volt[0])>0. and max(volt[0])==r
    assert 0.<residual<=1.01e-9 and abs(energy-r)<2.e-6
    return dict(cells=n,steps=int(steps),residual=float(residual),energy=float(energy),
                C801_mOhm=r,R814_mOhm=float(volt[0,7]),offset_cells=offset,
                feed_only_at_718_3mA_mV=.7183*r)

def main(work,write):
    b,identity=authority(work)
    w=E/'design'
    data={}
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/'foil'
        subprocess.run(['g++','-std=c++17','-O3','-ffp-contract=off',str(w/'foil.cpp'),'-o',str(exe)],check=True)
        for k,h in REJECTED.items():
            src=lzma.decompress((w/'controls'/(k+'.json.xz')).read_bytes())
            assert sha(src)==h
            old=json.loads(src)
            data[k]=dict(source=h,sites=topology(old),case=measure(old,exe,0.))
        assert data['226']['sites'][0] is None
        assert data['236']['sites']==('+3V3','GND','GND','GPS_EN')
        assert topology(b)==('+3V3','+3V3','GPS_EN','GND')
        now=[measure(b,exe,k) for k in (0.,.5)]
    before,cut=[data[k]['case']['C801_mOhm'] for k in REJECTED]
    assert abs(before-28.5473675)<.0001 and abs(cut-58.6919036)<.0001
    assert max(z['C801_mOhm'] for z in now)<before<cut
    check('bridge-HOLD.json',dict(**identity,controls=data,sites=topology(b),issued=now,
          width_factor=.8,pitch_mm=.05,temperature_C=125,source='R177.2',ports=PORTS,
          stress='Single port. No return or switch credit. Check the complete power matrix separately.',
          foil_py=sha((w/'foil.py').read_bytes()),solver=sha((w/'foil.cpp').read_bytes()),status='HOLD'),write)
    print('All-at-C801 feed mOhm, earlier and split controls',before,cut,'issued',*[z['C801_mOhm']for z in now])

if __name__=='__main__':
    assert __debug__ and sys.argv[2:]in([],['--write'])
    main(Path(sys.argv[1]).resolve(),len(sys.argv)>2)

"""Optional reroute experiment. No control or design files are modified."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from reextract import E, SITES, mesh, solve

EXTRA=['R516.2','R517.2','R526.2','R527.2']


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('board', type=Path, help='six-layer extraction, never a .kicad_pcb')
    ap.add_argument('target', type=Path, help='new disposable directory')
    ap.add_argument('--h', type=float, choices=[.135,.115,.10,.125], default=.125)
    a=ap.parse_args()
    assert not a.target.exists() and E not in a.target.resolve().parents
    a.target.mkdir()
    raw=a.board.read_bytes()
    phase={.135:.17,.115:0.,.10:.31,.125:.23}[a.h]
    sites=SITES[:4]+EXTRA+SITES[4:]
    sites.insert(sites.index('U1201.2'),'J705.2')
    source='U502.4'
    with TemporaryDirectory() as td:
        solver=Path(td)/'foil'
        subprocess.run(['g++','-O3','-std=c++17','-ffp-contract=off',
                        str(E/'design/foil.cpp'),'-o',str(solver)],check=True)
        n,edges=mesh(json.loads(raw),'GND',source,sites,h=a.h,temp=125,corner=True,
                     stack='7628B',offset=phase,track_width=.80)
        print('trial ground',sha256(raw).hexdigest(),n,len(edges),flush=True)
        M,stats=solve(solver,n,edges,len(sites),runs=range(8))
        print(stats,flush=True)
    for name,detail in [('full',True),('oil-ground-'+str(a.h),False)]:
        dest=a.target/(name+'.csv')
        with dest.open('x',newline='') as f:
            out=csv.writer(f)
            out.writerow(['pickup']+sites[:8 if detail else 4])
            for j,key in enumerate(sites+[source]):
                r=M[:,j] if j<len(sites) else [0.]*8
                # Absolute ideal D=1k || 2k || 10k with these pin locations.
                p=lambda i,j:.625*r[i]+.3125*r[j]+.0625*r[j+1]
                weighted=(r[0],p(1,4),r[2],p(3,6))
                out.writerow([key]+list(r if detail else weighted))
    if sys.version_info>=(3,9):
        from ground import responses
        from gain import noise, choice, TINY
        remaining=noise(choice,TINY,1000.)["spare_3sigma_ppm"]
        c=list(responses(dest))
        m=32*1.002/.998
        def magnitudes(r):
            return (m*abs(r['signed_uV'])+.21*abs(r['signal_B_uV']),
                    m*abs(r['exc_uV'])+.21*abs(r['exc_B_uV']))
        for active in (True,False):
            sig,exc=map(max,zip(*(magnitudes(r) for r in c if r['primary']==active)))
            shift=(sig+.9457*exc)/(.8*(4.90-.010)-exc*1.e-6)
            print('Primary',active,'opposed uV',sig,exc,'shift ppm',shift,'remaining ppm',remaining-shift)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    main()

"""Re-extract hot reciprocal DC ground transfer using the issued board."""
import csv
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

E = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(E/'auxiliary'),str(E/'design')]
from board_readback import native
from foil import mesh, solve

SITES = (
    "R512.2 R514.2 R522.2 R524.2 C511.2 C521.2 U905.1 U905.2 U905.4 "
    "U905.5 U905.8 C901.2 C902.2 C905.2 C906.2 U903.4 U904.4 U904.5 "
    "C513.2 C523.2 U201.1 U201.40 C201.2 C202.2 C203.2 C204.2 U401.3 "
    "U401.8 U401.12 U401.19 U402.1 U404.4 U405.2 C404.2 J201.3 J202.2 "
    "J203.2 TP213.1 U801.2 U804.4 U806.5 J801.6 C801.2 C121.2 C122.2 "
    "C128.2 C127.2 U121.14 U1401.1 U1401.4 C1402.2 C1408.2 C155.2 C156.2 "
    "U1002.2 U1001.7 U1102.5 F1.1 F1.2 J701.2 J702.2 J703.2 J704.2 "
    "U1201.2 J1201.A1 J1201.A12 C1201.2 C507.2 C503.2 C504.2 U501.9 U151.3 "
    "U151.4 U151.5 U151.17 C162.2 U1101.9 U1103.4 TP123.1 TP103.1 "
).split()


def regenerate(write=False):
    geo = native()
    source = 'U502.4'
    with TemporaryDirectory() as td:
        solver = Path(td) / 'foil'
        subprocess.run(['g++','-O3','-std=c++17','-ffp-contract=off',
                        str(E/'design/foil.cpp'),'-o',str(solver)],check=True)
        for pitch,phase in ((.135,.17),(.115,0.),(.10,.31),(.125,.23)):
            sites = SITES.copy()
            if pitch == .125:
                sites.insert(sites.index('U1201.2'),'J705.2')
            path = E / 'oil_study' / ('oil-ground-'+str(pitch)+'.csv')
            n,edges = mesh(geo,'GND',source,sites,h=pitch,temp=125,corner=True,
                           stack='7628B',offset=phase,track_width=.80)
            values,info = solve(solver,n,edges,len(sites),runs=(0,1,2,3))
            if write:
                with path.open('w',newline='') as f:
                    out=csv.writer(f)
                    out.writerow(['pickup']+sites[:4])
                    for j,key in enumerate(sites):
                        out.writerow([key]+list(values[:,j]))
                    out.writerow([source]+[0.]*4)
            with path.open() as f:
                expected = list(csv.reader(f,strict=True))
            assert expected[0] == ['pickup']+sites[:4]
            assert [r[0] for r in expected[1:]] == sites+[source]
            for j,row in enumerate(expected[1:]):
                benchmark = values[:,j] if j<len(sites) else [0.]*4
                assert len(row)==5 and all(abs(float(x)-y)<1.e-9
                                           for x,y in zip(row[1:],benchmark)),row[0]
            print('Verified hot ground',pitch,n,len(edges),info,flush=True)
            del edges


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without optimization')
    if sys.argv[1:] not in ([],['--write']):
        raise SystemExit('Use no arguments to compare or --write in a disposable copy')
    regenerate('--write' in sys.argv)

"""Enumerate static rail, shunt bias and feedback leakage corners with both monitors inactive."""
import argparse,csv,itertools,json
from pathlib import Path
from native import read,verify,value

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    for arg in ['xml','contract','out']:a.add_argument(arg,type=Path)
    p=a.parse_args();parts=read(p.xml);verify(parts,json.loads(p.contract.read_text()))
    refs=['R122','R123','R132','R135','R136','R150','R129','R171','R172','R173']
    spread=[.0006,.0006,.0006,.0006,.0006,.0006,.0225,.004125,.0006,.0006]
    p.out.mkdir(exist_ok=True,parents=True);points=[]
    for vals in itertools.product(*[[(1+d*sign)*value(parts,r) for sign in (-1,1)] for r,d in zip(refs,spread)]):
        r122,r123,r132,r135,r136,r150,r129,r171,r172,r173=vals
        gu=1/r122;ga=1/(r135+r150)+1/r171;glo=1/r123+1/r132+1/r136+1/r172+1/r173;gz=1/.275
        for fb,vz,ib,leak in itertools.product([.792,.808],[2.49,2.51],[-.2e-6,.2e-6],[0,160e-9]):
            # Current leaving FB includes the two reverse-biased diodes.
            # Solve KCL at FB and at the LM4030 anode including its finite dynamic resistance.
            idown=fb*glo+ib+leak;den=gu+1/r129+gz
            delta=(idown+gu*gz*vz/den)/(gu+ga-gu*gu/den)
            z=(gu*delta+gz*vz)/den
            points.append((*vals,fb,vz,ib,leak,fb+delta,1000*gz*(z-vz)))
    fields=refs+'fb_V zref_V input_bias_A diode_leakage_A TP122_V shunt_mA'.split()
    records=[min(points,key=lambda r:r[-2]),max(points,key=lambda r:r[-2]),min(points,key=lambda r:r[-1])]
    with (p.out/'dc-extrema.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['extremum',*fields]);w.writerows([(tag,*r) for tag,r in zip(['lowest_rail','highest_rail','lowest_shunt'],records)])
    print(len(points),*[r[-2:] for r in records])

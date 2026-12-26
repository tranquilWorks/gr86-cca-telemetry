"""Separate response study for the 16 V 4.7 uF spread trim. No network access."""
import argparse
import json
import os
from pathlib import Path
import k_model as Y

PARTS={'C0805C475J4RACAUTO':('Y_SIM_J47',4.7,16)}
TRIM,=PARTS
SEALS={TRIM:'fc3d9b805d727752f26bc4f90b320165388629497624c4262f791319f65d2de4'}
# Exact out-of-scale value at 100 Hz. Preserve the observation.
LOW_BAND={(TRIM,-55,100):23645.1568604}
OUT=Y.HERE/'c-model-HOLD.csv'
SPICE=Y.HERE/'c-spice-HOLD.csv'


def manifest():
    for tol,mode,t,v,h in Y.manifest(Y.FITTED):
        if tol=='J':
            yield 'J',mode,t,v,h


def inspect(root,part):
    folder,value,rating=PARTS[part]
    mdl={}
    seen={}
    for key in manifest():
        _,mode,t,v,h=key
        name=Y.path(*key)
        src=(root/folder/name).read_bytes()
        if mode=='spice':
            data=Y.passive(src,part,t,v,h)
        else:
            data=Y.chart(json.loads(src),part,*key,nominal=value*1.e6,rating=rating)
        mdl[mode,t,v,h]=data
        seen[name]=Y.digest(data)
    assert len(seen)==len(mdl)==143
    return mdl,Y.digest(sorted(seen.items()))


def fetch():
    root=Path(os.environ['KEMET_YSIM']).resolve(strict=True)
    raw,compared=[],[]
    for p in PARTS:
        mdl,token=inspect(root,p)
        assert token==SEALS[p],(p,token)
        raw.extend(Y.sample(p,mdl,Y.DENSE,token))
        compared.extend(Y.contrast(p,mdl))
    return {OUT:Y.render(raw),SPICE:Y.render(compared)}


def report(*,write=False,simulate=False):
    if not __debug__:
        raise ValueError('Enable assertions')
    raw=fetch() if simulate else {q:q.read_bytes() for q in (OUT,SPICE)}
    values=Y.audit(Y.read(raw[OUT]),Y.read(raw[SPICE]),parts=PARTS,
                   schedule=lambda part:Y.DENSE,seals=SEALS,count=1344,low_band=LOW_BAND)
    for dest,data in raw.items():
        if write:
            assert simulate
            dest.write_bytes(data)
        else:
            assert data==dest.read_bytes()
    return values


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--simulate',action='store_true')
    parser.add_argument('--requests',action='store_true')
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    if args.requests:
        print('MPN,path,tolerance,plotType,degC,V,spice_Hz')
        for p in PARTS:
            for key in manifest():
                print(f'{p},{PARTS[p][0]}/{Y.path(*key)},J,"{Y.ALIASES[key[1]]}",{key[2]},{key[3]},{key[4]}')
    else:
        values=report(write=args.write,simulate=args.simulate)
        print(len(values),'spread points, 21 circuit comparisons',
              'replayed' if args.simulate else 'archived','HOLD')

"""Separate response study for 50 V 4.7 and 2.2 uF aging controls. No network access."""
import argparse
import json
import os
from pathlib import Path
import k_model as Y

PARTS={'C1210C475J5RACAUTO':('Y_SIM_J475',4.7,50),
       'C1210C225K5RACAUTO':('Y_SIM_K225',2.2,50)}
FOUR,TWO=PARTS
SEALS={FOUR:'b9b75b4fd1c57ff2ce3ee7cd3b2a8fef00a250232251242847a756260fe7c0f5',
       TWO:'a14ca46cb7127cf7de0d2788b40f195ff4ee69f36353a9401b12705346ebc873'}
LOW_BAND={(TWO,-55,100):31341.5794373,(TWO,-40,100):24904.0184021}
OUT=Y.HERE/'d-model-HOLD.csv'
SPICE=Y.HERE/'d-spice-HOLD.csv'


def manifest(p):
    for tol,mode,t,v,h in Y.manifest(Y.FITTED):
        if tol=='J':
            yield p[9],mode,t,v,h


def inspect(root,part):
    folder,value,rating=PARTS[part]
    mdl={}
    seen={}
    for key in manifest(part):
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
                   schedule=lambda part:Y.DENSE,seals=SEALS,count=2688,low_band=LOW_BAND)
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
            for key in manifest(p):
                print(f'{p},{PARTS[p][0]}/{Y.path(*key)},{key[0]},"{Y.ALIASES[key[1]]}",{key[2]},{key[3]},{key[4]}')
    else:
        values=report(write=args.write,simulate=args.simulate)
        print(len(values),'1000 h points, 42 circuit comparisons',
              'replayed' if args.simulate else 'archived','HOLD')

"""Separate response study for balancing capacitors. No network access."""
import argparse
import json
import os
from pathlib import Path
import k_model as Y

PARTS={
    'C0805C225K4RACAUTO':('Y_SIM_225',2.2,16),
    'C0805C475K3RACAUTO':('Y_SIM_475',4.7,25),
    'C1210C335K5RACAUTO':('Y_SIM_335',3.3,50),
    'C1206C685K4RACAUTO':('Y_SIM_685',6.8,16),
}
AUX,HOST,ALT,INPUT=PARTS
SEALS={
    'C0805C225K4RACAUTO':'67878f427a806fb9076ee258958bc5ffd94813150b7c47f2bbd2f5967d4192fb',
    'C0805C475K3RACAUTO':'f3e7d4621dde16c7aade351538577c87c680942d4be348290e321f879f06bd37',
    'C1210C335K5RACAUTO':'aee6ec739d44d6f12a9fe2133a97da676b4a2d474564f6d0863c805fb24b196e',
    'C1206C685K4RACAUTO':'fd8032064cb26f5a6f50d6d6091e2f7a2ea318feba79d9d3ce9f006a3bf2f856',
}
# Series resistance in milliohms at 100 Hz. Retain all five
# excursions beyond the original 10 uF importer's 20 ohm scale.
LOW_BAND={(AUX,-55,100):47576.8127441,(AUX,-40,100):37804.4471741,
          (AUX,0,100):20477.4150848,(HOST,-55,100):28558.6605072,
          (HOST,-40,100):22692.7089691}
OUT=Y.HERE/'b-model-HOLD.csv'
SPICE=Y.HERE/'b-spice-HOLD.csv'


def manifest():
    for tol,mode,t,v,h in Y.manifest(Y.FITTED):
        if tol=='J':
            yield 'K',mode,t,v,h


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
                   schedule=lambda part:Y.DENSE,seals=SEALS,count=5376,low_band=LOW_BAND)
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
                print(f'{p},{PARTS[p][0]}/{Y.path(*key)},K,"{Y.ALIASES[key[1]]}",{key[2]},{key[3]},{key[4]}')
    else:
        values=report(write=args.write,simulate=args.simulate)
        print(len(values),'balance and alternative points, 84 circuit comparisons',
              'replayed' if args.simulate else 'archived','HOLD')

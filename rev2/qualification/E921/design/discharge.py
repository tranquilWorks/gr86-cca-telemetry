"""Independent, filled-board limits for Q152, the upstream link and socket branches.

The upper transient budgets in auxiliary/recovery.py are in ohms. These
tables work in milliohms and use both self and transfer terms. The cropped
return solve discards remote alternative paths, never adds a boundary ground.
"""
from pathlib import Path
import sys
import subprocess
import json
import math
import tempfile
import numpy as np
import shapely as sh
from foil import mesh,solve
from plotted import check,authority,E,sha

def cases():
    for h,offset in ((.050,0.),(.040,.37)):
        yield 'drain','3V3_DISCHARGE_DRAIN','Q152.3','R165.2 R184.2',h,offset,None
        yield 'source','3V3_SOURCE','R153.1','R165.1 R184.1 C155.1 C156.1 C157.1 C179.1',h,offset,None
        yield 'series','3V3_SERIES','R153.2','R177.1',h,offset,None
        yield 'logic','+3V3','R177.2','U801.1',h,offset,None
        yield 'card','SD_3V3','U801.6','J801.4 C803.1 C804.1',h,offset,None
        yield 'socket','GND','U801.2','J801.6 C803.2 C804.2',h,offset,(72,60,91,76)
    for h,offset in ((.115,0.),(.100,.37)):
        yield 'return','GND','Q152.2','C155.2 C156.2 C157.2 C179.2 U801.2',h,offset,(13,8,94,76)

def matrix(solver,b,items):
    label,net,source,ports,h,offset,window=items
    names=[source]+ports.split()
    clip=sh.box(*window) if window else None
    if window:
        for n in names:
            pad,=[p for p in b['p'] if p['ref']+'.'+p['num']==n]
            assert clip.buffer(-1.).contains(sh.Point(pad['xy']))
    nodes,edges=mesh(b,net,source,names[1:],h=h,offset=offset,clip=clip,track_width=.8,
                     temp=125,corner=True,stack='7628B')
    print(label,h,'mm',nodes,'nodes',len(edges),'arcs',flush=True)
    R,meta=solve(solver,nodes,edges,len(names)-1)
    R=np.pad(R,((1,0),(1,0)))
    out=[]
    for i,a in enumerate(names):
        for j,c in enumerate(names[i+1:],i+1):
            value=float(R[i,i]+R[j,j]-R[i,j]-R[j,i])
            assert value>0 and np.isfinite(value)
            out.append(dict(group=label,net=net,start=a,end=c,mesh_mm=h,offset=offset,
                window_mm=' '.join(map(str,window or [])),nodes=nodes,arcs=len(edges),
                max_steps=int(meta[:,0].max()),max_residual=f'{meta[:,1].max():.5e}',
                mOhm=value))
    print(label,'max',round(max(r['mOhm']for r in out),4),'mΩ')
    return out

def bounds(rows):
    def R(group,x,y):
        hits=[d['mOhm'] for d in rows if d['group']==group and {x,y}=={d['start'],d['end']}]
        assert len(hits)==2,(group,x,y)
        # Use the larger result, then charge the full mesh spread once again.
        return max(hits)+(max(hits)-min(hits))
    result=[]
    def add(path,via,positive,ret,limit):
        total=positive+ret
        result.append(dict(path=path,via=via,positive_mOhm=positive,return_mOhm=ret,
                           total_mOhm=total,allocation_mOhm=limit,spare_mOhm=limit-total))
    for r in ('R165','R184'):
        chain=R('drain',r+'.2','Q152.3')
        for cap in ('C155','C156','C157','C179'):
            add('local '+cap,r,chain+R('source',r+'.1',cap+'.1'),
                R('return','Q152.2',cap+'.2'),122.)
        # The remote allocation splits the same end-to-end current at the
        # Q152 and U801 reference points. No return segment is counted twice.
        add('up to R153',r,chain+R('source',r+'.1','R153.1'),
            R('return','Q152.2','U801.2'),122.)
    add('logic','R177 to U801',R('logic','R177.2','U801.1'),0.,44.)
    add('link','R153 to R177',R('series','R153.2','R177.1'),0.,1.)
    for r,p,q in (('socket','J801.4','J801.6'),('card bank','C803.1','C803.2'),('card bank','C804.1','C804.2')):
        add(r,p,R('card','U801.6',p),R('socket','U801.2',q),20.)
    for label in sorted({r['path'] for r in result}):
        print(label,'minimum spare mΩ',round(min(r['spare_mOhm'] for r in result if r['path']==label),4))
    assert all(r['spare_mOhm']>0. for r in result),result
    return result

def main(work,write):
    b,ids=authority(work)
    rows=[]
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        exe=Path(tmp)/'foil'
        subprocess.run(['g++','-std=c++17','-O3','-ffp-contract=off','-Wall','-Wextra','-Werror',
                        E/'design/foil.cpp','-o',exe],check=True)
        for c in cases():rows.extend(matrix(exe,b,c))
    check('si/bleed-mesh-HOLD.csv',rows,write)
    check('si/bleed-copper-HOLD.csv',bounds(rows),write)

if __name__=='__main__':
    assert __debug__ and sys.argv[2:] in ([],['--write'])
    main(Path(sys.argv[1]).resolve(),len(sys.argv)>2)

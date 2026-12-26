"""Resistive finite-volume checks of filled, freshly exported board geometry.

Lengths in mm, resistances in mΩ. Dirichlet source, unit-current probes.
Via walls are equipotential at each layer, linked by physical barrel segments.
The four-neighbor mesh never conductively joins layers except at drilled metal.
"""
from pathlib import Path
import json,math,struct,subprocess
import numpy as np
import shapely as sh
from shapely.geometry import Point,LineString,Polygon,box

Z=(0,.2555,.4505,1.0595,1.2545,1.510)
STACKS={'nominal':Z,'7628B':(0,.253,.433,1.087,1.267,1.520)}
EDGE=np.dtype([('a','<i4'),('b','<i4'),('g','<f8')])
def shape(polys):
    return sh.union_all([Polygon(p).buffer(0) for p in polys if len(p)>2])
def mesh(b,net,source,loads,h=.05,temp=125,corner=True,stack='7628B',offset=0.,clip=None,track_width=.90):
    assert source not in loads and loads and len(dict.fromkeys(loads))==len(loads)
    rho=.01724*(1+.00393*(temp-20))
    layers=[0,1,2,3,4,5] if net=='GND' else [0,2,3,5]
    z=STACKS[stack]
    # Historical 90% control or the additional 80% line-width challenge.
    # This pessimistic artwork sensitivity also retains independent edge
    # erosion on pours and the hot minimum finished conductor thickness.
    assert .80<=track_width<=1.
    width=track_width if corner else 1.
    copper={l:[]for l in layers}
    contacts={l:[] for l in layers}
    sites={source:-1,**{n:i for i,n in enumerate(loads)}}
    hits=set()
    barrel=[]
    count=len(loads)
    def drill(position,d,diam):
        nonlocal count
        pt=Point(position)
        land=pt.buffer(diam/2-(.015 if corner else 0))
        ring=pt.buffer(d/2+.01)
        for j,l in enumerate(layers):
            copper[l].append(land)
            contacts[l].append((count,ring))
            if j:
                g=math.pi*d*.020/(rho*(z[l]-z[layers[j-1]]))
                barrel.append((count,count-1,g))
            count+=1
    for v in b['v']:
        if v['n']==net:drill(v['xy'],v['d'],v['w'])
    for t in b['t']:
        if t['n']==net:
            copper[t['l']].append(LineString([t['a'],t['b']]).buffer(t['w']*width/2))
    # A KiCad zone boundary inside contiguous same-net copper is not
    # an etch edge. In particular, join the wing and reference fills
    # before applying a perimeter loss. Eroding individually cuts a
    # fictitious 100 µm slot through six GND layers at y = 0.75 mm.
    filled={l:[] for l in layers}
    for area in b['z']:
        if area['n']==net and not area['keep']:
            assert area['l'] in layers
            filled[area['l']].append(shape(area['fill']))
    for l,regions in filled.items():
        if not regions:continue
        p=sh.union_all(regions) if len(regions)>1 else regions[0]
        copper[l].append(p.buffer(-.05) if corner else p)
    for p in b['p']:
        if p['n']!=net:continue
        key=p['ref']+'.'+p['num']
        pad=shape(p['poly'])
        if pad.is_empty:continue
        # Retain the complete pad outline except for an independent 15 µm
        # recession. A central electrode avoids crediting zero pad spreading.
        if max(p['drill']):
            drill(p['xy'],min(p['drill']),min(p['size']))
        for l in p['l']:
            if l not in layers:continue
            land=pad.buffer(-.015) if corner else pad
            copper[l].append(land)
            if key in sites and (l==p['l'][0] or not max(p['drill'])):
                if max(p['drill']):
                    assert p['drill'][0]==p['drill'][1], 'probe requires a circular PTH'
                    # A plated land is an annulus. Recede from each rim
                    # without crossing the plated barrel's .01 mm electrode.
                    mid=pad.buffer(-.045).difference(Point(p['xy']).buffer(p['drill'][0]/2+.055))
                else:
                    mid=pad.buffer(-.19*min(p['size']))
                assert not mid.is_empty,key
                hits.add(key)
                contacts[l].append((sites[key],mid))
    assert hits==set(sites),(net,hits,set(sites)-hits)
    rows=[np.array(barrel,dtype=EDGE)]
    for l in layers:
        metal=sh.union_all(copper[l])
        if clip is not None:metal=metal.intersection(clip)
        if metal.is_empty:continue
        x0,y0,x1,y1=metal.bounds
        x=h*(np.arange(math.floor(x0/h)-1,math.ceil(x1/h)+2)+offset)
        y=h*(np.arange(math.floor(y0/h)-1,math.ceil(y1/h)+2)+offset)
        def cut(p):
            a,b,c,d=p.bounds
            i,j=x.searchsorted([a-1e-9,c+1e-9]);k,m=y.searchsorted([b-1e-9,d+1e-9])
            sh.prepare(p)
            return np.s_[k:m,i:j],sh.intersects_xy(p,x[i:j],y[k:m,None])
        tile=np.full((len(y),len(x)),-3,np.int32)
        for p in sh.get_parts(metal):
            if p.is_empty:continue
            sl,mask=cut(p);tile[sl][mask]=-2
        for key,p in contacts[l]:
            sl,mask=cut(p)
            sub=tile[sl]
            mask&=sub!=-3
            if clip is None:assert mask.any(),(net,key,'electrode smaller than mesh')
            assert np.all((sub[mask]==-2)|(sub[mask]==key)),(net,key,'overlapping contacts')
            sub[mask]=key
        inside=tile==-2;nn=inside.sum()
        tile[inside]=np.arange(count,count+nn,dtype=np.int32)
        count+=int(nn)
        thick=(.060 if corner else .070)
        if l not in (0,5):thick*=.5*(30/35 if stack=='7628B' else 1)
        for a,b1 in ((tile[:-1,:],tile[1:,:]),(tile[:,:-1],tile[:,1:])):
            sel=(a!=-3)&(b1!=-3)&(a!=b1)
            edge=np.empty(int(sel.sum()),dtype=EDGE)
            edge['a']=np.maximum(a[sel],b1[sel])
            edge['b']=np.minimum(a[sel],b1[sel])
            edge['g']=thick/rho
            rows.append(edge)
    return count,np.concatenate(rows)
def solve(solver,N,edges,probes,runs=None):
    requested=list(range(probes)) if runs is None else list(runs)
    header=struct.pack('<4i',N,len(edges),probes,len(requested))
    raw=header+edges.tobytes()+np.array(requested,dtype='<i4').tobytes()
    run=subprocess.run([solver],input=raw,capture_output=True)
    if run.returncode!=0:raise ValueError(run.stderr.decode().strip())
    result=np.array([list(map(float,row.split())) for row in run.stdout.decode().splitlines()])
    assert result.shape==(len(requested),4+probes)
    assert list(result[:,0])==requested
    R=result[:,4:]
    if len(requested)==probes:
        assert np.allclose(R,R.T,atol=5e-6,rtol=1e-6),'reciprocity'
        assert np.min(np.linalg.eigvalsh(R))>0
    return R,result[:,1:4]
def resistance(solver,b,net,source,loads,runs=None,**kwargs):
    N,edges=mesh(b,net,source,loads,**kwargs)
    return solve(solver,N,edges,len(loads),runs)

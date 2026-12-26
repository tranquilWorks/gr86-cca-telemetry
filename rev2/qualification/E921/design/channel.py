"""E9.20 USB section study. Reuse identical immutable E9.12 field inputs only.

The circuit-level step response is separate. A uniform section cannot certify
a connector breakout, a via field, a tee, or a board seam. Keep those flagged.
"""
from pathlib import Path
from collections import Counter
import csv
import math
import itertools
import subprocess
import sys
import io
import os
from plotted import authority,check,E,sha
from signal_sweep import parallel

HIST=E.with_name('E912')/'checks/lines'
STAMP={'parallel.csv':'a5b076abc015b7aa4586855b1f74fc912fffd0b1fa861d8498547b5b5386fef0',
       'process.csv':'3d842e20e52d145c8c16c82537829e775c12b1a22a0e773898695d91908c0c64',
       'mesh.csv':'2e91a8e6d50a42107de54d0f9deb8b0d2e958cfb33f878b9d45a29fa77afd4a6',
       'modes.csv':'069e56a884253f433a9f77dafaaeb38a982ec13744e660b0fef9c9634ba15642'}
KERNEL='89df8d2d8772a5db6904abed12fc39a64163869d6d382f0ceb77d3923ad1e732'
def read(p):
    with p.open() as f:return list(csv.DictReader(f))
def archived(name):
    assert sha((HIST/name).read_bytes())==STAMP[name],name
    return read(HIST/name)

def dimensions(r,level):
    return (int(int(r['layer'])==4),level,round(float(r['width']),8),round(float(r['gap']),8),
            *[float(r[k]) for k in ('core','t','Dk','side','opposite')])

def batch(work,keys,tag):
    # The isolated work directory is new for every complete verification.
    keys=list(dict.fromkeys(keys))
    if not keys:return {}
    text=''.join(' '.join(map(str,[i,*v]))+'\n' for i,v in enumerate(keys))
    with (work/(tag+'.raw')).open('w') as out:
        subprocess.run([work/'modes'],input=text,text=True,stdout=out,
                       env=dict(os.environ,OMP_NUM_THREADS='1'),check=True)
    rows=read(work/(tag+'.raw'))
    assert len(rows)==len(keys)
    sol={}
    for d,(k,r) in enumerate(zip(keys,rows,strict=True)):
        assert int(r.pop('id'))==d
        s={n:float(v) for n,v in r.items()}
        assert all(math.isfinite(z) and z>0 for z in s.values())
        assert 15<s['odd_ohm']<s['even_ohm']<250
        sol[k]=s
    return sol

def build(work):
    source=E.parent/'modes.cpp'
    assert sha(source.read_bytes())==KERNEL
    subprocess.run(['g++','-std=c++17','-O3','-fopenmp','-ffp-contract=off',source,'-o',work/'modes'],check=True)

def overlap(a,b):
    x,y=a['a']
    length=math.dist(a['a'],a['b'])
    dx,dy=(a['b'][0]-x)/length,(a['b'][1]-y)/length
    pts=[(b[p][0]-x,b[p][1]-y) for p in ('a','b')]
    u,v=sorted(dx*x+dy*y for x,y in pts)
    d=min(length,v)-max(0.,u)
    off=[dx*y-dy*x for x,y in pts]
    if d>.000001 and abs(off[0]-off[1])<.01:
        return d,min(abs(q) for q in off),max(abs(q) for q in off)

def trace_pairs(b):
    pairs=[]
    for i,t in enumerate(b['t']):
        if t['n'] not in ('USB_DP','USB_DM','CAN2_SCK'):continue
        for j,z in enumerate(b['t']):
            if z['l']!=t['l']:continue
            if t['n'].startswith('USB'):
                if z['n'] not in ('USB_DM','USB_DP') or (i>=j and t['n']==z['n']):continue
                if t['n']=='USB_DM' and z['n']=='USB_DP':continue
            elif z['n']==t['n']:continue
            par=overlap(t,z)
            if not par:continue
            d,lo,hi=par
            gap=lo-.5*(t['w']+z['w'])
            if gap>=1. or (t['n']==z['n'] and (gap>=.25 or gap<0)):continue
            pairs.append(dict(first=i,second=j,layer=t['l']+1,net1=t['n'],net2=z['n'],
                width1=t['w'],width2=z['w'],pitch_min_mm=lo,pitch_max_mm=hi,
                gap_min_mm=gap,overlap_mm=d,classification='local transition' if d<2 else 'uniform screen'))
    return pairs

def make_cases(b):
    orig=[r for r in archived('parallel.csv') if r['board']=='E912' and r['trace']=='USB_DP']
    now=[r for r in parallel(b) if r[0]=='USB_DP']
    assert len(orig)==len(now)==7
    lengths={}
    changed=[]
    for l in (0,3,5):
        then=[r for r in orig if int(r['layer'])==l]
        for i,(p,row) in enumerate(zip([x for x in now if x[2]==l],then,strict=True),1):
            assert p[1]=='USB_DM' and p[3]==p[4]==float(row['width1'])==float(row['width2'])
            pitch=p[3]+p[5]
            ident=(l+1,'parallel-'+str(i))
            if abs(p[5]-float(row['edge_gap_mm']))>1.e-8 or abs(p[6]-float(row['overlap_mm']))>1.e-8:
                changed.append(ident)
                assert .51618<float(row['width1'])+float(row['edge_gap_mm'])<.51620
                assert .44547<pitch<.44549
            lengths[ident]=(pitch,p[6])
    assert changed==[(1,'parallel-2')]
    original=archived('process.csv')
    assert len(original)==2835
    cases=[]
    for i,src in enumerate(original):
        a=dict(src,index=i)
        if src['track']!='coupon':
            p,l=lengths[int(src['layer']),src['track']]
            if (int(src['layer']),src['track']) in changed:
                a.update(pitch_mm=p,length_mm=l,gap=p-float(src['width']))
            else:
                assert abs(p-float(src['pitch_mm']))<1e-8
                assert abs(l-float(src['length_mm']))<1e-8
        assert abs(float(a['width'])+float(a['gap'])-float(a['pitch_mm']))<1e-8
        cases.append(a)
    return cases,original

def summarize(cases,fine):
    summary=[]
    for (section,mode) in sorted(set((r['section'],r['variant'])for r in cases)):
        group=[r for r in cases if (r['section'],r['variant'])==(section,mode)]
        finer=[r for r in fine if (r['section'],r['variant'])==(section,mode)]
        values=[r['Zdiff'] for r in group]+[r['mesh3'] for r in finer]
        gap=min(min(values)-81,99-max(values))
        spread=max((abs(r['mesh_delta_ohm']) for r in finer),default=0.)
        physical=group[0]['as_routed']=='True'
        summary.append(dict(section=section,process=mode,layer=int(group[0]['layer']),same_width=physical,
            sections=len(group),refinements=len(finer),outside=sum(not 81<=z<=99 for z in values),
            min_ohm=min(values),max_ohm=max(values),min_spare=gap,max_mesh_delta=spread if finer else '',
            extra_mesh_stress=gap-spread if finer else '',
            width_min=min(float(r['width']) for r in group),width_max=max(float(r['width']) for r in group),
            gap_min=min(float(r['gap']) for r in group),gap_max=max(float(r['gap']) for r in group),status='HOLD'))
        if mode=='request' or (section=='203um-unchanged' and mode=='precision'):
            print(section,mode,len(group),len(finer),round(min(values),5),round(max(values),5),
                  'spare less extra mesh change',round(gap-spread,6))
        if mode in ('request','precision'):
            assert len(finer)==4 and len(group)>=144 and spread<.5
            if section=='203um-unchanged':assert gap<0
            else:assert gap>=.5 and gap>spread,(section,mode,gap,spread)
    assert len(summary)==28
    assert all(any(r['outside'] and r['process']=='adverse' and r['section']==spec for r in summary)
               for spec in ('design','bottom','top'))
    return summary

def solve(work,b,write):
    pairs=trace_pairs(b)
    check('si/parallel-HOLD.csv',pairs,write)
    assert not any(p['net1']==p['net2'] for p in pairs)
    cases,hist=make_cases(b)
    # These are the complete historical solves; only reuse a result for
    # the same layer and the exact field inputs forwarded to modes.cpp.
    cache={}
    for z in hist:
        k=dimensions(z,2)
        assert cache.setdefault(k,float(z['Zdiff']))==float(z['Zdiff'])
    for z in archived('mesh.csv'):
        k=dimensions(z,3)
        assert cache.setdefault(k,float(z['mesh3']))==float(z['mesh3'])
    assert len({dimensions(r,2)for r in hist})==2030
    first=[dimensions(r,2)for r in cases if dimensions(r,2) not in cache]
    assert len(first)==105
    anchors=[dimensions(r,2)for r in hist if r['variant']=='nominal' and r['track']=='coupon' and
             r['section'] in ('design','bottom','top') and float(r['side'])==.3505 and float(r['opposite'])<1.3]
    assert len(anchors)==4
    print('new fields',len(first),'recalculated anchors',len(anchors))
    build(work)
    fresh=batch(work,first+anchors,'changed')
    for k in anchors:assert abs(cache[k]-2*fresh[k]['odd_ohm'])<1e-5
    new=[]
    for a in cases:
        k=dimensions(a,2)
        z=cache[k] if k in cache else 2*fresh[k]['odd_ohm']
        a['Zdiff']=z
        if k in first:
            new.append(dict(index=a['index'],**{n:a[n] for n in ('section','track','pitch_mm','length_mm','variant')},
                            width=k[2],gap=k[3],core=k[4],t=k[5],Dk=k[6],side=k[7],opposite=k[8],
                            Zdiff=z,spare_ohm=min(z-81,99-z),**fresh[k]))
    extreme=[]
    for section,mode,kind in itertools.product(sorted({r['section']for r in cases}),
                                                 ('request','precision'),('coupon','parallel')):
        part=[r for r in cases if r['section']==section and r['variant']==mode and r['track'].startswith(kind)]
        for f in (min,max):extreme.append(f(part,key=lambda a:a['Zdiff']))
    added=[dimensions(r,3)for r in extreme if dimensions(r,3) not in cache]
    print('new fine mesh solves',len(added))
    extra=batch(work,added,'refine')
    fine=[]
    for a in extreme:
        k=dimensions(a,3)
        z=cache[k] if k in cache else 2*extra[k]['odd_ohm']
        fine.append(dict(index=a['index'],section=a['section'],variant=a['variant'],track=a['track'],
                         Zdiff=a['Zdiff'],mesh3=z,mesh_delta_ohm=z-a['Zdiff'],
                         provenance='E912 same cross section' if k in cache else 'new field'))
    assert len(extreme)==56
    bad=[r for r in hist if r['section']=='top' and r['variant']=='request' and float(r['spare_ohm'])<0]
    assert bad and all(r['track']=='parallel-2' for r in bad)
    for name,data in (('channel',summarize(cases,fine)),('channel-mesh',fine),('channel-new',new)):
        check('si/'+name+'-HOLD.csv',data,write)

if __name__=='__main__':
    assert __debug__ and sys.argv[2:] in ([],['--write'])
    work=Path(sys.argv[1]).resolve()
    b,_=authority(work)
    solve(work,b,len(sys.argv)>2)

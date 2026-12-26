"""Read both temporary CAM sets, native nets and three independent etch cases."""
from pathlib import Path
import csv
from hashlib import sha256
import json
import lzma
import math
import sys

import numpy as np
import shapely as sh
from shapely import affinity as aff
from gerbonara import GerberFile
from ten_stage import E, HERE, scratch, PARENT, GEO, trial
T=trial
from readback import extract, by_net, check_net, CASES, packed
from wing import wing, digest, A
from contact import objects, flash, budget, sweep
from foil import shape
from rebuild import bound


def rows(f):
    with f.open(newline='') as handle:
        return list(csv.DictReader(handle))


def compact(b):
    return packed({k:v if k=='fp' else sorted(v,key=packed) for k,v in b.items()}).encode()


def reference(raw,alternate=None):
    # Use the trial-specific tongue on In2. KiCad 9 can tessellate
    # its arc ends in a different order. Compare both
    # true intersections AND every hot mesh cell before normalizing.
    w=wing(raw['z'])
    if alternate is None:
        if digest(w['fill'])==A:
            return raw
        path=E/'design/controls/253.json.xz'
        base=wing(json.loads(lzma.decompress(path.read_bytes()))['z'])
        assert digest(base['fill'])==A
    else:
        base=alternate
        if w==base:
            return raw
    assert {**w,'fill':base['fill']}==base
    left,right=shape(w['fill']),shape(base['fill'])
    # Individually guard disjoint end caps. Never discard an entire
    # polygon, a lost region or any change outside sub-nm interpolation.
    diff=left.symmetric_difference(right)
    area,distance=bound(left,right)
    pieces=[g.area for g in sh.get_parts(diff) if g.area]
    assert area<3.e-7 and distance<5.1e-7 and max(pieces,default=0)<1.1e-7
    zones=[base if z is w else z for z in raw['z']]
    for erosion in (0.,.050):
        planes=[sh.union_all([shape(z['fill']) for z in group if z['n']=='GND' and
                              z['l']==2 and not z['keep']]) for group in (raw['z'],zones)]
        u,v=[p.buffer(-erosion) if erosion else p for p in planes]
        x0,y0,x1,y1=sh.total_bounds([u,v])
        sh.prepare(u)
        sh.prepare(v)
        for h,phase in ((.10,0.),(.115,0.),(.09,0.),(.08,0.),(.075,0.),(.12,0.),(.10,.25),
                        (.06,0.),(.05,.37),(.065,.37),(.105,0.),(.09,.37),
                        (.10,.37),(.115,.37)):
            x=h*(np.arange(math.floor(x0/h)-1,math.ceil(x1/h)+2)+phase)
            y=h*(np.arange(math.floor(y0/h)-1,math.ceil(y1/h)+2)+phase)
            a,b=[sh.intersects_xy(p,x[None,:],y[:,None]) for p in (u,v)]
            assert np.array_equal(a,b),(erosion,h)
    print('Wing interpolation area (mm²), distance (mm), regions',area,distance,len(pieces))
    return dict(raw,z=zones)


def proof(work,b,pair=None,kemet=None):
    T=kemet or trial
    assert not (kemet and pair)
    balance=getattr(kemet,'CHANGES',{})
    mixed=T.BASE+T.EXTRA+(pair.BASE+pair.EXTRA if pair else ())
    pins,allparts,codes=extract(work/'native.xml')
    before,old,approved=extract(work/'parent.xml')
    assert (len(old),len(before))==((507,1408) if pair else (498,1390))
    assert set(allparts)==set(old)|set((pair or T).EXTRA)
    if balance:
        import k_native
        replacements=dict.fromkeys(mixed,k_native.PART)
        replacements.update({r:values[0] for r,values in balance.items()})
        assert codes=={**approved,**replacements}
    else:
        assert codes=={**approved,**dict.fromkeys(mixed,T.PART),**({'C409':pair.PART} if pair else {})}
    expect=dict(before)
    for _,key,base,extra,*_ in T.SECTIONS:
        for ref in base+extra:
            expect[ref+'.1']=key
            expect[ref+'.2']='GND'
    if pair:
        for _,key,base,extra,*_ in pair.SECTIONS:
            for ref in (base,extra):
                expect[ref+'.1']=key
                expect[ref+'.2']='GND'
        f=b['fp']['C409']
        assert f['part']=='RevB:E920_CGA4'==allparts['C409'].findtext('footprint')
        assert f['value']==allparts['C409'].findtext('value')=='3.3u /25V X7R 10%'
        assert f['l']==5 and f['models']==1 and not (f['dnp'] or f['exc'] or f['nopos'])
    assert pins==expect and len(pins)==(1410 if balance else 1406 if kemet else 1412 if pair else 1408)
    for r in mixed:
        f=b['fp'][r]
        footprint=T.SMALL if r in balance else k_native.FOOT if balance else T.FOOT
        if getattr(T,'FULL_SIZE',False):
            footprint=T.MID if r=='C216' else k_native.FOOT
        elif hasattr(T,'MID') and r in ('C801','C216'):
            footprint=T.MID
        assert f['part']=='RevB:'+footprint==allparts[r].findtext('footprint')
        value=balance[r][2] if r in balance else '10u /25V X7R 5%' if kemet else '10u /25V X7R 10%'
        assert f['value']==allparts[r].findtext('value')==value
        assert not (f['dnp'] or f['exc'] or f['nopos']) and f['models']==1
        assert f['l']==(5 if r in T.BACK or pair and r in pair.BACK else 0)
    for r,pose in {**T.POSITION,**(pair.POSITION if pair else {})}.items():
        f=b['fp'][r]
        assert tuple(f['xy']+[f['angle']])==pose
    assert {p['ref']+'.'+p['num']:p['n'] for p in b['p'] if p['n']}==pins
    for p in b['p']:
        if p['n']:
            assert pins[p['ref']+'.'+p['num']]==p['n']
    reports(work,b,[514,5018,913,1582,99] if getattr(T,'FULL_SIZE',False) else [514,5017,912,1582,99] if balance else [512,5008,912,1578,99] if kemet else [515,5019,912,1584,99] if pair else [513,5010,912,1580,99])


def reports(work,b,counts):
    for n,v in [('9','9.0.9'),('10','10.0.6')]:
        erc=json.loads((work/('erc'+('' if n=='9' else n)+'.json')).read_bytes())
        assert erc['kicad_version']==v and len(erc['sheets'])==23
        assert not any(s['violations'] for s in erc['sheets'])
        drc=json.loads((work/('drc'+n+'.json')).read_bytes())
        assert drc['kicad_version']==v and set(drc['included_severities'])=={'error','warning','exclusion'}
        assert not any(drc[k] for k in ('violations','unconnected_items','schematic_parity'))
    assert [len(b[k]) for k in ('fp','t','v','p','z')]==counts


def etch(raw,b):
    for data in [raw] if raw is b else [raw,b]:
        nets=by_net(data)
        assert len(nets)==324
        for key in ('as_drawn','foil80','extra75'):
            for n,items in sorted(nets.items()):
                if data is not raw and n!='GND':
                    continue
                groups,stubs=check_net(items,CASES[key])
                assert len(groups)==1 and not stubs,(key,n,groups,stubs)
            print(key,'324 nets',flush=True)


def proximity(b,pair=None,precision=None,kemet=None):
    T=kemet or trial
    f=b['fp']
    shapes={k:shape(v['court']) for k,v in f.items()}
    def distance(k,x):
        return min((x.distance(g),r) for r,g in shapes.items() if
                   f[k]['l']==f[r]['l'] and r!=k)
    probe=rows(E/'checks/probe-access-HOLD.csv')
    assert len(probe)==len({r['reference'] for r in probe})
    result=[]
    for r in probe:
        k=r['reference']
        pad,=[p for p in b['p'] if p['ref']==k]
        want=[float(r[n]) for n in ('X_native_mm','Y_native_mm')]
        assert pad['xy']==([13.76,15.16] if k=='TP305' and not precision else want)
        assert pad['n']==r['net'] and f[k]['l']==(0 if r['side']=='Top' else 5)
        d,rival=distance(k,sh.Point(pad['xy']))
        result.append((round(d,6),k,rival))
    minimum=min(float(r['center_to_court_mm']) for r in probe)
    assert min(result)[0]>=minimum
    moved,=[v for v in result if v[1]=='TP305']
    # Check actual soldered pins through the opposite face as well.
    pth=min((shape(p['poly']).distance(sh.Point(f['TP305']['xy'])),p['ref'],p['num'])
            for p in b['p'] if max(p['drill'])>0 and p['n'])
    assert pth[0]>=1.275
    active=precision.ALL if precision else T.BASE+T.EXTRA+(pair.ALL if pair else ())
    close=sorted((round(d,6),k,near) for k in active
                 for d,near in [distance(k,shapes[k])])
    assert close[0][0]>0.
    return dict(contact_count=len(probe),closest_probe=min(result),moved=None if precision else moved,
                opposite_pin=(round(pth[0],6),*pth[1:]),nearest_courts=close)


def films(work,b,version,pair=None,precision=None,kemet=None):
    T=kemet or trial
    assert not (kemet and (pair or precision))
    master={}
    balance=getattr(kemet,'CHANGES',{})
    folder=work/('read'+version)
    part=json.loads((work/'parts.json').read_bytes())
    stock={r for r,v in part.items() if v.get('Assembly','').startswith('FACTORY_') and not v['dnp']}
    pos=rows(work/('read'+version+'.csv'))
    assert len(pos)==len(stock)==(460 if balance else 458 if kemet else 450 if precision else 461 if pair else 459) and {r['Ref'] for r in pos}==stock
    assert {r['Ref'] for r in pos if r['Ref'].startswith('U401')}==set()
    for row in pos:
        k=row['Ref']
        f=b['fp'][k]
        assert row['Package']==f['part'].split(':')[-1] and row['Val']==f['value'],row
        assert [float(row['PosX']),-float(row['PosY'])]==f['xy']
        assert (float(row['Rot'])-f['angle'])%360==0.
        assert row['Side']==('top' if f['l']==0 else 'bottom')
    assert set(json.loads((work/'excluded.json').read_text()))==set('C203 D1203 R1006 R1217 R306 U401'.split())
    details={}
    faces=[]
    for l,s,side in [(0,'t','Top'),(5,'b','Bottom')]:
        ink=GerberFile.open(next(folder.glob('*.g'+s+'p'))).objects
        assert {o.attrs['.C'][0] for o in ink}=={r for r in stock if
                part[r]['Assembly']=='FACTORY_SMT' and b['fp'][r]['l']==l}
        assert all(o.polarity_dark for o in ink)
        mask,paste=(objects(folder,s+u) for u in ('s','p'))
        parts=list(sh.get_parts(sh.union_all(mask.geometries)))
        idx=sh.STRtree(parts)
        gap=min(g.distance(parts[j]) for i,g in enumerate(parts)
                for j in idx.query(g,predicate='dwithin',distance=.35) if i<j)
        assert gap>=.14-2.e-6,(side,gap)
        for v in b['v']:
            p=sh.Point(v['xy'])
            dist=parts[idx.nearest(p)].distance(p)
            d=round(max(0.,dist-v['d']/2),6)
            if d<=.251:
                faces.append((side,v['n'],*v['xy'],'fill and cap' if
                            round(d-(v['w']-v['d'])/2,6)<=.05 else 'confirm tent or cap'))
        if precision:
            details[side]=dict(positions=sum(r['Side']==side.lower() for r in pos),
                               apertures=len(ink),mask_web_mm=round(gap,6))
            if l==5:
                from precision_read import lands
                details['lands']=lands(b,mask,paste)
            continue
        count=0
        pads_checked=[]
        for k in T.BASE+T.EXTRA+(pair.BASE+pair.EXTRA if pair else ()):
            f=b['fp'][k]
            if f['l']!=l:
                continue
            count+=1
            pads=[q for q in b['p'] if q['ref']==k]
            assert len(pads)==2
            for p in pads:
                x,y=f['xy']
                ang=f['angle']+(180 if p['num']=='1' else 0)
                def local(g):
                    return aff.rotate(aff.translate(g,-x,-y),ang,origin=(0.,0.))
                cu,m,i=map(local,(shape(p['poly']),flash(mask,p['xy']),flash(paste,p['xy'])))
                if kemet:
                    from k_read import land
                    small=k in balance and f['part']=='RevB:E920_KEMET_0805'
                    if small not in master:
                        from k_read import master_land
                        master[small]=master_land(folder,b,small)
                    delta,ratio=land((cu,m,i),master[small][p['num']],small)
                    pads_checked.append((delta,ratio))
                    continue
                for item,add in [(cu,0),(m,.05),(i,0)]:
                    expected=sh.box(1.,-1.25,2.,1.25)
                    if add:
                        # Gerber rounded expansion, 16-sided 50 µm circle.
                        assert sh.hausdorff_distance(expected.buffer(add,quad_segs=4),item)<1.e-6
                        assert abs(item.area-2.8576536252)<1.e-7 and not item.interiors
                    else:
                        assert item.symmetric_difference(expected).area<1.e-7,(k,item)
                area=cu.intersection(m).intersection(i)
                d=(2.9,3.5,2.3,.30)
                delta=budget(area,1.5,(1.,2.5),d)[0]
                ratio=i.area/(.120*i.length)
                assert ratio>=.66 and delta>.175
                assert min(sweep(area,d,.175))>.075
        if kemet:
            assert len(pads_checked)==2*count
            delta,ratio=[min(group) for group in zip(*pads_checked)]
        details[side]=dict(new_code=count,positions=sum(r['Side']==side.lower() for r in pos),
                           apertures=len(ink),mask_web_mm=round(gap,6),ratio_120=round(ratio,7),
                           axial_margin_175_mm=round(delta-.175,7))
        if pair and l==5:
            import pair_read
            details['C409']=pair_read.contact(b,mask,paste)
    prev={(r['side'],r['net'],float(r['x']),float(r['y']),r['action'])
          for r in rows(E/'checks/via-requests-HOLD.csv')}
    details.update(via_faces=len(faces),physical=len({t[2:4] for t in faces}),
                   removed=sorted(prev-set(faces)),added=sorted(set(faces)-prev))
    return details


def main(work):
    scratch(work)
    raw=json.loads((work/'evidence/board.json').read_bytes())
    b=reference(raw)
    data=compact(b)
    assert sha256(data).hexdigest()==GEO,sha256(data).hexdigest()
    proof(work,b)
    details=proximity(b)
    masks=films(work,b,'9')
    assert masks==films(work,b,'10')
    etch(raw,b)
    summary=dict(parent=PARENT,geometry=GEO,probe=details,film=masks,
                 codes={'part':T.PART,'fitted_in_trial':15,'approved':False},
                 tools=['9.0.9','10.0.6'],ERC=0,DRC=0,parity=0,opens=0,nets=324,
                 etches=['as_drawn','foil80','extra75'],status='UNFITTED / HOLD')
    (work/'sorted.json').write_bytes(data)
    (work/'audit.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())

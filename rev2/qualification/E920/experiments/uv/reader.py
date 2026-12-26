"""Independent readback of the unissued U155 alternatives. Use the CAM interpreter."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import json
import math
import sys
import xml.etree.ElementTree as ET

import parts as p
import board as u
import ten_read as r
from ten_stage import E, PARENT, scratch
from k_routes import UV,SPLIT
import tap
import tapboard
from ten_read import sh, shape, flash, objects, GerberFile, rows

# The old case remains independently verifiable. Never extend a permit to
# another package or undocumented MR pull by matching the net count alone.
PARTS={
    'R186':('RNCF0603TKW10K0','R185'),'R187':('RNCF0603TKW2K00','R156'),
    'R188':('CRCW0805120RFKEA','R1111'),'R189':('TNPW06034K53BEEA','R811'),
    'R162':('TNPW060353K6BEEA','R808'),'R163':('RNCF0805TKW16K0','R523'),
    'C168':('C0603C152F5GACAUTO','C132'),'C186':('GCM188R71H104KA57D','C1414'),
    'C187':('GCM1885C2A271FA16D','C135'),'U155':('TPS3703E4080DSERQ1','U202')}
PINS={
    '+5V':'C186.1 R186.1 R189.1 U155.2',
    'GND':'C168.2 C186.2 C187.2 R163.2 R188.2 U155.5',
    '3V3_ISO_ENABLE':'R162.2 R163.1 TP154.1 U152.4',
    '/Power_3V3/ISO_OK':'R162.1 R189.2 U155.4',
    '/Power_3V3/ISO_TRIM':'R187.2 R188.1',
    '/Power_3V3/ISO_SENSE':'C168.1 R186.2 R187.1 U155.1',
    '/Power_3V3/ISO_DELAY':'C187.1 U155.3',
    'unconnected-(U155-~{MR}-Pad6)':'U155.6',
}

def config(dual):
    if not dual:
        return PARTS,PINS,{'U155':'C1849511','C187':'C3011694'},u.POSITION
    devices=dict(PARTS,U156=('TPS3710QDSERQ1','U202'),
                 R125=('RNCF0805TKW16K0','R523'),R141=('RT0603BRD073K09L','R183'),
                 R142=('TNPW060353K6BEEA','R808'),C142=('GCM188R71H104KA57D','C1414'))
    expect=dict(PINS)
    assert expect.pop('unconnected-(U155-~{MR}-Pad6)')=='U155.6'
    expect['+5V']+=' U156.2 C142.1'
    expect['GND']+=' U156.1 U156.3 U156.5 C142.2 R141.2'
    expect['5V_UV_RELEASE']='R125.1'
    expect['/Power_5V/UV_TAP']='R125.2 R141.1 R142.1'
    expect['/Power_5V/UV_LEG']='R142.2 U156.4'
    expect['ISO_PERMIT']='U155.6 U156.6'
    codes={'U155':'C1849511','C187':'C3011694','U156':'C2863756','R141':'C861371'}
    return devices,expect,codes,tapboard.POSITION


def topology(work,b,dual):
    devices,connections,links,positions=config(dual)
    pins,symbols,codes=r.extract(work/'new.xml')
    old,previous,approved=r.extract(work/'parent.xml')
    assert (len(old),len(previous),len(pins),len(symbols))==(1390,498,1420 if dual else 1408,509 if dual else 505)
    expect={k:v for v,group in connections.items() for k in group.split()}
    assert pins==old|expect and len(expect)==(40 if dual else 26)
    assert {q for q,val in old.items() if val!=pins[q]}==({'R162.1','C168.1','R125.2'} if dual else {'R162.1','C168.1'})
    assert {q['ref']+'.'+q['num']:q['n']for q in b['p']if q['n'] and q['num']}==pins
    assert {k for k,v in pins.items() if v=='3V3_ISO_ENABLE'}==set(PINS['3V3_ISO_ENABLE'].split())
    assert set(devices)==set(tap.ALL if dual else p.ALL)
    if dual:
        # The pull-up is inside U155. Check the input and drain roles
        # independently of ERC, including loss of either actual connection.
        mr,=[v for v in ET.parse(work/'new.xml').findall('nets/net') if v.get('name')=='ISO_PERMIT']
        roles=[(n.get('ref'),n.get('pin'),n.get('pintype'),n.get('pinfunction')) for n in mr.findall('node')]
        assert sorted(roles)==[('U155','6','passive','~{MR}_(internal_pull-up)'),('U156','6','open_collector','OUT')]
        for n in ('ISO_PERMIT','/Power_5V/UV_LEG','/Power_5V/UV_TAP'):
            assert {key for key,v in pins.items()if v==n}==set(connections[n].split())
        assert old['R125.1']=='5V_UV_RELEASE' and old['R125.2']=='GND'
    assert codes==approved|{k:w[0]for k,w in devices.items()}
    assembly=json.loads((work/'parts.json').read_bytes())
    evidence=[]
    for ref,(part,same) in devices.items():
        node=symbols[ref]
        f=b['fp'][ref]
        oldpart=previous[same]
        assert f['part']==node.findtext('footprint')==oldpart.findtext('footprint')
        assert f['value']==node.findtext('value')
        assert not any(f[k] for k in ('exc','dnp','nopos')) and f['models']==1
        assert f['l']==(5 if ref=='R189' else 0)
        assert (*f['xy'],f['angle'])==positions[ref]
        pop=assembly[ref]
        assert pop['MPN']==part==pop['SupplierMPN']
        assert pop['LCSC']==links.get(ref,assembly[same]['LCSC'])
        assert pop['Assembly']=='FACTORY_SMT'
        evidence.append(dict(reference=ref,part=part,code=pop['LCSC'],xy=f['xy'],
                             angle=f['angle'],side='B' if f['l']==5 else 'F',land=f['part']))
    nc={q['n'] for q in b['p'] if q['ref']=='U155' and not q['num']}
    assert nc=={''}
    assert sum(q['ref']=='U155' and not q['num'] for q in b['p'])==3
    if dual:
        assert sum(q['ref']=='U156' and not q['num'] and q['n']=='' for q in b['p'])==3
    return evidence

def access(b,dual):
    f=b['fp']
    courts={k:shape(v['court'])for k,v in f.items()}
    def close(k,g):
        return min((round(g.distance(s),6),i)for i,s in courts.items()
                   if f[i]['l']==f[k]['l'] and i!=k)
    clearance=[]
    for row in rows(E/'checks/probe-access-HOLD.csv'):
        key=row['reference']
        point,=[a for a in b['p'] if a['ref']==key]
        location=[float(row[k+'_native_mm']) for k in ('X','Y')]
        if key=='TP154':
            assert location==[33.,-1.]
            location=[33.89,-.78]
        assert point['xy']==location and point['n']==row['net']
        assert f[key]['l']==(0 if row['side']=='Top' else 5)
        clearance.append((*close(key,sh.Point(location)),key))
    assert min(clearance)[0]>=1.254999
    pads={a['num']:shape(a['poly']) for a in b['p'] if a['ref']=='C407'}
    forward={key:area for key,area in courts.items() if f[key]['l']==0}
    aperture=[min((round(v.distance(s),6),k)for k,s in forward.items())for _,v in sorted(pads.items())]
    assert len(aperture)==2 and aperture[0][0]>=.635 and aperture[1][0]>=.476002
    pin=min(shape(q['poly']).distance(sh.Point(f['TP154']['xy']))
            for q in b['p'] if max(q['drill'])>0 and q['n'])
    assert pin>=1.275
    active={key:close(key,courts[key])for key in config(dual)[0]}
    assert min(active.values())[0]>=.1-1e-6
    return dict(probes=len(clearance),limiting=min(clearance),
                TP154=next(i for i in clearance if i[2]=='TP154'),
                opposite_pin_mm=round(pin,6),C407=aperture,nearest=active)


def size(g):
    left,bottom,right,top=g.bounds
    return sorted((round(right-left,6),round(top-bottom,6)))

def aperture(b,mask,paste,device):
    # TI 4220552/B. Check the actual merged mask and paste. The first
    # row has inward registration reserve, the second outward.
    bank={'Cu':[],'mask':[],'paste':[]}
    scores=[]
    over=[]
    for land in b['p']:
        if land['ref']!=device or not land['num']:
            continue
        pin=int(land['num'])
        L=.8 if pin==1 else .7
        cu=shape(land['poly'])
        stop=flash(mask,land['xy'])
        ink=flash(paste,land['xy'])
        large,small=(cu,stop)if pin<=3 else (stop,cu)
        assert size(ink)==size(small)==[.25,L]
        assert size(large)==[.35,round(L+.1,6)]
        assert large.contains(small)
        low=small.distance(large.boundary)
        high=small.hausdorff_distance(large)
        assert (.0499<=low<=high<=.0525) if pin<=3 else (.0479<=low<=high<=.0501)
        over.append(ink.difference(stop).area/ink.area)
        scores.append(ink.area/ink.length/.125)
        for key,v in zip(bank,(cu,stop,ink),strict=True):
            bank[key].append(v)
    assert len(scores)==6 and max(over)<.004 and min(scores)>.762
    gaps={k:round(min(a.distance(v) for j,a in enumerate(h)for v in h[j+1:]),6)
          for k,h in bank.items()}
    assert list(gaps.values())==[.165,.150,.250]
    return dict(gap_mm=gaps,min_ratio_at_125um=round(min(scores),7),max_overprint=round(max(over),7))

def films(work,b,version,dual):
    devices=config(dual)[0]
    base=json.loads((work/'parts.json').read_bytes())
    pop={r for r,d in base.items() if d.get('Assembly','').startswith('FACTORY_') and not d['dnp']}
    folder=work/('read'+version)
    pos=rows(work/('read'+version+'.csv'))
    assert {row['Ref'] for row in pos}==pop and len(pos)==len(pop)==(461 if dual else 457) and 'U401' not in pop
    order=[]
    for row in pos:
        ref=row['Ref']
        f=b['fp'][ref]
        assert row['Package']==f['part'].split(':')[-1] and row['Val']==f['value']
        assert [float(row['PosX']),-float(row['PosY'])]==f['xy']
        assert (float(row['Rot'])-f['angle'])%360==0.
        assert row['Side']==('top' if f['l']==0 else 'bottom')
        order.append([ref,row['Side'],f['xy'],f['angle']%360,base[ref]['MPN']])
    assert set(json.loads((work/'excluded.json').read_text()))==set('C203 D1203 R1006 R1217 R306 U401'.split())
    prev={(r['side'],r['net'],float(r['x']),float(r['y']),r['action'])
          for r in rows(E/'checks/via-requests-HOLD.csv')}
    sides={}
    faces=set()
    observations={}
    source={a['ref']+'.'+a['pin']:a for a in rows(E/'checks/contact-HOLD.csv')}
    for side,s,l in [('Top','t',0),('Bottom','b',5)]:
        smt={r for r in pop if base[r]['Assembly']=='FACTORY_SMT' and b['fp'][r]['l']==l}
        prints=GerberFile.open(next(folder.glob('*.g'+s+'p'))).objects
        count=Counter(q.attrs['.C'][0] for q in prints)
        assert set(count)==smt and all(q.polarity_dark for q in prints)
        assert len(prints)==((619 if dual else 607) if l==0 else 726)
        mask,paste=(objects(folder,s+z)for z in ('s','p'))
        parts=list(sh.get_parts(sh.union_all(mask.geometries)))
        index=sh.STRtree(parts)
        gap=min(a.distance(parts[j]) for i,a in enumerate(parts)
                for j in index.query(a,predicate='dwithin',distance=.35)if i<j)
        assert gap>=.14-2e-6
        sides[side]=dict(smt=len(smt),prints=len(prints),mask_web_mm=round(gap,6))
        if l==0:
            sides['DSE']=aperture(b,mask,paste,'U155')
            if dual:
                sides['U156']=aperture(b,mask,paste,'U156')
        for v in b['v']:
            a=sh.Point(v['xy'])
            d=round(max(0.,a.distance(parts[index.nearest(a)])-v['d']/2),6)
            if d<=.251:
                faces.add((side,v['n'],*v['xy'],'fill and cap' if
                           round(d-(v['w']-v['d'])/2,6)<=.05 else 'confirm tent or cap'))
        for ref in set(devices)&smt-{'U155','U156'}:
            lands=[q for q in b['p'] if q['ref']==ref and q['num']]
            assert count[ref]==len(lands)==2
            for land in lands:
                center=land['xy']
                cu,stop,ink=shape(land['poly']),flash(mask,center),flash(paste,center)
                assert ink.area/ink.length/.120>=.66
                common=cu.intersection(stop).intersection(ink)
                assert common.area>.98*ink.area and common.covers(sh.Point(center))
                refpin=devices[ref][1]+'.'+land['num']
                basis=source[refpin]
                assert basis['MPN']==base[devices[ref][1]]['MPN']
                length,width=land['size']
                assert (length,width)==(float(basis['length']),float(basis['width']))
                # Transcribe the exact issued comparison envelope for each
                # matching land and PN. C187 has the 1608 family envelope
                # of C135, not an independent body/termination guarantee.
                d=tuple(float(basis[x]) for x in ('Lmin','Lmax','Wmin','wrap_min'))
                f=b['fp'][ref]
                theta=f['angle']+(180 if land['num']=='1' else 0)
                x,y=f['xy']
                local=r.aff.rotate(r.aff.translate(common,-x,-y),theta,origin=(0,0))
                left,_,right,_=local.bounds
                limit=r.budget(local,(left+right)/2,(right-left,width),d)[0]
                a,t=r.sweep(local,d,.100)
                assert limit>.100 and a>.0075 and t>.075
                if basis['basis']=='reflow':
                    assert limit>.175
                assert limit>=float(basis['combined_limit'])-1.e-6
                # Preserve nominal containment as a separate test including
                # any edge differences between the plotter arc models.
                observations[ref+'.'+land['num']]=dict(
                   body_control=refpin,limit_mm=round(limit,7),print_ratio_120um=round(ink.area/ink.length/.12,7),
                   min_extent_100um=round(t,7),mask_contains_paste=stop.contains(ink),
                   overprint=round(ink.difference(stop).area/ink.area,7),
                   edge_um=round(stop.hausdorff_distance(ink)*1000,5))
                assert size(ink)==size(cu)==size(stop) and abs(stop.centroid.x-ink.centroid.x)<1e-6
                assert abs(stop.centroid.y-ink.centroid.y)<1e-6
    assert sides['Top']['smt']+sides['Bottom']['smt']==(451 if dual else 447)
    assert len(observations)==(26 if dual else 18)
    return dict(lands=observations,sides=sides,placements=len(pos),factory_TH=10,
                placements_digest=sha256(r.packed(sorted(order)).encode()).hexdigest(),
                via_faces=len(faces),physical=len({v[2:4]for v in faces}),
                removed=sorted(prev-faces),added=sorted(faces-prev))

def read(work,dual):
    digest=SPLIT if dual else UV
    count=331 if dual else 329
    scratch(work)
    raw=json.loads((work/'evidence/board.json').read_bytes())
    b=r.reference(raw,json.loads((p.HERE/'split-wing-HOLD.json').read_bytes()) if dual else None)
    data=r.compact(b)
    assert sha256(data).hexdigest()==digest,(sha256(data).hexdigest(),digest)
    r.reports(work,b,[515,5074,915,1598,99] if dual else [511,5025,905,1583,99])
    replacements=topology(work,b,dual)
    tests=access(b,dual)
    films9=films(work,b,'9',dual)
    print('Assembly review',films9,flush=True)
    assert films9==films(work,b,'10',dual)
    for geo in ([raw] if raw is b else [raw,b]):
        nets=r.by_net(geo)
        assert len(nets)==count
        for case in ('as_drawn','foil80','extra75'):
            for name,items in sorted(nets.items()):
                if geo is not raw and name!='GND':
                    continue
                clusters,loose=r.check_net(items,r.CASES[case])
                assert len(clusters)==1 and not loose,(case,name,clusters,loose)
            print(case,len(nets),'nets',flush=True)
    report=dict(board=digest,parent=PARENT,pins=1420 if dual else 1408,parts=replacements,access=tests,
                factory=films9,tools=['9.0.9','10.0.6'],erc=0,drc=0,opens=0,parity=0,
                etch=['as_drawn','foil80','extra75'],nets=count,status='UNFITTED / HOLD')
    (work/'sorted.json').write_bytes(data)
    (work/'audit.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')

if __name__=='__main__':
    if not __debug__ or len(sys.argv)<2 or sys.argv[2:] not in ([],['--split']):
        raise SystemExit('Use the interlock driver.')
    read(Path(sys.argv[1]).resolve(),len(sys.argv)==3)

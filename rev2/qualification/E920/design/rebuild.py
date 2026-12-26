"""Prove identical native records and bound the KiCad 9 zone tessellation.

Only the generated filled_polygon records are permitted to differ. Compare
each zone separately to catch lapses in fill, priorities and returns, then
challenge the checks with missing metal and a small new hole. All geometry
is millimetres, with native coordinates on KiCad's one-nanometre grid.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

import numpy as np
import shapely as sh

if not __debug__:
    raise SystemExit("Enable assertions for native comparison")

def stable(board):
    source=board.read_bytes()
    text,n=re.subn(rb'^\t\t\(filled_polygon\n.*?^\t\t\)\n',b'',source,flags=re.M|re.S)
    assert n>0 and not b'(filled_polygon' in text
    return text,n

def files(root):
    return {str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*')
            if p.is_file() and p.suffix not in ('.kicad_pcb','.kicad_prl')}

def fills(items):
    x={}
    for z in items:
        key=json.dumps({k:v for k,v in z.items() if k!='fill'},sort_keys=True)
        assert key not in x
        x[key]=z['fill']
    return x

def shape(items):
    # KiCad serialized polygons include slit edges around voids.
    return sh.union_all([sh.Polygon(p).buffer(0)for p in items if len(p)>2])

def signature(g):
    return Counter(len(p.interiors) for p in sh.get_parts(g)if not p.is_empty)

def gap(a,b):
    # Match both vertices and segment midpoints against indexed exact segments.
    def segments(v):
        # get_coordinates returns the source geometry index. Explode rings
        # first to avoid any artificial link between separate boundaries.
        pts,idx=sh.get_coordinates(sh.get_parts(sh.boundary(v)),return_index=True)
        i=np.where(idx[:-1]==idx[1:])[0]
        return np.stack((pts[i],pts[i+1]),axis=1)
    u,v=map(segments,(a,b))
    def dist(s,t):
        pts=sh.points(np.concatenate((s[:,0],s.mean(axis=1))))
        tree=sh.STRtree(sh.linestrings(t))
        indices,d=tree.query_nearest(pts,return_distance=True,all_matches=False)
        assert len(d)==len(pts) and len(np.unique(indices[0]))==len(pts)
        return d.max()
    return max(dist(u,v),dist(v,u))

def bound(a,b):
    assert signature(a)==signature(b),'fill islands/voids'
    if a.equals(b): return 0.,0.
    area=a.symmetric_difference(b).area
    assert area<1e-5,('zone area changed',area)
    distance=gap(a,b)
    assert distance<=5.01e-6,('zone boundary displaced',distance)
    return area,distance

def compare(candidate,issued):
    path=Path('cad/GR86_Rev1.kicad_pcb')
    assert files(candidate/'cad')==files(issued/'cad')
    a,n=stable(candidate/path)
    b,m=stable(issued/path)
    assert a==b and n==m,'serialized board outside fill polygons'
    def model(k):
        raw=json.loads((k/'evidence/board.json').read_bytes())
        fill=fills(raw.pop('z'))
        return fill,{key:Counter(json.dumps(t,sort_keys=True)for t in v)
                     if isinstance(v,list)else v for key,v in raw.items()}
    u,x=model(candidate)
    v,y=model(issued)
    assert x==y and u.keys()==v.keys()
    out=[(0.,0.)]
    for k in u:
        if u[k]!=v[k]:
            assert len(u[k])==len(v[k]),k
            out.append(bound(shape(u[k]),shape(v[k])))
    print('Native records',sha256(a).hexdigest(),n,'fills',len(u),'zones.')
    print('Rebuilt fill max symmetric difference %.5g µm², max boundary error %.4g nm.'%(
          max(p for p,d in out)*1e6,max(d for p,d in out)*1e6))

def card_monitor(archive,issued):
    """Bound the isolated R816 change against the routed 40.2 kΩ lot control."""
    a,b=map(json.loads,(archive,issued))
    assert a.keys()==b.keys()
    for k in a.keys()-{'fp','p','z'}:
        assert a[k]==b[k],k
    assert a['fp'].keys()==b['fp'].keys()
    assert [r for r in a['fp'] if a['fp'][r]!=b['fp'][r]]==['R816']
    f=a['fp']['R816']
    g=b['fp']['R816']
    assert {k for k in g if f.get(k)!=g[k]}=={'part','value','court'}
    assert [f['part'],g['part']]==['RevB:E920_TNPW_0603','RevB:E920_RN73H_1J']
    assert [f['value'],g['value']]==['40.2k /0.1% 25ppm','40.7k /0.05% 5ppm']
    assert g['xy']==[94.2,70.93] and g['l']==5 and g['angle']==90
    assert [r for r in a['p'] if r['ref']!='R816']==[r for r in b['p'] if r['ref']!='R816']
    for board,centres,size in ((a,[71.73,70.13],[.9,1.]),(b,[71.68,70.18],[.5,.6])):
        pads=[p for p in board['p'] if p['ref']=='R816']
        assert len(pads)==2
        for p,i,n,y in zip(pads,'12',('SD_3V3','CARD_MON'),centres,strict=True):
            assert [p['num'],p['n'],p['xy'],p['size'],p['l']]==[i,n,[94.2,y],size,[5]]
    u,v=map(fills,(a['z'],b['z']))
    assert u.keys()==v.keys()
    window=sh.box(90.91,69.35,94.95,72.35)
    inside=outside=0.
    for key in u:
        if u[key]==v[key]:continue
        z=json.loads(key)
        old,new=shape(u[key]),shape(v[key])
        d=new.symmetric_difference(old)
        if (z['n'],z['l'],z['name'])==('GND',5,'GND_OUTER_RETURN'):
            inside+=d.intersection(window).area
            d=d-window
        else:
            bound(old,new)
        outside+=d.area
    assert 1.18803<inside<1.18804 and outside<.000003,(inside,outside)
    print('254 to 255. R816 and two lands. Rear ground change %.8f mm², other refill differences %.4f µm².'%(inside,outside*1e6))

def oil_and_trim(archive,issued):
    """The exact 255→256 artwork change beside the 255 card monitor proof."""
    a,b=map(json.loads,(archive,issued))
    assert a.keys()==b.keys()
    for k in a.keys()-{'fp','p','z'}:
        assert a[k]==b[k],k
    expected={'R1404':'14.3R /0.05% 10ppm'}
    for first in (510,520):
        for i,val in enumerate(('20k','499R','16k','499R'),1):
            expected['R'+str(first+i)]=val+' /0.01% 2ppm'
    assert a['fp'].keys()==b['fp'].keys()
    assert {r for r in a['fp'] if a['fp'][r]!=b['fp'][r]}==expected.keys()
    moved={'R511':(82.6,38.6,'OIL_SIG','OIL_FILTERED'),
           'R521':(74.87,39.3,'OIL_5V','OIL_EXC_FILTERED')}
    for r,v in expected.items():
        prev=a['fp'][r]
        now=b['fp'][r]
        assert now['value']==v
        if r in moved:
            x,y,first,second=moved[r]
            assert prev['xy']==[75. if r=='R521' else x,y]
            assert now['xy']==[x,y] and now['l']==5 and now['angle']==0
            assert prev['part']=='RevB:R_0805_2012Metric' and now['part']=='RevB:E920_RU73X_2A'
            assert now['models']==1 and now['refvisible']
            pads=[p for p in b['p'] if p['ref']==r]
            for p,n,s,k in zip(pads,(first,second),(-1,1),'12',strict=True):
                assert p['num']==k and p['n']==n and p['l']==[5]
                assert p['xy']==[x+s,y] and p['size']==[1.,1.35]
        else:
            assert now==dict(prev,value=v)
    assert [p for p in a['p'] if p['ref'] not in moved]==[p for p in b['p'] if p['ref'] not in moved]
    u,v=map(fills,(a['z'],b['z']))
    assert u.keys()==v.keys()
    windows=sh.box(73.2,37.16,75.34,40.01)|sh.box(80.83,37.57,82.32,39.6)
    inside=outside=0.
    for key in u:
        if u[key]==v[key]:continue
        z=json.loads(key)
        old,new=shape(u[key]),shape(v[key])
        d=new.symmetric_difference(old)
        if (z['n'],z['l'],z['name'])==('GND',5,'GND_OUTER_RETURN'):
            inside+=d.intersection(windows).area
            # Match every outside island and hole. Keep the same per-zone
            # area and distance requirements used on a fresh KiCad refill.
            bound(old-windows,new-windows)
            d=d-windows
        else:
            bound(old,new)
        outside+=d.area
    # Pin the complete inter-issue delta, summed over every physical layer.
    assert abs(inside-.3679829410674)<1e-10,inside
    assert abs(outside-3.489298801322e-6)<1e-11,outside
    print('255 to 256. Oil inputs and trim. Rear ground change %.8f mm², other refill differences %.4f µm².'%(inside,outside*1e6))

def population(issued):
    """Bind the earlier copper comparisons to the full issued extraction."""
    import lzma
    active=(issued/'evidence/board.json').read_bytes()
    assert sha256(active).hexdigest()=='c92065075a192eb98ee6e96c7f24223b324fa8ebb20fd99f35a197ffd1dedffd'
    latest=lzma.decompress((Path(__file__).with_name('controls')/'255.json.xz').read_bytes())
    oil_and_trim(latest,active)
    assert sha256(latest).hexdigest()=='8c4e62cad2d65f39968e592bb03fa265e33ef95087c1c957e4bc1f8908af7f95'
    current=lzma.decompress((Path(__file__).with_name('controls')/'254.json.xz').read_bytes())
    card_monitor(current,latest)
    assert sha256(current).hexdigest()=='bb140bcef8f30c64b0b713c52bd41eec89ac9c5779939802e54449a9c1c48e9e'
    now=lzma.decompress((Path(__file__).with_name('controls')/'253.json.xz').read_bytes())
    after=json.loads(current)
    before=json.loads(now)
    # Preserve the entire earlier trim proof below. Only two same-net
    # segments may be new. No components, vias, planes or rules can move.
    for key in ('fp','v','p','texts'):
        assert before[key]==after[key],key
    def tracks(rows):
        return Counter(json.dumps(t,sort_keys=True) for t in rows)
    extra=[{"a":[36.788736,70.177864],"b":[37.1666,69.8],"l":0,"w":0.38,"n":"SENSOR_REG"},{"a":[37.1666,69.8],"b":[37.925,69.8],"l":0,"w":0.38,"n":"SENSOR_REG"}]
    assert tracks(after['t'])==tracks(before['t']+extra)
    u,v=map(fills,(before['z'],after['z']))
    assert u.keys()==v.keys()
    window=sh.box(36.80,69.35,37.21,69.67)
    inside=outside=0.
    for key in u:
        if u[key]==v[key]:continue
        d=shape(u[key]).symmetric_difference(shape(v[key]))
        z=json.loads(key)
        if (z['n'],z['l'],z['name'])==('GND',0,'GND_OUTER_RETURN'):
            inside+=d.intersection(window).area
            d=d-window
        outside+=d.area
    assert .03767<inside<.03769 and outside<.000003,(inside,outside)
    print('253 to 254. Two segments to R1401.1. Ground fill delta %.8f mm², other refill differences %.4f µm².'%(inside,outside*1e6))
    assert sha256(now).hexdigest()=='9eda69e12bbff267def9ca0df771fc9decd6083e93cc18e71e4b7463badb1e83'
    trial=json.loads(now)
    # This trim iteration may change two populated values only. Reverse
    # both explicitly and compare the complete pre-trim extraction, even
    # polygon ordering, before accepting equivalence of either wire mesh.
    previous=json.loads(now)
    for ref,was,fitted in (('R1401','4.99k /0.01% 5ppm','4.99k /0.01% 2ppm'),
                           ('R1404','13.3R /0.1% 25ppm','14R /0.1% 25ppm')):
        assert previous['fp'][ref]['value']==fitted
        previous['fp'][ref]['value']=was
    assert sha256(json.dumps(previous).encode()).hexdigest()=='8afce8f3ab65558a26951304eef8d78b2f98007ab1285941f3277c44c0d0b3f7'
    src=lzma.decompress((Path(__file__).with_name('controls')/'190.json.xz').read_bytes())
    assert sha256(src).hexdigest()=='2ca30bf04be1961a51e13ecac992bbe3883c6889eccff2010efbd78eccf24f36'
    raw=json.loads(src)
    # Preserve the proof on the former board and independently fence every
    # change to the next issue. Refills are checked by compare() above.
    assert set(raw['fp'])-set(trial['fp'])=={'C505','C506'}
    assert set(trial['fp'])-set(raw['fp'])==set('C533 C534 C535 C536 C537 R531 R532 C1411 C1412 C1413 C1414 C1415 C210 C211 C212 C410 C411 C812 C813 C814 C815 C816 Q1401 Q1402 R1407 R1408 R1409 R415 R416 R822 R826 R827 R828 R829 R830 R831 U1403 U1404 U406 U806 U807 U808 U809'.split())
    assert {r for r,item in raw['fp'].items() if r in trial['fp'] and trial['fp'][r]!=item}==set('C501 C502 R505 C135 C1409 C1410 C408 C409 C521 C810 C811 R1104 R1401 R1404 R1405 R1406 R159 R164 R166 R167 R201 R203 R204 R414 R509 R807 R808 R809 R810 R818 U1402 U202 U405 U805'.split())
    for key,field,prior,added,allowed in (
            ('p', 'ref', 81, 239, 'C501 C505 C506 C533 C534 C535 C536 C537 R505 R531 R532 U501 C1409 C1410 C1411 C1412 C1413 C1414 C1415 C210 C211 C212 C408 C409 C410 C411 C521 C812 C813 C814 C815 C816 Q1401 Q1402 R1104 R1404 R1405 R1406 R1407 R1408 R1409 R159 R164 R166 R167 R201 R204 R414 R415 R416 R509 R807 R808 R809 R810 R818 R822 R826 R827 R828 R829 R830 R831 U1402 U1403 U1404 U154 U202 U405 U406 U802 U805 U806 U807 U808 U809'),
            ('t', 'n', 340, 630, 'OIL_5V OIL_DVDT OIL_EFUSE_OUT OIL_EFUSE_RTN OIL_ILIM OIL_ON +3V3 /Power_3V3/RUN /Sensor_Supply/Sensor_Recovery/SENSOR_BLEED /Sensor_Supply/Sensor_Recovery/SENSOR_DUMP /Sensor_Supply/Sensor_Recovery/SENSOR_INVERT 3V3_VIN ADC_READY_MCU CAN2_RXD CAN_RX_MCU CORE_RAILS_GOOD DUMP_RELEASE ESP_EN ETH_FREQ_MCU EXC_FB GND GPS_CHARGE_3V6 GPS_EN GPS_VIN I2C_SDA IMU_INT_MCU OIL_EXC_AMP_OUT OIL_EXC_FILTERED RUN RUN_DIV RUN_OK RUN_SENSE SD_3V3 SD_BUS_ON SD_CARD_TRIP SD_CLEAR_N SD_CLK SD_CLK_LINK SD_CLK_MCU SD_CLK_SINK SD_CLOCK_REQ SD_GATE_DROP SD_PERMISSION SD_PERMIT_SRC SD_POWER_EN SD_SWITCH_ON SENSOR_ENABLE SENSOR_GOOD SENSOR_REG SUP_RESET_DELAY SUP_RESET_RAW UART0_RX'),
            ('v', 'n', 43, 77, 'OIL_5V OIL_DVDT OIL_EFUSE_OUT OIL_EFUSE_RTN +3V3 /Sensor_Supply/Sensor_Recovery/SENSOR_DUMP ADC_READY_MCU CAN2_RXD CORE_RAILS_GOOD GND GPS_EN GPS_VIN I2C_SDA RUN RUN_OK RUN_SENSE SD_3V3 SD_BUS_ON SD_CARD_TRIP SD_CLK SD_CLK_LINK SD_CLOCK_REQ SD_GATE_DROP SD_PERMISSION SD_PERMIT_SRC SD_POWER_EN SD_SWITCH_ON SENSOR_GOOD SENSOR_REG SUP_RESET_DELAY SUP_RESET_RAW')):
        a,b=(Counter(json.dumps(r,sort_keys=True) for r in data[key]) for data in (raw,trial))
        assert (sum((a-b).values()),sum((b-a).values()))==(prior,added)
        assert {json.loads(r)[field] for r in (a-b)+(b-a)}==set(allowed.split())
    assert not any(v['n']=='SD_CLK' for v in trial['v'])
    assert all(t['l']==0 for t in trial['t'] if t['n']=='SD_CLK')
    print('Clock, interlock, reset and excitation. 239 pads, 630 segments and 77 vias added against 81, 340 and 43 withdrawn.')
    for ref,old,new in (('R810','7.15','7.50'),('R811','4.64','4.53')):
        f=raw['fp'][ref]
        assert f['value']==new+'k /0.1% 25ppm'
        f['value']=old+'k /0.1% 25ppm'
    previous=json.dumps(raw).encode()
    assert sha256(previous).hexdigest()=='1ff515ca021f090b952a96cb9645a12b576eb79d72ac91c8a91abc1c34583847'
    print('Historical control 190 has the same copper, fill, holes and pads as issue 189. Two value changes.')

def controls():
    a=sh.box(0,0,1,1)
    bound(a,sh.box(0,0,1,1.000001))
    for b in [sh.box(.001,0,1,1),a-sh.box(.11,.1,.110001,.101),
              a-sh.box(-.01,.1,.00002,.101)]:
        try:bound(a,b)
        except AssertionError:continue
        raise AssertionError('undetected fill change')

if __name__=='__main__':
    controls()
    if len(sys.argv)==3:
        compare(*map(Path,sys.argv[1:]))
    else:
        assert len(sys.argv)==1
        compare(Path('regenerated'),Path('issued'))
        population(Path('issued'))

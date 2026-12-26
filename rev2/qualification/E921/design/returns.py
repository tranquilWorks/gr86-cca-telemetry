"""Full-centerline return audit on plated, post-drill Gerbers in native mm.

Keep the E9.13/E9.14 selected set and thresholds. Also measure every other
segment, including slow, power, and GND straps. Summarize merged gaps so
subdivision cannot hide a projection break. Positive Y is down the board.
"""
import csv
from collections import Counter,defaultdict
import re
import subprocess
import math
from pathlib import Path
import sys
import numpy as np
import shapely as sh
from plotted import E,authority,BASE,F,check,sha

def codes(b,*,uv=False,dual=False):
    def read(path):
        with (BASE/path).open() as f:return list(csv.DictReader(f))
    groups={r['net']:r['function'] for r in read('qualification/classes.csv')}
    default={t['n'] for t in b['t'] if t['n'] not in groups}
    for fn,nets in (
        ('SPI','/ESP32/SCK_OUT /ESP32/MOSI_OUT /ESP32/CS_OUT_N /Expansion_CAN/SDO_OUT'),
        ('feedback','/Power_5V/5V_UV_MID /Storage/SD_Interlock/SD_REF_MID /Storage/SD_Interlock/INPUT_MON_MID /Storage/SD_Interlock/MON_RETURN'),
        ('card control','SD_SWITCH_ON SD_MUX_VDD SD_CLEAR_N SD_REF SD_ARM SD_BUS_ON SD_CLOCK_REQ SD_GATE_DROP SD_PERMISSION SD_PERMIT_SRC SD_CARD_TRIP'),
        ('SD','SD_CLK_LINK SD_CLK_SINK SD_CMD_CARD SD_DAT0_CARD'),
        ('switch','/Power_3V3/ISO_PG RUN RUN_SENSE RUN_OK 5V_SS 3V3_SS SENSOR_ENABLE SENSOR_GOOD DUMP_RELEASE /Sensor_Supply/Sensor_Recovery/SENSOR_DUMP /Sensor_Supply/Sensor_Recovery/SENSOR_INVERT /Sensor_Supply/Sensor_Recovery/SENSOR_BLEED'),
        ('supply','3V3_SERIES 5V_VCC C175_RETURN 5V_SUP_BIAS'),
        ('switch','GPS_EN OIL_ON'),('backup','GPS_VIN /GPS/GPS_STORE /GPS/VBACKUP GPS_CHARGE_3V6'),
        ('feedback','5V_FB_TRIM 3V3_COMP /Power_3V3/3V3_COMP_ZERO 3V3_RT RUN_DIV INPUT_MON CARD_MON')):
        for n in nets.split():
            default.remove(n)
            groups[n]=fn
    if uv:
        for net,kind in (('ISO_SENSE','feedback'),('ISO_TRIM','feedback'),
                         ('ISO_DELAY','switch'),('ISO_OK','switch')):
            name='/Power_3V3/'+net
            default.remove(name)
            groups[name]=kind
    if dual:
        assert uv
        for name,kind in (('ISO_PERMIT','switch'),('/Power_5V/UV_TAP','feedback'),('/Power_5V/UV_LEG','feedback')):
            default.remove(name)
            groups[name]=kind
    assert not default,default
    original={r['net'] for r in read('review/cam-returns.csv')}
    original.update('OIL_OVP OIL_DVDT PORT_FAULT_N PROTECTED_12V REV_BLOCKED_12V FUSED_12V 3V3_ISO_ENABLE 3V3_ENABLE 3V3_ISO_IN 3V3_VIN GPS_5V_IN 5V_SOURCE'.split())
    selected=original|{n for n,fn in groups.items() if fn in
        ('SPI','CAN','CAN logic','clock','GNSS logic','serial','interrupt','USB','RF',
         'card control','SD','switch','RS485','feedback','display control')}
    selected.update('3V3_SERIES 5V_VCC C175_RETURN 5V_SUP_BIAS GPS_CHARGE_3V6 GPS_VIN'.split())
    return groups,selected

def pieces(g):
    if g.geom_type=='LineString':
        if g.length>1e-6:yield g
    elif hasattr(g,'geoms'):
        for x in g.geoms:yield from pieces(x)

def clearance(b):
    # Match the original local antipad allowlist, including 5 µm polygonisation.
    openings=defaultdict(list)
    for via in b['v']:
        n=via['n']
        c=.60 if n in ('REV_BLOCKED_12V','FUSED_12V') else .25 if n in ('5V_SW','5V_BST','PROTECTED_12V') else .20
        openings[n].append(sh.Point(via['xy']).buffer(via['w']/2+c+.005,quad_segs=64))
    for pad in b['p']:
        if max(pad['drill'])>0:
            openings[pad['n']].extend(sh.Polygon(p).buffer(.205) for p in pad['poly'] if len(p)>=3)
    return {n:sh.union_all(holes) for n,holes in openings.items()}

def copper(folder):
    g=[sh.from_wkb((folder/f'ground-{i}.wkb').read_bytes()) for i in range(6)]
    for p in g:sh.prepare(p)
    return g

def study(b,g,*,uv=False,dual=False):
    local=clearance(b)
    group,selected=codes(b,uv=uv,dual=dual)
    netlist=defaultdict(list)
    usb=[]
    runs=[]
    gaps=[]
    outside=[]
    for i,t in enumerate(b['t']):
        n,l=t['n'],t['l']
        s=sh.LineString((t['a'],t['b']))
        near=1 if l<3 else 4
        far=5-near
        assert l in (0,2,3,5) and s.length>0
        cut=[] if g[near].covers(s) else list(pieces(s.difference(g[near])))
        absent=sum((p.length for p in cut),0.)
        both=sum((p.difference(g[far]).length for p in cut),0.)
        by_hole=local.get(n,sh.GeometryCollection())
        runs.append(dict(id=i,net=n,function=group[n],selected=int(n in selected),layer=F[l],
                         x0=t['a'][0],y0=t['a'][1],x1=t['b'][0],y1=t['b'][1],width_mm=t['w'],
                         adjacent=F[near],deeper=F[far],mm=s.length,gap_mm=absent,both_gap_mm=both,cuts=len(cut)))
        if n.startswith('USB_D'):
            launches=sh.union_all([sh.Point(v['xy']).buffer(.60) for v in b['v'] if v['n']==n])
            for ref in ([4,2] if l==3 else [near]):
                missing=s.difference(g[ref])
                d=[s.interpolate(f,normalized=True).distance(g[l])-t['w']/2 for f in (.25,.50,.75)]
                usb.append(dict(id=i,net=n,layer=F[l],reference=F[ref],width_mm=t['w'],mm=s.length,
                                off_ground_mm=missing.length,nonlaunch_mm=missing.difference(launches).length,
                                pour_25_mm=d[0],pour_50_mm=d[1],pour_75_mm=d[2]))
        for p in cut:
            x,y=p.coords[0]
            u,v=p.coords[-1]
            samples=sh.line_interpolate_point(p,np.linspace(.05,.95,max(3,1+math.ceil(p.length/.05))),normalized=True)
            dist=sh.distance(samples,g[near])
            pt=samples[dist.argmax()]
            remainder=p.difference(by_hole)
            unknown=remainder.length
            cls='local antipad'
            if n=='DISPLAY_EFUSE_RTN':cls='isolated display return'
            elif unknown>1e-6:
                cls='outside'
                outside.append((i,n,round(unknown,6),p.wkt))
            gaps.append(dict(id=i,net=n,selected=int(n in selected),layer=F[l],x0=x,y0=y,x1=u,y1=v,
                             length_mm=p.length,section_x=pt.x,section_y=pt.y,lateral_mm=float(dist.max()),
                             secondary=int(g[far].covers(pt)),width_mm=t['w'],dx=(y-v)/p.length,dy=(u-x)/p.length,
                             disposition=cls,nonlocal_mm=unknown))
            netlist[n,l].append(p)
    joined=[(p.length,n,F[l]) for (n,l),z in netlist.items() for p in pieces(sh.line_merge(sh.union_all(z)))]
    print(len(runs),'tracks',len(gaps),'gaps',len([r for r in runs if r['selected']]),'selected',
          sum(r['selected'] for r in gaps),'selected gaps',max(joined),'selected',max(r for r in joined if r[1] in selected))
    print('outside own antipad',len(outside),Counter(r[1] for r in outside))
    for r in outside[:6]:print(r)
    print('max clock',max(r for r in joined if r[1]=='CAN2_SCK'),'USB',max(r['nonlaunch_mm'] for r in usb))
    gaps.sort(key=lambda r:-r['length_mm'])
    return runs,gaps,usb,joined,outside

def stitches(b,g,*,expected_stitches=356):
    # A candidate stitch must actually bridge the reference foils in the Gerber.
    stitches=[v for v in b['v'] if v['n']=='GND']
    both=[]
    for v in stitches:
        ann=sh.Point(v['xy']).buffer(v['w']/2)
        if all(ann.intersection(g[l]).area>.10 for l in (1,4)):both.append(v['xy'])
    assert len(stitches)==len(both)==expected_stitches
    for xy in both:
        circumference=sh.Point(xy).buffer(.23,quad_segs=64).exterior
        assert all(g[l].covers(circumference) for l in (1,4)),xy
    print(len(both),'verified of',len(stitches),'stitches')
    pairs=[]
    for v in b['v']:
        if v['n']=='GND':continue
        xy=v['xy']
        distance,near=min((math.dist(xy,a),a) for a in both)
        pairs.append(dict(net=v['n'],x=xy[0],y=xy[1],stitch_x=near[0],stitch_y=near[1],centers_mm=distance))
    for prefix in ('USB_D','SD_','CAN2_SCK'):
        d=[r['centers_mm'] for r in pairs if r['net'].startswith(prefix)]
        print(prefix,len(d),'max stitch',max(d))
    for prefix,quantity,worst in [('USB_D',13,1.82),('SD_',44,3.67),('CAN2_SCK',2,1.151)]:
        matches=[r for r in pairs if r['net'].startswith(prefix)]
        assert len(matches)==quantity and max(r['centers_mm'] for r in matches)<=worst,prefix
    return pairs

def profiles(g,gaps,path):
    with path.open('w') as f:
        for k,row in enumerate(gaps):
            x,y,dx,dy=[row[q] for q in ('section_x','section_y','dx','dy')]
            line=sh.LineString([(x-3.4*dx,y-3.4*dy),(x+3.4*dx,y+3.4*dy)])
            def project(pt):return round(line.project(sh.Point(pt))-3.4,7)
            print(k,F.index(row['layer']),row['width_mm'],file=f)
            for foil in g:
                spans=[sorted((project(p.coords[0]),project(p.coords[-1]))) for p in pieces(line.intersection(foil))]
                print(len(spans),*(x for pair in spans for x in pair),file=f)

def scrutiny(b,runs,gaps,usb,joined,outside,*,expected_selected=1964,uv_gaps=None,dual=False):
    # Keep the E9.13 selection and clearances unchanged. Additional
    # classifications below only explain newly inventoried slow nets.
    critical=[r for r in gaps if r['selected']]
    new={'/Power_3V3/'+k for k in ('ISO_OK','ISO_SENSE','ISO_DELAY','ISO_TRIM')} if uv_gaps is not None else set()
    if dual:
        assert uv_gaps is not None
        new.update(('ISO_PERMIT','/Power_5V/UV_TAP','/Power_5V/UV_LEG'))
    assert new<={r['net'] for r in runs if r['selected']}
    assert len({r['net'] for r in runs})==262+len(new)
    assert len({r['net'] for r in runs if r['selected']})==151+len(new)
    assert sum(r['selected'] for r in runs)==expected_selected and len(critical)==(653 if uv_gaps is None else uv_gaps),(len(critical),sum(r['selected'] for r in runs))
    assert all(r['disposition']=='local antipad' or r['net']=='DISPLAY_EFUSE_RTN'
               for r in critical)
    assert not any(r['nonlocal_mm']>1e-6 for r in critical if r['net']!='DISPLAY_EFUSE_RTN')
    assert max(joined)[0]<5. and max(t[0] for t in joined if t[1]=='CAN2_SCK')<.5
    direct=[r for r in usb if r['reference']!='In2']
    secondary=[r for r in usb if r['reference']=='In2']
    assert len(direct)==103 and len(secondary)==8
    assert all(r['nonlaunch_mm']<1e-6 for r in direct)
    # L3 is farther than the solid L5 primary return for L4. Keep all its gaps.
    limits=(sum(r['nonlaunch_mm'] for r in secondary),max(r['nonlaunch_mm'] for r in secondary))
    assert limits[0]<1e-6 and limits[1]<1e-6
    text=(E/'cad/GR86_Rev1.kicad_dru').read_text()
    def nets(rule,spacing):
        start=text.index('(rule "'+rule+'"')
        a=text[start:text.index('(constraint clearance (min '+spacing+'mm)))',start)]
        x,y=[set(re.findall(prefix+r"\.NetName == '([^']+)'",a)) for prefix in ('A','B')]
        assert x==y
        return x
    high=nets('Protected automotive voltage clearance','0.25')
    raw=nets('Raw vehicle transient clearance','0.6')
    assert len(high)==18 and len(raw)==8
    def reserve(n):
        return .005+(.6 if n in raw else .25 if n in high else .20)
    expanded=defaultdict(list)
    for v in b['v']:
        n=v['n']
        expanded[n].append(sh.Point(v['xy']).buffer(v['w']/2+reserve(n),quad_segs=64))
    for t in b['p']:
        if max(t['drill'])>0:
            n=t['n']
            expanded[n].extend(sh.Polygon(p).buffer(reserve(n)) for p in t['poly'] if len(p)>2)
    broad={n:sh.union_all(v) for n,v in expanded.items()}
    isolated={(z['l'],z['n']):sh.union_all([sh.Polygon(p).buffer(0) for p in z['poly']]).buffer(.205)
              for z in b['z'] if z['n'] in ('DISPLAY_EFUSE_RTN','OIL_EFUSE_RTN') and z['l'] in (1,4)}
    assert len(isolated)==3
    excess=[]
    for r in gaps:
        r.update(inventory='own pin or via',beyond_clearance_mm=0.)
        if r['disposition']=='local antipad':continue
        n=r['net']
        line=sh.LineString([(r['x0'],r['y0']),(r['x1'],r['y1'])])
        remainder=line.difference(broad.get(n,sh.GeometryCollection()))
        r['beyond_clearance_mm']=remainder.length
        if remainder.length<=1e-6:
            r['inventory']='actual high voltage antipad' if n in high|raw else 'own pin or via'
            continue
        layer=1 if r['layer'] in ('F.Cu','In2') else 4
        pocket=[net for (l,net),area in isolated.items() if layer==l and area.covers(remainder)]
        if pocket:
            r['inventory']='isolated reference '+pocket[0]
            continue
        # No waiver. Record even the sub-0.1 mm residual on slow power at
        # coalesced openings where minimum fill thickness matters.
        assert not r['selected']
        r['inventory']='excess at clearance edge'
        excess.append(r)
    assert Counter(r['net'] for r in excess)=={'DISPLAY_LIMITED':2,'DISPLAY_VIN_PROTECTED':1,'/GPS/GPS_STORE':1}
    assert max(r['beyond_clearance_mm'] for r in excess)<.085
    return dict(primary_USB_nonlaunch_mm=sum(r['nonlaunch_mm'] for r in direct),
                secondary_USB_nonlaunch_mm=round(limits[0],7),max_secondary_segment_mm=round(limits[1],7),
                selected=Counter(r['disposition'] for r in critical),
                all_inventory=Counter(r['inventory'] for r in gaps),
                unclassified_by_original_clearances=len(outside),
                longest_continuous_mm=round(max(joined)[0],7),
                longest_clock_mm=round(max(q[0] for q in joined if q[1]=='CAN2_SCK'),7))

def fields(work,selected,write,*,sink=check):
    # Fixed 2D dielectric experiment at the point of largest projection
    # miss for each selected segment. Secondary reference is reported
    # separately. This does not approximate an L3 power pour as ground.
    src=E.parent/'field6.cpp'
    solver=work/'section'
    subprocess.run(['g++','-std=c++17','-O3','-ffp-contract=off',src,'-o',solver],check=True)
    with (work/'profiles.txt').open('rb') as inp,(work/'fields.csv').open('wb') as out:
        res=subprocess.run([solver],stdin=inp,stdout=out,stderr=subprocess.PIPE,check=True)
    assert res.stderr.decode().splitlines()==[f'{i} plate pF/m 1305.01 theory 1305.01' for i in (1,2)]
    with (work/'fields.csv').open() as f:rows=list(csv.DictReader(f))
    expected=[(i,k) for i in range(len(selected)) for k in ((1,2) if i<10 else (1,))]
    for row,(i,k) in zip(rows,expected,strict=True):
        r=selected[i]
        assert all(math.isfinite(float(x)) for x in row.values())
        assert int(row['section'])==i and int(row['mesh_factor'])==k and int(row['layer'])==F.index(r['layer'])
        assert float(row['C_pF_m'])>0 and float(row['restored_pF_m'])>0
        assert abs(float(row['charge_residual']))<.001
        assert abs(sum(float(v) for key,v in row.items() if key.endswith('_fraction'))-1)<.001
        row.update(segment=r['id'],net=r['net'],gap_mm=r['length_mm'],disposition=r['disposition'])
    sink('si/fields-HOLD.csv',rows,write)
    return dict(kernel=sha(src.read_bytes()),profiles=sha((work/'profiles.txt').read_bytes()),
                plate_control_pF_m=1305.01,solutions=len(rows),coarse=len(selected),
                min_restored_ratio=min(float(r['ratio']) for r in rows),
                max_residual=max(abs(float(r['charge_residual'])) for r in rows),
                largest_refinement_delta=max(abs(float(rows[k]['ratio'])-float(rows[k+1]['ratio'])) for k in range(0,20,2)))

def main(work,write):
    b,_=authority(work)
    g=copper(work/'readback')
    runs,gaps,usb,joined,outside=study(b,g)
    links=stitches(b,g)
    audit=scrutiny(b,runs,gaps,usb,joined,outside)
    # The two reworked slow nets terminate at through-vias. Every part
    # of their centreline shadow outside its own antipad requires copper.
    audit['reset_return']={}
    for net,via,points in [('ESP_EN',(72.45,8.2),[(69.5,7.2),(70.5,8.2),(72.45,8.2),(73.55,9.3)]),
                          ('SUP_RESET_RAW',(72.6,10.625),[(72.6,10.625),(72.6,10.2),(71.7,9.3)])]:
        assert any(v['n']==net and tuple(v['xy'])==via for v in b['v'])
        for x,y in zip(points,points[1:]):
            assert any(t['n']==net and t['l']==5 and {tuple(t['a']),tuple(t['b'])}=={x,y} for t in b['t'])
        shadow=sh.LineString(points)
        opening=shadow.difference(g[4])
        assert opening.length>0 and sh.Point(via).buffer(.455,quad_segs=64).covers(opening)
        audit['reset_return'][net]={'path_mm':round(shadow.length,7),'own_antipad_mm':round(opening.length,7)}
    critical=[r for r in gaps if r['selected']]
    profiles(g,critical,work/'profiles.txt')
    audit['field']=fields(work,critical,write)
    check('si/return-audit-HOLD.json',audit,write)
    for key,rows in (('runs',runs),('gaps',gaps),('usb-return',usb),('return-stitches',links)):
        check(f'si/{key}-HOLD.csv',rows,write)

if __name__=='__main__':
    assert __debug__ and sys.argv[2:] in ([],['--write'])
    main(Path(sys.argv[1]).resolve(),len(sys.argv)>2)

"""Projection checks at the two antennas. Does not predict RF performance."""
import sys
import json
from pathlib import Path
import shapely as sh
from plotted import authority,E,check,F
from views import outline

def area(q):
    return sh.union_all([sh.Polygon(seq).buffer(0) for seq in q if len(seq)>2])

def metal(t):
    return sh.LineString([t['a'],t['b']]).buffer(t['w']/2,quad_segs=48)

def solid(sheets,line):
    assert all(p.covers(line) for p in sheets)
    return min(line.distance(p.boundary)for p in sheets)

def main(work,write):
    b,ident=authority(work)
    radio=sh.box(88.254766,-1,109.254766,47)
    board=sh.Polygon(outline((E/'cad/GR86_Rev1.kicad_pcb').read_text()))
    assert board.is_valid and board.intersection(radio).area==0
    assert abs(board.boundary.intersection(radio).length-48.)<1.e-7
    patch=sh.box(47.7,0,61.3,17.4)
    areas=[z for z in b['z'] if z['name']=='GPS_PATCH_CLEAN_GROUND']
    assert len(areas)==5 and {z['l']for z in areas}=={0,1,2,4,5}
    assert all(z['keep'] and area(z['poly']).equals(patch) for z in areas)
    fields={r:area(g['court'])for r,g in b['fp'].items()}
    assert {r for r,g in fields.items() if g.intersection(radio).area>0}=={'U201'}
    assert {r for r,g in fields.items() if g.intersects(patch)}=={'U401'}
    # Independent of whether pcbnew serialized a footprint exclusion.
    foils={l:sh.union_all([area(z['fill']) for z in b['z'] if z['l']==l and z['n']=='GND'])for l in range(6)}
    via=[sh.Point(t['xy']).buffer(t['w']/2,quad_segs=48)for t in b['v']]
    pad=[area(q['poly'])for q in b['p']]
    width=[metal(t)for t in b['t']]
    d={name:min(k.distance(radio)for k in values if not k.is_empty)
       for name,values in (('traces',width),('vias',via),('pads',pad),
                           ('zones',[area(z['fill'])for z in b['z'] if z['fill']]))}
    assert min(d.values())>=.25 and not any(p.intersects(patch) for p in via)
    # The PA1616D locator relief and north edge account for both holes.
    center,=[p for p in b['p'] if p['ref']=='U401' and not p['num']]
    assert center['drill']==[1.2,1.2] and center['xy']==[54.5,8.55]
    holes=patch.difference(foils[1])
    assert holes.equals(patch.difference(foils[4]))
    assert len(sh.get_parts(holes))==2 and holes.area<3.93
    assert all(q.covers(sh.Point(center['xy'])) or q.bounds[3]<.251 for q in sh.get_parts(holes))
    rows=[]
    for n in sorted(set(t['n'] for t in b['t'])):
        hit=[(t['l'],p.intersection(patch)) for t,p in zip(b['t'],width,strict=True)
             if t['n']==n and p.intersects(patch)]
        if not hit:continue
        assert {l for l,p in hit}=={3}
        copper=sh.union_all([p for l,p in hit])
        gap=solid([foils[1],foils[4]],copper)
        assert gap>.30
        # Pull ground from beneath the route to prove the detector
        # needs a covering shield, not simply the right zone name.
        try:solid([foils[1].difference(copper),foils[4]],copper)
        except AssertionError:pass
        else:raise AssertionError('missing ground ignored')
        leftover=copper.difference(foils[2])
        if n=='STATUS_LED':assert leftover.area<.020
        else:assert leftover.is_empty
        rows.append(dict(net=n,layer=F[3],area_mm2=copper.area,outer_shields_min_mm=gap,
                        adjacent_above_uncovered_mm2=leftover.area,locator_bore_gap_mm=copper.distance(
                            sh.Point(center['xy']))-.6,status='HOLD'))
    assert {r['net']for r in rows}=={'CAN1_STB','STATUS_LED','USB_DP','USB_DM','USB_VBUS_VALID'}
    check('si/antenna-paths-HOLD.csv',rows,write)
    check('si/antenna-HOLD.json',dict(**ident,esp_radio_clearance_mm=d,edge_aligned_mm=48,
            GNSS_mm2=patch.area,outer_shield_holes_mm2=holes.area,holes=[list(a.bounds)for a in sh.get_parts(holes)],
            status='HOLD'),write)
    print('Radio projection',d,'GNSS inner traces',len(rows),'shields',min(r['outer_shields_min_mm']for r in rows))

if __name__=='__main__':
    assert __debug__ and sys.argv[2:] in ([],['--write'])
    main(Path(sys.argv[1]).resolve(),len(sys.argv)==3)

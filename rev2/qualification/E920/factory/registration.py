"""Conditional print-to-mask and copper stresses on both plotted layers.

All geometry is measured in millimetres. An inward offset by error radius r
bounds the points guaranteed to remain in that shape under any translation
of length <=r, and under any edge loss inside that same budget. Intersect
the three eroded shapes. This is a common area, not a transfer efficiency.
"""
from collections import defaultdict
import json
import math
import shapely as sh
import resistor_fit


METRICS=('nominal_exposed_fraction','common_print_fraction','adverse_print_fraction',
         'other_opening_mm','other_net_mm','nearest_uncapped_bore_mm')
EXPOSED='wide_drill_xy_d_mm'
COLUMNS=METRICS+(EXPOSED,)
WIDE=.056+.065+math.hypot(.075,.075)


def bounded(cut,mask,copper,print_cost,mask_cost,copper_cost):
    def inward(geometry,r):
        return geometry.buffer(-r,quad_segs=24) if r else geometry
    shape=inward(cut,print_cost).intersection(inward(mask,mask_cost))
    return shape.intersection(inward(copper,copper_cost)).area/cut.area


def physical(root):
    plan={(r['x_mm'],r['y_mm']):r['process'] for r in json.loads((root/'vias-report.json').read_bytes())}
    bores=[]
    for x,y,d,_,_ in json.loads((root/'vias.json').read_bytes()):
        if plan.get((x/1e6,y/1e6))!='fill and cap':
            bores.append((sh.Point(x/1e6,-y/1e6),d/2e6))
    return bores


def site(shape,mask,m_tree,metal,trace_tree,bores,holes,gcm=None,resistor=None):
    center=shape.centroid
    centers=m_tree.query(center,predicate='covered_by')
    assert len(centers)==1,"cut center outside opening"
    m=centers[0]
    nets={metal[i][0] for i in trace_tree.query(center,predicate='covered_by')}
    assert len(nets)==1,"cut center outside copper"
    net=nets.pop()
    touching=trace_tree.query(shape,predicate='intersects')
    assert all(metal[i][0]==net for i in touching),"other net under nominal cut"
    # Clip faraway planes to keep local computations bounded. 0.15 mm
    # exceeds every inward allowance on copper by more than 0.09 mm.
    local=sh.box(*shape.buffer(.15).bounds)
    copper=sh.union_all([metal[i][1].intersection(local) for i in trace_tree.query(local,predicate='intersects')
                         if metal[i][0]==net])
    # Cap reported lower bounds at 0.301 mm for distant features.
    other_mask=min([.301]+[shape.distance(mask[i]) for i in
                           m_tree.query(shape,predicate='dwithin',distance=.301) if i!=m])
    foreign=min([.301]+[shape.distance(metal[i][1]) for i in
                        trace_tree.query(shape,predicate='dwithin',distance=.301) if metal[i][0]!=net])
    uncapped=min([.301]+[shape.distance(bores[i][0])-bores[i][1] for i in
                         holes.query(shape,predicate='dwithin',distance=.601)])
    if resistor:
        resistor_fit.witness(shape,mask[m],copper,*resistor)
    if gcm:
        from gcm21 import witness
        witness(shape,mask[m],copper,*gcm)
    nominal=bounded(shape,mask[m],copper,0,0,0)
    # 25 um print placement + 3 edge, 20 um mask + 4 edge, 5 um Cu.
    # Separately 50 um placement + 5 edge on both and 50 um etch.
    # Include a further 1 um on every radius for numerical polygons.
    common=bounded(shape,mask[m],copper,.029,.025,.006)
    adverse=bounded(shape,mask[m],copper,.056,.056,.051)
    assert 0<adverse<=common<=nominal<=1.00000001
    return nominal,common,adverse,other_mask,foreign,uncapped


def registration(root,side,mask,m_tree,metal,trace_tree,cuts,key):
    bores=physical(root)
    assert max(r for _,r in bores)<=.300
    holes=sh.STRtree([p for p,_ in bores])
    rows=defaultdict(list)
    wide=defaultdict(set)
    pair=sorted((g.centroid.x,g.centroid.y)for s,g in cuts["C134"] if s=="B")
    assert len(pair)==2
    mid=tuple((i+j)/2 for i,j in zip(*pair,strict=True))
    for ref,entries in sorted(cuts.items()):
        resistor=None
        if ref in resistor_fit.FITTED and any(s==side for s,g in entries):
            centers=[g.centroid for s,g in entries if s==side]
            assert len(centers)==2
            resistor=(ref,(sum(p.x for p in centers)/2,sum(p.y for p in centers)/2))
        for shape in {key(s,g):g for s,g in entries if s==side}.values():
            for i in holes.query(shape,predicate='dwithin',distance=.601):
                p,r=bores[i]
                if math.floor((shape.distance(p)-r)*1e6+1e-8)/1e6<=WIDE:
                    # Back to board coordinates (Y downward), diameter last.
                    wide[ref].add(f'{p.x:.6f}/{-p.y:.6f}/{2*r:.6f}')
            gcm=(mid,1 if shape.centroid.x>mid[0] else -1) if ref=="C134" else None
            rows[ref].append(site(shape,mask,m_tree,metal,trace_tree,bores,holes,gcm,resistor))
    if side=="B":
        assert len(rows["C134"])==2
        print("PASS C134 two conditional contact stripes 0.148 and 0.06875 mm² per terminal")
    assert sum(map(len,rows.values()))==dict(F=591,B=720)[side]
    # Downward round measured lower bounds. Use precision coarser than
    # the native 1 nm plot grid and preserve smaller adverse results.
    result={ref:dict(zip(METRICS,[math.floor(min(values)*1e6+1e-8)/1e6
                for values in zip(*entries,strict=True)],strict=True))for ref,entries in rows.items()}
    for ref,line in result.items():
        line[EXPOSED]=' '.join(sorted(wide[ref]))
        assert bool(line[EXPOSED])==(line['nearest_uncapped_bore_mm']<=WIDE)
    print('Common stencil area',side,[(k, min((line[k],ref) for ref,line in result.items())) for k in METRICS])
    return result


def controls():
    # A square gives exact common area. A nominally aligned gauge also
    # needs challenge cases with good centers and hazardous outer edges.
    s=sh.box(-.2,-.2,.2,.2)
    g=sh.box(-.15,-.15,.15,.15)
    bore=[(sh.Point(.45,0),.1)]
    def measure(ms,cu,cut=s):
        return site(cut,ms,sh.STRtree(ms),cu,sh.STRtree([a for _,a in cu]),
                    bore,sh.STRtree([p for p,_ in bore]))
    a=measure([s],[('A',s)])
    assert all(abs(x-y)<1e-10 for x,y in zip(a,
             (1,((.4-.058)/.4)**2,((.4-.112)/.4)**2,.301,.301,.15),strict=True))
    assert .119<a[-1]<WIDE
    assert measure([g],[('A',s)])[0]<.57
    assert measure([s],[('A',g)])[0]<.57
    foreign=sh.box(.12,.10,.23,.20)
    attempts=[([], [('A',s)],s,'cut center outside opening'),
              ([s,g],[('A',s)],s,'cut center outside opening'),
              ([s],[],s,'cut center outside copper'),
              ([s],[('A',g),('B',s)],s,'cut center outside copper'),
              ([s],[('A',g),('B',foreign)],s,'other net under nominal cut')]
    for ms,cu,cut,why in attempts:
        try:
            measure(ms,cu,cut)
        except AssertionError as exc:
            assert str(exc)==why
        else:
            raise AssertionError('accepted registration fault')
    print('PASS common-area square, offset drill, mask/copper clipping and five print refusals')

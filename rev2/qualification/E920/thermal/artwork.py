"""Analyze thermal land area and fingerprint native six-layer K9 extracted artwork."""
from pathlib import Path
import hashlib,json,os,shutil,sys
import numpy as np
import shapely as sh
from shapely.geometry import LineString,Point,box
from common import HERE,E,compare,require,sha
sys.path.insert(0,str(E/'design'))
import foil

SITES=('F1.3 F101.1 F101.2 F1101.1 F1101.2 D1111.1 D1111.2 D101.1 D101.2 '
       'Q101.2 Q1103.2 U121.31 U151.17 C162.1 C162.2 C131.1 C136.1 '
       'L121.1 L121.2 L151.1 L151.2 R165.1 R165.2 R184.1 R184.2 U1101.17 '
       'U405.1 U405.2 U405.5 U406.5 U406.1 U1404.1 U1404.2 '
       'Q1401.2 Q1401.3 Q1402.2 Q1402.3 R415.1 R415.2 R413.1 R413.2 R1409.1 R1409.2 '
       'C408.1 C408.2 C411.1 C411.2 C409.1 C409.2').split()


def signature(b):
    # Copper/heat geometry only. Normalize incidental extract ordering.
    def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'))
    fields={'fp':b['fp']}
    for name in ('v','p','z','t'):fields[name]=sorted(canonical(item)for item in b[name])
    return hashlib.sha256(canonical(fields).encode()).hexdigest()


def toolcheck():
    require(__debug__,'enable checks')
    require(sha(Path(sys.executable))=='4703a3d15898c0b5d81c3f939e93bdd8ca6116342093fb160ab1e01860dd7d8b',
            'CAM Python binary')
    require((sys.version_info[:3],np.__version__,sh.__version__,sh.geos_version_string)==
            ((3,13,5),'2.2.4','2.1.0','3.13.1'),'CAM numerical versions')
    require(sha(shutil.which(os.environ.get('CXX','g++'))) ==
            'dd91977c184e327710578363ad93ebb175c3a457b6236b874fd3911b7c055c65',
            'thermal PCG compiler')


def area(b):
    pads={}
    for p in b['p']:
        if not p['num']:continue
        pads.setdefault(p['ref']+'.'+p['num'],[]).append(p)
    require(all(k in pads for k in SITES),'thermal pad set')
    nets={pads[p][0]['n']for p in SITES}
    surfaces={(n,l):[]for n in nets for l in range(6)}
    for name,p in pads.items():
        for item in p:
            if item['n'] in nets:
                for layer in item['l']:
                    surfaces[item['n'],layer].append(foil.shape(item['poly']))
    for t in b['t']:
        if t['n']in nets:
            path=LineString([t['a'],t['b']]).buffer(t['w']/2,quad_segs=32)
            surfaces[t['n'],t['l']].append(path)
    for v in b['v']:
        if v['n']in nets:
            for layer in range(6):
                surfaces[v['n'],layer].append(Point(v['xy']).buffer(v['w']/2,quad_segs=32))
    for z in b['z']:
        if z['n'] in nets and not z['keep'] and z['fill']:
            surfaces[z['n'],z['l']].append(foil.shape(z['fill']))
    metals={n:sh.union_all(items)for n,items in surfaces.items()}
    for name in SITES:
        selected=pads[name]
        terminal=sh.union_all([foil.shape(p['poly'])for p in selected])
        n=selected[0]['n']
        cx,cy=terminal.centroid.coords[0]
        footprint=box(cx-4.,cy-4.,cx+4.,cy+4.)
        for layer in range(6):
            metal=metals[n,layer]
            plated=terminal.area if layer in selected[0]['l']else 0.
            local=sh.union_all([r for r in sh.get_parts(metal)if r.intersects(terminal)])if plated else sh.GeometryCollection()
            yield dict(site=name,net=n,layer=layer+1,pad_mm2=plated,
                 all_net_gross_mm2=metal.area,within5_mm2=metal.intersection(terminal.centroid.buffer(5,quad_segs=64)).area,
                 within10_mm2=metal.intersection(terminal.centroid.buffer(10,quad_segs=64)).area,
                 surface_connected_mm2=local.area,under_8x8_mm2=local.intersection(footprint).area)


def run(board,write=False):
    toolcheck()
    b=json.loads(board.read_bytes())
    compare('artwork-HOLD.csv',area(b),write)
    compare('geometry-HOLD.csv',[dict(pcb_sha256=sha(E/'cad/GR86_Rev1.kicad_pcb'),
             filled_K9_copper_sha256=signature(b),sites=len(b['fp']),landings=len(b['p']),
             traces=len(b['t']),vias=len(b['v']),zones=len(b['z']),solver='K9.0.9')],write)


if __name__=='__main__':
    run(Path(sys.argv[1]),sys.argv[2:]==['--write'])

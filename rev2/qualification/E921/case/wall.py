"""Replay guarded housing contacts with E9.21 filled foil, via and actual archived mask and ink."""
from pathlib import Path
import csv,hashlib,io,json,sys,tempfile,zipfile
import mask
from mask import film,stand,E,B
import spread,coupled,press,grid

def approved_inputs(geometry,plots):
    locks=json.loads((E/'checks/plated-HOLD.json').read_bytes())
    digest=lambda b:hashlib.sha256(b).hexdigest()
    assert digest(geometry.read_bytes())==locks['native_extract_sha256']
    assert digest((E/'cad/GR86_Rev1.kicad_pcb').read_bytes())==locks['pcb_sha256']
    assert (E/'case/supports-HOLD.csv').read_bytes()==(B/'case/supports-HOLD.csv').read_bytes()
    files=json.loads((E/'quote/readback-HOLD.json').read_bytes())['films']
    with zipfile.ZipFile(E/'quote/CAM-HOLD.zip') as z:
        assert set(z.namelist())==set(files) and len(z.namelist())==15
        for f,h in files.items():
            data=z.read(f)
            assert digest(data)==h and Path(f).name==f
            (plots/f).write_bytes(data)
    film.inputs=mask.identity
    film.E=grid.E=E
    b=film.substrate(geometry)
    return b


def run(geometry,d,write):
    b=approved_inputs(geometry,d)
    m=grid.foil_map(b,.5)
    void=dict(coupled.solid(b,d))
    layout=list(coupled.panels(m,void,'guaranteed',press.COLUMNS))
    rooms=list(spread.rooms(b))
    assert all(x['clear'] for x in rooms)
    assert len(rooms)==len(stand.read(B/'case/rooms-HOLD.csv'))
    solver=grid.compile_solver(d)
    # In addition to the two older duty profiles put 14 mW at each
    # changed resistor, an opposing-drive continuous stress. No credit
    # for replacing part of the existing distributed budget.
    orig=spread.profiles
    def stress():
        for label,watts in orig():
            for ref in ('R203','R1407'): watts[ref]=watts.get(ref,0)+.014
            yield label,watts
    spread.profiles=stress
    selected=[s for s in spread.SURFACES if s[0] in ('first','local','local_duct')]
    checks=[]
    summary=[]
    detail=[]
    for spec in selected:
        data=spread.solve(solver,b,m,layout,spec)
        q=data[-1]
        checks.append(q)
        assert q['max_residual_W']<1e-7 and q['balance_W']<1e-7 and q['reciprocity_K_W']<1e-6
        for r in spread.summarize(spec,data,[]):
            if r['U_K_W']!=35 or r['D_K_W'] not in (50,65,75) or r['wall_K_W'] not in (.50,.75,1.):continue
            summary.append(r)
            if spec[0]=='local_duct' and r['D_K_W']==65 and r['wall_K_W']==.50:
                for s in spread.observations(spec,data,.50):
                    if s['U_K_W']==35 and s['D_K_W']==65:detail.append(s)
            print(r['model'],r['D_K_W'],r['wall_K_W'],r['compatible'],r['limiting'],round(r['spare_K'],5),flush=True)
    assert len(detail)==14 and len(summary)==27
    for tag,rows in [('wall',summary),('paths',detail),('balance',checks),('fit',rooms)]:
        stand.write(d,tag,rows)
        fn=stand.name(tag).name
        path=E/'case'/fn
        if write:path.write_bytes((d/fn).read_bytes())
        assert path.read_bytes()==(d/fn).read_bytes()
    print('HOLD',len(rooms),'projections. Physical insulation, air, joint, load and mounting impedance unknown.')

if __name__=='__main__':
    assert __debug__ and len(sys.argv)>=2
    with tempfile.TemporaryDirectory() as d:run(Path(sys.argv[1]),Path(d),'--write' in sys.argv)

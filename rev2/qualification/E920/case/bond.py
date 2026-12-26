"""Extra backside bonds on the optional shells, keeping every board interface fixed."""
from pathlib import Path
import sys
import tempfile

from shapely import union_all
from shapely.geometry import box

import spread
import exchange
from stand import inputs, write, require

# XY in mm. Adhesive footprints face outwards. Their complete projection
# lies on the previous sheet. No new electrical or mechanical contact
# to the PCB. Rear projected land at (3,29.5) stays clear of the tool cut.
STRIPS = {
    'F': ((33.,-5.,42.,12.), (43.,20.,48.,39.), (66.,20.,72.,29.)),
    'B': ((14.,1.,25.,12.), (2.,29.,15.,35.), (43.,20.,48.,39.)),
}
SETS = (
    ('pads',3.,120.,5000.,3.,'sheet',10.),
    ('pads_hi',6.,166.,5000.,3.,'sheet',10.),
    ('pads_bond',3.,120.,20000.,3.,'sheet',10.),
    ('pads_duct',3.,120.,5000.,15.,'sheet',15.),
    ('pads_force',3.,120.,5000.,20.,'sheet',20.),
)
FRACTIONS=(0.,.25,.30,.50,.70,.75,1.)


def lands(key,side):
    require(key in {q[0] for q in SETS},'outer land set')
    prior=spread.outside('local',side)
    expanded=union_all([prior,*[box(*row)for row in STRIPS[side]]])
    require(expanded.covers(prior) and spread.outline(side).covers(expanded)
            and expanded.area-prior.area=={'F':302.,'B':294.}[side],
            'added exterior lands')
    return expanded


def run(source,directory,dest):
    inputs()
    b=spread.substrate(source)
    m=spread.grid.foil_map(b,.5)
    void=dict(spread.coupled.solid(b,directory))
    layout=list(spread.coupled.panels(m,void,'guaranteed',spread.press.COLUMNS))
    checks=[]
    frontier=[]
    detailed=[]
    raw=[]
    with tempfile.TemporaryDirectory() as temp:
        solver=spread.grid.compile_solver(Path(temp))
        for spec in SETS:
            data=spread.solve(solver,b,m,layout,spec,lands)
            checks.append(data[-1])
            for q in spread.summarize(spec,data,[]):
                frontier.append(q)
                if (q['U_K_W'],q['D_K_W'],q['wall_K_W'])==(35.,65.,.5):
                    print(spec[0],q['limiting'],q['spare_K'],q['spare_U121_K_W'],flush=True)
            chosen={}
            for q in spread.observations(spec,data,.5):
                if (q['U_K_W'],q['D_K_W'])==(35.,65.):
                    chosen[q['fraction'],q['profile']]=q
                    detailed.append(dict(model=spec[0],wall_K_W=.50,**q))
            require(len(chosen)==14,'path coverage')
            # Independent contact redistribution for the forced-air
            # projection with the same external wall and source split.
            if spec[0]=='pads_duct':
                for f in FRACTIONS:
                    for r in exchange.direct(solver,b,m,layout,spec,f,.5,35.,65.,lands):
                        prior=chosen[f,r['profile']]
                        raw.append(dict(**r,**{'delta_'+k:r[k]-prior[k]for k in
                            ('spare_K','D1111_lead_C','U201_land_C','wall_C','U121_spare_K_W')}))
    write(dest,'bond-check',checks)
    write(dest,'bond',frontier)
    write(dest,'bond-paths',detailed)
    write(dest,'bond-direct',raw)


if __name__=='__main__':run(*map(Path,sys.argv[1:]))

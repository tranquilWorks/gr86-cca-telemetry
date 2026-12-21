"""Finite case sink and extra contacts. Validate the plate rank-one update."""
import json,sys,tempfile
from itertools import product
from pathlib import Path
import numpy as np
import artwork,grid,chassis,lid,extension
from common import HERE,require,read,compare

BASE=2.
RESISTANCE=(.5,1.,1.5,2.,2.5,3.)
SETTINGS=tuple(product((2,3,4,6),(2500.,3000.)))+((2,1500.),(6,1500.))


def adjust(model,r):
    # Use linearity only after each contact and air boundary is assembled.
    # Add a rank-one shunt at the common sink, then apply both package
    # contacts. The plate response to its own injection is row 5.
    m=model['temps']
    correction=1./r-1./BASE
    d=1.+correction*m[5,-1]
    require(0.<m[5,-1]<BASE and d>0.,'finite plate')
    revised=m-(correction/d*m[:,-1])[:,None]*m[5]
    require(np.all(revised>=-1.e-8),'passive map')
    return dict(model,temps=revised)


def run(board,update):
    artwork.toolcheck()
    b=json.loads(board.read_bytes())
    require(artwork.signature(b)==read(HERE/'geometry-HOLD.csv')[0]['filled_K9_copper_sha256'],
            'finite plate native copper')
    base=list(chassis.placement(b))
    compare('contacts-HOLD.csv',base)
    add=list(extension.more(b,base))
    compare('extra-contact-HOLD.csv',add)
    output=[]
    with tempfile.TemporaryDirectory()as temp:
        geometry=grid.foil_map(b,.5)
        solver=grid.compile_solver(Path(temp))
        for count,g in SETTINGS:
            def solve(r):
                m={}
                require(not list(chassis.assess(solver,b,geometry,base+add[:count],10.,g,r,[],[],m)),
                        'direct plate response')
                return m
            model=solve(BASE)
            check=.5 if count in (2,6)else 3.
            actual=solve(check)
            error=np.max(np.abs(actual['temps']-adjust(model,check)['temps']))
            require(error<1.e-6,'plate basis mismatch')
            for r in RESISTANCE:
                rows=list(lid.cases(adjust(model,r),10.,g,r))
                require(len(rows)==784,'film trajectories')
                for u,d in ((35.,35.),(35.,50.),(35.,75.),(35.,100.),(100.,500.)):
                    hot=[q for q in rows if q['U_K_W']==u and q['D_K_W']==d and q['voltage_V']==1.15]
                    require(len(hot)==14,'hot sides')
                    low=min(hot,key=lambda t:t['spare_K'])
                    top=max(q['plate_C']for q in hot)
                    spared=min(q['U121_spare_K_W']for q in hot)
                    plate=(top-60.)/r
                    output.append(dict(extra=count,pads=len(base)+count,film=10.,interface=g,
                        plate_K_W=r,direct_check_K_W=check,direct_error_K=error,U_can_K_W=u,D_case_K_W=d,
                        tested=14,conditional=sum(q['conditional']for q in hot),governing=low['lowest'],
                        least_spare_K=low['spare_K'],U121_spare_K_W=spared,
                        case_C=top,case_W=plate,case_share=plate/sum(model['power']['screen'].values()),
                        U_pad_C=max(t['U_pad_C']for t in hot),lead_C=max(t['D_lead_C']for t in hot),
                        fuse_C=max(t['fuse_pad_C']for t in hot),status='HOLD'))
                    if r==1. and u==35. and d==50.:
                        print(count,g,sum(t['conditional']for t in hot),low['lowest'],low['spare_K'],spared,flush=True)
    compare('transfer-HOLD.csv',output,update)

if __name__=='__main__':run(Path(sys.argv[1]),'--write'in sys.argv)

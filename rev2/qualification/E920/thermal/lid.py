"""Shared lid sensitivity. Differential heat transfer from two packages."""
import json,sys,tempfile
from pathlib import Path
import numpy as np
from shapely.geometry import box
from common import require,compare
from budget import LIMITS
import grid,chassis


def window(b):
    # Keep this dielectric pad away from both exposed diode terminations.
    # Physical creepage, compression, mold shape and retention still open.
    x,y=b['fp']['D1111']['xy']
    spot=box(x-1.,y-2.,x+1.,y+2.)
    pins=[grid.foil.shape(p['poly'])for p in b['p']if p['ref']=='D1111']
    require(len(pins)==2 and grid.foil.shape(b['fp']['D1111']['court']).contains(spot),
            'diode lid projection')
    nearest=min(spot.distance(t)for t in pins)
    require(nearest>1.,'lead projection')
    return dict(x=x,y=y,width_mm=2.,height_mm=4.,area_mm2=spot.area,
        nominal_lead_clearance_mm=nearest,minimum_case_height_mm=2.01,
        maximum_case_height_mm=2.62,verified='no')


def cases(m,film,interface,plate):
    # Independent unit heat responses for anode, cathode, U201 land and
    # the common plate. Reciprocal differential 2-port. Assume no thermal
    # credit for spreading or conduction inside the lid beyond this path.
    data=m['temps']
    d1,d2=m['diodes']
    pins=m['pins']
    device=pins['U201']
    def observe(field,point):
        return float(field[point[0]]@point[1])-field[-1]
    for fraction in (0.,.25,.30,.50,.70,.75,1.):
        b1=data[4]-data[5]
        chip=fraction*data[2]+(1.-fraction)*data[3]
        b2=chip-data[5]
        diode=lambda f:fraction*observe(f,d1)+(1.-fraction)*observe(f,d2)
        r11=observe(b1,device)
        r22=diode(b2)
        mutual=observe(b2,device)
        error=abs(diode(b1)-mutual)
        require(error<1.e-6 and r11>0 and r22>0 and r11*r22>mutual**2,
                'cross heat reciprocity')
        for i,label in enumerate(('fitted','screen')):
            p=m['power'][label]
            for vf in (.72,.8,.985,1.15):
                loss=p['D1111']+.75*(vf-1.15)
                original=data[i]+chip*loss
                g1,g2=observe(original,device),diode(original)
                require(g1>0 and g2>0,'hot package')
                for ru in (35.,100.):
                    for rd in (35.,50.,75.,100.,150.,250.,500.):
                        a=r11+ru
                        d=r22+rd
                        determinant=a*d-mutual**2
                        u=(g1*d-g2*mutual)/determinant
                        k=(g2*a-g1*mutual)/determinant
                        require(0<u and 0<k,'passive lift')
                        # Vector recomposition only at the probe locations
                        # plus the plate. No package-to-ground short credit.
                        spare={}
                        for ref,(limit,theta,_)in LIMITS.items():
                            ii=pins[ref][0]
                            hot=float((original[ii]-b1[ii]*u-b2[ii]*k).max())
                            spare[ref]=limit-60.-hot-theta*p.get(ref,0.)
                        plateC=60.+original[-1]-b1[-1]*u-b2[-1]*k
                        limiting=min(spare,key=spare.get)
                        junction=25.+spare['D1111']-10.*loss
                        budget=43.4-(65.-spare['U121'])/p['U121']
                        compatible=(u<=p['U201']and k<=.75*vf)
                        within=compatible and min(budget,junction,spare[limiting])>=0.
                        yield dict(profile=label,film=film,interface_W_m2K=interface,
                            plate_K_W=plate,cathode_fraction=fraction,voltage_V=vf,display_A=.75,
                            native_U_K_W=r11,native_D_K_W=r22,mutual_K_W=mutual,reciprocity=error,
                            U_gap_K=g1,D_gap_K=g2,U_K_W=ru,D_K_W=rd,U_to_plate_W=u,D_to_plate_W=k,
                            U_source_W=p['U201'],D_source_W=loss,plate_C=plateC,
                            U_pad_C=85.-spare['U201'],D_lead_C=100.-spare['D1111'],
                            U121_spare_K_W=budget,D_junction_spare_K=junction,
                            fuse_pad_C=105.-spare['F1101'],lowest=limiting,
                            spare_K=spare[limiting],ambient_limit_C=60.+spare[limiting],
                            conservative_path=compatible,conditional=within,decision='HOLD')


def run(board,update):
    b=json.loads(board.read_bytes())
    layout=list(chassis.placement(b))
    compare('contacts-HOLD.csv',layout)
    compare('canopy-HOLD.csv',[chassis.canopy(b)])
    compare('window-HOLD.csv',[window(b)],update)
    rows=[]
    with tempfile.TemporaryDirectory()as folder:
        solver=grid.compile_solver(Path(folder))
        m=grid.foil_map(b,.5)
        for h in (10.,20.,35.,60.):
            for interface,plate in ((3000.,2.),(5000.,1.)):
                model={}
                require(not list(chassis.assess(solver,b,m,layout,h,interface,plate,[],[],model)),
                        'heat matrix')
                tested=list(cases(model,h,interface,plate))
                rows.extend(tested)
                print('lid',h,plate,sum(r['conditional']for r in tested),len(tested),flush=True)
    compare('lid-HOLD.csv',rows,update)


if __name__=='__main__':run(Path(sys.argv[1]),'--write'in sys.argv)

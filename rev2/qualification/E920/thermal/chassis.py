"""Insulated contact placement and finite chassis impedance on the native board."""
import json
from pathlib import Path
import struct,subprocess,sys,tempfile
import numpy as np
import shapely as sh
from shapely.geometry import box,Point,LineString
import artwork,grid,sinks
from common import require,compare
from budget import LIMITS
from loads import profiles


def obstacles(b,face):
    # Keep the entire RF and GNSS regions clear, including the
    # under-board antenna areas and margins near their rear connects.
    keep=[box(68.,-30.,150.,100.),box(44.,-30.,68.,19.)]
    for k,v in b['fp'].items():
        if v['l']==face or k=='F1'or k.startswith(('J','H')):
            require(v['court'],k+' missing clearance shape')
            keep.append(grid.foil.shape(v['court']))
    for p in b['p']:
        if face in p['l']:keep.append(grid.foil.shape(p['poly']))
    hot={'RAW_12V','FUSED_12V','DISPLAY_FUSED_RAW','DISPLAY_RECTIFIED','REV_BLOCKED_12V',
         'INPUT_GATE','INPUT_GATE_DRIVE','DISPLAY_GATE','DISPLAY_GATE_DRV','5V_SW','3V3_SW'}
    for v in b['v']:
        if v['n']in hot:keep.append(Point(v['xy']).buffer(v['w']/2+.25))
    for t in b['t']:
        if t['l']==face and t['n']in hot:
            keep.append(LineString([t['a'],t['b']]).buffer(t['w']/2+.25))
    for z in b['z']:
        if z['l']==face and z['keep'] and z['poly']:keep.append(grid.foil.shape(z['poly']))
        if z['l']==face and z['n']in hot and z['fill']:keep.append(grid.foil.shape(z['fill']))
    return sh.union_all(keep)


def placement(b):
    copper=grid.stackup()
    surfaces={5:obstacles(b,5)}
    # Exhaust 0.5 mm lower-left origins for each size. Require a
    # fractionally oversized rectangle to avoid grazing corners. No
    # claim of optimality. Select by area and distance.
    for tag in ('D1111','U121','U201','U151'):
        a,c=b['fp'][tag]['xy']
        xx,yy=np.meshgrid(np.arange(round(a)-27,round(a)+21,.5),np.arange(round(c)-23,round(c)+21,.5))
        x,y=xx.ravel(),yy.ravel()
        choices=[]
        for face,avoid in surfaces.items():
            safe=copper.buffer(-2.).difference(avoid.buffer(.75))
            sh.prepare(safe)
            for w in (2,3,4,5,6,8,10,12):
                for h in (2,3,4,5,6,8,10,12):
                    d=np.hypot(x+w/2-a,y+h/2-c)
                    ok=(d<=24 if tag=='U201'else d<=21)
                    ii=np.flatnonzero(ok)
                    shapes=sh.box(x[ii]-.01,y[ii]-.01,x[ii]+w+.01,y[ii]+h+.01)
                    use=ii[sh.contains(safe,shapes)]
                    if not len(use):continue
                    i=use[np.argmin(d[use])]
                    # Nearest large contact, revised manually if there is
                    # no mechanically defensible local interface.
                    score=(w*h)**.65/(1.+(d[i]/7.)**2)
                    choices.append((score,float(x[i]),float(y[i]),w,h,d[i],face))
        require(len(choices)>0,'no contact candidates '+tag)
        _,x,y,w,h,d,face=max(choices)
        avoid=surfaces[face]
        patch=box(x,y,x+w,y+h)
        require(copper.contains(patch) and patch.distance(avoid)>=.75-1.e-7,
                'obstacle clearance '+tag)
        yield dict(near=tag,x_mm=x,y_mm=y,width_mm=w,height_mm=h,area_mm2=w*h,
                   center_distance_mm=d,clearance_mm=patch.distance(avoid),
                   edge_mm=patch.distance(copper.boundary),face='B.Cu'if face==5 else'F.Cu')
        surfaces[face]=avoid.union(patch.buffer(.25))


def contact(m,ix,edges,layout,areal,plate):
    # Effective contact in W/(m² K), after all contact, dielectric,
    # compression and spreading losses. One plate at a *finite* rise.
    # Remove face cooling under the interface to avoid double counting.
    sink=int(ix.max())+1
    columns=[]
    links=[]
    for p in layout:
        x,y=m['x'][None,:],m['y'][:,None]
        mask=(x>=p['x_mm'])&(x<p['x_mm']+p['width_mm'])&(y>=p['y_mm'])&(y<p['y_mm']+p['height_mm'])
        ids=ix[5 if p['face']=='B.Cu'else 0][mask]
        require((ids>=0).all() and len(ids)*m['pitch']**2==p['area_mm2'],'misregistered patch')
        area=m['area'][mask]*m['pitch']**2
        item=np.empty(len(ids),dtype=grid.foil.EDGE)
        item['a']=ids;item['b']=sink;item['g']=areal*area*1.e-6
        links.append(item)
        columns.append(ids)
    pins=np.concatenate(columns)
    require(len(pins)==len(np.unique(pins)),'contact overlap')
    covered=np.zeros(sink,dtype=bool)
    covered[pins]=True
    retain=(edges['b']!=-1)|(~covered[edges['a']])
    require(int((~retain).sum())==len(pins),'local convection removal')
    bond=np.array([(sink,-1,1./plate)],dtype=grid.foil.EDGE)
    return np.concatenate([edges[retain],*links,bond]),sum(a['g'].sum()for a in links)


def canopy(b):
    # ESP32-S3-WROOM-1, on-board antenna to the right. The body
    # drawing gives an approximate location. Confirm can fit, shield
    # load and compression with a dimensioned part or measured sample.
    part=b['fp']['U201']
    require(part['part'].startswith('RevB:ESP32-S3-WROOM-1_')and
            part['value']=='ESP32-S3-WROOM-1-N8R2'and part['angle']==-90.,'U201 body')
    x,y=part['xy']
    patch=box(70.5,17.,72.5,29.)
    antenna=x+25.5/2.-6.
    tolerance=.50
    spare=antenna-72.5-15.-tolerance
    require(spare>0 and grid.foil.shape(part['court']).contains(patch.buffer(tolerance))
        and y==23.,'RF gap')
    obstacles=sh.union_all([grid.foil.shape(v['court'])for ref,v in b['fp'].items()
                              if v['l']==0 and ref!='U201'and v['court']])
    require(patch.distance(obstacles)>tolerance,'U201 interference')
    return dict(x1=70.5,x2=72.5,y1=17.,y2=29.,area_mm2=patch.area,can_height_mm=3.10,
                nominal_antenna_x=antenna,allowance_mm=tolerance,spare_to_15mm=spare,
                nearest_court_mm=patch.distance(obstacles),confirmed='no')


def bridge(coupled,base,power,data,electrodes,rise,plate):
    # One watt from the GND land to a shared plate. Signed Green's
    # function by subtracting two independent, passive heat solves.
    pins,w=electrodes['U201']
    response=data[4,3:]-data[5,3:]
    gap=float((rise[pins]*w).sum())-rise[-1]
    equiv=float((response[pins]*w).sum())-response[-1]
    require(gap>0 and equiv>0 and abs(float((data[5,3:][pins]*w).sum())-data[4,-1])<1.e-6,
            'top transfer')
    for resistance in (10.,20.,35.,50.,100.):
        flow=gap/(resistance+equiv)
        require(flow>0.,'passive bridge')
        top=rise-response*flow
        drop=float((top[pins]*w).sum())-top[-1]
        require(abs(drop-flow*resistance)<1.e-8 and top.min()>0.,'top balance')
        spare={}
        for ref,(ceiling,theta,proxy)in LIMITS.items():
            dt=float(top[electrodes[ref][0]].max())
            spare[ref]=ceiling-60.-dt-power.get(ref,0.)*theta
        bound=min(spare,key=spare.get)
        u121=43.4-(65.-spare['U121'])/power['U121']
        coupled.append(dict(profile=base['profile'],film=base['film'],
                contact_W_m2K=base['contact_W_m2K'],net_plate_K_W=plate,
                display_A=base['display_A'],drop_V=base['drop_V'],cathode_fraction=base['cathode_fraction'],
                net_bridge_K_W=resistance,initial_gap_K=gap,native_K_W=equiv,to_plate_W=flow,
                final_gap_K=drop,plate_C=60.+top[-1],U201_before_C=base['U201_pad_C'],
                U201_after_C=85.-spare['U201'],D1111_after_C=100.-spare['D1111'],
                U121_43p4_spare_K_W=u121,obstruction=bound,lowest_spare_K=spare[bound],
                ambient_limit_C=60.+spare[bound],conditional=spare[bound]>=0 and u121>=0,
                effective_U201_W_m2K=1.e6/(24.*resistance),installation='unverified'))


def assess(solver,b,m,layout,film,interface,plate,frontier,coupled,export=None):
    ix,mesh=grid.thermal_mesh(m,film,'7628B','strip')
    edges,contact_W=contact(m,ix,mesh,layout,interface,plate)
    count=int(ix.max())+2
    field=dict(profiles())
    electrodes={k:grid.electrode(b,k,m,ix)for k in dict.fromkeys([*field['fitted'],*LIMITS])if k!='distributed'}
    diodes=[sinks.diode_pad(b,n,m,ix)for n in ('1','2')]
    drive=np.zeros((6,count),dtype='<f8')
    for line,label in zip(drive[:2],('fitted','screen'),strict=True):
        for k,w in field[label].items():
            if k=='D1111':continue
            if k=='distributed':
                for layer in (0,5):line[ix[layer][m['active']]]+=w/(2*m['active'].sum())
            else:
                jj,f=electrodes[k]
                line[jj]+=w*f
        require(abs(line.sum()+field[label]['D1111']-sum(field[label].values()))<1.e-9,'heat basis')
    for line,(pins,w)in zip(drive[2:4],diodes,strict=True):line[pins]=w
    pins,w=electrodes['U201']
    drive[4,pins]=w
    drive[5,-1]=1.
    packet=struct.pack('<3i',count,len(edges),len(drive))+edges.tobytes()+drive.tobytes()
    proc=subprocess.run([solver],input=packet,capture_output=True)
    require(proc.returncode==0,proc.stderr.decode())
    data=np.frombuffer(proc.stdout,dtype='<f8').reshape(6,count+3)
    a,c=diodes
    lr=float((data[2,3:][c[0]]*c[1]).sum())
    rl=float((data[3,3:][a[0]]*a[1]).sum())
    require(abs(lr-rl)<1.e-6,'contact reciprocity')
    if export is not None:
        export.update(power=field,temps=data[:,3:],pins=electrodes,diodes=diodes)
        return
    for i,label in enumerate(('fitted','screen')):
        power=field[label]
        for share in (0.,.25,.30,.5,.70,.75,1.):
            for vf in (.60,.72,.80,.985,1.15):
                # Both installed load profiles hold 0.75 A. Shift only
                # diode drop, including the same copper term as before.
                watts=power['D1111']+.75*(vf-1.15)
                rise=data[i,3:]+watts*(share*data[2,3:]+(1.-share)*data[3,3:])
                require(0.<rise[-1]/plate<sum(power.values())+.75*(vf-1.15),'thermal balance')
                spare={}
                for ref,(ceiling,theta,proxy)in LIMITS.items():
                    dt=float(rise[electrodes[ref][0]].max())
                    spare[ref]=ceiling-60.-dt-power.get(ref,0.)*theta
                bound=min(spare,key=spare.get)
                u121=43.4-(65.-spare['U121'])/power['U121']
                frontier.append(dict(profile=label,film=film,cathode_fraction=share,
                    contact_W_m2K=interface,net_plate_K_W=plate,display_A=.75,drop_V=vf,
                    source_including_copper_W=watts,plate_C=60.+rise[-1],
                    obstruction=bound,lowest_spare_K=spare[bound],ambient_limit_C=60.+spare[bound],
                    U121_43p4_spare_K_W=u121,D1111_lead_C=100.-spare['D1111'],
                    U201_pad_C=85.-spare['U201'],C162_before_ripple_C=105.-spare['C162'],
                    conditional=spare[bound]>=0 and u121>=0,installation='unverified'))
                bridge(coupled,frontier[-1],power,data,electrodes,rise,plate)
            temp=data[i,3:]+power['D1111']*(share*data[2,3:]+(1.-share)*data[3,3:])
            inlet=temp[-1]/plate
            watts=sum(power.values())
            require(0<inlet<watts,'passive splitter')
            for ref,(ceiling,theta,proxy)in LIMITS.items():
                rx=float(temp[electrodes[ref][0]].max())
                added=power.get(ref,0.)*theta
                # Preserve external-to-die and capacitor ripple checks.
                rise=rx+added
                spare43=43.4-rise/power[ref]if ref=='U121'else''
                yield dict(profile=label,ref=ref,grid_mm=m['pitch'],film=film,
                   cathode_fraction=share,contact_W_m2K=interface,face_W_K=contact_W,
                   net_plate_K_W=plate,ambient_C=60.,total_W=watts,plate_W=inlet,
                   plate_C=60.+temp[-1],max_board_C=60.+float(max(temp[:-1])),
                   local_pad_C=60.+rx,proxy_K=added,estimated_C=60.+rise,
                   limit_C=ceiling,spare_K=ceiling-60.-rise,ambient_limit_C=ceiling-rise,
                   U121_43p4_spare_K_W=spare43,boundary=proxy,
                   plate_area_if_h10_cm2=1.e4/(10*plate),reciprocity_abs=abs(lr-rl),
                   imbalance_W=max(abs(data[:,2])),residual_W=max(abs(data[:,1])))


def run(board,update=False,pilot=False):
    artwork.toolcheck()
    b=json.loads(board.read_bytes())
    patches=list(placement(b))
    compare('contacts-HOLD.csv',patches,update)
    print('contact candidate',[(p['near'],p['x_mm'],p['y_mm'],p['area_mm2'])for p in patches],flush=True)
    rows=[]
    frontier=[]
    coupled=[]
    compare("canopy-HOLD.csv",[canopy(b)],update)
    with tempfile.TemporaryDirectory()as folder:
        solver=grid.compile_solver(Path(folder))
        m=grid.foil_map(b,.5)
        for film in ((20.,)if pilot else (10.,20.,35.,60.,80.)):
            for transfer,path in (((3000.,2.),)if pilot else ((500.,5.),(1500.,3.),(3000.,2.),(5000.,1.))):
                q=list(assess(solver,b,m,patches,film,transfer,path,frontier,coupled))
                rows.extend(q)
                print(film,transfer,path,[(k,round(min(r['spare_K']for r in q if r['ref']==k),2))
                         for k in ('D1111','U121','U151','U201','C162')],flush=True)
    if not pilot:
        compare('chassis-HOLD.csv',rows,update)
        compare('displayplate-HOLD.csv',frontier,update)
        compare('bridge-HOLD.csv',coupled,update)


if __name__=='__main__':run(Path(sys.argv[1]),'--write'in sys.argv,'--pilot'in sys.argv)

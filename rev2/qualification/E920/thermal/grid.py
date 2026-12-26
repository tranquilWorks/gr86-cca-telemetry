"""Finite-volume heat-spreading sensitivity from KiCad artwork, six copper layers."""
from pathlib import Path
import csv,hashlib,json,math,os,re,struct,subprocess,sys,tempfile
import numpy as np
import shapely as sh
from shapely.geometry import Point,LineString,Polygon
from common import HERE,E,compare,require
from loads import profiles
sys.path.insert(0,str(E/'design'))
import foil


def outline(pcb):
    paths=[]
    for _,text in re.findall(r'\(gr_(line|arc)(.*?)\n\s*\(uuid',pcb,re.S):
        if '"Edge.Cuts"' in text:
            xy=[tuple(map(float,v.split())) for v in re.findall(r'\((?:start|mid|end) ([^)]*)\)',text)]
            paths.append(LineString(xy))
    parts=list(sh.get_parts(sh.polygonize(paths)))
    require(len(parts)==1 and 9000<parts[0].area<11000,'board boundary')
    return parts[0]


def stackup():
    pcb=(E/'cad/GR86_Rev1.kicad_pcb').read_text()
    stack=pcb.split('(stackup',1)[1].split('(copper_finish',1)[0]
    thick=[float(v) for v in re.findall(r'\(thickness ([.\d]+)\)',stack)]
    require(thick==[.01,.07,.203,.035,.16,.035,.574,.035,.16,.035,.203,.07,.01],
            'six-layer native stack')
    return outline(pcb)


def foil_map(b,pitch,line=.80):
    require(line in (.80,.90),"line width")
    board=stackup()
    # 62.5 um subcells. Use the identical subcell raster at both resolutions.
    n=round(pitch/.0625)
    require(abs(pitch-.0625*n)<1e-9,'subcell alignment')
    lo,ly,hi,hy=board.bounds
    x0,y0=math.floor(lo),math.floor(ly)
    width,height=map(lambda x:math.ceil(x/pitch),(hi-x0,hy-y0))
    x=x0+(np.arange(width*n)+.5)*pitch/n
    y=y0+(np.arange(height*n)+.5)*pitch/n
    def mask(s):
        sh.prepare(s)
        return sh.intersects_xy(s,x,y[:,None])
    def mean(f):
        return f.reshape(height,n,width,n).mean((1,3))
    holes=[]
    barrel=[]
    seats=[[]for _ in range(6)]
    for v in b['v']:
        barrel.append((v['xy'],v['d']))
        holes.append(Point(v['xy']).buffer(v['d']/2))
        for layer in seats:layer.append(Point(v['xy']).buffer(v['w']/2-.015))
    for p in b['p']:
        d=min(p['drill'])
        if d:
            # Inscribed circle on the four slots undercounts removed FR4.
            holes.append(Point(p['xy']).buffer(d/2))
            if p['num']:barrel.append((p['xy'],d))
        if p['num'] and p['l']:
            a=foil.shape(p['poly']).buffer(-.015)
            for layer in p['l']:seats[layer].append(a)
    for t in b['t']:
        seats[t['l']].append(LineString([t['a'],t['b']]).buffer(line*.5*t['w']))
    for z in b['z']:
        if z['keep'] or not z['fill']:continue
        seats[z['l']].append(foil.shape(z['fill']).buffer(-.05))
    boundary=mask(board)
    solid=boundary&~mask(sh.union_all(holes))
    compact=mean(solid)
    active=mean(boundary)>.25
    active &= compact>.05
    point=np.zeros_like(compact)
    via=np.zeros_like(compact)
    rings=[]
    for (u,v),d in barrel:
        row,col=int((v-y0)/pitch),int((u-x0)/pitch)
        if not active[row,col]:
            r,c=np.where(active)
            j=np.argmin((r-row)**2+(c-col)**2)
            row,col=r[j],c[j]
        point[row,col]+=math.pi*d
        if d<.5:
            via[row,col]+=math.pi*d
            continue
        # Large bores distribute axial conductance around the plated wall.
        # Arc quadrature at the rim also identifies consecutive sectors
        # connected tangentially by the wall. Use >= one mesh pitch for
        # each crossing path. Preserve the lumped point approximation as
        # a separate stress which can strand heat on one annular sector.
        prev=None
        sectors=[]
        nseg=128
        for j in range(nseg):
            theta=2*math.pi*(j+.5)/nseg
            radius=d*.5+.075
            key=(int((v+radius*math.sin(theta)-y0)/pitch),
                 int((u+radius*math.cos(theta)-x0)/pitch))
            if not active[key]:key=(row,col)
            via[key]+=math.pi*d/nseg
            if key!=prev:
                sectors.append([key,0.])
                prev=key
            sectors[-1][1]+=math.pi*d/nseg
        if len(sectors)>1 and sectors[0][0]==sectors[-1][0]:
            sectors[0][1]+=sectors.pop()[1]
        if len(sectors)>1:
            for (i,a),(j,b_) in zip(sectors,sectors[1:]+sectors[:1],strict=True):
                rings.append((i,j,max(pitch,(a+b_)*.5)))
    require(abs(via.sum()-point.sum())<1.e-7,'plated wall conservation')
    foils=[]
    for shapes in seats:
        cu=mask(sh.union_all(shapes))&solid
        # Count only paths across an entire center-to-center strip. A
        # dielectric strip still conducts where the copper is discontinuous.
        cx=cu[:,n//2:-n//2].reshape(height,n,width-1,n).all(3).mean(1)
        cy=cu[n//2:-n//2,:].reshape(height-1,n,width,n).all(1).mean(2)
        foils.append((mean(cu),cx,cy))
    return dict(pitch=pitch,x=x0+(np.arange(width)+.5)*pitch,
                y=y0+(np.arange(height)+.5)*pitch,area=compact,active=active,
                via=via,point=point,rings=rings,foils=foils,copper_mm2=[float(f[0].sum()*pitch*pitch)for f in foils])


def thermal_mesh(g,film,stack,mode):
    # A layer owns half the dielectric to each neighbor. Through-plane
    # coupling comes from dielectric and discrete through-hole walls.
    h=g['pitch']
    live=g['active'];area=g['area']
    z=np.array(foil.STACKS[stack])
    process=stack=='7628B'
    thick=np.array([.060]+[.030*30/35]*4+[.060]) if process else np.array([.070]+[.035]*4+[.070])
    gaps=np.diff(z)-(thick[1:]+thick[:-1])/2
    require(float(gaps.min())>.1,'dielectric')
    wall=.015 if process else .020
    kcu=315. if process else 385.
    kfr=.25 if process else .35
    plan=np.array([0]+list(gaps))/2+np.array([*gaps,0])/2
    ix=np.full((6,*live.shape),-1,dtype=np.int32)
    ix[:,live]=np.arange(int(6*live.sum())).reshape(6,-1)
    edges=[]
    def connect(A,B,V):
        item=np.empty(len(A),dtype=foil.EDGE)
        item['a']=A;item['b']=B;item['g']=V
        edges.append(item)
    for l,(cover,cx,cy) in enumerate(g['foils']):
        layer=ix[l]
        for axis,raster in [(1,cx),(0,cy)]:
            i,j=(np.s_[:,:-1],np.s_[:,1:])if axis else (np.s_[:-1,:],np.s_[1:,:])
            exists=live[i]&live[j]
            if mode=='average':
                # More optimistic interpolation can bridge gaps. Only
                # permitted as an independent discretization sensitivity.
                raster=np.minimum(cover[i],cover[j])
            v=(kfr*plan[l]*np.minimum(area[i],area[j])+kcu*thick[l]*raster)*1.e-3
            connect(layer[i][exists],layer[j][exists],v[exists])
        if g['rings']:
            tangential=np.array([(layer[i],layer[j],
                   kcu*wall*(plan[l]+thick[l])*1.e-3/length*(.9 if process else 1.))
                   for i,j,length in g['rings']],dtype=foil.EDGE)
            edges.append(tangential)
        if l:
            # Insulate open bores. Use 90% effective diameter in the
            # process corner and account for each layer's interval.
            through=kfr*(h*h*area)/gaps[l-1]
            through+=kcu*wall*g['via']*(.90 if process else 1.)/(z[l]-z[l-1])
            connect(ix[l-1][live],layer[live],through[live]*1.e-3)
        if l in (0,5):
            sink=film*h*h*area*1.e-6
            connect(layer[live],-1,sink[live])
    return ix,np.concatenate(edges)


def electrode(b,ref,g,ix):
    # Heat enters the exposed tab, drain pad or ground land. For passive
    # devices distribute heat by copper land area on the populated side.
    m=b['fp'][ref]
    face=m['l']
    pads=[p for p in b['p'] if p['ref']==ref and p['num'] and face in p['l']]
    tab={'U121':'31','U151':'17','U1101':'17','U501':'17','Q101':'2','Q1103':'2',
         'D101':'1','U201':'41','F1':'3','J705':'1'}.get(ref)
    if tab:pads=[p for p in pads if p['num']==tab]
    require(pads,'missing source pad '+ref)
    path=sh.union_all([foil.shape(p['poly'])for p in pads])
    x,y=g['x'],g['y']
    i,j,k,l=path.bounds
    cols=np.flatnonzero((x>i-g['pitch'])&(x<k+g['pitch']))
    rows=np.flatnonzero((y>j-g['pitch'])&(y<l+g['pitch']))
    coords=np.ix_(rows,cols)
    keys=ix[face][coords]
    weight=np.zeros(keys.shape)
    for dx in (-.4,-.2,0,.2,.4):
        for dy in (-.4,-.2,0,.2,.4):
            weight+=sh.intersects_xy(path,x[cols]+dx*g['pitch'],y[rows,None]+dy*g['pitch'])
    weight*=g['area'][coords]
    sel=(keys>=0)&(weight>0)
    require(sel.any(),'no live contact '+ref)
    return keys[sel],weight[sel]/weight[sel].sum()


def thermal_run(solver,b,g,film,stack,mode):
    ix,edges=thermal_mesh(g,film,stack,mode)
    shape=ix.max()+1
    states=dict(profiles())
    probes={k:electrode(b,k,g,ix) for k in [*states['fitted'],'C407','C408','C409','C411','U101','U1103','C121','C127','C128','C131','C136','C140','C1401','C162','C175','R165','R184','Q152','D103','D1101','D105','D1115','J1201']
            if k!='distributed'}
    q=np.zeros((len(states),shape),dtype='<f8')
    for line,power in zip(q,states.values(),strict=True):
        for ref,w in power.items():
            if ref=='distributed':
                for l in (0,5):line[ix[l][g['active']]]+=w/(2*g['active'].sum())
            else:
                i,weights=probes[ref]
                line[i]+=w*weights
        require(abs(line.sum()-sum(power.values()))<1e-9,'power projection')
    header=struct.pack('<3i',shape,len(edges),len(q))
    s=subprocess.run([solver],input=header+edges.tobytes()+q.tobytes(),capture_output=True)
    require(s.returncode==0,s.stderr.decode())
    output=np.frombuffer(s.stdout,dtype='<f8').reshape(len(states),shape+3)
    for (scenario,power),data in zip(states.items(),output,strict=True):
        temp=data[3:]
        for ref,(ii,w) in probes.items():
            peak=float(temp[ii].max())
            mean=float((temp[ii]*w).sum())
            yield dict(profile=scenario,stack=stack,model=mode,grid_mm=g['pitch'],
                       h_W_m2K=film,source_W=sum(power.values()),ref=ref,power_W=power.get(ref,0.),
                       contacts=len(ii),pad_mean_rise_K=mean,pad_max_rise_K=peak,
                       global_rise_K=float(temp.max()),peak_pad_at_60_C=60+peak,
                       iterations=int(data[0]),residual_W=float(data[1]),imbalance_W=float(data[2]))


def compile_solver(folder):
    solver=folder/'heat'
    subprocess.run([os.environ.get('CXX','g++'),'-std=c++17','-O3','-ffp-contract=off',
                    '-Wall','-Wextra','-Werror',HERE/'heat.cpp','-o',solver],check=True)
    # Exact two-cell test, independent of physical board assumptions.
    edges=np.array([(0,1,2.),(0,-1,1.),(1,-1,1.)],dtype=foil.EDGE)
    packet=struct.pack('<3i',2,3,2)+edges.tobytes()+np.array([[1.,0.],[0.,1.]]).tobytes()
    data=subprocess.run([solver],input=packet,capture_output=True,check=True)
    r=np.frombuffer(data.stdout,dtype='<f8').reshape(2,5)
    require(np.allclose(r[:,3:],[[.6,.4],[.4,.6]],rtol=0.,atol=1e-9),'analytic plate')
    bad=subprocess.run([solver],input=packet[:-1],capture_output=True)
    require(bad.returncode!=0,'truncated thermal input')
    return solver


def run(b,write=False):
    with tempfile.TemporaryDirectory()as folder:
        solver=compile_solver(Path(folder))
        outputs=[];areas=[]
        for h in (1.,.5):
            g=foil_map(b,h)
            areas.append(dict(pitch=h,live_cells=int(g['active'].sum()),via_count=len(b['v']),
                       full_face_mm2=stackup().area,active_face_mm2=float(g['area'][g['active']].sum()*h*h),
                       **{f'L{i+1}_mm2':a for i,a in enumerate(g['copper_mm2'])}))
            conditions=[(10.,'7628B','strip'),(20.,'7628B','strip'),(35.,'7628B','strip'),
                        (20.,'nominal','strip'),(20.,'7628B','average')]
            if h==.5:conditions.extend([(5.,'7628B','strip'),(60.,'7628B','strip')])
            for film,stack,mode in conditions:
                print('thermal',h,film,stack,mode,flush=True)
                outputs.extend(thermal_run(solver,b,g,film,stack,mode))
            lumped=dict(g,via=g['point'],rings=[])
            outputs.extend(thermal_run(solver,b,lumped,20.,'7628B','point barrel'))
        compare('surface-HOLD.csv',areas,write)
        compare('spread-HOLD.csv',outputs,write)
        g=foil_map(b,.5,.90)
        controls=[]
        for film in (20.,35.,60.):
            controls.extend(dict(line_width=.90,**r)for r in thermal_run(solver,b,g,film,'7628B','strip'))
        compare('width-HOLD.csv',controls,write)


if __name__=='__main__':
    run(json.loads(Path(sys.argv[1]).read_bytes()),sys.argv[2:]==['--write'])

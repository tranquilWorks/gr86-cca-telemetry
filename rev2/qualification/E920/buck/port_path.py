"""E920 four-connector excitation simulation and independent step guards.

The passive network uses the full copper resistance response between each
connector or bypass and the regulator return. Inductive coupling represents
shared trace length, with a separate local barrel or component ESL. This
bounded sensitivity study does not characterize the regulator internals.
"""
from collections import defaultdict
from itertools import product
from math import acosh,dist,isfinite
from pathlib import Path
import csv,json,sys,hashlib
from inlet import HERE,require,write

PLUGS=('J701','J702','J703','J704')
BANK=('C534','C535','C536','C537')
ENDS=('C503','C507',*PLUGS,*BANK)
N=len(ENDS)
BUS='OIL_5V'


def graph(board,stack,pitch):
    from input_board import foil,Point,self_per_mm
    import numpy as np
    z=foil.STACKS[stack]
    pins={p['ref']+'.'+p['num']:p for p in board['p'] if p['n']==BUS}
    points=defaultdict(set)
    graph=[]
    roots={}
    def trace(l,a,b,w):
        d=dist(a,b)
        if d<1.e-10:return
        h=min(abs(z[k]-z[l])for k in (1,4))
        image=self_per_mm(h,w)
        graph.append(((l,*a),(l,*b),d*(pitch or image)))
    def post(a,xy,d,bound,minimum=.4):
        for l,m in zip(a,a[1:]):
            span=abs(z[l]-z[m])
            nh=minimum*acosh(max(1.01,bound/d))
            graph.append(((l,*xy),(m,*xy),span*max(pitch or 0.,nh)))
    for t in board['t']:
        if t['n']!=BUS:continue
        points[t['l']].update((tuple(t['a']),tuple(t['b'])))
    for t in board['t']:
        if t['n']!=BUS:continue
        # Include T connections that end on a straight segment without
        # a KiCad split, preserving the length to the internal tap.
        a,b,l=t['a'],t['b'],t['l']
        path=sorted((dist(a,k),k)for k in points[l] if dist(a,k)+dist(k,b)-dist(a,b)<1.e-10)
        for (_,j),(_,k)in zip(path,path[1:]):trace(l,j,k,.80*t['w'])
    for key,p in pins.items():
        xy=tuple(p['xy'])
        for l in p['l']:
            shape=foil.shape(p['poly'])
            for end in sorted(points[l]):
                if shape.distance(Point(end))<.001:
                    trace(l,end,xy,min(p['size'])-.03)
            points[l].add(xy)
        roots[key]=(p['l'][0],*xy)
        if len(p['l'])>1:
            post(sorted(p['l']),xy,min(p['drill'])*.9,3.)
    for v in board['v']:
        if v['n']!=BUS:continue
        xy=tuple(v['xy'])
        contacts=sorted(l for l,pts in points.items()if xy in pts)
        bound=min(dist(xy,g['xy'])for g in board['v']if g['n']=='GND')
        post(contacts,xy,v['d']*.90,bound)
    # The inverse of the reduced inductive Laplacian gives shared
    # inductances for independent currents returned to R507.2. Treat
    # the thermal vias, pads and duplicate taps as actual conductors.
    ground=roots['R507.2']
    reach={ground}
    while True:
        n=len(reach)
        for a,b,L in graph:
            if a in reach or b in reach:reach.update((a,b))
        if len(reach)==n:break
    for k in ENDS:
        require(roots[k+'.1']in reach,'open route to '+k)
    indices={x:i for i,x in enumerate(sorted(reach-{ground}))}
    size=len(indices)
    y=np.zeros((size,size))
    for a,b,L in graph:
        if a not in reach:continue
        require(L>0,'nonpositive inductance')
        if a!=ground:y[indices[a],indices[a]]+=1./L
        if b!=ground:y[indices[b],indices[b]]+=1./L
        if a==ground or b==ground:continue
        i,j=indices[a],indices[b]
        y[i,j]-=1./L
        y[j,i]-=1./L
    j=[indices[roots[k+'.1']] for k in ENDS]
    i=np.zeros((size,N))
    i[j,list(range(N))]=1.
    out=np.linalg.solve(y,i)
    require(abs(y@out-i).max()<1.e-6,'trace solve')
    return symmetric(out[j,:],1.e-6)


def symmetric(a,guard=2.e-4):
    import numpy as np
    require(np.max(abs(a-a.T))<guard,'reciprocity')
    a=.5*(a+a.T)
    require(np.linalg.eigvalsh(a).min()>0 and np.isfinite(a).all(),'matrix positivity')
    return a


def read(tag,root):
    with (root/('watch-oil-'+tag+'-HOLD.csv')).open() as f:
        return list(csv.DictReader(f))


def dc(rows,profile):
    p={r['pin']:float(r['transfer_mOhm'])*.001 for r in rows if
       r['case']==profile and r['pin']==r['other']}
    for key in ('C1404','C1405','C1406','C1407'):
        p[key+'.1']+=p[key+'.2']
    return p


def resistance(rows,profile):
    import numpy as np
    d={(r['pin'],r['other']):float(r['transfer_mOhm'])for r in rows if r['case']==profile}
    return symmetric(np.asarray([[sum(d[a+k,b+k]for k in ('.1','.2'))for b in ENDS]for a in ENDS]))


def matrix(film,layers):
    for (stack,label,nh),L in layers.items():
        for i,a in enumerate(ENDS):
            for j,b in enumerate(ENDS):
                yield dict(stack=stack,case=label,manual_nH_mm=nh,drive=a,read=b,
                           R_mOhm=film[label][i,j],L_nH=L[i,j])


def portnet(config,port,wire,vin,pre,after,slew,load_cap,k,p,rb,esr):
    # Branch probes carry positive current from R507.2. Controlled
    # voltage sources realize the passive distributed R matrix. The
    # positive-definite L matrix is stamped using pairwise couplings.
    import numpy as np
    active=ENDS.index(port.split('.')[0])
    R=config['resistance']*.001
    L=config['coupling'].copy()
    for i,name in enumerate(ENDS):
        if name not in PLUGS:L[i,i]+=config['ESL']
    chosen=[i for i in range(N)if i==active or i<2 or
                (ENDS[i]in BANK and config['pad_uF']>0.)]
    lines=[]
    for i in chosen:
        I=pre if active==i else 0.
        V=vin-pre*R[i,active]
        lines.append(f'Vs{i} rail ar{i} 0')
        # SPICE transresistances are explicit, including all off-diagonals.
        start=f'ar{i}'
        for j in chosen:
            lines.append(f'H{i}_{j} {start} ar{i}_{j} Vs{j} {R[i,j]}')
            start=f'ar{i}_{j}'
        node='port'if active==i else f'pad{i}'
        lines.append(f'L{i}path {start} {node} {L[i,i]}n IC={I}')
        for j in chosen:
            if j>=i:continue
            scale=L[i,j]/np.sqrt(L[i,i]*L[j,j])
            require(abs(scale)<1.,'invalid branch coupling')
            lines.append(f'K{i}_{j} L{i}path L{j}path {scale}')
        if active==i:
            lines.extend([f'Cext port 0 {load_cap} IC={V}',
                    f'Iload port 0 PWL(0 {pre} 5u {pre} {5+slew}u {after})'])
        else:
            cv=(4.7*k if i==0 else 100.*p if i==1 else config['pad_uF'])
            cr=esr if i==0 else rb if i==1 else config['pad_esr']
            lines.extend([f'Rbind{i} {node} local{i} {cr}',
                          f'Cbind{i} local{i} 0 {cv*1e-6} IC={V}'])
    return '\n'.join(lines)+'\n'


# Tuple elements give the population, geometric model, added nH/mm
# (zero selects the strip-image approximation), capacitor parameters,
# C502 allowance, harness capacitance and output slew duration.
def primary_settings():
    for label,nh,cap,slew in product(('fine',),(0.,1.),(0.,.20,.35,.50,1.47),(.1,1.)):
        yield 'distributed',label,nh,cap,.003,.10,.10,0.,slew
    for cap in (0.,.20,.35,.44,.50,1.10,1.47):
        yield 'middle','fine',.5,cap,.015,.8,.10,0.,.1
    for label,nh,esr,esl,bulk,ext in (
        ('nominal',0.,.003,.1,.10,0.),
        ('thin',1.,.003,.1,.10,0.),
        ('fine',1.,.001,.1,.094,0.),
        ('fine',1.,.075,2.,.10,0.),
        ('fine',1.,.075,2.,.691,100.),
        ('fine',0.,.001,.1,.691,100.)):
        for slew in (.1,1.):
            yield 'parasitic',label,nh,.35,esr,esl,bulk,ext,slew


def settings():
    yield from primary_settings()
    # The installed WRB-14R3 clears the 0.20 uF stress which previously
    # failed at J704. Recompute the 255 control on the same 256 matrices.
    for name,line,nh,cap,*tail in primary_settings():
        if cap==.20:
            yield ('prior14_'+name,line,nh,cap,*tail)


def sweep(geom,root):
    import input_sensorac as ctl
    ctl.input_board.artwork.toolcheck()
    geometry=json.loads(geom.read_bytes())
    rows=read('foil',root)
    traces=read('compare',root)
    lim={(float(x['min_V']),float(x['max_V']))for x in traces if
         float(x['R1404'])==14.3 and x['top_ppm']=='2' and x['rt_ppm']=='10' and float(x['initial'])==.0005 and x['drifts']=='2' and float(x['nominal_bank_uF'])==100.}
    require(len(lim)==1,'DC limits')
    bounds=lim.pop()
    controls={(float(x['min_V']),float(x['max_V']))for x in traces if
              float(x['R1404'])==14. and x['top_ppm']=='2' and x['rt_ppm']=='25' and
              float(x['initial'])==.001 and x['drifts']=='2' and float(x['nominal_bank_uF'])==100.}
    require(len(controls)==1,'prior DC bounds')
    prior=controls.pop()
    film={k:resistance(rows,k)for k in ('nominal','thin','fine')}
    sets=list(settings())
    keys=sorted(set(('nominal'if w=='nominal'else '7628B',w,l)
                    for _,w,l,*rest in sets))
    layers={z:graph(geometry,z[0],z[2])for z in keys}
    lines=[]
    total=len(sets)*8
    grid=list(product(sets,PLUGS,(-1,1)))
    def solve(args,divisor):
        (group,label,nh,cap,esr,esl,bulk,ext,slew),port,sign=args
        stack='nominal' if label=='nominal' else '7628B'
        config=dict(sensor=98,common=22,c503=21,c507=45,harness=128,
                    resistance=film[label],coupling=layers[(stack,label,nh)],pad_esr=esr,
                    ESL=esl,pad_uF=cap,network=portnet)
        # Use low regulation, hot FET and total local leakage on loading.
        # On unloading use high regulation and the low-loss branch.
        working=sign<0
        legacy=group.startswith("prior14_")
        stated=.00085 if working else .00055
        step=min(.075,slew/6.)/divisor
        args=(.2,.2,.64,ext,.25 if working else .001,2500,.50,.096,step,
              sign,True,slew,206.8,.512,.21,{True:dc(rows,label)},prior if legacy else bounds)
        r=ctl.plant.stage(args,14. if legacy else 14.3,stated,
                  (port+'.1',nh or .20,config,bulk,.003))
        demand=r['max_source_V']*r['peak_drive_A']/(4.65*.70)+.005
        # Comparison to the original source envelope is one-sided. A
        # hypothetical negative drive is a physical sink requirement.
        ok=r['with_5mV_reserve'] and r['u501_peak']<=.080 and demand<=.480
        applied=cap>=.35 and bulk>=.10
        return dict(group=group,geometry=label,stack=stack,port=port,
            override_nH_mm=nh,local_uF=cap,ESR=esr,extra_nH=esl,C502_uF=bulk,
            current_guard_mA=1000.*(.080-r['u501_peak']),x_bound_A=demand,
            x_guard_mA=(.48-demand)*1.e3,design=applied,within=ok,**r)
    for item in grid:
        lines.append(solve(item,1.))
        if len(lines)%64==0:print('Connector step',len(lines),total,flush=True)
    refinement=[]
    for idx in anchors(lines):
        for d in (2.,4.,8.):
            out=solve(grid[idx],d)
            refinement.append(dict(source=idx,division=d,**out))
        print('Refined',idx,len(refinement),out['raw_guard_mV']-5.,flush=True)
    return list(matrix(film,layers)),lines,refinement


def anchors(rows):
    ids=set()
    for q in ('raw_guard_mV','current_guard_mA','x_guard_mA','min_in','min_drive_A'):
        for sign in (-1,1):
            chosen=[i for i,r in enumerate(rows) if str(r['design'])=='True' and int(r['sign'])==sign]
            # Compare at the recorded resolution before selecting an index.
            ids.add(min(chosen,key=lambda i:float(format(float(rows[i][q]),'.9g'))))
    return sorted(ids)


def convergence(rows,refined):
    worst=0.
    for i,r in enumerate(refined):
        base=rows[int(r['source'])]
        div=float(r['division'])
        for k in ('group','port','sign','geometry','local_uF','ESR','edge_us','design','fixed_A'):
            require(r[k]==base[k],'port step identity '+k)
        require(abs(float(r['max_step_us'])*div-float(base['max_step_us']))<1.e-7
               and div==(2.,4.,8.)[i%3] and r['design']=='True','refined step')
        charge=.080-float(r['u501_peak'])
        margin=1.e3*min(float(r['low_V'])-4.90,5.1-float(r['high_V']))
        x=.005+float(r['peak_drive_A'])*float(r['max_source_V'])/(4.65*.70)
        require(abs(margin-float(r['raw_guard_mV']))<1.e-4 and
                abs(charge*1.e3-float(r['current_guard_mA']))<1.e-5 and
                abs(x-float(r['x_bound_A']))<1.e-7 and
                charge>=0. and x<=.480 and margin>=5. and r['within']=='True',
                'refinement changes disposition')
        if i%3==2:
            for k in ('low_V','high_V','u501_peak','x_bound_A'):
                delta=abs(float(refined[i-1][k])-float(r[k]))
                worst=max(worst,delta)
                require(delta<.00025,'numerical refinement '+k)
    require([int(r['source']) for r in refined]==[i for i in anchors(rows) for _ in range(3)],
            'refined cases incomplete')
    print('Refined 4x to 8x, largest change in V or A',worst)


def inspect(mesh,rows):
    require(len(mesh)==500 and len(rows)==352,'terminal counts')
    turns={}
    for x in mesh:
        k=x['case'],float(x['manual_nH_mm']),x['drive'],x['read']
        require(k not in turns and min(float(x['R_mOhm']),float(x['L_nH']))>0.,'network visit')
        turns[k]=float(x['R_mOhm']),float(x['L_nH'])
    for (w,l,a,b),v in turns.items():
        require(turns[w,l,b,a]==v,'terminal reciprocity')
        u=turns[w,l,a,a]
        q=turns[w,l,b,b]
        require(all(a*b+1.e-7>=m*m for a,b,m in zip(u,q,v,strict=True)),'coupling bounds')
    stack=list(product(settings(),PLUGS,(-1,1)))
    picked=[]
    for (setting,port,sign),r in zip(stack,rows,strict=True):
        kind,l,nh,cap,esr,esl,bulk,ext,slew=setting
        f=lambda k:float(r[k])
        key=(r['group'],r['geometry'],f('override_nH_mm'),f('local_uF'),f('ESR'),
             f('extra_nH'),f('C502_uF'),f('external_uF'),f('edge_us'))
        require(key==setting and r['port']==port and sign==int(r['sign']),'sweep identity')
        margin=1000.*min(f('low_V')-4.90,5.10-f('high_V'))
        charge=1000.*(.080-f('u501_peak'))
        burden=.005+f('peak_drive_A')*f('max_source_V')/(4.65*.70)
        use=cap>=.35 and bulk>=.10
        require(abs(f('raw_guard_mV')-margin)<1.e-4 and
                abs(charge-f('current_guard_mA'))<1.e-4 and
                abs(burden-f('x_bound_A'))<1.e-7 and
                r['design']==str(use),'power or release arithmetic')
        okay=margin>=5.-1.e-7 and charge>=0. and burden<=.480
        require(r['within']==str(okay) and (not use or okay),'mounted port response')
        if use:picked.append(r)
    current=[r for r in rows[:312] if float(r['local_uF'])==.20]
    legacy=rows[312:]
    require(len(current)==len(legacy)==40 and len(picked)==216,
            '0.20 uF current and historical control coverage')
    for now,old in zip(current,legacy,strict=True):
        require(old['group']=='prior14_'+now['group'] and all(now[k]==old[k]for k in
                  ('geometry','port','override_nH_mm','edge_us','sign','local_uF')),
                '0.20 uF paired controls')
    require(any(float(r['local_uF'])==0. and float(r['raw_guard_mV'])<0. for r in rows)
            and any(o['port']=='J704' and float(o['raw_guard_mV'])<5. and
                    float(n['raw_guard_mV'])>5. for o,n in zip(legacy,current,strict=True)),
            'missing port controls')
    return picked


def evaluate(geom,update=False):
    from run_filter import consume
    m,r,refined=sweep(geom,HERE)
    consume('term-refined',refined,update)
    consume('term-matrix',m,update)
    consume('term-steps',r,update)
    check(update)


def check(update=False):
    from run_filter import consume
    paths=[HERE/('sensor-term-'+k+'-HOLD.csv')for k in ('matrix','steps')]
    sources=paths+[HERE/'sensor-term-refined-HOLD.csv',HERE/'watch-oil-foil-HOLD.csv',HERE/'watch-oil-compare-HOLD.csv',
                   HERE.parent/'cad/GR86_Rev1.kicad_pcb',HERE/'input_sensor_control.py',
                   HERE/'input_board.py',HERE/'port_path.py']
    consume('term-sources',[dict(file=x.name,SHA256=hashlib.sha256(x.read_bytes()).hexdigest())
                       for x in sources],update)
    def retained(path):
        with path.open()as stream:return list(csv.DictReader(stream))
    m,r=map(retained,paths)
    fitted=inspect(m,r)
    convergence(r,retained(HERE/'sensor-term-refined-HOLD.csv'))
    for table,key,value in ((m,'R_mOhm','-1.'),(fitted,'low_V','4.80'),
            (fitted,'design','False'),(fitted,'u501_peak','.090'),(r,'sign','0'),(r[312:],'group','distributed')):
        obj=table[0]
        old=obj[key]
        try:
            obj[key]=value
            inspect(m,r)
        except ValueError:
            pass
        else:
            require(False,'unrejected '+key)
        finally:
            obj[key]=old
    print('Terminal R/L and connector steps',len(r),'applied',len(fitted),
          'smallest guarded mV',min(float(a['raw_guard_mV'])-5. for a in fitted),
          'physical endpoints HOLD.')


if __name__=='__main__':
    require(len(sys.argv)in(2,3) and (len(sys.argv)==2 or sys.argv[2]=='--write'),'usage')
    evaluate(Path(sys.argv[1]),len(sys.argv)==3)

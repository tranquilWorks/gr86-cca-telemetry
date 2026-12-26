"""Apply the issued supply and supervisor screens to the independent KEMET population."""
from dataclasses import replace
from itertools import product
from tempfile import TemporaryDirectory
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import basis as p
import plate as cap
from plate import m,t,ac,ig,r,h,profiles,CHECK
import observations as obs
import ramp
import wave


def sets(data):
    return {b.name:b for b in cap.scenarios(data)}


def resistors(data):
    for name,b in sets(data).items():
        for band,loss in product(('hf','loop','lf','unit'),t.LOSSES):
            z=cap.package(data,b,loss,None,band)
            yield t.summary(b,loss,band)|dict(R1210_mOhm=1e3*z[0,0],L1210_nH=1e3*z[1,0],
                    R801_mOhm=1e3*z[0,3],L801_nH=1e3*z[1,3])


def corners(data):
    banks=sets(data)
    # Life, frequency interpolation, old C801, upper charge, linked
    # temperature, electrode placement and source-return controls.
    for name,b in banks.items():
        if name=='absent':
            continue
        losses=(t.LOSSES if name in ('rated','upper') else (t.BASE,t.CROSS,t.HIGH)
                if name in ('floor','lowLoss','highLoss') else (t.BASE,))
        for loss in losses:
            yield b,loss,r.STOCK
    b=banks['rated']
    for place in (r.Assumptions(grid=.05),r.Assumptions(cpu=False),r.Assumptions(gscale=0.),
                  r.Assumptions(gscale=2.),r.Assumptions(pgnd='U151.3'),r.Assumptions(pgnd='U151.4'),
                  r.Assumptions(cpu_ret='U201.40'),r.Assumptions(cpu_ret='U201.41')):
        yield b,t.BASE,place


def spectrum(data):
    for b,loss,places in corners(data):
        cross=places==r.STOCK and loss in (t.BASE,t.LOW,t.CROSS,t.HIGH) and b.name in (
                'rated','upper','life70','life85','lowLoss','highLoss','floor')
        for name,steps in [('selected',600)]+([('crossed',300)] if cross else []):
            shots=profiles.cases(b.t,True,custom=profiles.crossed() if name=='crossed' else None)
            output=[ac.case(data,b,row,line,loss,steps,places)for row,line in shots]
            tests=[v for v,_ in output]
            info=ac.ac.summary(b.t,loss.label,name,steps,tests)
            print('linear',b.name,loss.label,name,len(output),info['misses'],flush=True)
            yield b.summary()|places.text()|info|dict(max_residual=max(x for v,x in output))


def launches(data):
    banks=sets(data)
    count=0
    for sku,loss in (('upper',t.BASE),('rated',t.BASE),('basic',t.BASE),
                     ('highLoss',t.BASE),('lowLoss',t.CROSS),('floor',t.BASE)):
        for sign,V,f,fast in product((-1,1),(4.55,5.1),(570.,1090.),(True,False)):
            count+=1
            css,iss=(9.4,3.) if fast else (10.6,1.)
            b=banks[sku]
            a=m.launch('K'+str(count),b.t.cap,css,iss,-40 if sign<0 else 125,
                       sign,V,4.352,f,.10)
            a[0].update(bank=sku,profile=loss.label,panel='100mV')
            yield ig.pack(data,b,loss,a,startup=True)
    # Pressure on pre-bias waiting, L maximum, source upper bound,
    # startup from zero and integration of short switching events.
    for label,wait,pre,loss,dt in (
            ('warm_wait',True,.30,t.CROSS,.0125), ('warm_now',False,.30,t.CROSS,.0125),
            ('cold',True,0.,t.BASE,.0125),('fine',True,.10,t.BASE,.005),
            ('heavy',True,.10,t.HIGH,.0125)):
        for sign,wire in product((-1,1),(125,-40)):
            count+=1
            b=banks['upper']
            a=m.launch('K'+str(count),b.t.cap,9.4,3.,wire,sign,5.10,8.16,570.,pre,wait=wait,step=dt)
            a[0].update(bank='upper',profile=loss.label,panel=label)
            yield ig.pack(data,b,loss,a,startup=True)


def exercise(data,workers):
    with ProcessPoolExecutor(workers) as pool,TemporaryDirectory()as folder:
        exe=m.s.build(folder,p.compiled('start'))
        for i,row in enumerate(pool.map(m.starting.solve,((exe,x)for x in launches(data)))):
            if i%4==0 or not row['screen']:
                print('start',i,row['bank'],row['screen'],round(row['upper_guard_mV'],4),flush=True)
            yield row|dict(from_F1_ms=ramp.F1_BASE+row['complete_us']*.001,
                          spare_to_930_ms=930.-ramp.F1_BASE-row['complete_us']*.001,
                          legacy_14ms78_spare_us=14780.-row['complete_us'])


def deck(data):
    banks=sets(data)
    for b,loss,place in corners(data):
        yield b,loss,'selected',place,'hf'
    for label in ('rated','upper','floor','life85','lowLoss'):
        for tag in ('fine','crossed'):
            yield banks[label],t.BASE,tag,r.STOCK,'hf'
    for label in ('rated','upper','highLoss'):
        for freq in ('loop','unit','lf'):
            yield banks[label],t.BASE,'selected',r.STOCK,freq


def records(data,b,loss,kind,places,band,rows,ix):
    group=obs.group(data,b,loss,kind,places,band,rows)
    print('step',ix,b.name,kind,loss.label,band,len(rows),'unmet',group['placed_misses'],
          *(round(group[k],5) for k in ('local_min_mV','local_max_mV','hold_mV','falling_mV')),
          flush=True)
    summary=dict(group=ix)|group
    ids={v for k,v in group.items() if k.endswith('_id')}
    worst=[]
    power=[]
    for row in rows:
        if not row['power_ok'] or row['id'] in ids:
            keys=('id','T_path_C','shape','source_mesh_mm','high_A','f_kHz','L_uH','ref_V',
                  'SD_uF','stimulus','all_pads','power_ok')+obs.CHECKS+obs.SOCKET+tuple(m.b_sweep.SW)+wave.CARD
            keys+=tuple(name+x for name in
                ('p_cpu','p_ref','p_host','p_mon','p_card','p_comp','p_sense','p_sense202',
                  'C803',*r.CAP[8:]) for x in ('_lo','_hi'))
            worst.append(dict(group=ix)|{k:row[k] for k in keys})
    legs=cap.package(data,b,loss,None,band)
    for j,name in enumerate(r.CAP):
        peak=max(rows,key=lambda x:x[name+'_peak_A'])
        rms=max(rows,key=lambda x:x[name+'_rms_A'])
        power.append(dict(group=ix,port=name,peak_A=peak[name+'_peak_A'],peak_at=peak['id'],
                          rms_A=rms[name+'_rms_A'],rms_at=rms['id'],series_mW=1000*legs[0,j]*
                          rms[name+'_rms_A']**2,cases=len(rows)))
    return summary,worst,power


def motion(data,workers,write=False,run=m.run_steps):
    summary=[]
    worst=[]
    heat=[]
    with TemporaryDirectory() as tmp,ProcessPoolExecutor(workers) as pool:
        exe=m.s.build(tmp,p.compiled('switch'))
        for i,args in enumerate(deck(data)):
            cmds=obs.step_cmd(data,*args)
            output=run(pool,exe,cmds)
            one,history,power=records(data,*args,output,i)
            summary.append(one)
            worst.extend(history)
            heat.extend(power)
    h.emit('steps',summary,write)
    h.emit('corners',worst,write)
    h.emit('loading',heat,write)



def reduction(data,jobs):
    """Exercise a direct eight-node command on both paths, with extra terminals removed."""
    b=sets(data)['rated']
    n=r.N
    reference=[]
    enlarged=[]
    for row,line in profiles.cases(b.t):
        x=line.split()
        CHECK(len(x)==251,'input form')
        old=p.np.array(list(map(float,x[52:180]))).reshape(2,8,8)
        rl=p.np.zeros((2,n,n))
        rl[:,:8,:8]=old
        rl[0,4,4],rl[1,4,4]=row['series_SD_ohm'],.005
        rl[:,8:,8:]=p.np.eye(n-8)
        observe=p.np.zeros((len(r.OBSERVER),2,n))
        observe[:4,:,:8]=p.np.array(list(map(float,x[182:246]))).reshape(4,2,8)
        for contact,k in (('mon',4),('card',4),('host',3),('sense',1),('ref',3),
                          ('sense202',1),('comp',3),('cpu',1)):
            probe=observe[r.OBSERVER.index(contact)]
            probe[:]=-rl[:,k]
            if k==4:
                probe-=rl[:,3]
        imposed=p.np.zeros((2,n))
        imposed[:,:8]=p.np.array(list(map(float,x[36:52]))).reshape(2,8)
        legs=cap.package(data,b,t.BASE,row)
        # In this diagnostic, impose the common test losses at C155, C201, C204, C801,
        # C803, C156, C157, C179, shared by 3,3,2,1,2,1,1,3 equal loads.
        legs[:,:8]/=p.np.array((3,3,2,1,2,1,1,3))
        direct=' '.join([line,*map(str,legs[:,:8].ravel())])
        reference.append((row,direct))
        caps=[*x[28:36]]+['1']*(n-8)
        caps[r.SW[-1]]='0'
        left=[*x[:28],*caps,*imposed.ravel(),*rl.ravel(),*x[180:182],*observe[:4].ravel(),
              *x[246:251],*legs.ravel(),*([0.]*(5*(n+len(r.OBSERVER)))),*observe[4:].ravel()]
        enlarged.append((row,' '.join(map(str,left))))
    with TemporaryDirectory() as tmp,ProcessPoolExecutor(jobs) as pool:
        exe=m.s.build(tmp,t.dynamic_code(wave.source()))
        a=m.run_steps(pool,exe,reference)
        exe=m.s.build(tmp,p.compiled('reduced'))
        b=m.run_steps(pool,exe,enlarged)
    for row,second in zip(a,b,strict=True):
        names=obs.DENSE+tuple(m.b_sweep.SW)
        if row['SD_uF']:
            names+=('J801_lo','J801_hi')+wave.CARD
        diffs={k:abs(row[k]-second[k])for k in names}
        worst=max(diffs,key=diffs.get)
        CHECK(diffs[worst]<1e-6 and row['id']==second['id'] and
              row['all_pads']==second['all_pads'],(row['id'],worst,diffs[worst]))
        yield dict(id=row['id'],fields=len(names),metric=worst,direct=row[worst],
                   reduced=second[worst],error=diffs[worst],all_pads=row['all_pads'])


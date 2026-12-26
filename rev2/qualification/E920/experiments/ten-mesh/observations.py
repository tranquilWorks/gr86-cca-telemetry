"""Controller replay and signed checks at newly exposed terminals."""
import meshing as h
import routes as r
from routes import m,np
import integrator as ig
import wave
import ramp
import profiles
import mixed
import tens as t
from dataclasses import replace

CHECKS=('local_min_mV','local_max_mV','digital_min_mV','digital_max_mV','cpu_hold_mV',
        'ref_hold_mV','supervisors_mV','sense_pickup_mV','warning_mV')
SOCKET=('socket_min_mV','socket_max_mV','loaded_gap_mV','hold_mV','falling_mV')
DENSE=('peak_A','valley_A','initial_mean_V','prelo','prehi','postlo','posthi',
       'fb_min_ratio','fb_max_ratio','source_lo','source_hi','C201_lo','C204_lo','C801_lo')
LOSS=('mixed','mixedUpper','warm','rated','life70','pressure620')


def assess(row):
    actual_local=[x for x in ('pre','post','source_','c156','c157','c179','C180_','C181_','C182_','C183_')]
    down=[r.CAP[k]+'_' for k in r.DOWN]+['p_'+q+'_' for q in ('cpu','host','ref','sense','sense202','comp')]
    def limits(ports):
        return min(row[z+'lo'] for z in ports),max(row[z+'hi'] for z in ports)
    a,b=limits(actual_local)
    c,d=limits(down)
    h.check(abs(row['J801_lo']-row['p_card_lo'])<1e-10,'socket endpoint')
    gr,gc,gv=map(row.__getitem__,('gRef','gCard','gVin'))
    # Extra differential errors counted in addition to the full ±5 mV.
    # Use maximal opposite ground motions, including the separate Kelvin
    # return of the upper warning comparator. C810 and the switched card
    # monitor are both referenced to ground rather than a fixed supply.
    delta=.815*gr+.807*gc+2.*row['g810']
    obs=dict(local_min_mV=(a-3.255)*1000,local_max_mV=(3.455-b)*1000,
             digital_min_mV=(c-3.005)*1000,digital_max_mV=(3.455-d)*1000,
             cpu_hold_mV=(row['p_cpu_lo']-3.12105)*1e3,ref_hold_mV=(row['p_ref_lo']-3.12105)*1e3,
             supervisors_mV=(min(row['p_sense_lo'],row['p_sense202_lo'])-3.12105)*1e3,
             sense_pickup_mV=(min(row['minimum7'],row['minimum8'])-3.11605-4.38*gr-10.80*row['g810'])*1e3,
             warning_mV=(.003-.815*gr-.920*gv-2.*(row['g810']+row['g811']))*1e3,reference_uV=1e6*gr,card_uV=1e6*gc,C810_uV=1e6*row['g810'],C811_uV=1e6*row['g811'],
             warning_uV=1e6*gv,diff_uV=1e6*delta)
    obs['logic_ok']=bool(row['all_pads'] and min(obs[k] for k in CHECKS)>0)
    if row['SD_uF']>0.:
        u,v=limits(('C803_','C817_','p_card_'))
        obs.update(socket_min_mV=(u-3.005)*1e3,socket_max_mV=(3.455-v)*1e3,
              loaded_gap_mV=(.300-max(row['ref_gap'],row['cpu_gap']))*1e3,
              hold_mV=(min(row['lat7'],row['lat8'])-delta)*1e3,
              falling_mV=(min(row['off7'],row['off8'])-5.12*delta-max(0.,row['extra_gap']))*1e3)
        obs['socket_ok']=bool(wave.card_ok(row) and min(obs[k] for k in SOCKET)>0)
    else:
        obs.update({k:'' for k in SOCKET})
        obs['socket_ok']=True
    obs['power_ok']=obs['logic_ok'] and obs['socket_ok']
    row.update(obs)


def jobs(data):
    cases={b.name:b for b in mixed.trials(data)}
    for label in LOSS:
        b=cases[label]
        for loss in t.LOSSES if label=='mixed' else (t.BASE,t.HIGH,t.CROSS) if label=='mixedUpper' else (t.BASE,):
            yield b,loss,'selected',r.STOCK,'hf'
        if label in ('mixed','mixedUpper'):
            yield b,t.BASE,'fine',r.STOCK,'hf'
            yield b,t.BASE,'crossed',r.STOCK,'hf'
    b=cases['mixed']
    c=b.t.cap
    target=tuple(z*53./sum(c[:4]) for z in c[:4])+tuple(z*38./sum(c[4:7]) for z in c[4:7])+(12.,)
    for original,name,sd in ((b,'off8',8.),(cases['mixedUpper'],'charged',34.788)):
        augmented=replace(original,name=name,t=replace(original.t,name=name,
                    cap=original.t.cap[:7]+(sd,),source='socket pressure'))
        yield augmented,t.BASE,'selected',r.STOCK,'hf'
    anchored=replace(b,name='floor',t=replace(b.t,name='floor',cap=target,source='tightened'))
    for loss in (t.BASE,t.CROSS,t.HIGH):
        yield anchored,loss,'selected',r.STOCK,'hf'
    yield b,t.BASE,'selected',r.STOCK,'loop'
    for p in (r.Assumptions(grid=.05),r.Assumptions(gscale=0.),r.Assumptions(gscale=2.),
              r.Assumptions(mount=False),r.Assumptions(pgnd='U151.3'),
              r.Assumptions(pgnd='U151.4'),r.Assumptions(cpu_ret='U201.40'),r.Assumptions(cpu_ret='U201.41')):
        yield b,t.BASE,'selected',p,'hf'


def step_cmd(data,b,loss,kind,places,band):
    cases=profiles.cases(b.t,custom=profiles.crossed() if kind=='crossed' else None,
                         step=.005 if kind=='fine' else None)
    return [ig.pack(data,b,loss,x,places,band) for x in cases]


def group(data,b,loss,kind,places,band,rows):
    for row in rows:
        assess(row)
    q=wave.summary(b.t,rows,kind)
    summary=t.summary(b,loss,band)|places.text()|q
    summary['placed_ok']=sum(row['power_ok'] for row in rows)
    summary['placed_misses']=len(rows)-summary['placed_ok']
    summary['observed']=len(rows)
    # Preserve the original independent 206.5 mΩ and 50 mV controls.
    # The explicit card probes allow an additional absolute comparison.
    active=[x for x in rows if x['SD_uF']>0.]
    for k,func in (
        ('U801_mA',lambda z:1000.*max(-z['min_U801_A'],z['imax'])),
        ('U801_screen_mV',lambda z:1000.*max(z['gap'],z['imax']*.2065)),
        ('R814_or_C801_socket_mV',lambda z:1000.*z['ref_gap']),
        ('U201_or_U801_socket_mV',lambda z:1000.*z['cpu_gap'])):
        limiting=max(active,key=func)
        summary[k]=func(limiting)
        summary[k+'_id']=limiting['id']
    summary['observed_connected']=len(active)
    for k in CHECKS+SOCKET:
        w=min((row for row in rows if row[k]!=''),key=lambda x:x[k])
        summary[k]=w[k]
        summary[k+'_id']=w['id']
    for k in ('reference_uV','card_uV','warning_uV','diff_uV','C810_uV','C811_uV'):
        summary[k]=max(row[k] for row in rows)
    return summary


def replay(data,tmp,pool):
    base=mixed.make(data,'mixed')
    exe=m.s.build(tmp,ig.motion(True))
    raw=profiles.cases(base.t)
    tests=[ig.pack(data,base,t.BASE,x,collapsed=True) for x in raw]
    expanded=m.run_steps(pool,exe,tests)
    original=m.s.build(tmp,t.dynamic_code(wave.source()))
    direct=m.run_steps(pool,original,t.cmds(data,base,t.BASE))
    for x,y in zip(expanded,direct,strict=True):
        keys=DENSE+tuple(m.b_sweep.SW)
        if x['SD_uF']:
            keys+=('J801_lo','J801_hi')+wave.CARD
        errors={k:abs(x[k]-y[k]) for k in keys}
        key=max(errors,key=errors.get)
        h.check(errors[key]<1e-6 and x['id']==y['id'] and x['all_pads']==y['all_pads'],
                ('eight-state collapse',x['id'],key,errors[key]))
        yield dict(id=x['id'],connected=bool(x['SD_uF']),outputs=len(keys),largest_field=key,
                    old=y[key],collapsed=x[key],absolute_difference=errors[key],admitted=x['all_pads'])


def motion(data,workers,write):
    with m.ProcessPoolExecutor(workers) as pool,m.TemporaryDirectory() as tmp:
        h.emit('collapse',replay(data,tmp,pool),write)
        exe=m.s.build(tmp,ig.motion())
        summary=[]
        extrema=[]
        power=[]
        for idx,(b,loss,kind,places,band) in enumerate(jobs(data)):
            rows=m.run_steps(pool,exe,step_cmd(data,b,loss,kind,places,band))
            g=group(data,b,loss,kind,places,band,rows)
            print('step',idx,b.name,kind,loss.label,band,len(rows),'unmet',g['placed_misses'],
                  *(round(g[k],5) for k in ('local_min_mV','local_max_mV','hold_mV','falling_mV')),flush=True)
            summary.append(dict(group=idx)|g)
            for k,name in enumerate(r.CAP):
                rms=max(rows,key=lambda x:x[name+'_rms_A'])
                peak=max(rows,key=lambda x:x[name+'_peak_A'])
                def mw(row):
                    return 1.e3*row[name+'_rms_A']**2*ig.package(data,b,loss,row,band)[0,k]
                hot=max(rows,key=mw)
                power.append(dict(group=idx,port=name,peak_A=peak[name+'_peak_A'],peak_at=peak['id'],
                             rms_A=rms[name+'_rms_A'],rms_at=rms['id'],series_mW=mw(hot),
                             loss_at=hot['id'],cases=len(rows)))
            ids={v for k,v in g.items() if k.endswith('_id')}
            for row in rows:
                if not row['power_ok'] or row['id'] in ids:
                    keys=('id','T_path_C','shape','source_mesh_mm','high_A','f_kHz','L_uH','ref_V',
                          'SD_uF','stimulus','all_pads','power_ok')+CHECKS+SOCKET+tuple(m.b_sweep.SW)+wave.CARD
                    keys+=tuple(name+x for name in
                                ('p_cpu','p_ref','p_host','p_mon','p_card','p_comp','p_sense','p_sense202',
                                 'C803',*r.CAP[8:]) for x in ('_lo','_hi'))
                    extrema.append(dict(group=idx)|{k:row[k] for k in keys})
        h.emit('steps',summary,write)
        h.emit('corners',extrema,write)
        h.emit('loading',power,write)


def starts(data):
    b={x.name:x for x in mixed.trials(data)}
    i=0
    for title in ('mixedUpper','mixed','mixedBasic'):
        for sign,V,f,fast in m.product((-1,1),(4.55,5.1),(570.,1090.),(True,False)):
            i+=1
            bank=b[title]
            css,iss=(9.4,3.) if fast else (10.6,1.)
            row,txt=m.launch('D'+str(i),bank.t.cap,css,iss,-40 if sign<0 else 125,
                             sign,V,4.352,f,.10)
            row.update(bank=title,profile=t.BASE.label)
            yield ig.pack(data,bank,t.BASE,(row,txt),startup=True)
    for sign,wait in m.product((-1,1),(False,True)):
        i+=1
        bank=b['mixedUpper']
        row,txt=m.launch('D'+str(i),bank.t.cap,9.4,3.,125,sign,5.10,8.16,570.,.30,wait=wait)
        row.update(bank='prebias300',profile=t.CROSS.label)
        yield ig.pack(data,bank,t.CROSS,(row,txt),startup=True)


def launch(data,workers,write):
    with m.ProcessPoolExecutor(workers) as pool,m.TemporaryDirectory() as tmp:
        exe=m.s.build(tmp,ig.startup())
        def sequence():
            for i,d in enumerate(pool.map(m.starting.solve,((exe,x) for x in starts(data)))):
                if i%4==0 or not d['screen']:
                    print('start',i,d['bank'],d['screen'],round(d['upper_guard_mV'],5),flush=True)
                yield d|dict(from_F1_ms=ramp.F1_BASE+d['complete_us']*.001,
                             spare_to_930_ms=930.-ramp.F1_BASE-d['complete_us']*.001,
                             legacy_14ms78_spare_us=14780.-d['complete_us'])
        h.emit('starts',sequence(),write)


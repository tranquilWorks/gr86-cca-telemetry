"""Numerical pressure at the low-frequency ESR endpoint for 18 terminals."""
from keeper import CHECK,h

# The command format is the same for both transistor states. Linearize
# the passive current and charge dynamics between PWM events. Keep the
# current regulator and switching transitions in the actual simulations.
def modes(command):
    import numpy as np
    from basis import r
    x=command.split()
    n=18
    CHECK(x[1]=='0' and n==r.N,'passive comparison')
    caps=np.array(x[28:28+n],float)
    j=28+3*n
    wire=np.array(x[j:j+2*n*n],float).reshape(2,n,n)
    j+=2*n*n+2+8*n
    resistance=np.array(x[j+1:j+3],float)
    package=np.array(x[j+5:j+5+2*n],float).reshape(2,n)
    K=r.K.copy()
    if not caps[4]:
        CHECK(caps[16]==0.,'switch isolation')
        K[:,list(r.SW)]=0.
        caps[list(r.SW)]=1.
    R,L=[a+K.T@np.diag(b)@K for a,b in zip(wire,package)]
    L[0,0]+=float(x[7])
    result=[]
    for ohm in resistance:
        m=R.copy()
        m[0,0]+=float(x[8])+ohm
        top=-np.linalg.solve(L,np.column_stack((m,K.T)))
        bottom=np.column_stack((K/caps[:,None],np.zeros((n,n))))
        pole=np.linalg.eigvals(np.vstack((top,bottom)))
        CHECK(max(pole.real)<1.e-8,'passive stability')
        result.extend(e for e in pole if abs(e)>1.e-8)
    return result


def gain(z):
    return abs(1.+z*(1.+z*(.5+z*(1./6.+z/24.))))


def cases(data):
    import responses as q
    for i,inputs in enumerate(q.deck(data)):
        if inputs[-1]!='lf':
            continue
        b,loss,kind,place,band=inputs
        normal=q.prior_commands(data,*inputs)
        used=q.obs.step_cmd(data,*inputs)
        fine=q.low_frequency(data,*inputs,spacing=.0025)
        def guard(s):
            a=s.split()
            return a[:17]+a[18:]
        for old,main,other in zip(normal,used,fine,strict=True):
            CHECK(guard(old[1])==guard(main[1])==guard(other[1]),'only timestep may change')
            poles=modes(main[1])
            speeds=[float(x[1].split()[17]) for x in (old,main,other)]
            gains=[max(gain(hz*dt)for hz in poles)for dt in speeds]
            coeff=main[0]
            yield dict(group=i,test=b.name,id=coeff['id'],SD_uF=coeff['SD_uF'],
                       f_kHz=coeff['f_kHz'],coarse_ns=1000*speeds[0],step_ns=1000*speeds[1],
                       half_ns=1000*speeds[2],max_pole_per_us=max(map(abs,poles)),
                       coarse_gain=gains[0],step_gain=gains[1],half_gain=gains[2],
                       coarse_loss=gains[0]>1.+1.e-8,
                       step_hash=coeff['stimulus'],half_hash=other[0]['stimulus']),main,other


def runs(data,jobs,write=False):
    import responses as q
    rows=list(cases(data))
    h.emit('integration',(x for x,_,_ in rows),write)
    chosen={i for i,(d,_,_) in enumerate(rows) if d['id']=='0AFTC05788'}
    for test in ('rated','upper','highLoss'):
        for loaded in (False,True):
            ids=[i for i,(v,_,_)in enumerate(rows) if v['test']==test and bool(v['SD_uF'])==loaded]
            for field in ('max_pole_per_us','coarse_gain','f_kHz'):
                chosen.add(max(ids,key=lambda i:rows[i][0][field]))
            chosen.add(ids[-1])
    def selection(u):
        return [rows[j][u]for j in sorted(chosen)]
    with q.m.TemporaryDirectory()as tmp,q.m.ProcessPoolExecutor(jobs)as pool:
        exe=q.m.s.build(tmp,q.p.compiled('switch'))
        main,half=(q.m.run_steps(pool,exe,selection(u)) for u in (1,2))
    values=[]
    for dic,left,right in zip(selection(0),main,half,strict=True):
        CHECK(left['id']==right['id']==dic['id'],'same control')
        ref=bool(dic['SD_uF'])
        keys=q.obs.CHECKS+(q.obs.SOCKET if ref else ())
        for r in (left,right):
            q.obs.assess(r)
        key=max(keys,key=lambda k:abs(left[k]-right[k]))
        values.append(dict(group=dic['group'],test=dic['test'],id=dic['id'],SD_uF=dic['SD_uF'],
                           step_hash=dic['step_hash'],half_hash=dic['half_hash'],
                           step_min_mV=min(left[k]for k in keys),
                           half_min_mV=min(right[k]for k in keys),
                           step_pass=left['power_ok'],half_pass=right['power_ok'],
                           worst_shift_key=key,worst_shift_mV=abs(left[key]-right[key]),
                           step_A=left['peak_A'],half_A=right['peak_A']))
    h.emit('halved',values,write)


def review(read,near):
    run=read('integration')
    fine=read('halved')
    tests=('rated','upper','highLoss')
    CHECK(len(run)==99 and all(sum(r['test']==x for r in run)==33 for x in tests),
          'low-frequency coverage')
    ids={(x['test'],x['id']):x for x in run}
    CHECK(len(ids)==99,'stimulus')
    for d in run:
        CHECK(0.<float(d['coarse_ns'])<=12.5 and float(d['step_ns'])==5.
              and float(d['half_ns'])==2.5 and
              max(float(d[x])for x in ('step_gain','half_gain'))<=1.+1.e-8
              and (float(d['coarse_gain'])>1.+1.e-8)==(d['coarse_loss']=='True'),
              'fixed-state integration step')
    CHECK({(x['test'],float(x['SD_uF'])>0)for x in fine}==
          {(t,l)for t in tests for l in (True,False)},'substep coverage')
    for y in fine:
        x=ids[y['test'],y['id']]
        CHECK(all(x[k]==y[k]for k in ('group','test','id','SD_uF','step_hash','half_hash'))
              and y['step_pass']==y['half_pass'] and float(y['worst_shift_mV'])>=0.,
              'substep agreement')
        near(float(y['step_min_mV'])-float(y['half_min_mV']),0.,
             float(y['worst_shift_mV'])+1.e-7)
    print('Coarse RK4 growth cases, halved comparisons and largest mV change',
          sum(x['coarse_loss']=='True'for x in run),len(fine),
          max(float(y['worst_shift_mV'])for y in fine))

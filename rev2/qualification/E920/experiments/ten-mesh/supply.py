"""Check shared temperatures, nominal step endpoints and in-range U151 input."""
from dataclasses import replace
from itertools import product
from types import SimpleNamespace
import transfer as tr
from transfer import h


def common(data,n,temp,name,tol):
    import routes as r
    import tens,mixed
    # Same no-additional-age large ceramics and 80% C801 on each plate.
    # At room use the tabulated MNA point itself. At the hot endpoint
    # challenge the plausible high side of the allowed capacitance.
    m=r.m
    if n==8:
        vals=m.low(data,temp=temp,age=1.,k801=.80,hz=100000,tolerance=tol)
        return SimpleNamespace(name=name,t=SimpleNamespace(cap=vals,temp=temp))
    u10=data[tens.TY,temp,3.46,100000][1]*tol
    u22=data[m.M22,temp,3.46,100000][1]*tol
    b=mixed.make(data,name,temp=temp,age=1.,u10=u10,u22=u22)
    c=list(b.t.cap)
    c[6]=.80*m.C801_BASE
    return replace(b,t=replace(b.t,cap=tuple(c),k801=.80))


def inputs(data,n):
    from opening import selected
    seed=dict(selected())['V11960']
    # Interleave an intermediate controller tuple and the high reference,
    # slow-clock corner. The U801 bundle includes the old 6.5 mOhm in the
    # eight-port version. The mixed version resolves the wires explicitly.
    for name,temp,scale,tol,res in (('room',25,.78,1.,(.09,.155)),
                                    ('hot',125,1.1,1.10,(.16,.20)),
                                    ('cold',-40,.542,1.10,(.125,.20))):
        item=common(data,n,temp,name,tol)
        for source,ohm,shape in product((4.70,4.84,5.10),res,('middle','slow')):
            cmd=seed|dict(temp=temp,copper=scale,v=source)
            if shape=='middle':
                cmd.update(f=750.,L=6.80,sg=0,esr=.005,esl=.0007)
            for cap in (item.t.cap[7],8.16):
                key=shape+'-'+('ceramics' if cap>9. else 'fixture')
                yield 's'+str(int(round(100*source))),cmd,item,dict(
                    case=key,name=name,amp=1.,ohm=ohm+(.0065 if n==8 else 0.),
                    switch=cap)


def results(n,data):
    def schedule(n,unused):
        yield from inputs(data,n)
    for row in tr.generate(n,data,fn=schedule):
        middle=row['panel'].startswith('middle')
        fitted=row['panel'].endswith('ceramics')
        row.update(source_V=int(row['controller'][1:])*.01,
                   f_kHz=750. if middle else 570.,L_uH=6.8 if middle else 8.16,
                   tolerance=1. if row['scene']=='room' else 1.1,
                   RON_mOhm=row['U801_mOhm']-(6.5 if n==8 else 0.),
                   clears_cap_floors=(fitted and row['local_uF']>=53. and row['remote_uF']>=38.
                                      and row['socket_uF']>=12.),
                   port_headroom_mV=1e3*min(row['host_min_V']-3.005,3.455-row['host_max_V'],
                                            row['card_min_V']-3.005,3.455-row['card_max_V']))
        yield row


def check(n):
    rows=tr.read('transfer-service'+str(n))
    tr.verify(rows,n,False,service=True)
    h.check(len(rows)==72,'U801 service coverage')
    adverse={}
    for x in rows:
        v=lambda k:float(x[k])
        cap=(x['panel'].endswith('ceramics') and v('local_uF')>=53. and
             v('remote_uF')>=38. and v('socket_uF')>=12.)
        exposure=1e3*min(v('host_min_V')-3.005,3.455-v('host_max_V'),
                          v('card_min_V')-3.005,3.455-v('card_max_V'))
        h.check(x['caps_C']==x['path_C'] and v('source_V') in (4.70,4.84,5.10)
                and abs(v('U801_mOhm')-v('RON_mOhm')-(6.5 if n==8 else 0.))<1.e-7
                and v('step_fraction')==1. and v('slew_us')==.1 and v('setpoint_mA')==183.67
                and str(cap)==x['clears_cap_floors'] and abs(exposure-v('port_headroom_mV'))<1.e-6,
                'simultaneous hypotheses')
        key=(x['panel'],x['scene'],x['source_V'],x['RON_mOhm'])
        h.check(key not in adverse,'unique scenario')
        adverse[key]=(cap and exposure>0. and v('sampled_mA')>244.)
    h.check(any(adverse.values()),'disputed current excess')
    print('Nominal edge and service supply,',n,'ports,',sum(adverse.values()),
          'over 244 mA at cut offsets with C floors and observed port guards')

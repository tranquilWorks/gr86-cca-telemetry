"""Independent differential U1401 step. Neither controller is a vendor model.

Reproduce the surrogate bandwidth and passive components, but bias to a
DC operating point. Simultaneously solve every retained electrode and both
feedback arms against the local analog return and the switch power return.
"""
import argparse
from functools import lru_cache
from itertools import product
import math
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import numpy as np
from passive import AG, PG, HERE, E, node, unpack, coupling, path, render

DEFAULT=HERE
# E9.20 alternative test. The designation is not an authorization to fit.
# Oppose top and bottom errors and the specified two endurance allowances.


def trace(folder,issued,mode,port,sign,ff,scale,bank_R,chip_R,drift,leak,
          host,refine=1.,jump=.1,offset=0.,wire=.2,stub=0.,bw=2500.,zeta=.5,
          step_time=5.,prefix=None,array=False,candidate=False,load=None,
          foot_shift=None,return_shift=None,wire_limit=0.):
    sites,cu,_=unpack(folder,issued,mode,array,candidate)
    assert sign in (-1,1) and port in path.PLUGS and refine>=1.
    low=sign<0
    # Positive host makes the divider foot high relative to AGND.
    control=.8*(1.+sign*.01)
    assert (foot_shift is None)==(return_shift is None)
    vcmd=control-host*1.e-6
    fuser=.25 if low else .001
    local=.00085 if low else .00055
    if load is not None:
        local=load*.001
    before=local+(.075 if not low else 0.)
    after=local+(.075 if low else 0.)
    r1=4990*(1.+sign*(.0001+.000250+.0005))
    r2=360*(1.+sign*(.001+.00125+.001+.01/360))
    r3=1000*(1.-sign*(.0001+.000250+.0005))
    trim=(14.3 if candidate else 14. if issued else 14.1)+offset
    # Installed aggregate before the measured board copper. For the
    # split case both parallel legs move in the same adverse direction.
    r4=trim-sign*drift+wire_limit
    k=r4/trim
    top=r1+r2
    if low:
        top=1./(1./top+1./40.e6)
    beta=(r3+r4)/(r3+r4+top)
    g=1./beta
    if candidate:
        assert 6.24 < g < 6.30
    # Include the DC displacement between R1404 and analog ground by
    # inserting it physically at the bottom terminal. The port voltage
    # also moves relative to that analog reference. No double debit.
    if foot_shift is not None:
        assert candidate and host==0.
        vcmd=control
    w=math.tau*bw
    bank=(6.9*.2+94*.512)*1.e-6
    step=min(jump/6.,.075)/refine
    deck=['E920 distributed terminal challenge']
    add=deck.append

    def pin(name):
        assert name in sites,name
        return node(name)

    # Keep all of the power copper in the nodal solution, including
    # shared return and independent capacitor discharge current.
    for j,(a,b,r) in enumerate(cu):
        add(f'Rfoil{j} {pin(a)} {pin(b)} {scale*r:.15g}')

    out=pin('U1401.8')
    ag=pin(AG)
    fb=pin('U1401.5')
    add(f'Vset cmd 0 {vcmd*g:.15g}')
    add(f'Efeedback fbscaled 0 {fb} {ag} {g:.15g}')
    add(f'Gint 0 state cmd fbscaled {w*w*bank:.15g}')
    add('Cint state 0 1')
    add(f'Edamp demand state cmd fbscaled {2*zeta*w*bank:.15g}')
    add('Rdrive demand control 1')
    add(f'Cdrive control 0 {1/(5*w):.15g}')
    add(f'Gdrive 0 {out} control 0 1')
    add(f'Ibias {fb} {ag} {sign*150e-9:.14g}')

    for ref,r in (('R1401',r1),('R1402',r2),('R1403',r3),
                  ('R1404',r4 if issued else k*(trim-4.1)),
                  ('R1409',20. if issued else 16.)):
        end=pin(ref+'.2')
        if ref=='R1404' and foot_shift is not None:
            add(f'Vshift footbias {end} {foot_shift*1e-6:.15g}')
            end='footbias'
        add(f'{ref} {pin(ref+".1")} {end} {r:.15g}')
    if not issued:
        for ref in ('R1410','R1411'):
            add(f'{ref} {pin(ref+".1")} {pin(ref+".2")} {8.2*k:.15g}')
    feeds=[('C1409',1.)] if issued else [('C1409',.55),('C1416',.45)]
    if array:
        feeds=[(pin,.25) for pin in ('C1409','C1416','C1417','C1418')]
    for ref,ratio in feeds:
        add(f'{ref} {pin(ref+".1")} {pin(ref+".2")} {ff*ratio*1e-9:.15g}')
        if low:
            add(f'Rir{ref} {pin(ref+".1")} {pin(ref+".2")} {40.e6/ratio:.15g}')
    # Off leakage acts at the true source after R1409. It is worst
    # on the lower voltage edge only in the split-source case.
    drain=pin('Q1402.3')
    src=pin('Q1402.2')
    add(f'Ioff {drain} {src} {leak*1.e-6}')
    if low:
        add(f'Iaux {pin("R531.1")} 0 .00115')
        add('Ibiasin device 0 .00085')
    def cap(ref,top,ret,u,r):
        mid='m'+ref
        if r:
            add(f'Rcap{ref} {top} {mid} {r}')
        else:
            mid=top
        add(f'{ref} {mid} {ret} {u*1.e-6}')
    for j,u in ((4,47.*.512),(5,47.*.512),(6,2.2*.2),(7,4.7*.2)):
        ref='C140'+str(j)
        cap(ref,pin(ref+'.1'),pin(ref+'.2'),u,chip_R if j<=5 else 0.)
    cap('C502',pin('C502.1'),pin('C502.2'),.1,.003)
    cap('C504',pin('C504.1'),pin('C504.2'),10.*.2,.003)
    cap('C532',pin('C532.1'),pin('C504.2'),.010*.2,.003)
    add(f'Lin {pin("U501.1")} device {98*wire}n')
    add(f'Rfet device u501sense {fuser}')
    add(f'Vmeasure u501sense {pin("U501.15")} 0')
    add(f'R507 {pin("R507.1")} eout .0207')
    add(f'Ls eout {pin("R507.2")} {22*wire}n')
    # The L matrix comes from the physical Oil5V paths. Keep the harness
    # capacitance an explicit additional control rather than a default.
    ind=coupling(mode).copy()
    active=path.ENDS.index(port)
    use=[i for i,t in enumerate(path.ENDS) if t==port or t not in path.PLUGS]
    for i in use:
        if i!=active:
            ind[i,i]+=.10
    for i in use:
        name=path.ENDS[i]
        tap=f'oil{i}'
        ret=pin(name+'.2')
        add(f'Lpath{i} {pin(name+".1")} {tap} {ind[i,i]}n')
        for j in use:
            if j>=i:
                continue
            mag=ind[i,j]/math.sqrt(ind[i,i]*ind[j,j])
            assert abs(mag)<1.
            add(f'Kcross{i}_{j} Lpath{i} Lpath{j} {mag:.15g}')
        if name==port:
            if return_shift is not None:
                add(f'Voutlet portbias 0 {-return_shift*1.e-6:.15g}')
                add(f'Eport port portbias {tap} {ret} 1')
            else:
                add(f'Eport port 0 {tap} {ret} 1')
            add(f'Cext {tap} {ret} {max(1.e-13,stub*1e-6)}')
            add(f'Istep {tap} {ret} PWL(0 {before} {step_time}u {before} {step_time+jump}u {after})')
        else:
            cap(name,tap,ret,.94 if i==0 else 64. if i==1 else .35,bank_R if i==1 else .003)
    tap='footbias' if foot_shift is not None else pin('R1404.2')
    add(f'Efoot foot 0 {tap} {ag} 1')
    add(f'Ereg reg 0 {out} {ag} 1')
    add(f'Epick pick 0 {out} {pin("R1401.1")} 1')
    add(f'Ebottom lower 0 {pin("R1403.1")} {pin("R1403.2")} {1./r3:.15g}')
    add('.options method=gear maxord=2 reltol=1e-6 abstol=1e-11 vntol=1e-8')
    # No UIC. Require a stable initial value before the current change.
    add(f'.tran {step}u 1m 0 {step}u')
    values=dict(pre_V=f'find v(port) at={step_time-.5}u',
                precheck_V='find v(port) at=1u',
                post_V='find v(port) at=999u',
                min_V='min v(port)',max_V='max v(port)',
                reg_min='min v(reg)',reg_max='max v(reg)',
                foot_min='min v(foot)',foot_max='max v(foot)',
                pick_min='min v(pick)',pick_max='max v(pick)',
                peak_A='max v(control)',sink_A='min v(control)',
                switch_peak='max i(Vmeasure)',switch_min='min i(Vmeasure)',
                feedback_V='find v(fbscaled) at=1u',
                divider_A='find v(lower) at=1u',idle_A='find v(control) at=1u')
    for tag,request in values.items():
        add(f'.meas tran {tag} {request}')
    add('.end')
    data='\n'.join(deck)+'\n'
    if prefix:
        assert not prefix.resolve().is_relative_to(E)
        prefix.write_text(data)
    with TemporaryDirectory()as d:
        test=Path(d,'whole.cir')
        test.write_text(data)
        p=subprocess.run([os.environ['NGSPICE'],'-b',test],cwd=d,capture_output=True,
                         text=True,timeout=600)
        raw={key.lower():float(v)for key,v in re.findall(
            r'^([a-zA-Z_]+)\s*=\s*([-0-9.eE+]+)',p.stdout,re.M)}
        if p.returncode or set(k.lower() for k in values)-set(raw):
            raise ValueError((p.stdout[-1000:],p.stderr[-1000:]))
        m={k:raw[k.lower()]for k in values}
        delta=abs(m.pop('precheck_V')-m['pre_V'])
        bound=abs(m.pop('feedback_V')-g*vcmd)
        assert delta<2.e-6 and bound<2.e-6,(delta,bound)
        # Regulator source must supply pre-step steady demand, divider, gate
        # leakage and local bias. Varying mesh shape cannot change KCL.
        divider=m['divider_A']
        base=before+(.002 if low else 0.)+divider+leak*1.e-6+sign*150e-9
        kcl=abs(m['idle_A']-base)
        assert kcl<.1e-6,(m['idle_A'],base)
    upper=m['reg_max']*m['peak_A']/(4.65*.70)+.005
    assert all(math.isfinite(v) for v in m.values())
    return dict(board='candidate' if candidate else 'array' if array else 'issued' if issued else 'unfitted',
                mode=mode,port=port,local_mA=local*1e3,foot_shift_uV=foot_shift,
                outlet_shift_uV=return_shift,wire_limit_ohm=wire_limit,
                switch_spare_mA=1000.*(.080-m['switch_peak']),source_spare_mA=1000.*(.480-upper),
                step=sign,feed_nF=ff,resistance=scale,C507_ESR=bank_R,
                TCJ_ESR=chip_R,installed_ohm=trim,drift_ohm=drift,off_uA=leak,
                imposed_uV=host,step_ns=step*1000.,slew_us=jump,harness_uF=stub,
                bandwidth=bw,damping=zeta,lead_nH_per_mm=wire,
                **m,kcl_nA=1.e9*kcl,settled_uV=1.e6*delta,servo_uV=1.e6*bound,
                guard_mV=1e3*min(m['min_V']-4.905,5.095-m['max_V']))

def designs(issued,candidate=False):
    # All four outlets on both edges. Use the original 125 K stress on
    # each installed value. Host-only bias is separated from the local
    # transfer, which the passive stamping includes in the network.
    ff_cases=(206.8,233.2) if issued else (392.,408.)
    delta=14.*(.001+.003125)+2*(.005*14.+.05)+.05 if issued else .32
    if candidate:
        assert issued
        delta=14.3*(.0005+.00125)+2*(.005*14.3+.05)+.05
    # The low-resistance and .4 cases test the underdamped release.
    envelopes=(('nominal',.4,.012,.020),('grid',1.,.012,.020),
               ('fine',1.,.012,.020),('fine',1.,.096,.210))
    for (mode,scale,rb,rt),step,feed,port in product(
            envelopes,(-1,1),ff_cases,path.PLUGS):
        leak=10. if step<0 else 0.
        # Host maximum drives the output low. Minimum drives it high.
        yield 'outlets',dict(issued=issued,mode=mode,port=port,sign=step,ff=feed,
                scale=scale,bank_R=rb,chip_R=rt,drift=delta,leak=leak,
                host=75. if step<0 else -10.)
    for (mode,scale,rb,rt), step in (
           (envelopes[0],1),(envelopes[1],1),(envelopes[2],-1),(envelopes[3],-1)):
        low=step<0
        base=dict(issued=issued,mode=mode,port='J704' if low else 'J701',sign=step,
                  ff=ff_cases[0],scale=scale,bank_R=rb,chip_R=rt,drift=delta,
                  leak=10. if low else 0.,host=75. if low else -10.)
        for v in (0.,100.,250.,350.,500.):
            yield 'offset',dict(base,host=-step*v)
        for v in (2.,4.):
            yield 'resolution',dict(base,refine=v)
        for n,v in [('jump',1.),('wire',1.),('stub',100.),('bw',1500.),
                    ('zeta',.35),('bw',5000.),('step_time',15.)]:
            yield n,dict(base,**{n:v})
        # Do not apply arbitrary lifetime debits as characterized service.
        for drift,off in ((.32,10.),(.36,50.),(.40,100.),(.50,250.)):
            yield 'drift',dict(base,drift=drift,leak=off if low else 0.)


def installed(folder,cases):
    import outlet
    static=list(outlet.rows(folder))
    # For each actual network, carry adverse signed returns to the
    # complete step. Bound the winner across meshes and both endpoints
    # of the gain interval, then cross-pair the two remote errors as a
    # distinct pressure. This makes no DCDC-IQ, EMI or timing claim.
    assert len(static)==96
    for label,base in cases:
        if label!='outlets':
            continue
        low=base['sign']<0
        z=[r for r in static if r['port']==base['port']+'.2' and r['sign']==-base['sign']]
        assert len(z)==12
        for tag in ('paired','opposed','expanded'):
            extra=(tag=='expanded')
            rows=[r for r in z if extra or r['group']=='selected']
            if tag=='paired':
                pair=max(rows,key=lambda r:r['loss_uV'])
                foot,port=pair['foot_uV'],pair['port_uV']
            else:
                s=-base['sign']
                foot,port=(s*max(s*r[k] for r in rows)
                    for k in ('opposing_foot_uV','opposing_port_uV'))
            args=dict(base,host=0.,foot_shift=foot,return_shift=port)
            yield tag,args
            if tag=='paired':
                # Include the sparse oil load, no sender and the 300 µA
                # extraction control in addition to the full fixture.
                for load in (0.,.30,5.10/20.499+5.10/100.):
                    yield 'tap',dict(args,load=load)
                yield 'third',dict(args,drift=base['drift']+.1215)
                yield 'trace',dict(args,wire_limit=.05 if low else 0.,refine=2.)
            if tag=='opposed' and base['port']==('J704' if low else 'J701'):
                yield 'check',dict(args,refine=4.)


def run(folder,issued,workers=1,array=False,candidate=False):
    import concurrent.futures
    assert 1<=workers<=4

    def single(item):
        label,args=item
        out=trace(folder,array=array,candidate=candidate,**args)
        return dict(case=label,start_us=args.get('step_time',5.),**out)

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers)as pool:
        result=[]
        cases=list(designs(issued,candidate))
        if candidate:
            cases.extend(installed(folder,cases))
        for j,row in enumerate(pool.map(single,cases),1):
            result.append(row)
            if j%16==0:
                print('PGND/AGND',row['board'],j,
                      'minimum guard',min(x['guard_mV'] for x in result),file=sys.stderr,flush=True)
    return result


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('board',choices=['issued','unfitted','array','candidate'])
    cli.add_argument('--folder',type=Path,default=DEFAULT)
    cli.add_argument('--workers',type=int,default=1)
    a=cli.parse_args()
    if not __debug__:
        raise SystemExit('Assertions required')
    sys.stdout.write(render(run(a.folder,a.board in ('issued','candidate'),a.workers,a.board=='array',a.board=='candidate')))

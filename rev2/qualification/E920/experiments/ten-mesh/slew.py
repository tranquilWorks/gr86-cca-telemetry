"""Necessary finite-interval host-slew tests with independent charge integration."""
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from itertools import product
import transfer as tr
from transfer import h
import remedy
import supply

WINDOWS=(.1,1.,4.,10.,20.,40.)


def instrument(n):
    src=remedy.source(n)
    def add(marker,more):
        nonlocal src
        h.check(src.count(marker)==1,'port probe')
        src=src.replace(marker,marker+'\n'+more)

    add("const double unload=stod(name.substr(name.find('#')+1));",r'''        ofstream port("port"); port<<setprecision(16);
        auto store=[&](double a,double g,double i,double drop,const State &st){
            if(a>=-unload-10. && a<65.){
                double mean=MEAN;
                port<<a<<' '<<g*1e3<<' '<<i<<' '<<drop<<' '<<mean*1e3<<'\n';
            }
        };'''.replace('MEAN','st.v[4]' if n==8 else
                         '(c[4]*st.v[4]+c[16]*st.v[16])/(c[4]+c[16])'))
    add('visit(a1,i1,d1,endv.u[3],'+('endv.v[K_card]' if n==17 else 'endv.u[4]')+');',
        '                    store(a0,startv.u[3],i0,d0,x);store(a1,endv.u[3],i1,d1,next);')
    return src


def stimuli(data,n):
    import mixed
    from opening import selected
    # Exact occupied 4.84 V room-temperature scenario and the two
    # corresponding 8.16 uF fixtures, plus a slower release at equal load.
    for tag,kw,b,opts in supply.inputs(data,n):
        if tag=='s484' and opts['case'].startswith('middle') and opts['name']=='room':
            for speed in (.10,15.,80.):
                yield tag,kw,b,opts,speed
    # Allow comparison to minimum-capacitance pressure independent of
    # temperature coincidence. Duplicate the existing host-only schedule.
    tag='V11960'
    kw=dict(selected())[tag]
    b=mixed.make(data,'minimum',temp=-55)
    for cap,sw,speed in product((b.t.cap[7],34.788),(.09,.2065),(.09,15.,50.,80.)):
        yield tag,kw,b,dict(case='lower',name=b.name,amp=1.01,ohm=sw,switch=cap),speed


def calc(directory,meta):
    from routes import np
    path=Path(directory)/'port'
    t,H,I,D,U=np.fromstring(path.read_text(),sep=' ').reshape((-1,5)).T
    # Trace contains both sides of each solver interval. Keep the last
    # value at each time for the delayed term. A maximum over endpoint
    # pairs is a witness, not an assurance against unsampled excursions.
    h.check(np.diff(t).min()>-1e-8,'solver timestamp')
    t=np.maximum.accumulate(t)
    C=meta['socket_uF']
    load=meta['setpoint_mA']
    h.check(abs(load-183.67)<1.e-8 and len(t)>5000,'socket load')
    avg=(I[1:]+I[:-1])/2.-load
    dU=np.cumsum(avg*np.diff(t)/C)
    err=np.abs(dU-(U[1:]-U[0])).max()
    h.check(err<.010,'internal charge discrepancy '+str(err))
    # V=H-D is the socket. eta=V-U is the voltage from the card
    # measurement point to the capacitance-weighted internal voltage.
    eta=H-D-U
    jmax=int(np.argmax(I))
    dc=(244.-load)/C
    for delta in WINDOWS:
        take=t>t[0]+delta
        a=t[take]-delta
        step=lambda y: y[take]-np.interp(a,t,y)
        dh=step(H)
        du=step(U)
        d0=np.interp(a,t,D)
        de=step(eta)
        limit=dc*delta+50.-d0+de
        spare=limit-dh
        margin=dc*delta-du+50.-D[take]
        h.check(np.abs(spare-margin).max()<1.e-7,'host identity')
        i=int(np.argmin(spare))
        k=int(np.argmax(dh))
        yield dict(window_us=delta,tight_start_us=a[i],tight_loss_mV=d0[i],
                   eta_change_mV=de[i],internal_dV_mV=du[i],host_dV_mV=dh[i],
                   internal_limit_mV_us=dc,host_limit_mV_us=limit[i]/delta,
                   tight_host_mV_us=dh[i]/delta,margin_mV=spare[i],
                   steepest_host_mV_us=dh[k]/delta,steepest_at_us=a[k],
                   max_mean_current_mA=load+C*du.max()/delta,
                   peak_current_mA=I[jmax],peak_loss_mV=D.max(),charge_error_uV=err*1e3)


def produce(n,data):
    import mixed
    with TemporaryDirectory() as folder:
        exe=mixed.m.s.build(folder,instrument(n))
        for j,(tag,kw,b,opts,fall) in enumerate(stimuli(data,n)):
            inp,meta=tr.command(n,data,tag,kw,b,opts,f'{n}H{j:03d}#{fall}')
            (Path(folder)/'input').write_text(inp+'\n')
            subprocess.run([exe,'input','result'],cwd=folder,check=True,timeout=60)
            name=inp.split()[0]
            for i,result in enumerate(calc(folder,meta)):
                yield dict(id=name+'_'+str(i),source_V=kw['v'],fall_us=fall,**meta,**result)


def check(n):
    from collections import Counter
    import csv
    with (h.HERE/f'transfer-slew{n}-HOLD.csv').open() as f:
        rows=list(csv.DictReader(f))
    h.check(len(rows)==len({r['id'] for r in rows})==28*len(WINDOWS)
            and Counter(float(r['window_us'])for r in rows)=={w:28 for w in WINDOWS},'host windows')
    failed=0
    for r in rows:
        f=lambda k:float(r[k])
        s=(244.-f('setpoint_mA'))/f('socket_uF')
        limit=s*f('window_us')+50.-f('tight_loss_mV')+f('eta_change_mV')
        h.check(r['status']=='HOLD' and None not in r and int(r['branches'])==n and
                abs(limit-f('host_dV_mV')-f('margin_mV'))<1.e-6 and
                abs(limit-f('host_limit_mV_us')*f('window_us'))<1.e-6 and
                f('charge_error_uV')<10. and f('max_mean_current_mA')<=f('peak_current_mA')+.1,
                'independent host slope')
        if f('margin_mV')<0.:
            failed+=1
            h.check(f('peak_current_mA')>244. or f('peak_loss_mV')>50.,'slew counterexample')
    print(n,'ports,',len(rows),'time apertures,',failed,'exceed host slope condition')

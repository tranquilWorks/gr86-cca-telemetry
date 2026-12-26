"""Conditional U801 load and slew screening under a separate host edge."""
from itertools import product
import transfer as tr
from transfer import h
from pathlib import Path
import csv,subprocess
from tempfile import TemporaryDirectory


def source(n):
    # Fix rising slew. Change just the duration of the final unloading edge.
    # No change to the event schedule of the converter or the card demand.
    src=tr.code(n)
    def swap(old,new,c=1):
        nonlocal src
        h.check(src.count(old)==c,old)
        src=src.replace(old,new)
    swap('const double interval=hold+45.;','''const double interval=hold+45.;
        const double unload=stod(name.substr(name.find('#')+1));
        if(!(unload>=.085 && unload<=200. && edge<=.11))throw runtime_error("timing");''')
    swap('hold-edge','hold-unload',4)
    swap('a=(hold-s)/edge;da=-1/edge;', 'a=(hold-s)/unload;da=-1/unload;')
    swap('rel>=-edge-1e-8','rel>=-unload-1e-8')
    return src


def draw(n,books,data):
    from opening import selected
    import routes as r
    import mixed
    from types import SimpleNamespace
    tag='V11960'
    kw=dict(selected())[tag]
    # Keep 256's 4+2+1 population, physical charge and component temperatures.
    # The integrated fixed-loss solver still uses the reference profile losses.
    if n==8:
        for label,temp,copper in (('cold',-40,.542),('room',25,.78),('hot',125,1.1),('upper',125,1.1)):
            cap=(r.m.high(extra=1.608) if label=='upper' else
                 r.m.low(data,temp=temp,age=.85,k801=.40,hz=100000))
            t=SimpleNamespace(t=SimpleNamespace(cap=cap,temp=temp))
            for ron,extra in product((.09,.125,.16,.2065),(0.,3.12)):
                if label=='upper' and extra>0:continue
                yield kw|dict(temp=temp,copper=copper),t,dict(case='actual256',name=label,amp=1.01,
                    ohm=ron,switch=cap[7]+extra),.09
    # Original V11960 is in the same low-control, high-resistance family
    # as the command at the physical minimum. Both boards use its 4.55 V
    # source and 570 kHz carrier. Ramp the two host groups together.
    low=books['minimum']
    upper=books['upper']
    for b in (low,upper):
        capacitances=(8.,b.t.cap[7],34.788)
        for bank,ohm in product(capacitances,(.09,.2,.2065)):
            for slew in (.09,5.,10.,15.,20.,25.,35.,50.,80.,120.,200.):
                yield kw,b,dict(case='fall',name=b.name,amp=1.01,switch=bank,ohm=ohm),slew
        for ohm in (.09,.125,.16,.2,.2065):
            for bank in (8.,8.16,9.,10.,11.,12.,13.,14.,16.,18.,22.,26.,28.,30.,32.,34.788):
                yield kw,b,dict(case='socket',name=b.name,amp=1.01,switch=bank,ohm=ohm),.09
    # At ≤244 mA physically limit card draw or the common host increment.
    # The forced 183.67 mA, ±1% cases remain separate. Altering one load
    # does not qualify another.
    for bank,ohm in product((8.,low.t.cap[7],34.788),(.09,.2,.2065)):
        for card_mA in (90.,110.,125.,140.,155.,165.,175.,181.834,183.67,185.506):
            yield kw,low,dict(case='card',name=low.name,amp=1.01,switch=bank,ohm=ohm,
                             current=card_mA*.001),.09
        for ratio in (.25,.375,.5,.625,.75,.875,.99,1.,1.01):
            yield kw,low,dict(case='host',name=low.name,amp=ratio,switch=bank,ohm=ohm,
                             rise=.09),.09


def output(n,data):
    import mixed
    books={t:mixed.make(data,t,temp=v) for t,v in (('minimum',-55),('hot',125))}
    books['upper']=mixed.make(data,'upper',delta=1.608)
    seen={}
    with TemporaryDirectory() as folder:
        exe=mixed.m.s.build(folder,source(n))
        for i,(kw,b,params,slew) in enumerate(draw(n,books,data)):
            text,meta=tr.command(n,data,'V11960',kw,b,params,f'{n}r{i:04d}#{slew}')
            bare=str(slew)+' '+text.split(' ',1)[1]
            if bare not in seen:
                (Path(folder)/'input').write_text(text+'\n')
                subprocess.run([exe,'input','result'],cwd=folder,check=True,timeout=60)
                with (Path(folder)/'result').open() as f:
                    obs,=csv.DictReader(f,fieldnames=tr.FIELDS)
                h.check(obs['id']==text.split()[0] and obs['samples']=='27','probe cadence')
                seen[bare]=obs
            obs=seen[bare]
            peak=max(float(obs['peak_feed_mA']),-float(obs['trough_mA']))
            gap=float(obs['max_abs_mV'])
            active=peak<244. and gap<50.
            prior=(peak*.2065<50. and active)
            # Weighted internal plate voltage on the two switch-side
            # capacitors, independent of resistance or series inductance.
            window=meta['setpoint_mA']
            cap=meta['socket_uF']
            yield dict(id=text.split()[0],reuse=obs['id'],**meta,fall_us=slew,
                       effective_host_mA=457.93*meta['step_fraction'],
                       slope244_mV_us=(244.-window)/cap,
                       slope_mV_us=(float(obs['peak_feed_mA'])-window)/cap,
                       margin244_mA=244.-peak,margin50_mV=50.-gap,
                       previous_guard_mV=50.-peak*.2065,joint=active,historic=prior,
                       **{k:float(v) for k,v in obs.items() if k!='id'})


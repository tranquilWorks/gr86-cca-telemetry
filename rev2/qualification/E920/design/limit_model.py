"""Warm-source pressure tests. Extra paired limiters are deliberately unfitted.

All trials retain the fitted display network, harness and both fuse probes.
The overdrive estimate is a bandwidth sensitivity, not a vendor macromodel.
"""
from pathlib import Path
import re
import sys
import tempfile
import numpy as np
from prereg import E
import tracker_model as m
sys.path.insert(0,str(E/'case'))
import source
from inlet import require


def network(feed,out,k,amps,ohm,lag,ind,cp,iq,local):
    # Passive R and hard, one-way current saturation. Measure the
    # resistive/saturating element on its own side of the feedthrough C.
    # The incremental positive overdrive above Iset R is a first-order
    # high-pass sensitivity. No delay is credited on recovery.
    s=f"""
R{k}iq {feed} 0 {12./iq}
L{k}feed {feed} {k}in {ind}u
V{k}probe {k}in {k}p 0
B{k}lim {k}p {out} I={{clip(v({k}p,{out})/{ohm},0,{amps})}}
C{k}c {k}in {out} {cp}p
"""
    if local:
        s+=f"C{k}in {k}in 0 {local}u\n"
    if lag:
        s+=f"""B{k}diff {k}e 0 V={{max(0,v({k}p,{out})-{amps*ohm})}}
R{k}h {k}e {k}f 1k
C{k}h {k}f 0 {lag}n
B{k}a {k}p {out} I={{max(0,v({k}e,{k}f)/{ohm})}}
"""
    return s


def setup(g):
    dc=m.initial(g)
    require(dc['vin5']>10. and dc['display_box']>7.,'raw precondition')
    return dc


def powered(s,dc):
    # Guess the initial state using the resistor solution. The full circuit
    # still solves its own operating point. Do not set UIC or change the
    # native controller initial conditions or any acceptance threshold.
    z=re.sub(r'^\.nodeset .+\n','',s,flags=re.M)
    for k,v in dc.items():
        if re.fullmatch(r'[a-z][a-z0-9_]*',k) and k not in ('time','ptimer','allow_d'):
            z=z.replace('.control',f'.nodeset v({k})={v}\n.control')
    return z


class Preload(Exception):
    """The physical fixture requires actual initial display current."""


def evaluate(spec,*,main=.671,aux=.819,ohm=.18,lag=0.,ind=.005,cp=300.,iq=.001,
             raw=False,watts=0.,eta=.80,local=0.):
    measures={}
    dc_guess={}
    def install(*x,adjust,observe,**kw):
        folder=x[0]
        def modified(s):
            s=adjust(s)
            def edit(find,repl):
                nonlocal s
                require(s.count(find)==1,'deck anchor '+find)
                s=s.replace(find,repl)
            if watts:
                expr,=[l for l in s.splitlines()if l.startswith('Bdisplay display_box ')]
                edit(expr,f'Bdisplay display_box 0 I={{{watts}/{eta}/max(7.,v(display_box))*clip(v(display_box)/6.,0,1)}}')
            if not raw:
                for a,b,k,amps in (('PROTECTED_12V','main_load','zp',main),('dnew','defuse','za',aux)):
                    src=network(a,b,k,amps,ohm,lag,ind,cp,iq,local)
                    if k=='zp':
                        edit('C103 PROTECTED_12V 0',src+'C103 main_load 0')
                        edit('R109 PROTECTED_12V BUCK_FEED','R109 main_load BUCK_FEED')
                    else:edit('Rdpass drect defuse ',src+'Rdpass drect dnew ')
            if not raw or watts:
                g=s
                if not raw:
                    for name,end in [('zp','main_load'),('za','defuse')]:
                        g=re.sub('^B'+name+'lim .*',f'R{name}trial {name}p {end} {ohm}',g,flags=re.M)
                        g=re.sub('^B'+name+'a .*','',g,flags=re.M)
                if watts:
                    seed=setup(re.sub('^Bdisplay display_box .*',expr,g,flags=re.M))
                    g=powered(g,seed)
                dc=setup(g)
                if watts:
                    amps=watts/(eta*dc['display_box'])
                    if abs(spec[6]-amps)>1.e-6:raise Preload(amps)
                dc_guess.update({4:dc['vin5'],17:dc['display_box']})
                s=powered(s,dc)
            if not raw:
                edit('\nquit\n','\nwrdata limiter.txt v(zpin) v(main_load) i(vzpprobe) v(zain) v(defuse) i(vzaprobe)\nquit\n')
            return s

        def captured(*v):
            r=observe(*v)
            t=v[0]
            require(max(np.diff(t))<spec[-1]*1.001e-6,'limiter time resolution')
            require(.3<v[11][0]<.59,'energized main path')
            if not raw or watts:
                measures['dc_error_V']=max(abs(v[k][0]-dc_guess[k]) for k in (4,17))
                require(measures['dc_error_V']<.001,'running state differs from reference')
            else:
                measures['dc_error_V']=''
            if watts:
                load=watts/(eta*v[17])
                require(abs(load[0]-spec[6])<.0005,'display power precondition')
                require(min(v[17])>=7.,'CPL outside model')
            measures['max_display_A']=max(load) if watts else spec[6]
            measures['box_first_V']=v[17][0]
            measures['F1_max']=max(abs(v[11]+v[18]))
            # The step fixture first sits at 12.6 V for 20 us. Integrate
            # the partial first interval explicitly from that exact edge.
            start=20.e-6
            j=np.searchsorted(t,start,side='right')
            require(t[j-1]<=start<t[j] and spec[0]=='step','cycle edge')
            for fuse,current in (('F101',v[11]),('F1101',v[18]),('F1',v[11]+v[18])):
                ci=float(np.interp(start,t,current))
                e=.5*(t[j]-start)*(ci*ci+current[j]**2)+np.trapezoid(current[j:]**2,t[j:])
                measures[fuse+'_cycle_uA2s']=e*1.e6
            if not raw:
                t2,mp,mo,mi,ap,ao,ai=np.loadtxt(folder/'limiter.txt',skiprows=1).T
                require(np.array_equal(t,t2),'misaligned inlet capture')
            for k,ip,op,current in ([('main',mp,mo,mi),('aux',ap,ao,ai)] if not raw else
                                     [('main',v[3],v[3],None),('aux',v[21],v[21],None)]):
                drop=ip-op
                p=drop*current if not raw else np.zeros_like(t)
                measures[k+'_maxdrop_V']=max(drop)
                measures[k+'_min_delta_V']=min(drop)
                measures[k+'_start_V']=drop[0]
                measures[k+'_end_V']=drop[-1]
                measures[k+'_peak_A']=max(current) if not raw else ''
                measures[k+'_max_V']=max(ip)
                measures[k+'_min_V']=min(ip)
                measures[k+'_mJ']=1000.*np.trapezoid(p,t) if not raw else ''
                measures[k+'_max_W']=max(p) if not raw else ''
                require(min(p)>=-1e-7,'limiter returned energy')
            return r
        return m.orig(*x,adjust=modified,observe=captured,**kw)
    old,previous=source.display.fitter,source.protected.solve
    try:
        if not raw:source.display.fitter=lambda *a:old(*a,extra_mA=1000.*iq)
        with tempfile.TemporaryDirectory() as tmp:
            for _ in range(4):
                try:
                    r=source.test(install,Path(tmp),m.lead,spec)
                    break
                except Preload as correction:
                    spec=(*spec[:6],float(correction.args[0]),*spec[7:])
            else:raise ValueError('no consistent display initial current')
    finally:
        source.display.fitter=old
        source.protected.solve=previous
    require(abs(measures['F1_max']-r['peak_both'])<1.e-9,'simultaneous current')
    return {**r,**measures}

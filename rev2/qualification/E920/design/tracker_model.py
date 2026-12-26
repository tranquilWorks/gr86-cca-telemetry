"""Linear tracking hypothesis on both live feeds. No substitution authorized.

Reuse the candidate harness, hot/warm path and display deck. Extend the
source through a second pulse. Report both the input and actuator challenges,
including ideal-amplifier assumptions that are violated by the experiment.
"""
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from prereg import E,read


import numpy as np
sys.path.insert(0,str(E/'buck'))
import input_protected as pp
import input_display as disp
from input_check import get
from inlet import require
lead=next(r for r in get('tvslead',E/'buck','watch-') if r['candidate']=='candidate')
orig=pp.solve


def initial(deck):
    # Solve an ideal-ratio reference to seed the running DC branch. DO NOT
    # impose an initial voltage, UIC or forced gate in the pass simulation.
    short=re.sub(r'wrdata wave.txt .*','wrdata wave.txt all',
                 re.sub(r'\.tran .*', '.tran .025u .1u 0 .025u',deck))
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        (root/'guess.cir').write_text(short)
        proc=subprocess.run([os.environ.get('NGSPICE','ngspice'),'-n','-b','guess.cir'],
                            cwd=root,capture_output=True,text=True,timeout=600)  # Host scheduling guard, independent of transient stop and timestep.
        require(proc.returncode==0 and 'aborted' not in proc.stdout+proc.stderr,proc.stderr[-900:])
        data=root/'wave.txt'
        require(data.is_file(),'display precondition')
        q=data.read_text().splitlines()
        return dict(zip(q[0].split(),map(float,q[1].split()),strict=True))

def fill(s,dc,case,guess):
    ns={k:v for k,v in dc.items() if re.fullmatch(r'[a-z][a-z0-9_]*',k) and k not in ('time','ptimer','allow_d')}
    for p,o,a in (('dq','defuse','pre1101'),('mq','mqout','protected_12v')):
        vin=dc[a]
        vo=dc[o]+guess
        j=dc['b'+p+'dummy#branch']
        delta=vin-vo
        require(delta>.03 and j>0., "unpowered load estimate")
        beta=case.get('kp',6)*(1+case.get('z',.01)*delta)
        u=math.sqrt(2*j/beta)
        delta-=2*j*case.get('fet_r',.01)
        x=u if u<delta else delta/2+j/(beta*delta)
        pole=-case.get('vto',1.6)-x
        ns.update({p+'src':vo,p+'ref':vo,p+'pole':pole,p+'plus':vo,p+'minus':vo,
          p+'oa':vin+pole,p+'gate':vin+pole,p+'pr':vin,p+'nr':vin+pole})
        if case.get('zv'):
            lo=vin-case['zv']
            close=vin-(vin-vo)*case['sense']-case.get('to_lo',0.)*case['zv']
            ns.update({p+'lo':lo,p+'tap':vin,p+'damp':vin,p+'plus':close,p+'minus':close,p+'bc':vo-.56,
                       p+'bd':vo,p+'em':vo})
    t=re.sub(r'^\.nodeset .+\n','',s,flags=re.M)
    for k,v in ns.items():t=t.replace('.control',f'.nodeset v({k})={v}\n.control')
    return t



def seed(s,case):
    t=s
    for p,o,a,r in (('dq','defuse','pre1101',115),('mq','mqout','PROTECTED_12V',case['r'])):
        # DC guesses omit the compensator current, which is solved later.
        t=re.sub(r'\.model '+p+r'p pmos.*?\.nodeset v\('+o+r'\).*?\n',
                 f'B{p}dummy {a} {o} V={{(v({a})+{r*case.get("to_lo",0.)*case.get("zv",4.7)/case.get("rin",33.)})*{10/(r+10)}}}\n'
                 f'B{p}bias {a} 0 I={{max(0,(v({a})-5)/4700)}}\n'
                 f'R{p}dummy {a} 0 {r+10}k\n',t,flags=re.S)
    sample=t.replace('v(mqout) v(pre1101)','v(ov_bad) v(clamp105)')
    dc=initial(sample)
    if not (10.<dc['vin5']<12.6 and 7.<dc['display_box']<12.6):
        # A different display load can land the unrestricted DC solve on the
        # unpowered branch. Use the 700 mA branch only to initialize Newton.
        # The actual load and limits in the transient remain unchanged.
        pilot=re.sub(r'Bdisplay display_box 0 I=\{[0-9.]+\*','Bdisplay display_box 0 I={0.7*',sample)
        for node,hint in [('pre1101',11.03),('defuse',10.15),('display_box',9.81),
                          ('dpost',9.97),('drect',11.23)]:
            pilot=re.sub(rf'v\({node}\)=[.0-9]+',f'v({node})={hint}',pilot)
        dc=initial(pilot)
        require(10.<dc['vin5']<12.6 and 7.<dc['display_box']<12.6,'unpowered guess')
    # Select a converged running operating point. Only the Newton hints
    # differ between attempts. No rejected transient is restarted or clipped.
    for number,guess in enumerate((0.,-.01,.01,-.025,.025,-.05,.05,-.08,.08),1):
        circuit=fill(s,dc,case,guess)
        try:
            point=initial(circuit)
        except ValueError:
            continue
        if 10.<point['vin5']<12.6 and 7.<point['display_box']<12.6:
            return circuit,number
    raise ValueError('no powered initial condition')



def device(p,s,o,init,*,kp=6,vto=1.6,fs=1,z=.01,offset=0.,r=215,c=.22,k=.33,
           ci=12.,rin=33.,speed=1.,iso=68,cd=47.,rd=10.,rf=2.,clipq=.05,hyst=.01,
           dci=33.,dc=1.5,reset='active',sink=1.,delta=.60,bf=120.,fet_r=.010,sense=1.,match=0.,cmcap=0.,zv=None,iq=.75,bcap=.1,zr=95.,br=4700.,arm=2.,to_lo=0.):
    assert reset in ('active','transistor','diode','none')
    swing=4.85
    a=init*r/(10+r)
    raw=f'''
.model @p pmos(level=1 kp={kp} vto=-{vto} lambda={z} rd={fet_r} rs={fet_r})
M@p @src @gate {s} {s} @p L=1u W=1u
V@q @src {o} 0
C@d {s} {o} {50*fs}p
C@g {s} @gate {1000*fs}p
C@m @gate {o} {100*fs}p
R@b {s} @gate 1meg
R@edge {s} @damp {rd}
C@edge @damp 0 {cd}n
B@bias {s} 0 I={{max(0,(v({s})-5)/4700)}}
R@ref {s} @ref 10k
R@div @ref 0 {r}k
B@recenter @ref 0 I={{clip((v(@ref)-{hyst}-{r/(10+r)}*v({s}))/{rf},0,{clipq})}}
C@lag @ref 0 {c}u
R@plus {o} @plus {rin}k
R@minus @ref @minus {rin}k
C@p @pr @plus {ci}n
C@n @nr @minus {ci}n
R@p {s} @pr {rin*k}k
R@n @oa @nr {rin*k}k
C@p1 @plus {s} 5p
C@n1 @minus {s} 5p
B@amp 0 @pole I={{clip((v(@plus,@minus)+{offset})*{.0062831853*speed},-{.00065*speed},{.00065*speed})}}
R@pole @pole 0 15.915meg
C@pole @pole 0 100p
B@anti @pole 0 I={{.1*(v(@pole)-clip(v(@pole),-{swing},-.05))}}
B@drive @oa {s} V={{clip(v(@pole),-{swing},-.05)}}
R@gate @oa @gate {iso}
.nodeset v({o})={a} v(@src)={a} v(@ref)={a} v(@plus)={a} v(@minus)={a} v(@pole)={-vto-.4} v(@gate)={init-vto-.4}
'''
    if to_lo:
        assert sense==.12 and to_lo==.16 and rin==33.
    if reset=='none':
        raw=re.sub(r'B@recenter .*', '',raw)
    if reset=='diode':
        raw=re.sub(r'B@recenter .*',
                   f'D@reset @ref {s} @fast\n.model @fast d(is=2u n=1.2 rs=1 cjo=100p)',raw)
    if reset=='transistor':
        # Drive a second high-side divider off a diode drop and the input.
        # Bias relies on emitter follower action and AC bootstrap.
        replace=f'''
R@bd {s} @bd {10000/sink}
R@bl @bc 0 {r*1000/sink}
D@bd @bd @bc @diode
C@bd {s} @bc 0.22u
R@em @ref @em 5
Q@shunt 0 @bc @em @pnp
.model @diode d(is={2.e-14*math.exp((.6-delta)/.026)} n=1 rs=1 cjo=4p)
.model @pnp pnp(is=2.e-14 bf={bf} vaf=60 ikf=.16 re=.1 rb=10 cjc=5p cje=15p tf=.5n tr=25n)
'''
        raw=re.sub(r'B@recenter .*',replace,raw)
    if sense!=1.:
        dist=rin*sense/(1.-sense)
        adj=1./(.1-1./(rin+dist))
        raw=raw.replace(f'R@ref {s} @ref 10k',f'R@ref {s} @ref {adj}k')
        if to_lo:
            assert sense+to_lo<1.
            # E96 resistor trial on the attenuated pair.
            dist=5.49
            raw=raw.replace(f'@ref {adj}k','@ref 13.7k')
            raw=raw.replace('@em 5\n','@em 5.1\n')
            raw+=f"""
R@spos @plus @lo 24.9k
R@sneg @minus @lo 24.9k
"""
        raw+=f"""
R@spi {s} @plus {dist*(1+match)}k
R@sni {s} @minus {dist*(1-match)}k
"""
        raw=raw.replace(' 5p\nB@amp',f' {5+cmcap}p\nB@amp')
    if zv:
        # The gate sink current returns to the local negative
        # supply. Add clamps at the floating op amp inputs. Model the bias
        # path from local negative supply to the common negative return.
        v=f'v({s},@lo)'
        low=f'min(-.05,-{v}+.15)'
        ready=f'clip(({v}-{arm})/.2,0.,1.)'
        clipper=f'clip(v(@pole),{low},-.05)'
        raw=re.sub(r'B@bias .*',f"""
R@drop @lo 0 {br}
C@drop {s} @lo {bcap}u
B@drain {s} @lo I={{{iq}m*clip({v}/1.8,0,1)}}
B@shunt {s} @lo I={{max(0,({v}-{zv})/{zr})-max(0,(-{v}-.6)/2)}}
B@ls @lo @plus I={{max(0,(v(@lo,@plus)-.3)/50)}}
B@rs @lo @minus I={{max(0,(v(@lo,@minus)-.3)/50)}}
B@lp @plus {s} I={{max(0,(v(@plus,{s})-.3)/50)}}
B@rp @minus {s} I={{max(0,(v(@minus,{s})-.3)/50)}}
V@tap {s} @tap 0
B@extra {s} @lo I={{max(0,-i(V@tap))}}
""",raw)
        raw=re.sub(r'B@drive .*', f'B@drive @oa @tap V={{{ready}*{clipper}}}',raw)
        raw=re.sub(r'B@anti .*', f'B@anti @pole 0 I={{.1*(v(@pole)-{clipper})}}',raw)
    else:
        raw+='B@const @lo 0 V={v('+s+')-5}\n'
    # Keep the complete block inside the temporary precondition substitution.
    stop,=[v for v in raw.splitlines() if v.startswith('.nodeset ')]
    raw=raw.replace(stop+'\n','')+'\n'+stop+'\n'
    return raw.replace('@',p)

def setup(s,control,case,plateau,extra,report):
    def sub(a,b):
        nonlocal s
        require(s.count(a)==1,'replace '+a)
        s=s.replace(a,b)
    if control:
        q=device('mq','PROTECTED_12V','mqout',11.6,**case)
        sub('R109 PROTECTED_12V BUCK_FEED','R109 mqout BUCK_FEED')
        sub('C103 PROTECTED_12V 0',q+'\nC103 mqout 0')
        cfg=dict(case,r=115,c=case['dc'],ci=case['dci'])
        line,=[l for l in s.splitlines() if l.startswith('.nodeset v(defuse)=')]
        initial=float(re.search(r'v\(defuse\)=([.0-9]+)',line).group(1))
        q=device('dq','pre1101','defuse',initial,**cfg)
        q+='\nRdcbox dpost 0 100meg\n'
        q+='.nodeset v(pre1101)='+str(initial)+'\n'
        delta=initial*10/(cfg['r']+10)
        new=re.sub(r'(v\((?:defuse|dpost|display_box)\)=)([.0-9]+)',lambda m:m[1]+str(float(m[2])-delta),line)
        sub(line,new)
        sub('Rdpass drect defuse ','Rdpass drect pre1101 ')
        sub('Cd1102 defuse 0',q+'\nCd1102 defuse 0')
        s=re.sub(r'v\(vin5\)=[0-9.]+','v(vin5)=11.01 v(bias)=11.01 v(active)=1 v(release)=6.8',s)
        # Preserve reported channel count. Re-use the inactive snubber taps.
        sub(' v(ov_bad) v(clamp105) ',' v(mqout) v(pre1101) ')
    line,=[q for q in s.splitlines()if q.startswith('VBAT BAT breturn PWL(')]
    a=line.split()
    t1=float(a[-6][:-1])
    t3=float(a[-2][:-1])+plateau-20.
    a[-4],a[-2]=f'{t1+plateau:.12g}u',f'{t3:.12g}u'
    if extra>0.:
        tm=t1-20.
        a[-1]=a[-1][:-1]
        dt=extra-2*tm-50.
        require(dt>=0.,'inter-edge low interval')
        a.extend([f'{t3+dt}u','12.6',f'{t3+dt+tm}u','16.0',f'{t3+dt+tm+50}u','16.0',f'{t3+extra}u','12.6)'])
    sub(line,' '.join(a))
    old,=[q for q in s.splitlines()if q.startswith('.tran ')]
    _,step,end,z,h=old.split()
    sub(old,f'.tran {step} {float(end[:-1])+plateau-20.+extra:.12g}u {z} {h}')
    if control:
        s,report['nodeset_tries']=seed(s,case)
        taps=' '.join(' '.join(f'v({p}{node})' for node in ['plus','minus','gate','ref','lo'])+
                      f' i(v{p}q)'for p in ('mq','dq'))
        sub('\nquit','\nwrdata pass.txt '+taps+'\nquit')
    return s

def test(work,case,control=True,profile='full',v=16.,t=20.,dt=.025,d=.70,cap=120.,plateau=20.,extra=0.,kind='hot'):
    report={}
    def install(*a,adjust,observe,**kw):
        def capture(*y):
            z=observe(*y)
            tm,raw,blocked,out,vin,vgs,bias,gate,sense,en,active,fuse,ava,stage,fet,filt,pre,box,current,rect,_,efuse,post=y
            expected=(120.+2*t+plateau+extra)*1.e-6
            require(abs(tm[-1]-expected)<1.e-10 and np.all(np.diff(tm)>0.),'truncated repeat')
            report.update(EN_ground_V=min(en),EN_supply_V=min(vin-en),initial_display_A=current[0],
                          op_VIN_delta_V=np.ptp(vin[tm<19.e-6]),turned_off=int(min(active)<.5))
            if control:
                traces=np.loadtxt(work/'pass.txt',skiprows=1)
                require(np.array_equal(tm,traces[:,0]),'probe skew')
                for prefix,base,s,o in (('main',1,out,filt),('display',7,pre,efuse)):
                    plus,minus,g,ref,lo,load=traces[:,base:base+6].T
                    # Evaluate both rails of the floating amplifier.
                    # Report the distance to the nearest supply before any IC extension.
                    lower=np.minimum(plus,minus)-lo
                    upper=s-np.maximum(plus,minus)
                    heat=(s-o)*load
                    vals=dict(VCC_min=min(s-lo),VCC_max=max(s-lo),CM_hi_V=min(upper),CM_lo_V=min(lower),VGS_V=max(abs(s-g)),
                              reset_V=max(ref-s),pass_W=max(heat),pass_A=max(load),reverse_A=max(0.,-min(load)),
                              pass_mJ=1e3*np.trapezoid(np.maximum(heat,0.),tm),
                              high_stop_us=1e6*np.trapezoid((s-g<=.051)*1.,tm),
                              low_stop_us=1e6*np.trapezoid((g<=lo+.151)*1.,tm))
                    report.update({prefix+'_'+k:v for k,v in vals.items()})
                report.update(main_diff=max(out-filt),display_diff=max(pre-efuse),
                 main_reverse=max(0.,-min(out-filt)),display_reverse=max(0.,-min(pre-efuse)),main_dc=out[0]-filt[0],display_dc=pre[0]-efuse[0])
            report['main_A']=fuse[0];report['initial_V']=vin[0]
            return z
        try:
            return orig(*a,adjust=lambda s:setup(adjust(s),control,case,plateau,extra,report),observe=capture,**kw)
        except ValueError as e:
            raise RuntimeError(str(e)) from e
    pp.solve=disp.fitter(install,'native',kind,cap,0.,extra_mA=1.25 if control else 0.)
    try:
        r=pp.run_case(work,lead,4.,profile,v,t,d,dt)
        return {k:float(v) if isinstance(v,np.number) else v for k,v in dict(**r,**report).items()}
    finally:
        pp.solve=orig


def solve_pass(circuit,name='stage'):
    """Independent startup or loaded fixed point of one trial actuator."""
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)
        (path/(name+'.cir')).write_text(circuit)
        proc=subprocess.run([os.environ.get('NGSPICE','ngspice'),'-n','-b',name+'.cir'],
                            cwd=path,capture_output=True,text=True,timeout=90)
        require(proc.returncode==0 and 'aborted' not in proc.stdout+proc.stderr,proc.stderr[-900:])
        traces=np.loadtxt(path/'stage.txt',skiprows=1,ndmin=2)
        require(np.isfinite(traces).all(),'non-finite stage')
        return traces.T

def stage(actuator,stimulus,analysis,channels,temperature):
    return f"""E920 linear pass sensitivity, HOLD
.func clip(a,l,h) {{min(h,max(l,a))}}
.options method=gear maxord=2 reltol=1e-5 abstol=1n vntol=1u
.temp {temperature}
{actuator}
{stimulus}
{analysis}
.control
run
set wr_vecnames
set wr_singlescale
set numdgt=11
wrdata stage.txt {channels}
quit
.endc
.end
"""

def dc_load(d,routes,case,tj):
    """F1 minimum with a 1 A equivalent other branch, incl. all common losses."""
    f=lambda k:float(d[k])
    v=f('F1_V')
    g=f('stress')
    p=f('load_A')*5.1/f('eta')+f('extra_power_W')
    common=.1+g*routes['F101.1']
    before=.12+.24+g*(routes['D101.2']+routes['Q101.2'])
    after=.05+.035+g*(routes['R109.1']+routes['R110.1']+routes['U121.21'])
    upstream=v-.005-f('drop_V')-common
    # DC precondition only. .nodeset does not force a voltage.
    dev=device('mq','s','o',upstream-.40,**case)
    load=f"""Vs in 0 {upstream}
Rpre in s {before+common}
Rpost o pin {after}
Bdemand pin 0 I={{{p}/max(8,v(pin))+{f('total_aux_A')}}}
.nodeset v(pin)={upstream-.8} v(s)={upstream-.3}
"""
    x=solve_pass(stage(dev,load,f'.dc Vs {upstream} {upstream} 1',
                 'i(Vs) v(s) v(o) v(pin) v(mqgate) i(vmqQ)',tj))
    assert x.shape==(7,1)
    a,neg,vs,vo,pin,gate,load=x[:,0]
    current=-neg
    duty=f('peak_duty')
    rms=math.sqrt((current**2+f('ripple_RMS_A')**2)*(1-duty)+.80**2*duty)
    assert abs(upstream-a)<1e-6 and 8.0<pin<upstream
    assert abs(load-(p/pin+f('total_aux_A')))<.00002
    return dict(F1_V=v,drop=f('drop_V'),foil=g,load_A=f('load_A'),eta=f('eta'),ripple=f('ripple_RMS_A'),
                duty=duty,reset=case['reset'],divider_k=case['r'],offset=case.get('offset',0.),
                diode_shift=case.get('delta',.60),temp=tj,I_A=current,bias_A=current-load,drop_V=vs-vo,
                VGS=vs-gate,local_V=pin,RMS=rms,local_spare_V=pin-10.,rms_spare_mA=1000.*(.60-rms),
                loss_W=(vs-vo)*load,decision='HOLD')

def cold(side,case,edge,c,amp,late,micro):
    """Unpowered trial, not the full harness. Nonnegative source throughout."""
    # Idealize a 5 V local floating supply and disable actuation below 4 V.
    # The CMV screen still applies above 5 V. No load-current term at 0 V.
    main=side=='main'
    if not main:case=dict(case,r=115,c=case['dc'],ci=case['dci'])
    dev=device('mq','s','o',0.,**case)
    dev=re.sub(r'^\.nodeset .+\n','',dev,flags=re.M)
    dev=dev.replace('V={clip(v(mqpole),','V={clip((v(s)-4.)/.8,0,1)*clip(v(mqpole),')
    limit=.79 if main else .89
    target=10. if main else 7.
    end=10.+edge
    duration=8_000. if main else 40_000.
    awake=late*.001
    load=f"""Vs in 0 PWL(0 0 10u 0 {end}u 12.6)
Rpre in s .5
Rpost o pin .05
Ctest pin 0 {c}u
Bdemand pin 0 I={{{amp}*clip(v(pin)/6,0,1)*clip((time-{awake})/.0001,0,1)}}
"""
    fields='i(Vs) v(s) v(o) v(pin) v(mqgate) v(mqplus) v(mqminus) i(vmqq) v(mqlo)'
    t,neg,s,o,v,gate,pos,inv,act,lo=solve_pass(stage(dev,load,
               f'.tran {micro}u {duration}u 0 {micro}u',fields,27.))
    assert t[-1]>=duration*.999999e-6 and max(abs(v[:2]))<.001
    valid=s-lo>=1.8
    cm=min(min((s-np.maximum(pos,inv))[valid]),min((np.minimum(pos,inv)-lo)[valid]))
    heat=np.maximum((s-o)*act,0.)
    below=t[v<target]
    peak=max(abs(neg))
    return dict(side=side,reset=case['reset'],rise_us=edge,bank_uF=c,A=amp,load_ms=late,step_us=micro,
                peak_A=peak,source_spare_mA=1000.*(limit-peak),last_low_ms=1000.*below[-1],
                final_V=v[-1],pass_W=max(heat),pass_mJ=1.e3*np.trapezoid(heat,t),
                common_mode_spare_V=cm,max_VCC=max(s-lo),cm_off=min(np.minimum(pos,inv)-lo),excess_mA=max(0.,1000.*(peak-limit)),decision='HOLD')

def routes():
    s=read('supply-HOLD.csv')
    return {k:max(float(t['self_mOhm'])for t in s if t['port']==k)/1000 for k in sorted({j['port']for j in s})}

def keyed(supply,key,step,abuse,case):
    import input_keyed as primary
    saved=primary.build
    def insert(*args):
        s=saved(*args)
        q=device('mq','PROTECTED_12V','mqout',0.,**case)
        q=re.sub(r'^\.nodeset .+\n','',q,flags=re.M)
        q=q.replace('V={clip(v(mqpole),','V={clip((v(PROTECTED_12V)-4.)/.8,0,1)*clip(v(mqpole),')
        require('R109 PROTECTED_12V BUCK_FEED' in s and 'C103 PROTECTED_12V 0' in s,'native insertion')
        s=s.replace('R109 PROTECTED_12V BUCK_FEED','R109 mqout BUCK_FEED')
        s=s.replace('C103 PROTECTED_12V 0',q+'\nC103 mqout 0')
        s=s.replace('\nquit','\nwrdata pass.txt v(PROTECTED_12V) v(mqout) i(Vmqq) v(mqplus) v(mqminus) v(mqgate) v(mqref) v(mqlo)\nquit')
        return s
    primary.build=insert
    try:
        with tempfile.TemporaryDirectory()as d:
            work=Path(d)
            rows=list(primary.solve(work,('native',supply,key,step,abuse)))
            t,a,b,load,pos,inv,gate,ref,lo=np.loadtxt(work/'pass.txt',skiprows=1).T
            assert np.isfinite([a,b,load,pos,inv,gate,ref,lo]).all()
            for i,z in enumerate(rows):
                selected=(t>=.084*i)&(t<=.069+.084*i)
                mask=(a-lo>=1.8)&selected
                upper=a-np.maximum(pos,inv)
                lower=np.minimum(pos,inv)-lo
                cm=min(min(upper[mask]),min(lower[mask]))
                power=(a-b)*load
                z.update(name='trial',reset=case['reset'],attenuation=case['sense'],
                         cm_spare_V=cm,full_min=min(lower[selected]),vcc=max((a-lo)[selected]),negative_VGS=min((a-gate)[selected]),
                         positive_VGS=max((a-gate)[selected]),ref_surplus=max((ref-a)[selected]),
                         reverse_A=max(0.,-min(load[selected])),reverse_V=max(0.,max((b-a)[selected])),
                         pass_W=max(power[selected]),pass_mJ=1.e3*np.trapezoid(np.maximum(power[selected],0.),t[selected]))
            return rows
    finally:
        primary.build=saved

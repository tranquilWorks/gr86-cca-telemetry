"""Illustrative FET charge paths. All comparisons use differential V(G,S)."""
from pathlib import Path
from tempfile import TemporaryDirectory
import re,os,subprocess
from itertools import product
from plant import BASE
from inlet import require


def solve(top,branch,delay,leak,polarity,nom,c,ce,rise,lim,pull,cap,check=False):
    # Rcharge in kohm. Dead time before X returns can leave G negative.
    # Q1 drain and Q2 gate leakage are kept independent, with gate current
    # terminating on S. No source/body clamp credit is taken during release.
    r=pull*(1.+.035*polarity)
    bleed=16.-1.23*polarity
    cgate=cap*(1.+.06*polarity)
    time=12000.
    drop=.75 if nom>.5 else .12
    end=time+20.
    initial=-(leak+10.)*r*.001
    sky=4.65 if polarity==1 else 5.10
    # Substitute the Q2 turn-on response only as sensitivity. This is
    # deliberately a conductance law rather than a purported SPICE model.
    net=f"""Q1402 negative source and positive command displacement
Vx x 0 pwl(0 0 {delay}u 0 {delay+rise}u {sky})
R1408 x gate {r}k
I1 gate 0 {leak}u
I2 gate src 10u
C1411 gate 0 {cgate}p ic={initial}
Cgs gate src {ce*.9}p ic={initial}
Cgd gate drain {ce*.10}p ic={initial-5.10}
Cg1 gate 0 6p ic={initial}
Vrule on 0 pwl(0 0 12000u 0 12000.005u 1)
Bpull gate 0 I=V(on)*min({lim}m,max(0,V(gate))*{lim}m/.20)
Bbleed drain src I=V(drain,src)*(1e-11+min(1,max(0,(V(gate,src)-{nom})/(2.5-{nom})))^2/{drop})
R1409 reg drain {bleed}
Rlead src foot .05
R1410 foot gr {2.*branch}
R1411 foot gr {2.*branch}
Vref gr 0 {top}
Cout reg 0 {c}u ic=5.1
Ch reg fb .408u ic=4.292
Rh reg fb 5355.42
Rl fb foot {1011.60-branch}
Evgs gs 0 gate src 1
.options method=gear maxord=2 reltol=1e-6
.tran 1u {end}u 0 1u uic
.meas tran fbmin MIN V(fb)
.meas tran fblow FIND V(fb) at=11999u
.meas tran terminal FIND V(reg) at=11999u
.meas tran vmax MAX V(gs)
.meas tran vmin MIN V(gs)
.meas tran source_max MAX V(src)
.meas tran source_min MIN V(src) FROM=12000u
.meas tran weak MIN V(gs) FROM=1000u TO=11999u
.meas tran debug MIN V(gate) FROM=1000u TO=11999u
.meas tran on_time WHEN V(gs)=2.5 RISE=1
.meas tran remote WHEN V(gate)=2.5 RISE=1
.meas tran off_time WHEN V(gs)=.15 FALL=LAST
.meas tran gate_off WHEN V(gate)=.15 FALL=LAST
.meas tran tail TRIG v(gate) VAL=.15 FALL=1 TD=11999u TARG v(gs) VAL=.15 FALL=1 TD=11999u
.end
"""
    if check:
        # The converter is being inhibited with charged output and a
        # previous drive state. Leave X present and hold no negative gate
        # precharge. Use the maximum proposed Kelvin source lead.
        offset=top
        resistance=.15
        start=0.
        net=net.replace('Rlead src foot .05',f'Rlead src foot {resistance}')
        net=net.replace(f'Vx x 0 pwl(0 0 {delay}u 0 {delay+rise}u {sky})',f'Vx x 0 {sky}')
        net=net.replace(f'ic={initial-5.10}',f'ic={start-5.10}').replace(
                         f'ic={initial}',f'ic={start}')
        extra="""Eshunt qshunt 0 drain src 1
Eload qload 0 reg drain 1
.meas tran first WHEN V(gs)=.22 RISE=1
.meas tran prior FIND V(src) WHEN V(gs)=.22 RISE=1
.meas tran first_gate WHEN V(gate)=.22 RISE=1
.meas tran gzero FIND V(gs) at=25n
.meas tran head MAX V(qload)
.meas tran off_source FIND V(src) WHEN V(gs)=.15 FALL=LAST
.meas tran first_v FIND V(reg) WHEN V(gs)=.22 RISE=1
.meas tran charge MIN V(src) FROM=25n TO=1u
"""
        net=net.replace('.end',extra+'.end')
    with TemporaryDirectory() as tmp:
        fn=Path(tmp)/'test.cir'
        fn.write_text(net)
        res=subprocess.run([os.environ['NGSPICE'],'-n','-b',fn],text=True,capture_output=True,check=True,cwd=tmp,timeout=30)
    wanted=('fbmin','fblow','terminal','vmax','vmin','source_max','source_min',
            'weak','debug','on_time','remote','off_time','gate_off','tail')
    if check:wanted+=('first','prior','first_gate','gzero','head','off_source','first_v','charge')
    vals={k:float(v)for k,v in re.findall(r'^(\w+)\s*=\s*([-+0-9.eE]+)',res.stdout,re.M)if k in wanted}
    require(len(vals)==len(wanted),'gate measurement '+res.stderr[-300:]+str(vals))
    row=dict(offset=top,branch=branch,X_late_us=delay,leak_uA=leak,fast_slow=polarity,
                knee=nom,C_uF=c,Cgs_Cgd_pF=ce,rise_us=rise,off_mA=lim,
                FB_min=vals['fbmin'],FB_prior=vals['fblow'],before=vals['terminal'],
                vgs_max=vals['vmax'],vgs_min=vals['vmin'],Smax=vals['source_max'],
                Smin=vals['source_min'],held_gs=vals['weak'],observed_g=vals['debug'],
                strong_us=vals['on_time']*1e6,remote_us=vals['remote']*1e6,
                discrepancy_us=1.e6*(vals['on_time']-vals['remote']),
                off_delta_us=1.e6*vals['tail'])
    if check:
        row.update(Rpull_k=pull,Cgate_pF=cap,Rdrain=bleed,Rlead=resistance,start_gate=start,
                   VGS_25ns=vals['gzero'],pre_source_V=vals['prior'],early_min=vals['charge'],
                   off_source_V=vals['off_source'],peak_drain_A=vals['head']/bleed,
                   path_start_V=vals['first_v'],VGS_cross_us=1e6*vals['first'],
                   gate_cross_us=1e6*vals['first_gate'],lead_ns=1e9*(vals['first']-vals['first_gate']))
    return row



def rows(pull=21.,gate_cap=2700.):
    for c,polarity,knee,ce in product((49.528,172.802),(-1.,1.),(.3,1.),(130.,650.)):
        for delay,step in ((0.,.010),(500.,100.)):
            yield solve(0.,4.3,delay,30.,polarity,knee,c,ce,step,50.,pull,gate_cap)
    for offset,cap,mA in product((-.030,.030),(130.,650.),(15.,50.)):
        yield solve(offset,4.3,500.,30.,1.,.30,172.802,cap,100.,mA,pull,gate_cap)


def coupled():
    # Signed pre-bias when the output is already charged. Repeat each
    # combination on two storage banks with opposite current corners.
    for (pull,gate),branch,offset,ce,knee,sign,c in product(
                ((20.,2700.),(21.,2700.),(20.,3300.)),(3.9,4.30),(-.001,.001),
                (130.,650.),(.30,1.),(-1.,1.),(49.528,172.802)):
        yield solve(offset,branch,0.,30. if sign==1. else -20.,sign,knee,c,
                    ce,0.,50.,pull,gate,True)

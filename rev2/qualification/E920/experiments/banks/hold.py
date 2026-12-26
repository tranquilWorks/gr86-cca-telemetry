"""Analytical upper envelope for the three capacitor groups during a release."""
from math import log,exp
from itertools import product
from pathlib import Path
import csv

A=Path(__file__).resolve().parents[2]/'auxiliary'


def table(name):
    with (A/(name+'-HOLD.csv')).open() as f:
        return list(csv.DictReader(f))


def ensure(ok,item):
    if not ok: raise ValueError(item)


def shunt(c0,c1,c2,rd=.750,inject=.00145):
    """One initially connected or open card. No new connection during the decay."""
    # In a frozen on state G^-1[i,j] is the common path resistance to
    # ground. For G w=C w/tau take w0=1. Then tau=r0 sum(C_i w_i).
    # Subtract w0 and use tau>=r0 sum(C_i) to upper-bound w2, then
    # w1. This comparison works for any fixed lower wiring resistance
    # while connected. Decreasing r0 only increases the common sink.
    r0,r1,r2=4.70*1.08/2+.122+rd,.146+.044,.207+.020
    denom=r0*(c0+c1+c2)
    w2=1./(1.-(r1*(c1+c2)+r2*c2)/denom)
    w1=1.+r1*(c1+c2)*w2/denom
    tau=r0*(c0+c1*w1+c2*w2)*.001
    # Static comparison vector for independent 13.5uA into EACH leg
    # plus full 3.46/2417.5 ohms at the middle regardless of card state.
    leakage=.0000135
    s0=r0*(3.*leakage+inject)
    s1=s0+r1*(2.*leakage+inject)
    # Local and remote are both bounded by the remote supersolution.
    # On opening the last switch its previous upper-bound contribution
    # to node 1 disappears, increasing G*w at that node. The card itself
    # is no longer subject to the 0.10 V logic re-arm limit.
    def cross(target):
        return .295+tau*log(3.46*w1/(target-s1))
    def voltage(t):
        return min(3.46,3.46*w1*exp(-(t-.295)/tau)+s1)
    return dict(w1=w1,w2=w2,tau_ms=tau,steady_mV=1000*s1,ms_300=cross(.3),
                ms_100=cross(.1),at4200_mV=1000*voltage(4.2))


def support():
    from split import network,dot
    from math import sqrt
    # Bound every late interval by extending the modal split Y envelope
    # from 4200 us. Positive initial modes only shrink. The independent
    # negative extrema and ESR drops have already been applied over the
    # full interval. Only the DC charge mode needs a new penalty.
    split=table("R415-split")
    second=table("RUN-second")
    limits=table('RUN-separate')
    # The positive transient terms still present at 4.2 ms can shrink
    # to zero later. Recompute their value instead of assuming a settled
    # reservoir. Negative terms only improve their interval lower bound.
    shrink={}
    for s in second:
        j=int(s['split_index'])
        row=split[j]
        cc=[210.56]+[float(row[k+'_uF']) for k in ('C408','C411','C175')]
        rr=[.120]+[float(row[k+'_ohm']) for k in ('C408','C411','C175')]
        roots,w,z=network(cc,rr,float(row['R415_ohm']))
        applied=float(row['V408_start'])
        state=[sqrt(c)*a for c,a in zip(cc,[4.025,applied,applied,4.025])]
        shrink[j]=sum(max(0.,dot(w[0],x)*dot(x,state))*exp(-4200.*rate) for rate,x in roots[1:])
    ensure(max(shrink.values())<1e-6,'tail mode guard')
    modes=[]
    for case in ('loaded_extra','second500','second100'):
        group=[r for r in limits if r['storage']==case and r['case']=='plus15mV'
               and float(r['extra_uA'])==50. and float(r['GND_A'])<=4.25]
        ensure(len(group)==72,'return signs')
        entries=[]
        for s in second:
            row=split[int(s['split_index'])]
            cap=210.56+sum(float(row[k+'_uF']) for k in ('C408','C411','C175'))
            # Extra 1.5mA and full GPS fill already included at 4.2.
            # Keep another 1uV CSV guard when folding secondary cases.
            g=float(s['after70_mOhm'])*.001
            inc={'loaded_extra':0.,'second500':.442,'second100':.842}[case]
            base=min(float(row['Y150_V']),float(row['Y4200_V'])+inc*g)
            entries.append((base-2.e-6-shrink[int(s['split_index'])],cap))
        ensure(len(entries)==2025,'retention population')
        before=min(y for y,c in entries)
        ensure(abs(before-float(group[0]['Y_cap_V']))<3.e-6,'Y terminal readback')
        vgs=min(float(r['Q152_spare_mV']) for r in group)
        src=min(float(r['source_spare_mV']) for r in group)
        modes.append((case,entries,vgs,src))
    return modes


def audit():
    demand=table('residual-demand')
    # Full second charge allowance, no credit for early release. Only
    # the once-only R164 pulses and C409 fill are excluded from repeat.
    ma=sum(float(r['allowance_mA'])for r in demand if r['component'] not in
           ('R164_gate150us_mA','R164_MR600us_mA','C409_one_fill'))+1.5
    ensure(35.<ma<36.,'residual charge')
    ydata=support()
    # Upper demand beyond the 4.2ms gate remains an independent test.
    for (a,b),left,sd in product(((0,0),(11,0),(0,11),(11,11),(25,0),(0,25),
                                (25,25),(22,11),(25,11),(2,6),(2,16),(4,16)),(0.,1.608),(31.668,34.788,54.632)):
        c0=137.436+1.56*a
        c1=95.956+1.56*b+left
        # A larger shunt resistance increases the electrical bound here.
        # Keep a direct numerical witness for the indicated maximum by
        # evaluating both sides, without assuming a particular Rds(T).
        lo,hi=0.,2.
        for _ in range(60):
            mid=(lo+hi)/2
            if shunt(c0,c1,sd,mid)['ms_100']<4.2:lo=mid
            else: hi=mid
        if lo>0.:ensure(abs(shunt(c0,c1,sd,lo)['ms_100']-4.2)<1e-6,'Q152 boundary')
        result=shunt(c0,c1,sd)
        # Cross-check the common 4.2 ms target with a direct bisection.
        ensure(shunt(c0,c1,sd,hi+1e-6)['ms_100']>4.2,'upper crossing')
        extra=max(0.,result['ms_100']-4.2)
        for label,entries,gate,source in ydata:
            peak=min(v-ma*extra/c for v,c in entries)
            old=min(v for v,c in entries)
            debit=(old-peak)*1000.+.003
            yield dict(local_delta_uF=a,remote_delta_uF=b,added_uF=left,card_uF=sd,
                       local_uF=c0,remote_uF=c1,logic_uF=c0+c1,**result,
                       spare_300_us=(4.2-result['ms_300'])*1000.,spare_100_us=(4.2-result['ms_100'])*1000.,
                       Q152_max_mOhm=lo*1000.,after80us=label,post_mA=ma,
                       extension_ms=extra,needed_Y_V=peak,Y_debit_mV=debit,
                       gate_spare_mV=gate-debit,source_spare_mV=source-debit)



def reverse():
    # These are debit sensitivities. They do not assume a particular
    # physical time to disable U152 or reverse trip while still enabled.
    # Suffixes at the same peak retain the rectangular AC debit only
    # if the measured total remains within the original peak at ALL times.
    split=table('R415-split')
    take=table('RUN-second')
    for case,entries,vgs,src in support():
        before=min(v for v,c in entries)
        minc=min(c for v,c in entries)
        y_bound=before-(src-.003)*.001
        g_bound=before-(vgs-.003)*.001
        for mode,peak in (('same-peak',0.),('extra-100mA',.100)):
            partial=[]
            for (volts,c),s in zip(entries,take,strict=True):
                raw=split[int(s['split_index'])]
                # The Y self-impedance impulse is the delta term plus
                # positive decaying modes plus a uniform charge mode.
                # An independent extra peak costs its full mode integral.
                cost=float(raw['effective_Y_mOhm'])*.001+1.e-8
                partial.append((volts-peak*cost,c))
            qi=min((v-y_bound)*c for v,c in partial)
            qg=min((v-g_bound)*c for v,c in partial)
            for duration in (0.,10.,20.,50.,80.,100.,150.,200.,400.):
                q=.100*duration
                volt=min(v-q/c for v,c in partial)
                yield dict(history=case,peak=mode,minimum_support_uF=minc,
                           additional_us=duration,additional_uC=q,
                           Y_lower_V=volt,source_spare_mV=1000*(volt-y_bound),gate_spare_mV=1000*(volt-g_bound),
                           source_extra_uC=qi,gate_extra_uC=qg,equivalent_100mA_source_us=10.*qi,
                           equivalent_100mA_gate_us=10.*qg)


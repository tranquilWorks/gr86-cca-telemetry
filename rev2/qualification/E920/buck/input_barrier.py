"""Post-D103 current-only alternatives with finite response and extra energy.

Use the same coupled feed as input_slew. The overload regulator has
a first-order approach to clipping. Keeping the positive-rail load live
after clipping is optimistic. This is not either vendor's dynamic model.
"""
from pathlib import Path
from itertools import product
import numpy as np
import sys,re
import input_slew as origin
from input_slew import protected
from inlet import require,write
from input_check import get
from barrier import STAGES,LEAD,limits

# Fixture settings: nominal series inductance and hot resistance, nominal
# supply bypass and optional *effective* output reservoir with 50 mOhm.
PATHS={
    'direct':(0.,100.,0.),
    'increase':(0.,100.,47.),
    'choke':(22.,100.,0.),
    'both':(22.,100.,47.),
    'next':(100.,100.,47.),
    'large':(470.,100.,47.),
    'bypass':(22.,1000.,47.)
}


def test(transport,tag,filter_name,hot,rise,power,pole,seed,long=False):
    name='pilot'
    lead,entry,extra=PATHS[filter_name]
    p=STAGES[tag]
    low,top,iq=limits(tag)
    R=p[5 if hot else 4]
    origin.BUDGET[name]=(R,top,0.,1000.*iq,entry,200.)
    detail={}
    def apply(*args,adjust,observe,**kwargs):
        def edit(s):
            s=adjust(s)
            start=s.index('Centry PROTECTED_12V')
            end=s.index('Vseries addpass',start)
            oi='PROTECTED_12V'
            addition=''
            if lead:
                addition=f'Llim PROTECTED_12V LIMWIRE {lead}u\nRlim LIMWIRE EFIN {LEAD[lead]}\n.nodeset v(EFIN)=11.6 v(LIMWIRE)=11.66\n'
                oi='EFIN'
            addition+=f'Centry {oi} 0 {entry}n\nBstandby {oi} 0 I={{{iq}*clip(v({oi})/4.,0,1)}}\n'
            if extra:
                addition+=f'Radded filtered PLUS .050\nCadded PLUS 0 {extra}u\n'
            # A conducting RON FET without limiting would pass max(dv/R,0).
            # With ideal clipping, current is min(that,ceiling). Filter the
            # excess above the ceiling to model a finite corrective action.
            raw=f'v({oi},filtered)/{R}'
            law=f'clip({raw},0,{top})'
            if pole:
                addition+=f'Bexcess want 0 V={{max({raw}-{top},0)}}\nRsense want done 1k\nCsense done 0 {pole}n\n'
                law+='+max(v(want,done),0)'
            addition+=f'Bswitch {oi} addpass I={{{law}}}\nCfeed {oi} addpass 200p\n'
            s=s[:start]+addition+s[end:]
            if long:
                # 3 ms high and 3 ms recovery. The 470 µH control can
                # shift most of the stored energy well past 180 µs.
                before='VBAT BAT breturn PWL(0 12.6 20u 12.6 40u 16.0 60u 16.0 80u 12.6)'
                require(s.count(before)==1 and s.count('u 180u 0 ')==1,'plateau')
                s=s.replace(before,'VBAT BAT breturn PWL(0 12.6 20u 12.6 40u 16 3040u 16 3060u 12.6)')
                s=s.replace('u 180u 0 ','u 6060u 0 ')
            if seed is not None:
                load=origin.POWER[power]/11.6+.012
                line=11.81-.30*load+seed
                src=line-(load+iq)*LEAD[lead]
                target=src-R*load
                for node,x in [('PROTECTED_12V',line),('LIMWIRE',line),('EFIN',src),
                               ('filtered',target),('addpass',target),('vin5',target-.038*load)]:
                    s=re.sub(rf'v\({node}\)=[0-9.]+',f'v({node})={x:.10g}',s)
            require(s.count('v(ov_bad) v(clamp105)')==1,'limiter input capture')
            return s.replace('v(ov_bad) v(clamp105)',f'v({oi}) v(clamp105)')
        def collect(*a):
            base=observe(*a)
            t=a[0]
            node=a[15]
            filtered=a[17]
            current=a[18]
            d=node-filtered
            pwr=np.maximum(0.,d*current)
            detail.update(fet_W=max(pwr),fet_mJ=1.e3*np.trapezoid(pwr,t),pos_max=max(node),
                     pos_min=min(node),reverse_delta=max(-d),max_delta=max(d))
            return base
        return transport(*args,adjust=edit,observe=collect,**kwargs)
    return origin.model(apply,name,power,0.),detail


def cases(pilot):
    for tag in ('B1','A3'):
        for path in PATHS:
            for pole in ((0.,.25,4.5)if tag=='B1'else (0.,.22,1.50)):
                yield tag,path,True,'full',20.,'full',pole,.025
    if pilot:return
    for path,profile,resident,edge,watts,pole in product(('direct','both','next'),
             ('short','full'),(False,True),(20.,500.),('full','ramp'),(0.,.25,4.5)):
        yield 'B1',path,resident,profile,edge,watts,pole,.005 if edge==20 else .125
    for path,profile,pole in product(('direct','both','next','large'),('short','loss'),(0.,4.5)):
        yield 'B1',path,False,profile,.10,'full',pole,.005
    # The first 202 traces contain a late A3 peak miss, but A3
    # was evaluated only with the largest bank. Preserve those traces
    # and also exercise the depleted bank and its faster edge.
    for path,pole in product(PATHS,(0.,.22,1.5)):
        yield 'A3',path,True,'short',20.,'full',pole,.025


def longer():
    for tag,path,profile,pole in product(('A3','B1'),('direct','next','large'),('full','short'),(0.,1.)):
        yield tag,path,True,profile,20.,'full',pole*(4.5 if tag=='B1'else 1.50),.125


def run(dest,scratch,pilot,long=False):
    lead=next(r for r in get('tvslead',dest,'watch-')if r['candidate']=='candidate')
    rows=[]
    default=protected.solve
    try:
        for tag,path,hot,profile,rise,power,pole,dt in (longer()if long else cases(pilot)):
            # Include the default starting point. With the extra
            # inductance, it can converge to Q101 turned OFF. Retain
            # that count and repeat the operating-point solve with
            # different Newton seeds. All equations are unchanged.
            for attempt,seed in enumerate((None,0.,-.3,.3,.1,-.1,.6,-.6),1):
                protected.solve,detail=test(default,tag,path,hot,rise,power,pole,seed,long)
                try:
                    q=protected.run_case(scratch/str(len(rows))/str(attempt),lead,4.,profile,16.,rise,.75,dt)
                except ValueError as failure:
                    if str(failure)!='raw precondition':raise
                    continue
                q.update(op_attempts=attempt,seed='prior'if seed is None else seed)
                break
            else:raise ValueError(('no energized branch',tag,path,hot,rise,power,pole))
            L,C,B=PATHS[path]
            q.update(**detail,tag=tag,variation=path,temperature='hot'if hot else'cold',
                    extra_uH=L,added_R=LEAD[L],reserve_uF=B,delay_us=pole,
                    ideal_relief=bool(pole==0.))
            require(10.<q['initial_VIN']<12.6 and q['decision']=='HOLD','initial limiter state')
            rows.append(q)
            print(len(rows),tag,path,profile,hot,rise,power,pole,*[round(q[x],5)for x in
                  ('raw_min','raw_max','peak_F101','gate_peak','VIN5_min','slew_up','pos_max','fet_W')],flush=True)
    finally:
        protected.solve=default
        origin.BUDGET.pop('pilot',None)
    write((scratch if pilot else dest)/('watch-limit-long-HOLD.csv'if long else 'watch-limiter-HOLD.csv'),rows)


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]),'pilot'in sys.argv[3:],'long'in sys.argv[3:])

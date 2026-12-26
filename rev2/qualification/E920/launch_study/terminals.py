"""Compare the unfitted sensor divider against the candidate copper matrices."""
from pathlib import Path
import csv, sys
import numpy as np
from itertools import product

BASE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(BASE/'buck'))
import input_sensor_control as plant
import port_path as path
import input_sensorac as ctl
from inlet import require


def dc(trim,err,trace,leak,rs,IR):
    # B = R1403 + R1404 + Rs. Q leakage positive into S opposes FB
    # divider demand by I*Rs/B. Force both envelope signs explicitly.
    def corner(a):
        r=plant.fb((-a,-a,a,a,-a,-a),0.,125.,True,50.,IR if a>0 else None,
                   trim,0,err-.001*trim,trace if a>0 else 0.,2)
        top=r['R1401']+r['R1402']
        b=r['R1403']+r['R1404']
        if IR and a>0:top=1/(1/top+1e-6/IR)
        return r['reg_V']-top*rs*leak*1e-6/b if a>0 else r['reg_V']
    return corner(1.),corner(-1.)


def matrix():
    bank=path.read('foil',path.HERE)
    with (path.HERE/'sensor-cold-matrix-HOLD.csv').open()as fp:bank.extend(csv.DictReader(fp))
    with (path.HERE/'sensor-term-matrix-HOLD.csv').open()as fp:m=list(csv.DictReader(fp))
    mats={}
    for label in ('nominal','fine','grid'):
        stack='fine' if label=='fine' else 'nominal'
        p={(r['drive'],r['read']):float(r['L_nH']) for r in m if r['case']==stack and float(r['manual_nH_mm'])==0.}
        P=path.symmetric(np.array([[p[x,y]for y in path.ENDS]for x in path.ENDS]))
        mats[label]=(path.resistance(bank,label),path.dc(bank,label),P)
    return mats


def tests():
    inputs=[
        # case, nominal trim, independent change (ohm), positive copper,
        # channel leakage uA, upper source resistance, aggregate cap IR.
        ('service',14.1,.32,.10,10.,4.30,40.),
        ('hot',14.1,.36,.15,100.,4.30,40.),
        ('extreme',14.1,.50,.20,250.,4.30,20.),
        ('triple',14.,.32,.10,10.,4.11,40.),
        ('single',13.9,.62,.10,100.,4.35,40.),
    ]
    for name,r,w,pathR,leak,rs,ir in inputs:
        lo,hi=dc(r,w,pathR,leak,rs,ir)
        for label,factor,sign,rb,rt in (
                     ('nominal',.4,1,.012,.020),('grid',1.,1,.012,.020),
                     ('fine',1.,-1,.096,.210),('fine',1.,-1,.012,.020)):
            for pin in path.PLUGS if name in ('service','hot') else ('J701',):
                for ff in (392.,408.):
                    yield name,r,w,pathR,leak,rs,ir,lo,hi,pin,label,factor,sign,rb,rt,ff,1.
    for div in (2.,4.):
        lo,hi=dc(14.1,.32,.10,10.,4.30,40.)
        yield 'refine',14.1,.32,.10,10.,4.30,40.,lo,hi,'J701','nominal',.4,1,.012,.020,392.,div


def runs(start=0,source=None):
    layers=matrix()
    for j,(name,r,w,extra,leak,rs,ir,lo,hi,pin,label,alpha,sg,rb,rt,ff,div) in enumerate(tests() if source is None else source):
        if j<start:continue
        film,term,L=layers[label]
        config=dict(sensor=98,common=22,c503=21,c507=45,harness=128,resistance=alpha*film,
                    coupling=L,pad_esr=.003,ESL=.1,pad_uF=.35,network=path.portnet)
        a=.2,.2,.64,0.,.25 if sg<0 else .001,2500,.5,rb,.1/6/div,sg,True,.1,ff,.512,rt,{True:{k:t*alpha for k,t in term.items()}},(lo,hi)
        q=plant.stage(a,r,.00085 if sg<0 else .00055,(pin+'.1',.2,config,.1,.003))
        yield dict(case=name,trim=r,dR=w,copper=extra,Ioff_uA=leak,Rs=rs,IR_Mohm=ir,
                   reg_min=lo,reg_max=hi,port=pin,foil=label,R_factor=alpha,step_sign=sg,
                   ESR_507=rb,ESR_1404=rt,total_nF=ff,refine=div,port_min=q['low_V'],
                   port_max=q['high_V'],guard_mV=q['raw_guard_mV']-5.,peak_A=q['u501_peak'],
                   supply_A=.005+q['peak_drive_A']*q['max_source_V']/(4.65*.70))

if __name__=='__main__':
    for q in runs():
        print(q['case'],q['port'],q['foil'],q['step_sign'],q['guard_mV'],q['peak_A'],flush=True)


def frequency():
    rows=path.read('foil',path.HERE)
    res=ctl.terminals({w:{q['pin']:float(q['transfer_mOhm'])*.001 for q in rows
                          if q['case']==w and q['pin']==q['other']}for w in ('nominal','fine','thin')})
    # Set the local imported parameter only and restore it after this pass.
    old=ctl.FF
    try:
        ctl.FF=(.392,.408)
        yield from ctl.frequency(res)
    finally:
        ctl.FF=old


def hot_edges():
    def cases():
        # Absolute, independent bounds on both the ganged trim resistance
        # and feedback-shunt leakage. Include an asymmetric catalog pair.
        for label,r,rs,err,wire,leak in (
             ('two',14.1,4.3,.32,.10,100.),
             ('two_50u',14.1,4.3,.36,.15,50.),
             ('stray',14.1,4.3,.32,.10,125.),
             ('history',14.1,4.3,.36,.10,100.),
             ('pair_7R5',10.+8.2*7.5/(8.2+7.5),4.10,.36,.15,100.),
             ('pair_7R5_history',10.+8.2*7.5/(8.2+7.5),4.10,.45,.15,100.)):
            lo,hi=dc(r,err,wire,leak,rs,40.)
            for pin,foil,sign in (('J704','fine',-1),('J701','grid',1)):
                for div in ((1.,2.,4.)if label in ('two','history') else (1.,)):
                    yield label,r,err,wire,leak,rs,40.,lo,hi,pin,foil,1.,sign,.012,.020,392.,div
    yield from runs(source=cases())


def ground():
    """Oppose the lifted source by a measured local ground potential.

    The chip samples FB relative to its own AGND. A positive displacement
    of the paired resistors' ground therefore *reduces* regulated voltage.
    Each displaced setpoint drives an actual four-port transient.
    """
    def cases():
        for tag,delta in (('two',.32),('history',.36)):
            low,high=dc(14.1,delta,.10,100.,4.30,40.)
            for bias in (-2.,-.5,-.10,-.05,.0,.05,.10,.5,2.):
                # H/B <5.3 for H <=5355.5 and B >=1011.6.
                shift=-5.30*bias*.001
                pin,foil,sign=('J704','fine',-1) if bias>=0 else ('J701','grid',1)
                yield (tag,14.1,delta,.10,100.,4.30,40.,low+shift,high+shift,
                       pin,foil,1.,sign,.012,.020,392.,1.)
    for row,case in zip(runs(source=cases()),cases(),strict=True):
        low,_=dc(14.1,case[2],.10,100.,4.30,40.)
        delta=round((row['reg_min']-low)*1e3,6)
        yield dict(ground_mV=round(-delta/5.30,6),command_delta_mV=delta,**row)

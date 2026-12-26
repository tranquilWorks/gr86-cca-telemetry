"""Provisional C1404/C1409 alternatives under the same step and connector tests.

A second capacitor series is a hypothesis only, not a native BOM item.
"""
from itertools import product
from pathlib import Path
import csv,json,sys
from inlet import HERE,require
from run_filter import consume

FEEDS=(206.8,215.6,224.4,258.,268.,261.66,272.34)
BANKS=((33.,2),(39.,2),(47.,2),(33.,3))


def challenge(board):
    import input_tps,input_sensor_control as plant,port_path as r,input_sensorac as ctl
    ctl.input_board.artwork.toolcheck()
    rows=r.read('foil',HERE)
    film={k:r.resistance(rows,k)for k in ('nominal','thin','fine')}
    layers={w:r.graph(board,'nominal' if w=='nominal' else '7628B',0.)for w in ('nominal','fine')}
    def dc(trim,n):
        fitted=trim==14.3
        c=[plant.fb(z,10 if fitted else 25,125,True,50.,ir,trim,n,.05,q,2,
                    .0005 if fitted else .001)for z,ir,q in
             product(product((-1,1),repeat=6),(40,None),(0.,.05))]
        return min(q['reg_V']for q in c),max(q['reg_V']for q in c)
    common=ctl.terminals({w:{q['pin']:float(q['transfer_mOhm'])*.001 for q in rows
                        if q['case']==w and q['pin']==q['other']}for w in film})
    for trim,(right,n),ff in product((14.,14.3),BANKS,FEEDS):
        for group,label,slew,sign,alpha,rb,te,ef in (
                ('common','fine',1.,-1,1.,.096,.020,.250),
                ('common','fine',1.,-1,1.,.096,.210,.250),
                ('cold','nominal',.1,1,.4,.012,.020,.001),
                ('hot','fine',.1,-1,1.,.096,.21,.25)):
            z=dict(sensor=98,common=22,c503=21,c507=45,harness=128,resistance=film[label]*alpha,
                   coupling=layers[label],pad_esr=.003,ESL=.1,pad_uF=.35,network=r.portnet)
            p={True:{k:v*alpha for k,v in r.dc(rows,label).items()}}
            w=None if group=='common'else ('J701.1',.2,z,.1,.003)
            args=(.2,.20,.64,0.,ef,2500,.50,rb,min(.075,slew/6.),sign,True,slew,ff,.512,
                    te,common if w is None else p,dc(trim,n),.512*right/47.,te*1.15)
            q=plant.stage(args,trim,.00085 if sign<0 else .00055,w)
            yield dict(R1404=trim,C1_uF=47.,C2_uF=right,tests=n,Cff_nF=ff,group=group,
                      ESR1=te,ESR2=te*1.15,slope_us=slew,scale=alpha,
                      guarded_mV=q['raw_guard_mV']-5.,oil_checked=w is not None,
                      u501_A=q.get('u501_peak',0.))


def check():
    with (HERE/'sensor-option-HOLD.csv').open()as f:rows=list(csv.DictReader(f))
    pairs=set()
    for row in rows:
        def g(k):return float(row[k])
        k=g('C2_uF'),int(row['tests'])
        pairs.add((g('R1404'),*k,g('Cff_nF'),row['group'],g('ESR1')))
        require(g('R1404') in (14.,14.3) and k in BANKS and g('Cff_nF')in FEEDS and g('C1_uF')==47. and
                abs(g('ESR1')*1.15-g('ESR2'))<1.e-7 and
                row['oil_checked']==str(row['group']!='common')and
                0.<=g('u501_A')<.1 and -20.<g('guarded_mV')<20.,'alternative field')
    require(len(pairs)==len(rows)==8*len(BANKS)*len(FEEDS),'alternative count')
    for c in (33.,39.,47.):
        z=[float(r['guarded_mV'])for r in rows if float(r['C2_uF'])==c and r['group']=='cold'
             and r['tests']=='2' and float(r['Cff_nF'])==206.8 and float(r['R1404'])==14.]
        require(len(z)==1 and ((z[0]>=0.)==(c==47.)),'low loss control')
    print('C1404/5 and C1409 alternatives',len(rows),'controls only')


if __name__=='__main__':
    require(len(sys.argv)in(2,3) and (len(sys.argv)==2 or sys.argv[2]=='--write'),'usage')
    consume('option',list(challenge(json.loads(Path(sys.argv[1]).read_bytes()))),len(sys.argv)==3)
    check()

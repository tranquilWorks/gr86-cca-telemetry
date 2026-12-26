"""Apply the full-return correction to the prior thin hot/minimum corner."""
import csv
from itertools import product
import numpy as np
import tracking as t

def rows():
    # Repeat the 1 nH/mm hot grid where cable-free J704 had the smallest
    # voltage reserve before the feedback tap correction. Reuse its
    # solved branch impedances and existing 75 mA/100 ns step.
    pp=t.port_path
    foil=pp.read('foil',pp.HERE)
    raw=pp.resistance(foil,'thin')
    paths={True:pp.dc(foil,'thin')}
    with (pp.HERE/'sensor-term-matrix-HOLD.csv').open()as fp:
        load={(r['drive'],r['read']):float(r['L_nH'])for r in csv.DictReader(fp)
              if r['case']=='thin' and float(r['manual_nH_mm'])==1.}
    L=pp.symmetric(np.array([[load[x,y]for y in pp.ENDS]for x in pp.ENDS]))
    config=dict(sensor=98,common=22,c503=21,c507=45,harness=128,
                resistance=raw,coupling=L,pad_esr=.003,ESL=.1,pad_uF=.35,
                network=pp.portnet)
    for pin,ff,(ppm,trim,fitted) in product(pp.PLUGS,(206.8,233.2),
            ((2,14.,False),(2,14.1,False),(2,14.2,False),
             (2,14.3,False),(5,14.3,False),(2,14.3,True))):
        lo,hi=t.port_cold.dc(ppm,trim,2,125.,fitted)
        args=(.2,.2,.64,0.,.25,2500,.5,.096,.1/6.,-1,True,.1,ff,.512,.210,paths,(lo,hi))
        g=5.10/(4.65*.70)
        for mode,gain,dc,offset in (
                ('control',0.,0.,0.),('host',g,.005,.000075),
                ('offset',g,.005,.000100),('joint',0.,.480,.0001)):
            solve=t.plant.stage if mode=='control' else t.coupled(
                    'thin',pin,gain,dc,offset,(0.,0.,0.))
            q=solve(args,trim,.00085,(pin+'.1',1.,config,.10,.003))
            bound=.005+q['peak_drive_A']*q['max_source_V']/(4.65*.70)
            high=gain*q['peak_drive_A']+dc
            margin=q['raw_guard_mV']-5.
            yield dict(mode=mode,port=pin,fitted=fitted,upper_ppm=ppm,R1404=trim,Cff_nF=ff,
                 extra_foot_mV=offset*1000.,x_gain=gain,dc_A=dc,
                 start_reg_V=q['DC_V'],pre_step_foot_mV=1.e3*q.get('gfoot',0.),
                 kcl_uV=q.get('error_uV',0.),implied_peak_A=bound,applied_max_A=high,
                 low=q['low_V'],high=q['high_V'],margin_mV=margin,max_U501_A=q['u501_peak'],
                 passed=margin>=0. and q['u501_peak']<=.080 and bound<=.480 and high<=.480)

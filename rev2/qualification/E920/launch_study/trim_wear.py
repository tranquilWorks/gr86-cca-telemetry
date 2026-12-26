"""Couple the installed RT absolute drift controls to the corrected outlets.

Only the two limiting representative outlets are used here. The main matrix
covers every outlet at the fitted drift allowance. The n=3,6 controls ask
how many additional independent RT test excursions the active case permits.
"""
import csv
from itertools import product
import numpy as np
import tracking as t


def rows():
    pp=t.port_path
    table=pp.read('foil',pp.HERE)
    with (pp.HERE/'sensor-cold-matrix-HOLD.csv').open() as f:
        table.extend(csv.DictReader(f))
    with (pp.HERE/'sensor-term-matrix-HOLD.csv').open() as f:
        lines=list(csv.DictReader(f))
    for hot in (False,True):
        case,pin,tag,nh,sign,rb,te,cap=(
            ('thin','J704','thin',1.,-1,.096,.210,206.8) if hot else
            ('grid','J701','cold',.0,1,.012,.020,206.8))
        geom='thin'if hot else'nominal'
        m={(r['drive'],r['read']):float(r['L_nH']) for r in lines
                if r['case']==geom and float(r['manual_nH_mm'])==nh}
        L=pp.symmetric(np.asarray([[m[i,j]for j in pp.ENDS]for i in pp.ENDS]))
        config=dict(sensor=98,common=22,c503=21,c507=45,harness=128,
                    resistance=pp.resistance(table,case),coupling=L,pad_esr=.003,
                    ESL=.1,pad_uF=.35,network=pp.portnet)
        paths={True:pp.dc(table,case)}
        history=[(125.,n)for n in (2,3,6)]
        if not hot:history.extend([(65.,2),(65.,3)])
        settings=((2,14.,False),(2,14.1,False),(2,14.2,False),
             (2,14.3,False),(5,14.3,False),(2,14.3,True))
        for (ppm,trim,fitted),(tk,n)in product(settings,history):
            g=5.10/(4.65*.70)
            limits=t.port_cold.dc(ppm,trim,n,tk,fitted)
            for mode,gain,idle,offset in (
                    ('host',g,.005,.000075 if hot else -.000010),
                    ('offset',g,.005,-sign*.000100),('joint',0.,.480,-sign*.000100)):
                refine=(n==2 and tk==125. and ppm==2 and mode=='host')
                solve=t.coupled(tag,pin,gain,idle,offset,(0.,0.,0.))
                for step in ((1,2,4) if refine else (1,)):
                    args=(.2,.2,.64,.0,.25 if hot else .001,2500,.5,rb,.1/6./step,
                        sign,True,.1,cap,.512,te,paths,limits)
                    q=solve(args,trim,.00085 if hot else .00055,(pin+'.1',nh or .2,config,.1,.003))
                    x=.005+q['peak_drive_A']*q['max_source_V']/(4.65*.70)
                    peak=gain*q['peak_drive_A']+idle
                    margin=q['raw_guard_mV']-5.
                    yield dict(profile=case,port=pin,mode=mode,fitted=fitted,upper_ppm=ppm,R1404=trim,
                        Cff_nF=cap,dK=tk,history=n,refinement=step,extra_foot_mV=offset*1000.,
                        dc_min_V=limits[0],dc_max_V=limits[1],start_reg_V=q['DC_V'],
                        pre_step_foot_mV=1.e3*q['gfoot'],kcl_uV=q['error_uV'],
                        implied_peak_A=x,applied_max_A=peak,low=q['low_V'],high=q['high_V'],
                        margin_mV=margin,max_U501_A=q['u501_peak'],
                        passed=margin>=0. and q['u501_peak']<=.080 and x<=.480 and peak<=.480)

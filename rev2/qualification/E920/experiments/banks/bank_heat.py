"""Transfer the actual 256 pad temperature screen to the proposed pulse energies."""
import csv
from itertools import product
from math import isclose
from pathlib import Path


def rows(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def records(path):
    paired=rows(Path(__file__).resolve().parents[2]/'auxiliary/paired-HOLD.csv')
    table=rows(path.parent/'thermal/banked-HOLD.csv')
    # Preserve the signed source entries. Select the old extreme by its
    # physical values rather than assuming its row number remains fixed.
    index,=[n for n,x in enumerate(paired) if isclose(float(x['onboard_uF']),233.392,abs_tol=.001)
            and x['sd_uF']=='34.788' and x['IL_A']=='5.3']
    before=paired[index]
    inputs=[x for x in table if int(x['row'])==index]
    if len(inputs)!=15:
        raise ValueError('thermal film or component')
    for name,cap in (('issued',233.392),('nine-six-two',263.08),('mixed',266.20),
                     ('two33',269.32),('two47',311.392)):
        for sd,il,inj,rise,pad in product((31.668,34.788,54.632),(2.9,5.3),(13.,1490.5),(.150,.295),inputs):
            lower=4.7*.92
            upper=4.7*1.08+.122
            peak=3.46**2/lower
            switch=pad['component']=='Q152'
            th,watts,tail=(192.,peak/2.,.30**2/(2.*lower))if switch else(150.,peak,.30**2/lower)
            if not (isclose(float(pad['tail_W']),tail,abs_tol=1e-8)
                 and isclose(float(pad['max_power_W']),watts,abs_tol=1e-8)):
                raise ValueError('pressure power')
            cap_mJ=.0005*(cap+sd)*3.46**2
            magnet=.0005*8.16*il*il+3.46*il*.0001
            back=3.46*inj*4.2e-6
            total=cap_mJ+magnet+back
            heat=(min(total,rise*watts+total*.75/(.75+lower/2.)) if switch
                  else total*upper/(upper+lower))
            prior=float(pad['burst_mJ'])
            if name=='issued' and sd==34.788 and il==5.3 and inj==13. and rise==.150:
                if not (abs(prior-heat)<2.e-6 and abs(float(before['total_mJ'])-total)<2.e-6):
                    raise ValueError('thermal handoff')
            # Allow no loss to other components during those 4.2 ms.
            preheat=th*(tail+heat/(140.-4.2))
            room=125.-5.-float(pad['pad_C'])-preheat
            zth=room/watts
            yield dict(bank=name,direct_uF=cap,socket_uF=sd,coil_A=il,extra_uA=inj,overlap_us=rise*1000.,
                       total_mJ=total,component=pad['component'],peak_W=watts,
                       film_W_m2K=float(pad['film']),prior_pad_C=float(pad['pad_C']),
                       energy_mJ=heat,issued_5p3_A_mJ=prior,
                       excess_over_issued_mJ=heat-prior,preheat_K=preheat,spare_K=room,
                       positive=zth>0.,max_Zth_K_W=zth,previous_Zth_K_W=float(pad['maximum_Zth_K_W']),
                       delta_Zth_K_W=zth-float(pad['maximum_Zth_K_W']))


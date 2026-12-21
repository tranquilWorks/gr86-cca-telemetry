"""Keep the E912 U403 and U401 limits with separated 5 V feed paths."""
from itertools import product
from pathlib import Path
import sys
from inlet import require,write


def gps():
    # The original 23 mOhm total referred to the 20 mOhm component and
    # joints. Independently stack tolerance, TCR, drift and solder on 39 mOhm.
    delta=.039*(.01+.000075*125+.01)+.0005
    require(.039-delta>=.03666 and .039+delta<=.04134,'R128 allowance')
    for case,link,shared,post,input_path in (
         ('mesh hot',.04134+.0019,.00018410,.04032388+.00472,.00241742),
         ('split limit',.04134+.0019,.0015,.0555,.0025),
         ('cold low',.03666,.000085,.018,.0012),
         ('shared trunk',.04134+.0019,.045,.01050,.0025),
         ('470m trial',.04134+.0019,.0015,.0555,.0025)):
        for isolator,branch,total,ambient in product((.020,.050),(.045,.055,.080,.150),
                                                   (.8,.93,.99),(25,60,85)):
            r401=isolator if case!='470m trial' else .470*1.06
            # The transfer resistance already appears in the branch diagonal.
            # Deliberately count the shared segment again for worst uncertainty.
            load=.930 if total==.93 else total
            vin=4.90-.030-load*(input_path+link+shared)-branch*(r401+post)
            dropout=.98*3.3+(.65 if branch<=.05 else 1.40)
            vout=3.3*.99-.010-.050-.030-.005
            low=vout-branch*.035
            high=3.3*1.01+.010+.050+.030+.005
            watts=(5.10+.030-vout)*branch+(5.10+.030)*.000350
            tj=ambient+212.1*watts
            screen=case in ('mesh hot','split limit','cold low') and branch<=.055 and total<=.93 and ambient<=60
            ok=vin>=4.8 and vin>=dropout and low>=3.15 and high<=3.465 and tj<=125
            yield dict(case=case,accepted=screen,R128_joint_ohm=link,pre_ohm=input_path,
                    mutual_ohm=shared,GPS_route_ohm=post,R401_ohm=r401,GPS_A=branch,
                    total_A=total,ambient_C=ambient,VIN_V=vin,load_test_mV=1000*(vin-4.8),
                    dropout_mV=1000*(vin-dropout),Tj_C=tj,U401_min_V=low,U401_max_V=high,
                    U401_low_mV=1000*(low-3.15),U401_high_mV=1000*(3.465-high),within=ok)


def run(dest):
    rows=list(gps())
    require(all(r['within']for r in rows if r['accepted']),'U403')
    for tag in ('shared trunk','470m trial'):
        require(any(not r['within'] and r['case']==tag and r['GPS_A']==.055
                    and r['total_A']==.93 and r['ambient_C']==60 for r in rows),'branch control')
    write(dest/'branches-HOLD.csv',rows)


if __name__=='__main__':
    run(Path(sys.argv[1]))

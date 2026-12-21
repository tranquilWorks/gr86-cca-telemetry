"""Survival and contamination controls for the full installed comparator."""
from itertools import product
from pathlib import Path
import sys
from inlet import require,write
from input_derate import bias,GATE,enabled,protection,rebuild
from input_threshold import thresholds


def ageing():
    # Signed sum. Temperature and initial spread are independent of
    # load life and the additional 50 milliohm joint allocation.
    for ref,r,initial,tcr,life,installed in (
        ('R125',19100.,.001,5.,.003,.007),
        ('R132',10000.,.0001,2.,.002,.0024),
        ('R133',33200.,.0005,5.,.002,.00313),
        ('R185',10000.,.0001,2.,.002,.00236),
        ('R134',2870.,.0005,5.,.003,.00425),
        ('R135',20.e6,.010,100.,.0174,.040),
        ('R139',4700.,.010,100.,.0174,.040)):
        for span,extra in product((100.,125.),(0.,.001,.01)):
            allowance=.15 if ref=='R133' else .05
            total=initial+tcr*span*1.e-6+life+allowance/r+extra
            yield dict(ref=ref,ohm=r,initial=initial,ppm_K=tcr,delta_K=span,life_budget=life,
                       contact_ohm=allowance,extra=extra,total=total,installed=installed,
                       spare_ppm=(installed-total)*1.e6,inside=total<=installed)


def contamination():
    # Additional positive current increases trip voltage, negative
    # current lowers it. This table tests each sign at the applied rails.
    for name in ('selected43_8k','selected43','highKOA','abuseKOA','extra100','extra500'):
        q=list(thresholds(19100.,name))
        for source in (8.,16.,24.,40.,60.):
            surf=max(abs(r['IN_nA'])for r in q)-25.
            # U123 A minimum hysteresis 2 mV. OUTA is high before
            # dropout, then sinks to no more than 0.25 V per assumption.
            def hysteresis(d):
                k=d['R133']/d['R135']
                return .002*(1.+d['R133']/d['R134']+k)+k*(d['release_at_drop']-.25)
            row=min(q,key=hysteresis)
            total=hysteresis(row)
            # Additional required worst-case resistance to the applied
            # rail, or ground, for the entire external path in parallel.
            yield dict(stack=name,source=source,max_board_nA=surf,minimum_parallel_Mohm=source*1000./surf,
                       min_drop=min(r['drop']for r in q),max_drop=max(r['drop']for r in q),
                       minimum_static_H_mV=total*1.e3,feed_H_mV=1.e3*row['R133']/row['R135']*(row['release_at_drop']-.25),
                       worst_R133_mW=source**2/min(r['R133']for r in q)*1.e3,
                       V_rating_spare=75.-source,margin_to_30mV=total*1.e3-30.,
                       reverse_scale_R135_uA=source*1.e6/min(r['R135']for r in q))


def launches(folder):
    tests=list(protection.cases())
    with bias(*GATE):
        i=0
        for n,opposite,sgn,ohmic in product(range(96,100),(-1,1),(-1,1),(-1,1)):
            for span in (.02,.03,.06):
                signs=(sgn,opposite*span/.06,-opposite*span/.06,-sgn)
                arg=('installed and extended',tests[n],signs,2000*(1+.04*ohmic),680000*(1-.04*ohmic),-ohmic*200.e-9)
                row=enabled.solve((folder,i,arg))
                yield dict(parent=n,fractional_envelope=span,**row)
                i+=1


def main(dest,folder):
    rebuild.pins()
    for name,rows in [('age',ageing()),('leak',contamination()),('direct',launches(folder))]:
        q=list(rows)
        write(dest/f'watch-{name}-HOLD.csv',q)
        print(name,len(q),flush=True)


if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))

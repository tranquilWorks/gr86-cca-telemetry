"""Break correlations among the error sign, charge, storage and switch phase."""
import os
from itertools import product
from pathlib import Path
import sys
import recorder
from inlet import write,require


def run(dest,folder):
    data=[]
    # Independent sign sensitivity at X. Lower demand can increase the rail
    # on release, so the positive-current proof alone is insufficient.
    for err in (10,-10):
        work=folder/str(err)
        src=recorder.harness
        def signed():
            text=src()
            require(text.count('double ix=(.010+.026+')==1,'uncertainty anchor')
            return text.replace('double ix=(.010+.026+',f'double ix=({err*.001}+.026+')
        recorder.harness=signed
        try:
            binary=recorder.compile_sim(work)
        finally:
            recorder.harness=src
        jobs=[]
        for name,(cp,r),phase,pre,ff in product(
                ('hot16','upperLowC16','crankLow'),
                ((15.4,.03201),(15.4,.065),(28,.098),(15.4,.098)),
                (0.,.5),(0.,.30),(63.92,72.08)):
            # A 300 mV precharged card can take the same current for less
            # time. Scale both charge and duration to preserve dV/dt.
            portion=1-pre/3.46
            jobs.append(recorder.case(name,3,'X',forced_P_uF=cp,Rpoly_plus_link_ohm=r,
                      phase_cycles=phase,digital_duty=.55,pwm_kHz=360,card=34.476*portion,
                      edge=.8*portion,Cff_pF=ff))
        rows=recorder.solve(work,binary,jobs)
        for q,r in zip(jobs,rows,strict=True):
            ch=q['changes']
            data.append(dict(X_error_mA=err,P_uF=ch['forced_P_uF'],lead_pF=ch['Cff_pF'],
                    card_prebias_V=.30 if q['card']<34.476 else 0.,**r))
    write(dest/'crossed-HOLD.csv',data)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))

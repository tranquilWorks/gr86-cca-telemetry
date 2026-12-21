"""Installed ESR and capacitance feasibility, independent of the switched screen."""
from itertools import product
from pathlib import Path
import sys
from inlet import write
from loop import measure,plant,contour

# Selected leg 47 mOhm, add independent manufacturing + temperature allowance
# up to 6%. Include the second branch's extra 4 mOhm in the plant itself.
RMIN=.047*.94
RMAX=.047*1.06
BASE=RMAX+.024


def test(tag,poly,pbank,esrs,ffs):
    results=[]
    for ff,t,p,b,(x,y,z),r,load,fs,tau,gain,delay in product(
            ffs,(13.2,102.96),poly,pbank,((6.65,376,8.127),(16.44,564,36.2232)),
            esrs,(None,-.15,.15),(440000,560000),(20,21),(.8,1.2),(.5,1.)):
        q=measure(ff,(t,p,b,x,y,z),r,load,fs,tau,gain,delay)
        # Absence of a phase crossing below Nyquist is not a gain number.
        # Independently count closed-loop RHP roots at +6 dB for every case.
        q['RHP_at_plus6dB']=contour(plant(ff,(t,p,b,x,y,z),r,load,fs,tau,gain,delay),
                                   fs,scale=10**(6/20))[1]
        results.append(q)
    rows=[]
    for metric,fn in (('PM_deg',min),('clockwise_dB',min),('fc_over_fsw',max),('min_distance',min)):
        q=fn((r for r in results if r[metric] is not None),key=lambda r:r[metric])
        rows.append(dict(study=tag,count=len(results),worst=metric,
            absent_crossing=sum(r['clockwise_dB'] is None for r in results),
            unstable_at_plus6dB=sum(r['RHP_at_plus6dB']>0 for r in results),
            misses=sum(r['PM_deg'] is None or r['PM_deg']<45 or
                (r['clockwise_dB'] is not None and r['clockwise_dB']<6) or r['closed_RHP']>0 or r['RHP_at_plus6dB']>0 or
                r['fc_over_fsw']>.10 or r['crossings']!=1 for r in results),
            **q))
    return rows


def run(dest):
    # Cross TDK, polymer, Samsung, and downstream storage independently.
    rows=[]
    for tag,caps,legs in [('initial',(160,240),(RMIN,BASE)),('aging',(128,288),(RMIN,.065)),
                          ('unbounded',(128,288),(.081,.098))]:
        rows+=test(tag,caps,(15.4,68.64),legs,(36.66,41.34))
    # Locate the adverse corner numerically. No credit for a different part
    # or an ESR guaranteed at one frequency only.
    data=[]
    for p in (128,160,240,288):
        for r in (.03201,.03783,.04418,.05799,.06417,.065,.07382,.067,.068,.069,.070,.081,.098):
            for local in (15.4,20.,25.,28.,30.,35.):
                low=measure(36.66,(102.96,p,68.64,16.44,564,36.2232),RMIN,None,440000,20,.8,1.)
                hi=measure(41.34,(13.2,p,local,6.65,376,8.127),r,None,440000,20,1.2,1.)
                data.append(dict(P_uF=local,poly_uF=p,ESR_plus_link_mohm=r*1000,
                                 R_max_poly_mohm=(r-RMAX)*1000,PM_deg=low['PM_deg'],
                                 GM_dB=hi['clockwise_dB'],fc_over_fsw=hi['fc_over_fsw'],
                                 PM_spare=low['PM_deg']-45,GM_spare=hi['clockwise_dB']-6))
    write(dest/'envelope-HOLD.csv',rows)
    write(dest/'ESR-HOLD.csv',data)


if __name__=='__main__':
    run(Path(sys.argv[1]))

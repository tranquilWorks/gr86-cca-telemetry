"""Stress total oscillator extremes, cross bias/tolerances and logic draw at new RT."""
from pathlib import Path
import sys
from common import E,compare,require
sys.path.insert(0,str(E/'buck'))
import recorder,physical,overlap,crossed,y_route,probe


def corners(name):
    if name=='cross':
        for job in crossed.tests():
            old=job['changes']['pwm_kHz']
            if old==360:continue  # retained separately in buck/crossed-HOLD.csv
            job['changes']['pwm_kHz']=490 if old==460 else 775
            yield job
        return
    if name in ('ripple','extreme'):
        for job in probe.cases():
            if job['group']!='clocks':continue
            old=job['changes']['pwm_kHz']
            if old==575.55:continue
            job['changes']['pwm_kHz']=(469 if old==450 else 790)if name=='ripple'else(468 if old==450 else 791)
            job['group']='oscillator overrun'
            yield job
        return
    for job in overlap.cases(name):
        for f in (490,775):
            yield dict(job,changes=dict(job['changes'],pwm_kHz=f))


def run(folder,write=False):
    original=recorder.harness
    try:
        for name in ('extreme','ripple','estimated','distributed','cross'):
            recorder.harness=(lambda:y_route.harness(original))if name=='distributed'else original
            jobs=list(corners(name))
            rows=physical.solve(folder/name,jobs)
            for q,r in zip(jobs,rows,strict=True):
                if r['min_off_spare_ms'] is None:r['min_off_spare_ms']=''
                if name=='cross':
                    r.update(X_error_mA=r['currentError']*1000,lead_pF=q['changes']['Cff_pF'],
                            card_prebias_V=.30 if q['card']<34.632 else 0.)
            compare('edges-'+name+'-HOLD.csv',rows,write)
    finally:
        recorder.harness=original


if __name__=='__main__':
    run(Path(sys.argv[1]),sys.argv[2:]==['--write'])

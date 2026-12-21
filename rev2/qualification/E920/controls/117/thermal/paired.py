"""E920 U151 RT overlay on the full U121 operating, storage and control suite."""
from pathlib import Path
import sys
from common import E,compare,require
sys.path.insert(0,str(E/'buck'))
import recorder, y_route, extracted, physical, probe, lifecycle, damping

NOM=15770./25.5
GRID={0:0,360:360,450:490,460:500,500:520,560:580,575.55:NOM,
      580:620,600:640,640:680,700:760}


def run(folder,write=False):
    original=recorder.harness
    cases=(('probe',probe.cases,original),('media',lifecycle.trials,original),
           ('split',extracted.cases,lambda:extracted.harness(original)),
           ('damping',damping.cases,lambda:extracted.harness(original)),
           ('y',y_route.cases,lambda:y_route.harness(original)))
    try:
        for name,inputs,harness in cases:
            recorder.harness=harness
            jobs=list(inputs())
            for q in jobs:
                c=q['changes']
                f=float(c['pwm_kHz'])
                c['pwm_kHz']=GRID[f]
                if q['group']=='clocks' and f==700:c['pwm_kHz']=775
                if name=='y':
                    if f==450:c['pwm_kHz']=490
                    if f==700:c['pwm_kHz']=775
                if name=='damping'and q['group']=='fast socket':
                    c['pwm_kHz']=490 if f==460 else 775
            rows=physical.solve(folder/name,jobs)
            for row in rows:
                if row['min_off_spare_ms'] is None:row['min_off_spare_ms']=''
            compare('paired-'+name+'-HOLD.csv',rows,write)
    finally:
        recorder.harness=original


if __name__=='__main__':
    run(Path(sys.argv[1]),sys.argv[2:]==['--write'])

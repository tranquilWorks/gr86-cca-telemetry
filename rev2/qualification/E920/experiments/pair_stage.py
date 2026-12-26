"""Build a second, independent scratch KiCad layout on the mixed replay."""
import sys
import os
from pathlib import Path
from hashlib import sha256
from ten_stage import prepare,films,scratch,HERE,E,run
import pair_native as P


def precision(work):
    import precision_native as Q
    prepare(work,precision=True)
    films(work,precision=Q)
    run(work,os.environ['CAM'],'-B',HERE/'precision_read.py',work)
    scratch(work)
    assert sha256((work/'sorted.json').read_bytes()).hexdigest()==Q.IDENTITY
    assert (work/'audit.json').read_bytes()==(HERE/'precision-layout-HOLD.json').read_bytes()
    run(E,os.environ['CAM'],'-B',HERE/'pair_body.py',work,'precision')


def stage(previous,work):
    prepare(work,previous)
    films(work,P)
    cam=os.environ['CAM']
    run(work,cam,'-B',HERE/'pair_read.py',work)
    scratch(work)
    assert sha256((work/'sorted.json').read_bytes()).hexdigest()==P.IDENTITY
    assert (work/'audit.json').read_bytes()==(HERE/'pair-layout-HOLD.json').read_bytes()
    for d,name in [(previous,'mixed'),(work,'paired')]:
        run(E,cam,'-B',HERE/'pair_body.py',d,name)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('Use an existing mixed trial and two new directories outside the project')
    trial,paired,film=[Path(a).resolve() for a in sys.argv[1:]]
    stage(trial,paired)
    precision(film)

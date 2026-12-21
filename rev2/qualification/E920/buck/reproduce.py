"""Invoke the supplied R128 replay in its unmodified E919 environment."""
from pathlib import Path
import subprocess
import sys
from inlet import HERE,require,write


def run(dest):
    ref=HERE.parents[2]/'reviews/B3-E9/7459032/replay/tests/buck_repro.py'
    run=subprocess.run([sys.executable,'-B',ref,'r128'],cwd=HERE.parents[1]/'E919',
                       check=True,text=True,capture_output=True,timeout=900)
    labels=run.stdout.splitlines()[1].split()
    # recorder.solve also emits a progress line for each electrical solve.
    rows=[dict(zip(labels,x.split(),strict=True)) for x in run.stdout.splitlines()
          if x.startswith(('22 ','25 '))]
    require(len(rows)==6 and float(rows[3]['core_incl'])==932.815,'R128 reproduction')
    write(dest/'independent-R128-HOLD.csv',rows)


if __name__=='__main__':
    run(Path(sys.argv[1]))

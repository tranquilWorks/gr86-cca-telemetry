"""Updated divider and U123 filter, including a separate ngspice linearization."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import numpy as np

from inlet import require,write
import input_bias as ib
import input_spice as spice
import input_watch as watch
import input_edges as edges
import input_derate as derate
from input_check import read
from input_board import artwork


@contextmanager
def installed():
    old=(ib.R139,spice.network,spice.WARN_RATIO,spice.WARN_REF,spice.DEMAND)
    with watch.alarm(watch.LEGS),derate.bias(*derate.GATE):
        try:
            ib.R139=(4512.,4888.)
            spice.network=edges.network
            spice.WARN_RATIO=1+110000/10014.3
            spice.WARN_REF=7.922111460320304
            spice.DEMAND=.870695775
            yield
        finally:
            ib.R139,spice.network,spice.WARN_RATIO,spice.WARN_REF,spice.DEMAND=old


def check():
    s=spice.deck('middle',.35,440,8192,'cold',8.,.93).splitlines()
    for ref,unit in (('R125','19.1k'),('R133','33.2k'),('R185','10k'),('Cuv_mid','1p'),('R134','2.87k'),('R135','20Meg'),('C134','5355.0p'),('C141','2310.0p')):
        rows=[r for r in s if r.startswith(ref+' ')]
        require(len(rows)==1 and rows[0].split()[-1]==unit,'deck '+ref+' '+str(rows))
    require(sum('tap im_mid 100000' in r for r in s)==1 and
            sum('im_mid imon 10000' in r for r in s)==1 and
            sum('imon mon_return 10000' in r for r in s)==1 and
            sum('mon_return 0 14.3' in r for r in s)==1,'terminal electrodes')


def run(dest,scratch,detail):
    artwork.toolcheck()
    with installed():
        check()
        if detail:
            with TemporaryDirectory()as w:
                d=Path(w)
                spice.produce(d,scratch/'controls')
                for k in ('enable','spice'):
                    x=d/f'pwm-{k}-HOLD.csv'
                    (dest/f'watch-{k}-HOLD.csv').write_bytes(x.read_bytes())
        ib.generate(dest,scratch/'physical')
    rows=read(dest/'pwm-bias-HOLD.csv')
    require(len(rows)==384 and {float(r['R139'])for r in rows}=={4512.,4888.},'sensitivity coverage')


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3:]==['detail'])

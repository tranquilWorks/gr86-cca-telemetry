"""Repeat the EN regression and worst polarities with the 44.2 shared library."""
import os
import math
from pathlib import Path
import subprocess
import sys
import protection
from comparison import table
from inlet import HERE,write,require


def selected():
    rows=table('slew')
    op=[x for x in rows if float(x['VIN'])<=16 and float(x['fall_rate'])<=.25]
    critical={int(r['row'])for r in rows if r['case']=='independent'}
    for key in ('EN_low','above_VIN_V','EN_min_active','above_VIN_active','reverse_A','reverse_uC'):
        for candidates in (op,[r for r in rows if float(r['VIN'])<=16]):
            op1=min if key in ('EN_low','EN_min_active') else max
            critical.add(int(op1(candidates,key=lambda q:float(q[key]))['row']))
    return sorted(critical)


def compare(out):
    base=table('slew')
    require([int(x['row'])for x in out]==selected(),'44.2 cases')
    for r in out:
        original=base[int(r['row'])]
        for field,value in r.items():
            if field in ('sequence','case','MOS_cap'):
                require(original[field]==value,field)
            else:
                require(math.isclose(float(original[field]),float(value),rel_tol=1e-7,abs_tol=1e-7),
                        ('44.2 slew difference',r['row'],field))
        for k in ('absolute_spare_V','active_margin_V'):
            require((float(original[k])>=0)==(float(r[k])>=0),'margin reversal')


def run(dest,folder):
    os.environ['NGSPICE']=str(HERE/'shared.py')
    require('ngspice-44.2 ' in subprocess.check_output([os.environ['NGSPICE'],'--version'],text=True),'44.2')
    folder.mkdir(exist_ok=True,parents=True)
    trials=list(protection.cases())
    rows=[protection.ramp(folder,i,trials[i])[0] for i in selected()]
    compare(rows)
    write(dest/'slew44-HOLD.csv',rows)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))

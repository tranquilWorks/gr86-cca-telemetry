"""Confirm the four E919 failed corners under E920 under the independent v44.2 solver."""
import os
from pathlib import Path
import sys
import subprocess
from comparison import table
from inlet import HERE,write,require
from tolerance import solve
import protection


def run(dest,folder):
    os.environ['NGSPICE']=str(HERE/'shared.py')
    require('ngspice-44.2 ' in subprocess.check_output([os.environ['NGSPICE'],'--version'],text=True),'44.2')
    bad=[r for r in table('dense',HERE.parents[1]/'E919/buck') if float(r['absolute_spare_V'])<0]
    require(len(bad)==4,'tail case count')
    out=[]
    for row in bad:
        case=list(list(protection.cases())[60])
        case[2]=float(row['fall_us'])
        case[6]=800
        case[7]=.025
        case[9]=float(row['threshold_V'])
        q=solve((folder,int(row['row']),60,case,(1,-1,-1,-1,1)))
        require(q['above_VIN_V']<=.3 and q['active_margin_V']>0,'EN fix not reproduced')
        out.append(q)
    write(dest/'tail44-HOLD.csv',out)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))

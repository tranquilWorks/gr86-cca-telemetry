"""Run both inlet populations with a separately identified ngspice library."""
import os
from pathlib import Path
import sys
import subprocess
from inlet import HERE,spice,write,require


def run(folder,dest,version):
    os.environ['NGSPICE']=str(HERE/'shared.py')
    version_text=subprocess.check_output([os.environ['NGSPICE'],'--version'],text=True)
    require('ngspice-'+version+' shared library' in version_text,version_text)
    short=version.split('.')[0]
    for old,label in ((True,'replay'),(False,'inlet')):
        name=label+short
        rows,edges,traces=spice(folder/name,old)
        for suffix,data in (('',rows),('-edges',edges),('-trace',traces)):
            write(dest/(name+suffix+'-HOLD.csv'),data)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])

"""Run a second, independent ±6% CT test with the complete C812 burden.

Keep the 9.212–9.588 nF primary transfer and 8.836–9.964 nF controls
in separate files. Rebuild every charge profile from its CT endpoint.
Qualification always requires the same absolute timing and peak current.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import sys
import input_tps
import input_mix
import input_socket
import input_recovery
import input_shape
import input_launch
from inlet import require


def run(out,scratch,case,pilot=False):
    solve={'tps':input_tps.simulate,'mix':input_mix.run,'socket':input_socket.run,
           'recovery':input_recovery.run,'shape':input_shape.run}[case]
    standard=input_launch.PROFILES
    original=input_shape.CT
    require(original==9212.,'shape lower endpoint')
    try:
        input_launch.PROFILES={k:({9212.:8836.,9588.:9964.}[r[0]],*r[1:])for k,r in standard.items()}
        input_shape.CT=8836.
        with TemporaryDirectory()as work:
            root=Path(work)
            for name in ('native','terminals','returns'):
                f=out/('pwm-'+name+'-HOLD.csv')
                shutil.copyfile(f,root/f.name)
            solve(root,scratch,pilot)
            for name in (('launch','storage')if case=='socket'else(case,)):
                f=root/('pwm-'+name+'-HOLD.csv')
                shutil.copyfile(f,out/('pwm-wide-'+name+'-HOLD.csv'))
    finally:
        input_shape.CT=original
        input_launch.PROFILES=standard


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3],sys.argv[4:]==['pilot'])

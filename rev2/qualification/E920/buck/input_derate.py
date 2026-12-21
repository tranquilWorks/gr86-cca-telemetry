"""Re-run the nonlinear R125 gate-bias study without changing historical decks."""
from contextlib import contextmanager
from pathlib import Path
import os
import sys

import dense,enabled,protection,intermediate,pull,tolerance,inlet,rebuild
from inlet import require
from input_pair import spread as uv_error


GATE=(19100.,5100.,2200.,43200.,20.e6,1500.,150.,2870.)


@contextmanager
def bias(value,c134=1000,c141=1000,top=180000.,feedback=1500000.,c132=1500.,c135=22.,bottom=11000.):
    old=protection.supervisor
    limits=protection.limits
    require(inlet.supervisor is old,'shared supervisor')
    def replacement(*args):
        s=old(*args)
        require(s.count('R125 RELEASE 0 18k')==1,'R125 source')
        a=[x for x in s.splitlines()if x.startswith('C134 ')]
        require(len(a)==1 and a[0].endswith('p'),'C134 source')
        if c134!=1000:
            s=s.replace(a[0],'C134 SENSE 0 '+str(float(a[0].split()[-1][:-1])*c134*.001)+'p')
        a=[x for x in s.splitlines()if x.startswith('C141 ')]
        require(len(a)==1 and a[0].endswith('p'),'C141 source')
        if c141!=1000:
            s=s.replace(a[0],'C141 RELEASE 0 '+str(float(a[0].split()[-1][:-1])*c141*.001)+'p')
        for key,f in (('C132',c132/1500.),('C135',c135/22.)):
            a=[x for x in s.splitlines()if x.startswith(key+' ')]
            require(len(a)==1 and a[0].endswith('p'),key+' source')
            if f!=1.:
                s=s.replace(a[0],a[0].rsplit(' ',1)[0]+' '+str(float(a[0].split()[-1][:-1])*f)+'p')
        require(s.count('R134 SENSE 0 11k')==1,'R134 source')
        s=s.replace('R134 SENSE 0 11k','R134 SENSE 0 '+format(bottom*.001,'.10g')+'k')
        require(s.count('R133 VIN5 SENSE 180k')==1,'R133 source')
        s=s.replace('R133 VIN5 SENSE 180k','R133 VIN5 SENSE '+format(top*.001,'.10g')+'k')
        if top==43200.:
            s=s.replace('R133 VIN5 SENSE 43.2k','R133 VIN5 uv_mid 33.2k\nR185 uv_mid SENSE 10k\nCuv_mid uv_mid 0 1p')
            require('Cuv_mid uv_mid 0 1p' in s,'R133 midpoint')
        require(s.count('R135 RELEASE SENSE 1.5Meg')==1,'R135 source')
        s=s.replace('R135 RELEASE SENSE 1.5Meg','R135 RELEASE SENSE '+format(feedback*1.e-6,'.10g')+'Meg')
        return s.replace('R125 RELEASE 0 18k','R125 RELEASE 0 '+format(value*.001,'.10g')+'k')
    def values(spread=.025):
        if value==18700.:return limits(spread,value)
        if top==43200.:
            return limits(spread,value,[uv_error(),.00425,.04,.0024,.007,spread,.04],top,feedback,bottom)
        return limits(spread,value,[.010 if top!=180000. else .005,.005,.04,.0024,.007,spread,.04],top,feedback)
    protection.R134_BASE=bottom
    enabled.C132_PF=tolerance.C132_PF=c132
    enabled.C135_PF=tolerance.C135_PF=c135
    protection.R133_BASE=top
    protection.limits=values
    enabled.C134_PF=tolerance.C134_PF=c134
    enabled.C141_PF=tolerance.C141_PF=c141
    inlet.supervisor=protection.supervisor=replacement
    try:yield
    finally:
        enabled.C134_PF=tolerance.C134_PF=1000
        enabled.C141_PF=tolerance.C141_PF=1000
        protection.R134_BASE=11000.
        enabled.C132_PF=tolerance.C132_PF=1500
        enabled.C135_PF=tolerance.C135_PF=22
        protection.R133_BASE=180000.
        protection.limits=limits
        inlet.supervisor=protection.supervisor=old


def run(dst,work,value=18700.,c134=1000.,c141=1000.,top=180000.,feedback=1500000.,c132=1500.,c135=22.,bottom=11000.):
    rebuild.pins()
    require(int(os.environ.get('EN_JOBS','1'))in range(1,5),'1 to 4 jobs')
    os.environ.setdefault('EN_JOBS','1')
    with bias(value,c134,c141,top,feedback,c132,c135,bottom):
        for test in (dense,pull,enabled,tolerance,intermediate,protection):
            print('R125',test.__name__,flush=True)
            test.run(dst,work/test.__name__)


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]),*map(float,sys.argv[3:]))

"""Same-receiver altered loading, independent of the issue 256 experiments."""
from pathlib import Path
import sys,csv
HERE=Path(__file__).resolve().parent
UP=HERE.parent/'rebound'
sys.path.insert(0,str(UP))
import simulate as sim
import assess
from inlet import write,require
from simulate import Sweep, FAST

# The intervention harness normally stops after the last sample. Keep its
# unperturbed parent through the third attempt to recover startup and write.
oldcode=sim.instrument
oldbuild=sim.build
def source(p,s):
    src=oldcode(p,s)
    key='if(!child && at==stimuli.size())_exit(0);'
    require(src.count(key)==1,'parent exit')
    return src.replace(key,'// Continue the unchanged parent.')
sim.instrument=source

def decks(s,tmp,compile_cpp=True):
    prefix,where,cases=oldbuild(s,tmp,compile_cpp)
    if s.name.endswith('_late'):
        path=where/'test.csv'
        with path.open() as f:row,=list(csv.DictReader(f))
        row['late']=1
        write(path,[row])
    return prefix,where,cases
sim.build=decks

def config(name,**kw):
    base=dict(step_ns=20.,style='corner',logic=.003,duration=FAST,rms=True,
              duty=.742,amplitude=.021682,triangle=.38,esrY=.04,
              C408=7.7,C411=7.7,c175=7.7,ycer=7.777,xcap=6.65,
              leakage=.0047,bulkY=210.56)
    return Sweep(name,**dict(base,**kw))

def bank():
    # position, capacitance in uF, ESR in ohm, leakage in A
    for key,cap,r,i in [
        ('fitted',210.56,.04,.0047),
        ('single',210.56,.025,.0047),
        ('single_age',210.56,.05,.0047),
        ('two',421.12,.0125,.0094),
        ('two_age',421.12,.025,.0094),
        ('two_double',421.12,.025,.0188),
        ('two_min',752.,.0125,.00094),
        ('two_hot',752.,.0125,.0094),
        ('two_hi',1128.,.025,.0094),
        ('two_max',1466.4,.025,.0094),
        ('two_over',1613.04,.025,.0188),
        ('smallV',304.64,.05,.004284),
        ('smallV_max',1060.8,.025,.004284),
        ('wish',448.,.025,.010),
        ('wish_max',1560.,.025,.010)]:
        yield config('bank_'+key,bulkY=cap,esrY=r,leakage=i)

def stress():
    for key,c,esr,leak in [
        ('single',210.56,.04,.0047),
        ('age',421.12,.025,.0094),
        ('hi',1466.4,.025,.0094),
        ('max',1613.04,.025,.0188)]:
        for name,opts in [
            ('joint',dict(logic=.0043,triangle=.49)),
            ('retry',dict(style='retry',timing='firmware',logic=.0043,triangle=.49)),
            ('guard',dict(style='guard',xcap=10.35,C408=9.87,C411=9.87,c175=9.87,ycer=9.947)),
            ('charged',dict(xcap=14.,C408=34.32,C411=34.32,c175=34.32,ycer=34.6632,R415=3.7,ESR408=.12,ESR411=.18,L411=.016)),
            ('late',dict(xcap=14.,C408=34.32,C411=34.32,c175=34.32,ycer=34.6632,R415=3.7,ESR408=.12,ESR411=.18,L411=.016))]:
            yield config('timing_'+key+'_'+name,bulkY=c,esrY=esr,leakage=leak,**opts)

"""Replay U121/R128 and SD/Q152 overlap with the unchanged candidate harness."""
import os,sys
from pathlib import Path
from itertools import product
from tempfile import TemporaryDirectory
import shutil

BASE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(BASE/'buck'))
import sensor_rectifier as rectifier
from inlet import HERE,require


def exposure(case):
    c,ff,z,T,vf,nJ,early=case
    fn=rectifier.envelope(*case)
    # With a large FF, 1.20V may be reached after the reference settles.
    # Challenge both sides of both changes, including the preceding bin.
    marks=[T]
    for threshold in (1.2,3.9):
        lo,hi=0.,12000.
        require(fn(lo)[0]<threshold<fn(hi)[0],'output launch')
        for _ in range(45):
            mid=(lo+hi)*.5
            if fn(mid)[0]<threshold:lo=mid
            else:hi=mid
        marks.extend((lo,hi))
    points=[fn(i) for i in range(12002)]
    bins=[max(l[-1],h[-1])for l,h in zip(points,points[1:])]
    for t in marks:
        bins[int(t)]=max(fn(t)[-1],bins[int(t)])
    cyc=max(max(x[-2]for x in points),max(fn(t)[-2]for t in marks))
    return dict(C_uF=c,ff_nF=1000.*ff,pre_V=z,linear_us=T,Vf=vf,
           extra_nJ=nJ,early_port=early,to1200_us=marks[1],
           cycle_A=cyc,sliding_A=max(bins)),bins


def trials(_):
    tests=[(.2068,0.,1.,20.,False),(.392,0.,.70,20.,False),
           (.392,0.,1.,20.,False),(.392,.0109,1.,20.,False),
           (.392,.35,1.,20.,False),(.408,0.,1.,20.,False),
           (.392,0.,1.,20.,True),(.392,.0109,1.,50.,False)]
    for phase,(ff,z,vf,loss,early)in product((0.,.5),tests):
        wave=172.802,ff,z,400.,vf,loss,early
        yield (wave,True,phase,16.,570.,'resonant',3.,25.,'none'),'hot',235.,0,.44 if phase else .56,376.,.08,.0013


def solve(width):
    import input_tps as t,input_stroke as b
    slot=b.slot
    old=b.input_launch.PROFILES,slot.build,slot.instrument
    def build(p,d,case,*args):
        record,samples=exposure(case[0])
        job,detail=t.build(p,d,('ft1V8',*case[1:]),*args)
        detail.update(record)
        (d/'waveoil').write_text(' '.join(map(str,samples)))
        return job,detail
    with TemporaryDirectory()as root:
        dest=Path(root)
        for k in ('native','terminals','returns'):
            shutil.copyfile(HERE/('pwm'+width+'-'+k+'-HOLD.csv'),dest/('pwm-'+k+'-HOLD.csv'))
        try:
            slot.build=build
            def instrument(p,base):
                s=b.instrument(p,base)
                # Preserve U154 225 uA. Give R1408 a 310 uA allocation,
                # 150 uA above the previous 160 uA including overdrive.
                for before,after in (('double ix=(c.currentError+.026+.000385+local',
                                      'double ix=(c.currentError+.026+.000535+local'),
                                     ('w.iSense=(oil+.00016)*norm','w.iSense=(oil+.00031)*norm')):
                    require(s.count(before)==1,'X allocation changed')
                    s=s.replace(before,after)
                return s
            slot.instrument=instrument
            b.input_launch.PROFILES=dict(b.input_launch.PROFILES,**b.input_ft.TESTS)
            rows=slot.solve(dest,dest/'cases','hot',trials,False)
        finally:
            b.input_launch.PROFILES,slot.build,slot.instrument=old
    fields=('index additional_3V3_mA cap3_high_uF VIN primary_kHz C_uF ff_nF pre_V linear_us Vf extra_nJ early_port to1200_us cycle_A sliding_A raw128_A inclusive128_A shunt_spare_mA electrical_screen').split()
    for row in rows:
        yield dict(foil=width or '90',gate_uA=310,**{k:row[k]for k in fields})


if __name__=='__main__':
    import csv
    table=list(solve('80'))+list(solve(''))
    f=csv.DictWriter(sys.stdout,list(table[0]))
    f.writeheader()
    f.writerows(table)

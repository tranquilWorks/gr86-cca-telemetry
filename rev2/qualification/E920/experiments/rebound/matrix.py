"""Exhaustive list of discrete branches in the rebound comparison."""
from itertools import product
from simulate import FAST, Sweep


def nominal():
    yield Sweep('service')
    yield Sweep('endpoint',duration=FAST)
    yield Sweep('over',logic=.0043)
    yield Sweep('both',logic=.0043,duration=FAST)


def single():
    for name,kw in [
     ('min315', dict(R415=3.15)),
     ('min330', dict(R415=3.30)),
     ('min370', dict(R415=3.70)),
     ('cap9', dict(C408=9.,C411=9.)),
     ('cap10', dict(C408=10.,C411=10.)),
     ('maxESR', dict(ESR408=.120,ESR411=.180,L411=.016)),
     ('fastbuck',dict(duty=.735,triangle=.49)),
     ('maxcap',dict(C408=34.32,C411=34.32)),
     ('onemin',dict(C408=34.32,ESR411=.180,L411=.016)),
     ('twomin',dict(C411=34.32,ESR408=.120,L411=.016)),
     ('pitch',dict(width=90)),
     ('limit297',dict(R415=2.97)),
     ('limit290',dict(R415=2.90)),
     ('limit390',dict(R415=3.9))]:
        yield Sweep(name,step_ns=15.,style='compare',logic=.0043,duration=FAST,**kw)


def ratio():
    for name,kw in [
     ('plausible',dict(style='ratio',logic=.003,triangle=.38,step_ns=10.)),
     ('pressure',dict(style='ratio',step_ns=10.)),
     ('endcaps12',dict(C408=12.,C411=12.)),
     ('endcaps16',dict(C408=16.,C411=16.)),
     ('endcaps22',dict(C408=22.,C411=22.)),
     ('actual',dict(logic=.003,duration=6909.,triangle=.37)),
     ('vguard',dict(yref=4.684,xref=4.79)),
     ('excessESR',dict(ESR408=.120,ESR411=.180,L411=.016)),
     ('retry',dict(style='retry',step_ns=25.))]:
        defaults=dict(step_ns=15.,style='corner',duty=.735,triangle=.49,logic=.0043,duration=FAST)
        defaults.update(kw)
        yield Sweep(name,**defaults)


def charts():
    common=dict(C408=10.95,C411=10.95,ycer=11.027,c175=10.95,xcap=10.35)
    for name,kw in [
     ('chart',common),
     ('chart38',dict(common,triangle=.38,logic=.003)),
     ('chart22',dict(common,triangle=.38,duration=6909.,logic=.003)),
     ('chart40ESR',dict(common,esrY=.040)),
     ('esr40',dict(esrY=.040)),
     ('limit120',dict(esrY=.120)),
     ('esr20',dict(esrY=.020)),
     ('chartX',dict(common,xcap=6.65)),
     ('chartY',dict(common,c175=7.70,ycer=7.777)),
     ('chartYonly',dict(ycer=11.027,c175=10.95)),
     ('chartXonly',dict(xcap=10.35)),
     ('chartA',dict(common,xcap=11.55,R415=3.15)),
     ('chartB',dict(common,xcap=11.55,ESR408=.120,ESR411=.180,L411=.016)),
     ('chartC',dict(common,xcap=11.55,width=90)),
     ('chartHigh',dict(common,xcap=14.,ycer=16.23,c175=16.1,C408=16.1,C411=16.1)),
     ('chartAged',dict(C408=10.,C411=10.,ycer=10.077,c175=10.,xcap=9.7))]:
        defaults=dict(step_ns=15.,style='corner',duty=.735,triangle=.49,logic=.0043,duration=FAST)
        defaults.update(kw)
        yield Sweep(name,**defaults)


def signalling():
    co=dict(C408=9.71,C411=9.71,ycer=9.787,c175=9.71,xcap=10.35)
    for name,kw in [
     ('bias',co),
     ('biasreal',dict(co,logic=.003,triangle=.38)),
     ('bias40',dict(co,esrY=.04)),
     ('bias50',dict(co,esrY=.05)),
     ('bias60',dict(co,esrY=.06)),
     ('bias70',dict(co,esrY=.07)),
     ('biasY',dict(co,xcap=6.65)),
     ('esr25',dict(esrY=.025)),
     ('esr50',dict(esrY=.050)),
     ('esr60',dict(esrY=.060)),
     ('esr70',dict(esrY=.070)),
     ('esrX',dict(esrY=.040,xcap=10.35)),
     ('auxreal',dict(co,duty=.742,amplitude=.021682,logic=.003,triangle=.38)),
     ('auxworst',dict(co,duty=.742,amplitude=.021682)),
     ('assist',dict(co,duty=.742,amplitude=.021682,esrY=.040,style='ratio')),
     ('firmware',dict(co,duty=.742,amplitude=.021682,esrY=.040,style='retry',timing='firmware',step_ns=25.))]:
        defaults=dict(step_ns=15.,style='corner',duty=.735,triangle=.49,logic=.0043,duration=FAST)
        defaults.update(kw)
        yield Sweep(name,**defaults)


def aging():
    def combined(c):return dict(C408=c,C411=c,ycer=c+.077,c175=c,xcap=10.35)
    for name,kw in [
     ('esr30',dict(esrY=.030)),
     ('esr10',dict(esrY=.010)),
     ('esr1',dict(esrY=.001)),
     ('low55',combined(8.89)),
     ('low40',combined(9.25)),
     ('coldX',dict(combined(8.89),xcap=6.65)),
     ('cold40r',dict(combined(9.25),logic=.003,triangle=.38)),
     ('low40e',dict(combined(9.25),esrY=.04)),
     ('low55e',dict(combined(8.89),esrY=.04,xcap=6.65)),
     ('low55a',dict(combined(8.89),esrY=.04,xcap=6.65,amplitude=.021682,duty=.742)),
     ('hi20',dict(esrY=.02,bulkY=564.)),
     ('hi120',dict(esrY=.12,bulkY=564.))]+[
     (profile+str(r),dict(esrY=.001*r,leakage=leak,bulkY=c))
     for profile,leak,c,esrs in [('rated',.00094,376.,(20,40,60)),('aged',.00235,300.8,(20,40,60)),('hot',.0047,300.8,(20,40)),('decay',.0047,210.56,(20,40,80))] for r in esrs]:
        defaults=dict(step_ns=15.,style='corner',duty=.735,triangle=.49,logic=.0043,duration=FAST)
        defaults.update(kw)
        yield Sweep(name,**defaults)


def ripple():
    for c,leak,r in product((210.56,376.),(.0047,.0094,.00047),(20,25,40,50,80,120,200)):
        name=f'ripple{int(c)}c{int(leak*1e6)}u{r}'
        defaults=dict(step_ns=15.,style='corner',duty=.735,triangle=.49,logic=.0043,duration=FAST,
                      rms=True,esrY=.001*r,bulkY=c,leakage=leak)
        yield Sweep(name,**defaults)


def paired():
    # 3.46 V / 4.70 V upstream duty, plus applied Ron/winding losses.
    # .38 A peak-to-peak at the corresponding 4.70 V limit.
    factor=dict(duty=.742,amplitude=.021682,triangle=.38)
    model=dict(C408=8.89,C411=8.89,ycer=8.967,c175=8.89,xcap=10.35)
    hot=dict(leakage=.0047,bulkY=210.56)
    for group,corners in [
     ('effective',[(r,dict(model,**hot)) for r in (20,25,40,50,80,120,200)]),
     ('floor',[(r,hot) for r in (20,25,40,50,80,120,200)]),
     ('overlap',[(r,dict(model,**hot,logic=.0043,triangle=.49)) for r in (20,25,40,50)]),
     ('life',[(r,dict(model,leakage=.0094,bulkY=210.56)) for r in (20,25,40,50)]),
     ('service',[(r,dict(model,**hot,quiescent=.022606,duration=6909.)) for r in (40,50,80,120)]),
     ('service2',[(r,dict(model,**hot,quiescent=.022606,duration=6909.,style='ratio',step_ns=10.)) for r in (40,)]),
     ('irregular',[(40,dict(model,**hot,logic=.0043,triangle=.49,style='retry',timing='firmware',step_ns=20.))]),
    ]:
        for r,kw in corners:
            defaults=dict(step_ns=15.,style='corner',logic=.003,duration=FAST,rms=True,esrY=r*.001,**factor)
            defaults.update(kw)
            yield Sweep(group+str(r),**defaults)


PANELS=(nominal,single,ratio,charts,signalling,aging,ripple,paired)


def temperature():
    hot=dict(step_ns=15.,style='corner',logic=.003,duration=FAST,rms=True,
             duty=.742,amplitude=.021682,triangle=.38,esrY=.05,
             C408=9.87,C411=9.87,c175=9.87,ycer=9.947,xcap=10.35,
             leakage=.0047,bulkY=210.56)
    for r in (20,25,40,50,80,120,200):
        yield Sweep('temperature'+str(r),**dict(hot,esrY=r*.001))
    for name,kw in (
        ('hot25',dict(style='guard',esrY=.025)),
        ('hot40',dict(style='guard',esrY=.04)),
        ('hot50',dict(style='guard')),
        ('hot80',dict(style='guard',esrY=.08)),
        ('hot200',dict(style='guard',esrY=.2)),
        ('hot50ex',dict(style='guard',logic=.0043,triangle=.49)),
        ('hotlife',dict(style='guard',leakage=.0094)),
        ('hot80nom',dict(style='guard',esrY=.08,quiescent=.022606,duration=6909.,R415=3.3)),
        ('hot50nom',dict(style='guard',quiescent=.022606,duration=6909.,R415=3.3))):
        yield Sweep('guard_'+name,**dict(hot,**kw))


def perturb():
    base=dict(step_ns=15.,style='corner',logic=.003,duration=FAST,rms=True,
              duty=.742,amplitude=.021682,triangle=.38,esrY=.04,
              C408=8.89,C411=8.89,c175=8.89,ycer=8.967,xcap=10.35,
              leakage=.0047,bulkY=210.56)
    for name,kw in (
       ('low',dict(source=8.)),('phase',dict(phase=0.)),
       ('fast',dict(primary=.56)),('lowfast',dict(source=8.,primary=.56)),
       ('middle',dict(secondary=800.,triangle=.28)),
       ('upper',dict(secondary=1090.,triangle=.20)),
       ('cold',dict(foil='cold',hi=False,cold=True,leakage=.00047,bulkY=376.,esrY=.020)),
       ('mesh',dict(foil='fine')),('offset',dict(foil='shift')),
       ('legacy',dict(width=90)),('strict',dict(local_stack=1)),
       ('more',dict(leakage=.0094,logic=.0043,triangle=.49,local_stack=1)),
       ('refine',dict(step_ns=5.)),('power',dict(gain=1.2)),
       ('settled',dict(R415=3.70)),('yref',dict(yref=4.684,xref=4.79)),
       ('eff82',dict(eff=.82)),('eff78',dict(eff=.78)),
       ('eff90',dict(eff=.90))):
        yield Sweep('variation_'+name,**dict(base,**kw))


PANELS+=temperature,perturb

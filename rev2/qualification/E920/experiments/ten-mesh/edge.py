"""Refine the 8.16 µF fixture near limiting U801 loop settings."""
import window as w
from window import tr,h
from itertools import product

LOOPS=(110,130,150,160,165,170,175,180,185,190,192,194,196,198,200,202,204,206.5,208,210)
SCENES=(('V11920',4.55),('V11920',4.70),('V11920',5.10),
        ('V11960',4.55),('V11960',4.70),('V11960',5.10),
        ('V11965',4.70),('V11965',5.10))


def scenarios(n,books):
    from opening import selected
    options=dict(selected())
    b=books['minimum'] if n==17 else None
    for (tag,source),loop in product(SCENES,LOOPS):
        kw=options[tag]|dict(v=source)
        copper=w.residual(n,b,kw)
        yield tag,kw,b,dict(case='edge',name=str(round(source*100)),
                 amp=1.01,ohm=.001*(loop-copper),switch=8.16,current=.18367*1.01)


def output(n,data):
    for x,(setting,loop) in zip(tr.generate(n,data,scenarios),product(SCENES,LOOPS),strict=True):
        yield dict(**x,source_V=setting[1],loop_mOhm=loop,wire_mOhm=loop-x['U801_mOhm'])


"""Check TPS259472A as a replacement for U152. No assumed ideal switch."""
from itertools import product
from math import log1p
from pathlib import Path
import csv

ROOT=Path(__file__).resolve().parent


def rows(f):
    with f.open() as stream:
        return list(csv.DictReader(stream))


def extremes(upper,lower,threshold,pin):
    # Opposing leg signs at 0.65% installed, leakage into or out of the pin.
    return [trip*(1+a/b)+i*1e-6*a
            for a,b,trip,i in product([upper*x for x in (.9935,1.0065)],
                                      [lower*x for x in (.9935,1.0065)],threshold,pin)]


def test():
    import power
    en=(1.183,1.223)
    off=(1.076,1.116)
    pg=(-.1,.3)
    old_en=min(extremes(4990,1000,en,(-.1,.1)))
    old_pg=min(extremes(6340,931,en,pg))
    assert min(old_en,old_pg)>5.10
    rise=extremes(4990,2000,en,pg)
    fall=extremes(4990,2000,off,pg)
    assert 3.58798<min(rise)<max(rise)<4.46642 and 3.164<min(fall)<max(fall)<3.953
    print('Original minimum EN and PG (V)',old_en,old_pg,'redrawn PG bounds',
          min(rise),max(rise),min(fall),max(fall))
    # Optimistic supply ramp from a step to 4.65 V. EN charging in ms.
    delay=max(-3.432e-3*a*b/(a+b)*log1p(-1.223/((4.65/a-.1e-6)*a*b/(a+b)))
              for a,b in product((4990*.9935,4990*1.0065),(2000*.9935,2000*1.0065)))
    traces=rows(ROOT.parent/'reverse/signed-HOLD.csv')
    ymax=max(float(x['Y_uF']) for x in traces)
    assert ymax==695.117
    prior=float(rows(ROOT.parent/'rejoin/time-HOLD.csv')[0]['prior_ms'])
    fixed=prior-4.46642144*31.41125
    # Equation 4, and a sensitivity proportional to the listed dVdt
    # charging current. A fixed mirror ratio is not a guaranteed limit.
    def ramp(c,current):
        return .5*c*2.21/current
    room=930.-fixed-delay
    keep_fast=16.88325/ramp(.94,3.82)
    keep_time=room/5.10/ramp(1.06,.81)
    assert keep_fast>keep_time>0.
    print('Conditional nF minimum for existing fast edge and maximum for budget',
          keep_fast,keep_time,'EN ms',delay)
    for c in (15.,68.):
        fast,slow=ramp(.94*c,3.82),ramp(1.06*c,.81)
        margin=room-5.1*slow
        print(c,'nF, ms/V',fast,slow,'cap-only mA',ymax/fast,'schedule spare ms',margin)
        assert (c==15 and margin>0 and fast<16.88325) or (c==68 and margin<0)
    # Extracted resistances of the prior route are a screening proxy
    # only. A different package changes the copper and pin reference.
    table=rows(ROOT/'single-loaded-HOLD.csv')
    feeds=[]
    for width,case in product(('0.8','0.9'),('hot','fine','shift','cold')):
        sub=[x for x in table if x['width']==width and x['case']==case]
        feeds.append(next(v-182 for k,v,_,_ in power.limits(sub) if k=='X to Y high'))
    for r in (150,140):
        lo=r*.97+min(feeds)
        hi=r*1.03+max(feeds)+45
        print(r,'mOhm R151 at 3% plus path, 0 to 45 mOhm switch',lo,hi)
        assert lo>141 and (hi>230 if r==150 else hi<230)
    # Passive pull-down for 10-30k MR pull and +/-5uA allocation.
    highs=[(v/r+i*1e-6)/(1/r+1/d) for r,v,i,d in
           product((10000,30000),(4.25,5.1),(-5,5),(150000*.95,150000*1.05))]
    assert min(highs)>2.3 and max(highs)<5.
    print('150k PG shunt high V',min(highs),max(highs),'unloaded 5.10 exceeds 5.00 V')
    print('No guaranteed prebias response or maximum switch delays. HOLD.')


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    test()

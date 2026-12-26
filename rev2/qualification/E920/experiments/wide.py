"""Compare an automotive 22 µF alternative, with its own model and tolerance."""
import csv
import os
import math
from hashlib import sha256
from pathlib import Path
from itertools import product
import bias
import ten

WIDE='MCAST32MAB7226KPCA01'
SERIES=((WIDE,'260415','1.0',ten.GRID),)
ROOT=bias.HERE
ARCHIVE=ROOT/'wide-HOLD.csv'


def generate():
    return bias.render(bias.panel(Path(os.environ['TY_MLCC_MODELS']),SERIES))


def load():
    def models(name,series):
        with (ROOT/(name+'-HOLD.csv')).open() as f:
            return bias.audit(csv.DictReader(f),series)
    return {**models('bias',bias.PARTS),**models('ten',ten.SERIES),**models('wide',SERIES)}

ITEMS=(bias.MPN,WIDE,ten.PART,bias.ALT)
NOM=(22,22,10,47)
LIMITS=(53.,38.,12.)
# Same 10-year baseline, one-hour pressure, 0.4 bias as ten.py.
EXTRA=.80*.85*.60


def entries():
    with (bias.E/'auxiliary/bank-life-HOLD.csv').open() as f:
        r=[d for d in csv.DictReader(f) if all(float(d[k])==v for k,v in
                    [('years',10),('reference_h',1),('bias22',1),('bias801',.4),('bias_small',.6)])]
    assert len(r)==4
    return {float(d['age_factor_others']):float(d['C801_uF']) for d in r}


def nominal(c):
    return sum(i*j for i,j in zip(NOM,c,strict=True))


def count(s):
    return tuple(s.count(letter) for letter in 'OWTF')


def key(q):
    return ''.join(letter*n for n,letter in zip(q,'OWTF',strict=True))


def choices(degree):
    # For each independent bank even without board space constraints.
    # Sites behind U801 have a separate 34.788 µF upper challenge
    # including 0.30 µF for the other elements before the 1.56 factor.
    limit=(132,132,22)[degree]
    for n in product(*(range(1+limit//v) for v in NOM)):
        if 0<nominal(n)<=limit:
            yield n


def tally(values):
    point={}
    for n in choices(0):
        a=[]
        for t,f in product(bias.T,bias.F[:6]):
            a.append((sum(c*values[p,t,'3.46',f] for c,p in zip(n,ITEMS) if c),t,f))
        point[n]=min(a)
    assert set(choices(2))<=set(point)
    return point


def options(caps,age,c801,n):
    for qty in choices(n):
        value,t,f=caps[qty]
        a=(.9*value+(.1,6.4,.1)[n]*EXTRA)*age+(c801 if n==1 else 0.)
        yield dict(sites=key(qty),minimum_uF=a,margin_uF=a-LIMITS[n],nominal=nominal(qty),
                   count=sum(qty),t=t,Hz=f)


def sizes(caps):
    # Enumerate the minimum nominal total without exchanging a low
    # installed value for a smaller (unverified) positive tolerance.
    for age,c in sorted(entries().items()):
        for mode in ('all','without W','W only','no 47','issued plus T'):
            def allow(k):
                return not set(k).difference({'all':'OWTF','without W':'OTF','W only':'W',
                                              'no 47':'OWT','issued plus T':'OT'}[mode])
            banks=[]
            for n in range(3):
                group=[q for q in options(caps,age,c,n) if allow(q['sites'])]
                ok=[q for q in group if q['margin_uF']>=0.]
                obj=min(ok,key=lambda q:(q['nominal'],q['count'],-q['margin_uF'])) if ok else None
                banks.append(obj)
            if all(banks[:2]):
                a=banks[0]['nominal']+banks[1]['nominal']
                b=(a+10.)*1.56+11.872+1.608
            else:
                a=b=None
            yield dict(age=age,menu=mode,
                       **{k:v['sites'] if v else '-' for k,v in zip(('local','remote','socket'),banks)},
                       **{k:v['margin_uF'] if v else '' for k,v in zip(('local_uF','remote_uF','socket_uF'),banks)},
                       logic_min_nameplate_uF=a or '',stress_uF=b or '',
                       stress_spare_uF=235.-b if b else '',
                       simultaneous=bool(b and b<=235. and all(banks)),status='HOLD')


def selected(caps):
    # Preserve the issued positions and the mixed build alongside the new
    # counts. Clearing a lower limit alone does not qualify a substitution.
    for age,c in sorted(entries().items()):
        tables=[{q['sites']:q for q in options(caps,age,c,n)} for n in range(3)]
        for label,a,b,d in [
            ('issued','OOOO','OO','O'),('mixed','OTTTTTTT','TTTTTT','TT'),
            ('wide only','WWWW','WW','W'),('extra three','WWWWT','WWTT','W'),
            ('extra two','WWWWT','WWT','W'),('one extra 22','WWWW','WWW','W'),
            ('two extra 22','WWWWW','WWW','W')]:
            x,y,z=[table[name] for table,name in zip(tables,(a,b,d))]
            q=x['nominal']+y['nominal']+10
            stress=q*1.56+11.872+1.608
            yield dict(age=age,test=label,local=a,remote=b,socket=d,
                 local_uF=x['margin_uF'],remote_uF=y['margin_uF'],socket_uF=z['margin_uF'],
                 extra_parts=len(a+b+d)-7,upper_uF=stress,stress_spare_uF=235.-stress,
                 upper_1p265_uF=q*1.265+11.872+1.608,
                 headroom_1p5ms_mA=930.-1000.*(.1005+(.2543+stress*.001*3.46/1.50)*3.46/(.8*4.55)),
                 status='HOLD')

def threshold(caps):
    for q in ('TTTTTTTT','TTTTT','TT','OTTTTTTT','TTTTTT','WWWW','WW','W','OOOO','OO','O'):
        degree=0 if len(q) in (4,8) else 1 if q in ('TTTTT','TTTTTT','WW','OO') else 2
        v,t,f=caps[count(q)]
        c801=entries()[.85] if degree==1 else 0.
        net=(.9*v+(.1,6.4,.1)[degree]*EXTRA)
        needed=(LIMITS[degree]-c801)/net
        for ref in (1.,48.,100.):
            yield dict(sites=q,bank=('local','remote','card')[degree],temperature_C=t,Hz=f,
                   C801_uF=c801,required_fraction=needed,spare_at_85_uF=net*.85+c801-LIMITS[degree],
                   spare_at_90_uF=net*.90+c801-LIMITS[degree],reference_h=ref,
                   loss_max_pct_decade=100.*(1-needed)/math.log10(10*365.25*24/ref),
                   already_short=needed>1.,status='HOLD')


def ycaps(values):
    for age,t,f in product(sorted(entries()),bias.T,bias.F[:6]):
        w=values[WIDE,t,'5.1',f]
        old=values[bias.MPN,t,'5.1',f]
        pair=2.*values[ten.PART,t,'5.1',f]
        g=.90*age
        yield dict(age=age,T=t,Hz=f,original_uF=g*old,wide_uF=g*w,pair_uF=g*pair,
                   original_spare_uF=g*old-7.7,wide_spare_uF=g*w-7.7,pair_spare_uF=g*pair-7.7,
                   status='HOLD')


def reports():
    values=load()
    caps=tally(values)
    assert len(caps)==196 and len(list(choices(2)))==4
    grids={'widths':list(sizes(caps)),'cases':list(selected(caps)),
           'retention':list(threshold(caps)),'reservoir':list(ycaps(values))}
    r=grids['widths']
    assert len(r)==20 and not any(d['simultaneous'] for d in r if d['age']<=.85)
    sole=[d for d in r if d['menu']=='all']
    assert [d['simultaneous'] for d in sole]==[False,False,True,True]
    assert abs(sole[1]['stress_spare_uF']+28.08)<1e-6
    assert abs(sole[2]['stress_spare_uF']-3.12)<1e-6
    assert [sole[2][k] for k in ('local','remote','socket')]==['T'*8,'T'*5,'TT']
    assert not any(d['margin_uF']>=0 for d in options(caps,.70,entries()[.70],2))
    assert len(grids['cases'])==28 and len(grids['retention'])==33 and len(grids['reservoir'])==168
    return grids


if __name__=='__main__':
    import argparse
    cli=argparse.ArgumentParser()
    mode=cli.add_mutually_exclusive_group()
    mode.add_argument('--simulate',action='store_true')
    mode.add_argument('--sources',action='store_true')
    opts=cli.parse_args()
    if not __debug__:
        raise SystemExit('Use Python assertions')
    if opts.sources:
        print(bias.render(bias.sources(SERIES)).decode(),end='')
        raise SystemExit()
    bias.issue()
    assert sha256(ARCHIVE.read_bytes()).hexdigest()=='aa30f62fef84393902beb7bff84439e1b8505e0ec0bd3cf9ff23629d336381c8'
    if opts.simulate:
        assert generate()==ARCHIVE.read_bytes()
    for title,data in reports().items():
        assert (ROOT/('wide-'+title+'-HOLD.csv')).read_bytes()==bias.render(data)
    print('Additional wide MLCC, 63 models and 819 points. 196 populations. No simultaneous 85% / 1.56 solution.')

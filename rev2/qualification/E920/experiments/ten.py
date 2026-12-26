"""Second population. Do not conflate with the issued single 22 uF sites."""
import argparse
import csv
from hashlib import sha256
from itertools import product
import math
import os
from pathlib import Path
import bias

PART='MCAST32MSB7106KPNA01'
GRID=bias.RAIL+('5.1',)
SERIES=((PART,'230906','1.0',GRID),)
ARCHIVE=bias.HERE/'ten-HOLD.csv'


def compare():
    folder=Path(os.environ['TY_MLCC_MODELS'])
    return bias.render(bias.panel(folder,SERIES))

def challenge(rows):
    assert __debug__ and len(rows)==63*len(bias.F)
    values=bias.audit(rows,SERIES)
    assert 8.228 < values[PART,-55,'3.46',100000] < 8.230
    assert len({r['model'] for r in rows})==63
    return values


def controls(rows):
    def reject(seq):
        try:
            challenge(seq)
        except (AssertionError,KeyError,ValueError,TypeError):
            return
        raise ValueError('bad model point accepted')
    reject(rows[:-1])
    reject(rows[:-1]+[rows[0]])
    for name,value in [('MPN',bias.MPN),('model','f'*64),('degC','55'),('Hz','110'),
                       ('V','3.46'),('R_mOhm','0'),('X_mOhm','nan'),
                       ('series_uF','10'),('independent',''),('status','OK')]:
        reject([dict(rows[0],**{name:value})]+rows[1:])


def floor(new,old):
    # Do not substitute C803 for the small independent C801. C801 uses
    # the 10 y/one hour reference row for the lowest bias challenge.
    with (bias.E/'auxiliary/bank-life-HOLD.csv').open() as f:
        reference=[r for r in csv.DictReader(f) if
                   all(float(r[k])==t for k,t in [('years',10),('reference_h',1),
                       ('bias22',1),('bias801',.4),('bias_small',.6)])]
    assert len(reference)==4
    for t,f,r in product(bias.T,bias.F[:6],reference):
        age=float(r['age_factor_others'])
        ten=new[PART,t,'3.46',f]
        high=old[bias.MPN,t,'3.46',f]
        k801=float(r['C801_uF'])
        small=.80*.85*.6
        a=.9*(7.*ten+high)+.1*small
        b=.9*6.*ten+6.4*small
        c=.9*2.*ten+.1*small
        yield dict(degC=t,Hz=f,age=age,ten_uF=ten,twentytwo_uF=high,C801_uF=k801,
                   local_uF=a*age,remote_uF=b*age+k801,socket_uF=c*age,
                   local_spare_uF=a*age-53.,remote_spare_uF=b*age+k801-38.,
                   socket_spare_uF=c*age-12.,needed=max(53./a,(38.-k801)/b,12./c),
                   pair_at_5V1_uF=2*.90*age*new[PART,t,'5.1',f],status='HOLD')


def transfer(new,old):
    with (bias.E/'auxiliary/charge-integral-HOLD.csv').open() as f:
        slopes=[r for r in csv.DictReader(f) if r['profile']=='flat']
    assert len(slopes)==7
    # Thirteen new on the logic rail, not fifteen. Two behind the socket switch.
    # The C153 equation and the 235 uF screen are independent requirements.
    volts=tuple(map(float,bias.RAIL))
    for t,f in product(bias.T,bias.F[:6]):
        series=[(13*new[PART,t,v,f]+old[bias.MPN,t,v,f])*1.10+15.6+11.872 for v in bias.RAIL]
        for model,points in [('typical_plus',series),('initial_hot',[162.*1.265+11.872]*8),
                             ('upper',[162.*1.56+11.872]*8),('incl_allowance',[266.2]*8)]:
            peak=max(points)
            area=sum(.5*(b-a)*(x+y)for a,b,x,y in
                     zip(volts,volts[1:],points,points[1:]))
            assert 0<area<=peak*3.46+1.e-9
            for r in slopes:
                ms=float(r['t_rise_ms'])
                def spare(dose):
                    return 930-1.e3*(.1005+(.2543+dose*.001/ms)*3.46/(.8*4.55))
                yield dict(degC=t,Hz=f,profile=model,rise_ms=ms,area_uC=area,
                           avg_uF=area/3.46,peak_uF=peak,spare_uF=235.-peak,
                           avg_spare_mA=spare(area),peak_spare_mA=spare(peak*3.46),
                           status='HOLD')


def reports(rows):
    values=challenge(rows)
    with (bias.HERE/'bias-HOLD.csv').open() as f:
        earlier=bias.audit(csv.DictReader(f))
    lows=list(floor(values,earlier))
    ramp=list(transfer(values,earlier))
    return lows,ramp


def guard(lows,ramp):
    assert len(lows)==168 and len(ramp)==1176
    for field in ['local_spare_uF','remote_spare_uF','socket_spare_uF']:
        assert min(r[field] for r in lows if r['age']==.85)>.60
        assert min(r[field] for r in lows if r['age']==.70)<0
    assert .8401<max(r['needed'] for r in lows)<.8403
    assert math.isclose(min(r['spare_uF'] for r in ramp),-31.2)
    assert min(r['avg_spare_mA'] for r in ramp)<0
    assert 4.10<min(r['peak_spare_mA'] for r in ramp if r['rise_ms']==1.5)<4.11


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    mode=cli.add_mutually_exclusive_group()
    mode.add_argument('--simulate',action='store_true')
    mode.add_argument('--sources',action='store_true')
    opts=cli.parse_args()
    if not __debug__:
        raise SystemExit('assertions required')
    if opts.sources:
        print(bias.render(bias.sources(SERIES)).decode(),end='')
        return
    bias.issue()
    assert sha256(ARCHIVE.read_bytes()).hexdigest()=='d74d5f87b8e5aee680aa8ddacc6707626cb50568c7a326e819b95031804d12bc'
    with ARCHIVE.open() as f:
        rows=list(csv.DictReader(f))
    if opts.simulate:
        assert compare()==ARCHIVE.read_bytes()
    lows,ramp=reports(rows)
    controls(rows)
    guard(lows,ramp)
    for title,group in [('floor',lows),('charge',ramp)]:
        assert bias.render(group)==(bias.HERE/('ten-'+title+'-HOLD.csv')).read_bytes()
    print('63 manufacturer models, 819 AC points, 12 controls, 168 low and 1,176 dose screens. HOLD')


if __name__=='__main__':
    main()

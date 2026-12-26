"""Verify independent nonuniform-ramp timing, charge, current and gate coverage."""
from itertools import product
from inlet import require
import input_native
from input_check import get,close


def check(rows,expanded=False):
    cap=8836. if expanded else 9212.
    expected={(label,*v)for label in ('hot','cold')for v in
          product((3800.,4600.),(2.,3.),(0.,.45,.9),(570.,1090.),(440.,560.))}
    expected.update((label,sr,3.,where,570.,440.)for label,sr,where in
          product(('hot','cold'),(7000.,8300.,9300.,13840.),(0.,.45,.9)))
    require(len(rows)==len(expected)==120,'front count')
    input_native.activation(rows)
    fitted=[]
    for r in rows:
        x=lambda k:float(r[k])
        speed=x('SRON_bound')
        slot=x('slot')
        peak=x('front')
        key=(r['matrix'],speed,peak,slot,x('pwm'),x('primary_kHz'))
        require(key in expected,'front grid')
        expected.remove(key)
        # Directly integrate the recorded time endpoints using normalized
        # progress at the independent steepest and background rates.
        Q=x('dose_uC')
        rate=speed/cap
        high=34.788*rate
        background=high*(1./peak-.1)/.9
        duration=x('full_us')
        def integral(t):
            elapsed=t*1.e3-x('delay_us')
            fast=min(.1*duration,max(0.,elapsed-slot*duration))
            return .001*(background*(elapsed-fast)+high*fast)
        require(x('initial_wait_ms')==630 and x('wait_ms')==110 and x('attempts')==1
                and x('CT_installed_pF')==cap and x('tol_pct')==(6 if expanded else 2) and x('delay_us')>0.
                and close(high,x('rush_mA'))and close(high,x('expected_rush_mA'))
                and close(Q,3.46*34.788)and close(Q,integral(x('stable_ms')))
                and close(.1*Q,integral(x('t10_ms')))and close(.9*Q,integral(x('t90_ms')))
                and close(.5*34.788,integral(x('stable_ms')-x('host_ms')))
                and close(x('t90_ms')-x('t10_ms'),x('t10_90_ms'))
                and close(x('stable_ms')+x('dwell_ms'),110.)
                and x('t90_ms')<=75.7264 and .10<=x('host_ms')<=35. and x('dwell_ms')>=20.,
                'ramp profile')
        label={3800.:'1900 x2',4600.:'2300 x2'}.get(speed,'unbounded')
        require(label==r['scope']and r['card']=='X'and x('currentError')==.010,'front label')
        if label!='unbounded':
            # Preserve the original absolute peak limit at both endpoints.
            # The doubled 5 V coefficient fails at 8836 pF with C812.
            miss=high>34.632*3.46*1.e3/6627.
            require(miss==(expanded and speed==4600.),'peak requirement')
            fitted.append(r)
    require(not expected and len(fitted)==96,'shape cases')
    input_native.service('shape',fitted)
    require(any(r['conditional_screen']=='False'and float(r['shunt_spare_mA'])<0 and
            r['scope']=='unbounded'for r in rows),'sharp pulse sensitivity')
    return fitted


def main():
    for w in ('','80'):
        t=get('shape',prefix='pwm'+w+'-')
        q=check(t)
        for k in ('slot','rush_mA','dose_uC','host_ms','shunt_spare_mA','scope'):
            try:check([dict(t[0],**{k:'-99'}),*t[1:]])
            except ValueError:continue
            raise ValueError('mutant '+k)
        print('shape',w or '90',len(q),min(float(r['shunt_spare_mA'])for r in q),
              min(float(r['minimum_guard_mV'])for r in q),6,'refusals')


if __name__=='__main__':main()

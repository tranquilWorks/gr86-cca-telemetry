"""Unfitted SXN and negative public controls. No authenticated quantity or proposed CAD switch."""
from hashlib import sha256
from math import cos, radians, sin
from itertools import product
from decimal import Decimal as D


def checks(here, read, require, exact, heat, power):
    filename = 'public-HOLD.csv'
    rows = read(here,filename)
    require(len(rows)==len({q['source'] for q in rows})==5 and
            all(q['status']=='HOLD' and q['utc_day']=='2026-12-26' and
                q['source'].endswith('/'+q['code']) and len(bytes.fromhex(q['page_sha256']))==32
                for q in rows), 'public snapshot')
    for q in rows[:2]:
        for key, src in dict(code='code',mpn='listed_mpn',buy_ok='isBuyComponent',
            no_buy_reason='noBuyReason',preorder_hint='canPresaleNumber',preorder_min='preMinPurchaseNum',
            factory_reel='reel',process='process').items():
            require(q[key]==exact[src], 'JLC page fields '+key)
    x,b,k = rows[2:]
    require([q['mpn'] for q in rows]==['7443551221']*2+
            ['SMPQ1306-220MT','SRP1265A-220M','FHC1365-220M'], 'same-value candidates')
    require([q['code'] for q in rows[2:]]==['C22396364','C2041465','C2761928'] and
            all(q['buy_ok']=='1' and q['process']=='smtWeld' for q in (x,b))
            and k['process']=='manualWeld' and k['buy_ok']=='0', 'route pressure')
    def price(q,n):
        return str(n*D(q['USD_'+str(n)+'_unit']))
    require(D(price(x,25))==D('16.79') and D(price(x,50))==D('29.495'),'SXN parts only')
    # Bourns already exhausts the hot DCR envelope. Even the 32.5 typical is too high
    # under the same copper-TCR screen. No need for a new land library.
    b_limit = 42-37*(1+.00393*100)
    require(b_limit<42-32.5*(1+.00393*100)<0, 'Bourns adverse')
    # SXN sheet p.2. Conditional on centered flat rectangular contacts referenced
    # to opposite outer edges. Do not infer hidden coplanarity or solderability.
    lo,hi=(13.-1)/2,(13.+1)/2
    short=3.-1
    core=(hi-short,lo,(2.5-.5)/2)
    require(core==(5.,6.,1.) and (4.5,5.,6.)==(7.5-3.,2*2.5,2*3.), 'bearing spine')
    def inset(xy, yaw, loss):
        a,b,c=core
        # Rotate from local pad-axis coordinates then debias every side separately.
        # Using cos<=1 on expanding terms gives a lower bound over all intermediate yaw.
        inner = a*cos(radians(yaw))-c*sin(radians(yaw))
        outer = b+c*sin(radians(yaw))
        lateral = c+b*sin(radians(yaw))
        return min(inner-3.,7.5-outer,2.5-lateral)-.25-xy-loss
    # Project-wide and additive displacement stresses. 'loss' is separate edge erosion.
    guard = inset(.10,2,.056)
    require(guard>0 and inset(1.,3,.1)<0, 'terminal pressure')
    # The table uses 25 C and no guaranteed minimum DC resistance.
    # Treat heat endurance acceptance at face value as a single adverse sensitivity.
    d125 = 27.17*(1+.00393*100)
    aged = d125*1.10
    require(0 < 42-aged < .4 and aged+.4>42,'SXN resistance pressure')
    # Ideal high-side voltage and zero-output onset. No surge or waveform rating is inferred.
    require(30-16>0>30-(40-5.0995), 'SXN voltage stress')
    budgets = dict(public_csv_sha=sha256((here/filename).read_bytes()).hexdigest(),
        SXN_25_USD=price(x,25),SXN_50_USD=price(x,50),gap_core_mm=guard,core_mm2=2.,
        delta_limit_16_V=30-16,delta_limit_40_V=30-(40-5.0995),
        max125_DCR_mOhm=d125,post_LR_pressure_mOhm=aged,spare_after_mOhm=42-aged,
        Bourns_spare_mOhm=b_limit,theta105_125_K_W=1000*(125-105)/heat,
        theta105_155_K_W=1000*(155-105)/heat,spare_blank457_mm=457.2-400,
        spare_blank381_mm=381-400,fitted=0,reserved=0,status='HOLD')
    trials = []
    for name,tol,retention,change,r in (
        ('nominal',1,1,1,24.7),('low_corner',.8,.8,1,d125),('single_down10',.8,.9,.9,aged),
        ('down10_bias20',.8,.8,.9,aged),('down10_twice_bias20',.8,.8,.9*.9,aged),
        ('high_corner',1.2,1,1,d125),('up10',1.2,1,1.1,aged)):
        L=22*tol*retention*change
        rows = [power(v,u,i,f,L,r) for v,u,i,f in
                product((8,10,12,16),(4.9005,5.0995),(.869510775,.93),(440,500,560))]
        di,pk,i2=(max(t[n] for t in rows) for n in (0,1,2))
        failures = [criterion for criterion, fail in
                    [('low_L', L<14.08-1e-9),('high_L', L>26.4+1e-9),
                     ('ripple_proxy',di>.57),('winding',pk>1.25),('hot_DCR',r>42)] if fail]
        expected = {'down10_bias20':['low_L','ripple_proxy'],
                    'down10_twice_bias20':['low_L','ripple_proxy','winding'],
                    'up10':['high_L']}
        require(failures==expected.get(name, []), 'SXN control '+name)
        trials.append(dict(mpn=x['mpn'],case=name,tolerance_factor=tol,bias_factor=retention,
            history_factor=change,L_uH=L,spare_low_uH=L-14.08,spare_high_uH=26.4-L,
            trial_DCR_mOhm=r,ripple_A=di,peak_A=pk,spare_1250_mA=(1.25-pk)*1000,
            winding_mW=i2*r,screen_reasons=' '.join(failures),status='REJECT' if failures else 'HOLD'))
    return [budgets], trials

"""Independent installed timing and KEMET life checks. Material and scope gates stay open."""
from itertools import product
from inlet import HERE,require,write
from input_check import get,read,close
import sd_ramp,input_native
import sys
from tempfile import TemporaryDirectory
from pathlib import Path


def material():
    # KEMET C1062 FT-CAP, C0G. The 0.3% shifts are environmental test
    # limits, not a guarantee that combined stresses cannot be additive.
    for state,spread in (('original',.05),('alternate',.02),('issued',.01)):
        for count,span,board in product((1,2,3,6),(100,125),(0.,10.,25.,50.)):
            upper=9400.*(1.+spread)*(1.+span*30.e-6)*1.003**count+board
            lower=9400.*(1.-spread)*(1.-span*30.e-6)*.997**count
            n=sd_ramp.scenario('bound',upper,3.46,2.,3.8,1.6,1900,110,tail=1.,card=34.788)
            rush=34.788*3.46*1000./(.75*lower)
            yield dict(state=state,initial=spread,delta_K=span,environmental_limits=count,
                positive_parasitic_pF=board,low_pF=lower,high_pF=upper,
                low_spare_pF=lower-9212.,high_spare_pF=9588.-upper,
                host_1ms=n['host_ramp_ms'],to35_ms=35.-n['host_ramp_ms'],t90=n['on90_ms'],
                rush_mA=rush,inside=lower>=9212. and upper<=9588.)


def timing():
    for p,v,factor,tail,table in product((9212.,9400.,9588.),(3.11605,3.28,3.46),
            (.5,1.,2.),(0.,1.,3.),((3.6,1.2,1100),(3.8,1.6,1900))):
        r=sd_ramp.scenario('issued',p,v,factor,*table,110,tail=tail,card=34.788)
        yield dict(acceptable=sd_ramp.passes(r),**r)


def fitted(q):
    keys=set(product(('hot','cold'),('ft1V8','ft3V6','ftSlow','ftTail','ftRetry','ftPeak'),(570,1090),(440,560)))
    require(len(q)==len(keys),'mismatch')
    input_native.activation(q)
    selected=[]
    for r in q:
        x=lambda k:float(r[k])
        p=r['profile']
        k=r['matrix'],p,x('pwm'),x('primary_kHz')
        require(k in keys,'duplicate')
        keys.remove(k)
        a=p in ('ftSlow','ftTail')
        tol=9588. if a else 9212.
        peak=3. if p=='ftPeak' else 1.
        C=34.788
        V=3.46
        Q=C*V
        n=3 if p=='ftRetry' else 1
        host=(1.-.5/V)*x('full_us')*.001+(p=='ftTail')
        if peak==3.:host=(1.-.5/V/3.)*x('full_us')*.001
        require(x('CT_installed_pF')==tol and x('tol_pct')==2. and
            close(x('rush_mA'),1000.*Q*peak/x('full_us'),1.e-4)and
            close(x('rise_us'),x('full_us'))and close(x('expected_rush_mA'),x('rush_mA'),1.e-4)and
            close(x('dose_uC'),n*Q)and x('attempts')==n and x('front')==peak and
            close(x('host_ms'),host)and x('initial_wait_ms')==630 and x('wait_ms')==110 and
            x('t90_ms')<=72.8688001 and close(x('stable_ms')+x('dwell_ms'),110.)and
            close(x('slow_t90_ms'),72.8688)and x('dwell_ms')>=20. and .1<=host<=35.,
            'fitted timing')
        require(input_native.launch_ok(r)==(peak==1.)==(r['profile_ok']=='True'),'launch decision')
        if peak==1.:
            require(x('shunt_spare_mA')>=0. and x('winding_spare_mA')>=0.,'FT current')
            selected.append(r)
    input_native.service('launch',selected)
    require(len(selected)==40 and not keys and
         any(float(r['shunt_spare_mA'])<0 for r in q if r['profile']=='ftPeak'),'sharp control')
    return selected


def run(update=False):
    life=list(material())
    for r in life:
        if (r['state']=='issued'and r['environmental_limits']==1 and r['positive_parasitic_pF']<=25.):
            require(r['inside']and r['to35_ms']>1.,'installed bounds')
    require(any(not r['inside']for r in life if r['state']=='issued'),'stacked tests')
    t=list(timing())
    require(len(t)==162 and all(r['acceptable']for r in t if r['tail_ms']<=1.)and
             any(not r['acceptable']for r in t if r['tail_ms']==3.),'timing controls')
    with TemporaryDirectory()as tmp:
        for name,rows in (('ft-life',life),('ft-ramp',t)):
            f=Path(tmp)/(name+'-HOLD.csv')
            write(f,rows)
            if update:write(HERE/f.name,rows)
            require(f.read_bytes()==(HERE/f.name).read_bytes(),name+' stale')
    for w in ('','80'):
        q=get('ft',prefix='pwm'+w+'-')
        good=fitted(q)
        for k in ('CT_installed_pF','host_ms','front','rush_mA','dose_uC','shunt_spare_mA','t90_ms'):
            try:fitted([dict(q[0],**{k:'-1'if k=='shunt_spare_mA'else '99999'}),*q[1:]])
            except ValueError:continue
            require(False,'mutation '+k)
        print(w or '90','FT',len(good),min(float(r['shunt_spare_mA'])for r in good),7,'refusals')


if __name__=='__main__':run(sys.argv[1:]==['--write'])

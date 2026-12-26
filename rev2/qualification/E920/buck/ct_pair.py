"""Independent checks of the issued and expanded CT transfers with C812.

The ±6% cases remain mandatory overdrives. Test every formerly required
converter margin even where the original socket current limit now fails.
Never use the overdrive current as a new acceptance threshold.
"""
from itertools import product
from input_check import get,require,close
import input_native as native
import sd_ramp
import shape_check

MA=34.632*3.46*1000./6627.
COUNT={'launch':(106,78),'storage':(128,128),'tps':(226,222),
       'mix':(112,80),'recovery':(80,80),'shape':(96,48)}
WAVES=(*native.PROGRAMS,'shape')


def sweeps():
    for tol,ct,v,f,table in product((2,6),(-1,0,1),(3.11605,3.28,3.46),(.5,1.,2.),
                                ((3.6,1.2,1100),(3.8,1.6,1900))):
        r=sd_ramp.scenario('socket with C812',9400+94*tol*ct,v,f,*table,110,card=34.788)
        valid=sd_ramp.passes(r)
        miss=tol==6 and ct==-1 and f==.5 and v==3.46 and table[1]==1.2
        require(valid!=miss and (r['secant_spare_mA']<0)==miss,'stacked endpoint')
        yield dict(tolerance_pct=tol,within=valid,**r)


def check_pair(name,normal,wide):
    n=native.WAVES.get(name,120)
    require(len(normal)==len(wide)==n,'comparative coverage')
    shape=name=='shape'
    if shape:
        shape_check.check(normal)
        selected=shape_check.check(wide,True)
    else:
        native.activation(wide,name=='storage')
        if name=='mix':native.crossing(wide)
        selected=[]
    fails=0
    for a,b in zip(normal,wide,strict=True):
        keys='matrix style profile VIN pwm phase primary_kHz attempts front AC branch_hi U1402_us'.split()
        keys+=([k for k in a if k.startswith('set_')]if name=='mix'else[])
        if name=='recovery':keys+='dump_ohm freewheel_us extra_shutdown_us'.split()
        if name=='storage':keys+='yu ye additional_3V3_mA'.split()
        if shape:keys+='slot SRON_bound'.split()
        require(all(a[k]==b[k] for k in keys),'paired stimuli')
        slow=a['profile']in ('slow','tail')
        for row,tol in ((a,2),(b,6)):
            x=lambda k:float(row[k])
            ct=9400+tol*(94 if slow else -94)
            require(x('CT_installed_pF')==ct and x('tol_pct')==tol and x('card_uF')==34.788,
                    'installed endpoint')
            ramps=x('attempts')*(2 if name=='recovery'else 1)
            Q=34.788*3.46
            require(close(x('dose_uC'),Q*ramps,1.e-4)and
                close(x('rise_us'),x('full_us'),1.e-4)and
                close(x('rush_mA'),Q*1000.*x('front')/x('rise_us'),1.e-4)and
                close(x('rush_mA'),x('expected_rush_mA'),1.e-4),'actual charge')
            if name in ('launch','storage'):
                require((row['profile_ok']=='True')==native.launch_ok(row),'timing flag')
        ratio=float(a['CT_installed_pF'])/float(b['CT_installed_pF'])
        for k in ('delay_us','full_us','t90_ms'):
            require(close(a[k],ratio*float(b[k]),1.e-4),'paired timing '+k)
        if shape:
            chosen=b['scope']!='unbounded'
        else:
            # No measured transfer value is changed. This classifies the
            # prior test matrix by its original independent stimulus names.
            if name in ('launch','tps'):
                chosen=b['profile']in ('1V8','3V6','retry','immediate','detuned','release','slow')
                if name=='tps':chosen&=570<=float(b['pwm'])<=1090 and b['style']not in ('excess','aggressive')
            else:chosen=native.installed_case(name,b)
            if chosen:selected.append(b)
        if chosen:
            require(float(a['rush_mA'])<=MA+1.e-6,'normal current')
            if not shape:require(native.launch_ok(a),'normal timing')
            over=float(b['rush_mA'])>MA+1.e-6
            if not shape:require(native.launch_ok(b)!=over,'expanded timing')
            fails+=over
    require((len(selected),fails)==COUNT[name],('preserved expanded tests',name,len(selected),fails))
    # Every selected converter case must pass even with increased charge
    # and a socket waveform outside the allowed profile.
    native.service('expanded',selected)
    return selected


def tables(prefix,mutate):
    for name in WAVES:
        normal=get(name,prefix=prefix)
        wide=get('wide-'+name,prefix=prefix)
        selected=check_pair(name,normal,wide)
        if mutate:
            for field,wrong in (('CT_installed_pF','9212'),('card_uF','34.632'),('dose_uC','0'),
                              ('rise_us','0'),('shunt_spare_mA','-1')):
                altered=[dict(wide[0],**{field:wrong}),*wide[1:]]
                try:check_pair(name,normal,altered)
                except ValueError:continue
                raise ValueError('expanded mutation '+name+' '+field)
        yield name,selected,wide


def summary(prefix,width):
    for name,q,full in tables(prefix,True):
        m=lambda k:min(float(r[k])for r in q)
        yield dict(width=width,study=name,total=len(full),required_transfer=len(q),
            transfer_misses=sum(r['conditional_screen']=='False'for r in q),
            limit_mA=MA,over_limit=sum(float(r['rush_mA'])>MA+1.e-6 for r in q),
            current_mA=max(float(r['rush_mA'])for r in q),R128_spare_mA=m('shunt_spare_mA'),
            IL_spare_mA=m('winding_spare_mA'),P_spare_mV=m('minimum_guard_mV'),
            X_spare_mV=m('X_spare_mV'),Y_spare_mV=m('Y_spare_mV'),
            table=prefix+'wide-'+name+'-HOLD.csv',scope='expanded, qualification required')


def media(rows):
    # Add 5 and 10 uF on top of the deliberately stacked upper bank.
    # Also apply 5 uF with +10%, +15% and an independent +7% excursion.
    cards={'reflow5':35.247,'full5':39.788,'full10':44.788}
    require(0.<cards['reflow5']-(22*1.1*1.15*1.07+3*.156+5.)<.001,'round up to nF')
    full=22.*1.56+.156*3
    require(close(cards['full5'],full+5.)and close(cards['full10'],full+10.),'upper bank')
    keys=set(product(('hot','cold'),cards,(8836,9212),(1,3),(570,1090),(440,560)))
    require(len(keys)==len(rows)==96,'media sweep')
    for r in rows:
        name=r['medium']
        require(name in cards,'media')
        C=cards[name]
        native.activation([r],charge=C)
        x=lambda k:float(r[k])
        ct=x('CT_installed_pF')
        n=x('attempts')
        key=(r['matrix'],name,ct,n,x('pwm'),x('primary_kHz'))
        require(key in keys,'media grid')
        keys.remove(key)
        Q=C*3.46
        current=1000.*Q/(ct*.75)
        within=(ct==9212 and name=='reflow5')
        require((current<=MA)==within==native.launch_ok(r)==(r['profile_ok']=='True')and
            close(x('rush_mA'),current)and close(x('expected_rush_mA'),current)and
            close(x('dose_uC'),Q*n)and close(x('rise_us'),.75*ct)and
            x('tol_pct')==(2 if ct==9212 else 6)and x('initial_wait_ms')==630 and
            x('dwell_ms')>=20 and .1<=x('host_ms')<=35.,'media charge')
    # Require the converter tests even when the socket limit is crossed.
    native.service('media',rows)
    require(not keys,'media gaps')
    return rows

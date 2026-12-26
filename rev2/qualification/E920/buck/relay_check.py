"""Independent identities and deliberately corrupted switched-recovery trials."""
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from math import exp,isfinite
import io
import sys
import physical
from inlet import HERE,require
from input_check import get,sha,close
from input_native import compare,service
import input_relay,input_shelf,enable_margin,burden,run_filter

EARLY={'supervised':(200,48),'partial':(840,28),'timing':(384,32),'retire':(240,32),
       'runmr':(25920,1536),'runinput':(14336,2688),'runoutput':(10080,648),'enablecpu':(9720,768),'highgate':(1920,32),
       'charger':(864,24),'gpsoff':(1536,40)}
LOCAL={'stroke':(1872,1440),'bleed':(360,162),'warm':(4992,2304),'shunt':(324,90)}
SEQUENCES={'fold':(60,32),'rearm':(34,22),'stroke':(84,64),'reverse':(40,40)}


def cases(rows,total,field='within',adverse=True):
    use=[a for a in rows if a.get('design','True')=='True']
    require((len(rows),len(use))==total,('coverage',total,len(rows),len(use)))
    require(all(a[field]=='True'for a in use),('lost mandatory corner',[(i,r.get('index'))
            for i,r in enumerate(rows)if r[field]!='True'and r.get('design','True')=='True'][:5]))
    require(not adverse or any(a[field]=='False'for a in rows),'lost adverse '+field)
    return use


def table(root,name):
    return get(name,root,'watch-')


def static(root):
    # Compare all RC and DC rows independently of any numerical summary.
    with TemporaryDirectory() as tmp,redirect_stdout(io.StringIO()):
        input_relay.run(Path(tmp))
        for name in EARLY:
            f='watch-'+name+'-HOLD.csv'
            require((root/f).read_bytes()==(Path(tmp)/f).read_bytes(),'relay replay '+name)
    valid={}
    for name,total in (EARLY|LOCAL).items():
        valid[name]=cases(table(root,name),total,'safe'if name=='partial'else'within')
    v=valid['supervised']
    fit=max(float(r['sensor_rise_us'])for r in v if float(r['Cen_pF'])<=47.)
    extra=max(float(r['sensor_rise_us'])for r in v if float(r['Cen_pF'])==50.)
    fall=max(float(r['sensor_fall_us'])for r in v)
    slew=max(float(r['slew_us'])for r in valid['runmr']if r['high']=='False')
    old=[r for r in table(root,'runmr')if r['high']=='False' and
            4473.<float(r['line_ohm'])<4587. and float(r['VDD'])>=1.7 and
            float(r['up_ohm'])>=45000. and float(r['input_pF'])<=30.]
    before=max(float(r['slew_us']) for r in old)
    require(len(old)==512 and fit<10<extra and 6.5<fall+before<7. and
            0.<slew<before and fall+slew<6.12,'disable or release dead time')
    # Preserve the loaded 1.7 V direct upward pressure below SENSE
    # when U1402 must hold, and the previous 33.2k timing comparison.
    under=[r for r in table(root,'runinput')if r['group']=='installed' and
            float(r['VDD'])==1.70 and float(r['RUN'])>.3]
    require(len(under)==192 and any(r['within']=='False' for r in under)and
            all(float(r['overdrive_reserve_mV'])>32. for r in under),'low-rail sensitivity')
    require(all(r['population']=='unfiltered_244' for r in table(root,'runinput')),
            'filtered circuit represented as unfiltered')
    for r in valid['runinput']:
        n=lambda k:float(r[k])
        raw=(n('source_V')-n('pin_V'))*1.e3/n('RT_k')
        spare=n('pin_V')-.61 if n('RUN')>1. else .3704-n('pin_V')
        require(abs(raw-n('load_uA'))<2.e-6 and
                abs(raw+n('weak_uA')+n('IO_uA')-n('lower_uA'))<3.e-6 and
                abs(spare*1000-n('overdrive_reserve_mV'))<2.e-5 and
                spare>.032 and 0<n('ideal_step_us')<1.75,'comparator conversion')
    for r in valid['runoutput']:
        n=lambda k:float(r[k])
        rem=.205-n('swing_V')-n('offset_V')-2.*n('rail_V')
        load=(n('VDD')+n('rail_V')+n('offset_V'))*1.e3/n('pull_k')+n('leak_uA')
        require(rem>.004 and abs(1.e3*rem-n('nonrail_mV'))<1.e-6 and
                abs(load-n('hold_uA'))<1.e-6 and n('propagation_left_us')>.709 and
                close(n('flight_us')+n('propagation_left_us'),2.),'buffer response')
    # Additional .4 us for SENSOR_GOOD clamp, 12 us for U1402 and
    # uncertainty, with near-end MR low and upstream settled RUN clock.
    require(fall+.4+12.+slew<=20.,'no response allocation')
    for r in valid['timing']:
        require(180.+1.<=float(r['MR_min_ms'])+1. and float(r['sense_max_ms'])<=420.
                and int(r['count'])==3 and float(r['tol'])==.02,'CT span')
    sh=valid['shunt']
    require(len({r['test'] for r in sh})==10 and len([r for r in sh if r['location']=='separation'])==10,
            'guarded gate cases')
    for r in sh:
        dt=float(r['dt_us']);k=r['location'];a=float(r['worst'])-float(r['bound'])
        margin=a-2*dt if k in ('turn','separation') else -a-dt*int(k in ('enfall','enrise','riseMr','fallMr'))
        require(margin>0 and close(margin,r['margin']),'shunt gate arithmetic')
    for r in valid['warm']:
        require(float(r['switched_max_A'])<=.48 and float(r['before_V'])<=.35 and
                float(r['initial_FB_min'])>=-.30 and float(r['bleed_us'])>=11000.,'sensor residual')
    for r in valid['bleed']:
        require(float(r['average_spare_W'])>0 and float(r['peak_spare_W'])>0,'bleeder thermal')
    return valid


def sequence(name,rows):
    for n,r in enumerate(rows):
        f=lambda k:float(r[k])
        if name=='stroke':design=f('ref_us')>=400. and f('bleed_us')>=11000. and f('Cff_uF')in(.2068,.2332)
        elif name=='rearm':design=r['policy']=='timer'and f('oil_A')<=.48
        elif name=='fold':design=f('cap3_high_uF')<=233.392 and r['style']!='quarter'
        else:design=True
        require(r.get('design','True')==str(design),'changed recovery selection')
        require(close(930-1000*f('inclusive128_A'),f('shunt_spare_mA'),.00003) and
                close(1250-1000*f('IL_high_A'),f('winding_spare_mA'),.00003),'peak arithmetic')
        if not design:continue
        require(physical.decision(r),('physical '+name,n))
        if name=='rearm':
            expect=1+int(r['sense']=='True')
            require(f('cpu_starts')==f('enables')==expect and f('rearm_us')>=31799.99 and
                    f('oil2_to_cpu_us')>=179999.99,'warm re-arm timeout')
        elif name=='reverse':
            require(f('starts')>=2 and f('resets')>=1 and f('CPU_rises')>=2 and
                    f('reverse_A')==.1 and f('freewheel_us')>=145,'shutdown current')
        elif name=='stroke':
            new=f('earliest_oil_V')==3.90
            require(f('pre_A')==(.00207 if new else 0.) and
                    close(f('pre_guard_A'),f('pre_A')*f('earliest_oil_V')/(4.65*.70)) and
                    f('additional_3V3_mA')==(1.3 if new else 0.) and
                    f('actual_bound_A')+1.e-7>=f('switched_max_A')+f('pre_guard_A'),
                    'pre-UVLO dose')
            require(f('earliest_oil_V') in (4.292,4.10,3.90) and f('actual_bound_A')<=.48 and f('initial_FB_min')>-.3,'sensor dose')
    if name=='stroke':
        require(Counter(float(r['earliest_oil_V'])for r in rows)=={4.292:60,4.10:12,3.90:12},'UV pressure')
    q=cases(rows,SEQUENCES[name],'conditional_screen',name!='reverse')
    service(name,q)
    return q


def pulse(r,rebound=False):
    f=lambda k:float(r[k])
    gap=f('gap_us')+f('lag_us')
    period=1000/f('fs_kHz')
    d=f('charge_uC')
    design=f('gate')==2 and min(f('C408'),f('C411'))>=7.7 and r['style']not in ('extra500','impossible','short_cap')
    if rebound:design=f('socket_tail_us')<=25. and f('extra_A')<=.475894
    require(r['design']==str(design),'pulse design')
    require(f('stage')in (0,1,2) and abs(f('sampled_uC')-d)<1.e-5 and
            0<=f('residual_nA')<10 and 0<=d<=27.72,'charge or KCL')
    first=f('initial_us')
    require(0<=first<=f('span_us') and close((f('span_us')-first)*f('extra_A')+first*f('initial_A'),d),
            'command integral')
    if design:
        if f('stage')==0:
            require(d==0.,'no permission')
        elif f('stage')==1 or f('gap_us')>=10000.:
            require(d==27.72,'full charge')
        else:
            c=7.332
            rloss=163.8
            rem=(3.42-.4*3.83/rloss+1e-5*rloss)*exp(-(gap+period)/(c*rloss))-1.e-5*rloss
            require(close(d,c*(3.78-max(0.,rem))),'C409 droop')
        require(f('R415')in(2.97,3.,3.7) and f('C408')in (7.7,34.32) and
                f('C411')in (7.7,34.32) and .002<=f('L411_uH')<=.016,
                'terminal model')
    local=f('start_us')-gap
    require((94.99<local<106.01)if f('stage')==1 else(-.001<=local<=period+.001),'recharge timing')
    settled=r['settled_min_V']!=''
    require(settled==(f('tail_us')>0),'recovery duration')
    peak=max(f('inclusive128_A'),f('load_A'))
    require(close(930.-1000.*peak,f('spare_mA'),2e-5),'pulse margin')
    keep=(peak<=.93 and f('IL_A')<=1.25 and f('x_V')>4.87 and f('y_V')>4.70 and
          f('guard_mV')>0 and f('pin_min_V')>2.72 and (not settled or f('settled_min_V')>4.62))
    require(r['within']==str(keep) and (not design or keep),'recharge limits')


def reject(fn,row,changes):
    for k,v in changes.items():
        try:fn(dict(row,**{k:v}))
        except ValueError:continue
        raise ValueError('probe accepted '+k)


def recharge(rows,tail):
    for r in rows:pulse(r,tail)
    if tail:
        require({float(r['socket_tail_us']) for r in rows}=={2.2,10.,15.,25.,35.,50.,75.,100.,150.,2000.},
                'socket decay sweep')
    else:
        require({r['style']for r in rows if r['within']=='False'}>=
             {'adverse','impossible','passive','preCPU','limiter','short_cap'},'lost pressure controls')
    valid=cases(rows,(1107,384) if tail else (3780,2097))
    reject(lambda r:pulse(r,tail),valid[-1],dict(residual_nA='10',x_V='4.86',IL_A='1.251',
            inclusive128_A='.9301',charge_uC='190',sampled_uC='100',pin_min_V='2.719',
            R415='5.',design='False',within='False',start_us='3e5'))
    require({int(r['trial']) for r in valid}==set(range(27)),'missing current trial')
    return valid



def duration():
    # Actual driver and clamp bounds. Include the pressure where EN
    # starts at VDD even though the divider prevents that high when
    # assembled. Do not credit the optional MR pull for normal drive.
    from itertools import product
    from math import log
    w=.0125
    top=180000*(1-w)
    bot=90900*(1+w)
    pull=12000*(1-w)
    en=(3.49+pull*1.35e-6+(pull+top)*.5e-6)*bot/(top+bot+pull)
    # Upper with RESET clamped. Maximize RC time independently.
    low=(.430+top*.5e-6)*bot/(top+bot)
    R=bot*180000*(1+w)/(bot+180000*(1+w))
    for v,c,t in product((en,1.30,3.46),(45.66,47.,50.,100.),(.5,1.,2.,5.)):
        dt=R*c*1.e-6*log((v-low)/(.67-.030-low))
        mx=20.-dt-.4-t
        uses=v<=1.30 and c<=47. and t<=1.
        yield dict(upper_installed=en,EN_pre_V=v,EN_clamp_V=low,pF=c,Rmax_ohm=R,
                   intrinsic_us=t,clamp_us=.4,passive_us=dt,after_MR_us=dt+.4+t,
                   max_RUN_to_MR_us=mx,design=uses,within=mx>15.9)


def model(rows,tag):
    if tag=='foil':
        require(len(rows)==1440,'sensor foil count')
        for case in ('nominal','thin','fine'):
            q=[r for r in rows if r['case']==case]
            require(len(q)==480 and all(0<=float(r['err_A'])<1.e-6 for r in q),'path residual')
            selfR={r['pin']:float(r['transfer_mOhm'])for r in q if r['other']==r['pin']}
            require(len(selfR)==40 and min(selfR.values())>0,'foil coverage')
            for r in q:
                a=r['pin'];b=r['other'];z=float(r['transfer_mOhm'])
                require(-.005<z<min(selfR[a],selfR[b])+.005,'passivity')
    elif tag=='cap':
        require(len(rows)==7560,'C sweep')
        for r in rows:
            f=lambda k:float(r[k])
            g=470.-(7.37*f('primary')+94.*f('TCJ')+18.71*f('port')+100*f('SVT')+f('external_uF')+f('C1409_uF'))
            available=(g>=0 and f('guard_40_uF')>=0 and f('extra_current_mA')<5.)
            require(close(g,f('guard_470_uF')) and r['within']==str(available) and
                    (r['design']!='True'or available),'output C')
    elif tag=='zero':
        require(len(rows)==864 and sum(q['design']=='True'for q in rows)==216 and min(float(r['Vout']) for r in rows if r['design']=='True')>4.90 and
                max(float(r['Vout'])for r in rows if r['design']=='True')<5.10,'feedback IR')
    elif tag=='frequency':
        require(len(rows)==384 and sum(int(r['trials'])for r in rows)==104448,'AC WIP')
        for r in rows:
            require(0<=float(r['nonpositive'])<=float(r['below'])<=float(r['trials']),'AC masks')
        for ff in (.2068,.22,.2332,1.):
            q=[r for r in rows if float(r['C1409_uF'])==ff]
            require(len(q)==96 and sum(int(r['nonpositive']) for r in q)>0,'adverse surrogates missing')
    elif tag in ('steps','compare'):
        require(len(rows)==(768 if tag=='steps'else 1248)and Counter((float(r['fixed_A']),float(r['other_reg_A']))for r in rows)=={(.00055,0.):len(rows)//2,(.00085,.002):len(rows)//2},'step coverage')
        if tag=='steps':
            require(all(r['with_5mV_reserve']=='True'for r in rows if float(r['C1409_nF'])<900.),
                   'mounted sensor step')
        else:
            valid=cases(rows,(1248,192),'with_5mV_reserve')
            require(Counter(float(r['nominal_bank_uF']) for r in rows)=={100.:864,82.:192,68.:192},'C507 reductions')
            require(all(float(r['R1404'])==14.3 and r['top_ppm']=='2' and r['rt_ppm']=='10' and
                        float(r['initial'])==.0005 and float(r['drifts'])<=2 for r in valid)
                    and sum(float(r['R1404'])==14.3 and r['top_ppm']=='5'for r in rows)==96
                    and sum(float(r['R1404'])==14.0 for r in rows)==576
                    and any(r['with_5mV_reserve']=='False'and float(r['drifts'])==6 for r in rows),
                    'old trim or stacked pressure')
            # The newly shortened lead now leaves 20 uV in the earlier
            # no-contact 14.3-ohm replay. Require its matched-loading
            # failure with the same copper, contact and drift as the 14-ohm part, but with the older 5 ppm top.
            import sensor_trim
            sensor_trim.inspect(sensor_trim.rows('sensor-trim'),rows)
        for r in rows:
            margin=min(float(r['low_V'])-4.9,5.1-float(r['high_V']))*1e3
            require(close(margin,r['raw_guard_mV'],1.e-4)and
                    r['with_5mV_reserve']==str(margin>=5.-1.e-7),'step receipt')


def linked(rows):
    require(len(rows)==480 and {(int(r['trial']),int(r['stage'])) for r in rows}==
            {(a,b) for a in range(3) for b in (1,2)},'life coverage')
    for r in rows:
        f=lambda k:float(r[k])
        peak=max(f('inclusive128_A'),f('load_A'))
        require(f('R415')in(2.90,3.90) and f('socket_tail_us')==25. and
                f('extra_A')==.475894 and f('residual_nA')<10 and
                close(f('sampled_uC'),f('span_us')*f('extra_A')) and
                close(930-1e3*peak,f('spare_mA'),.00002) and
                (not r['RAW_to_EN_us'] or abs(f('RAW_to_EN_us')-f('raw_lead_us'))<=f('period_us')+.0001),
                'life exposure')
        require(peak<=.930 and f('IL_A')<=1.25 and f('x_V')>4.87 and f('y_V')>4.70 and
                f('guard_mV')>0 and f('pin_min_V')>2.72 and
                (not r['settled_min_V'] or f('settled_min_V')>4.62)and r['within']=='True',
                'life limits')
    return rows


def manifest(folder,prefix,name,rows,valid,flag='within'):
    path=folder/(prefix+name+'-HOLD.csv')
    return dict(study=prefix+name,rows=len(rows),active=len(valid) if valid is not None else '',
       active_misses=sum(r.get(flag)=='False'for r in valid) if valid is not None else '',
       diagnostic_misses=sum(r.get(flag)=='False'for r in rows)if flag else '',sha256=sha(path))


def decay():
    # The long collapse in input_relay.levels assumes a direct 3.46 V
    # initial precharge. Preserve that adverse comparison separately.
    # Test normal first-order discharge from the physical divider. A step
    # to a simultaneous 3.49 V source with opposed leakage bounds a
    # passive RC; injected charge must be checked independently.
    from itertools import product
    from math import log
    for error,ce,initial,duration in product((.0125,.035), (33.66,47.,50.,100.),
                  (1.30,3.46),(1.,1.5,12.)):
        hi,lo=180.e3*(1.-error),90.9e3*1.0125
        high=1.30
        ceiling=0.
        floor=3.
        # Maximize the positive leakage recovery voltage with all
        # independent upper and lower resistance corners.
        for u,t,b in product((-1.,1.), repeat=3):
            pull=12000*(1.+u*.0125)
            upper=180000*(1.+t*error)
            lower=90900*(1.+b*.0125)
            maximum=(3.49+pull*1.35e-6+(pull+upper)*.5e-6)*lower/(pull+upper+lower)+.030
            minimum=(2.97-pull*1.35e-6-(pull+upper)*.5e-6)*lower/(pull+upper+lower)-.030
            floor=min(floor,minimum)
            ceiling=max(ceiling,maximum)
        require(ceiling<high,'unbounded precharge')
        tail=(.430+.5e-6*hi)*lo/(hi+lo)
        tau=(1./(1./(180.e3*(1.+error))+1./lo))*ce*1.e-6
        flight=tau*log((initial-tail)/(.64-tail))
        total=duration+.4+flight
        flag=error==.0125 and ce<=47. and initial==high and duration==1.
        yield dict(R1405_error=error,Cen_pF=ce,observed_initial_limit_V=initial,
              Vdivider_min_V=floor,Vdivider_max_V=ceiling,overcharge_pC=(high-ceiling)*32.34,
              depletion_pC=(floor-.83)*32.34,
              fall_clamp_V=tail,TC_us=tau,internal_us=duration,reset_to_EN_us=flight,
              MR_to_EN_us=total,MR_to_EN_spare_us=4.1-total,RUN_to_EN_budget_us=20.-total,
              design=flag,within=total<=4.1)


def shelf(rc,traces):
    require(len(rc)==124 and len(traces)==18724,'U154 coverage')
    good=[]
    for j,r in enumerate(rc):
        require(int(r['case'])==j and float(r['charge_error_nC'])<1.,'U154 descent identity')
        series=traces[151*j:151*(j+1)]
        t,v=zip(*[(float(q['t_us']),float(q['supply_V'])) for q in series])
        require(all(int(q['case'])==j for q in series) and t[0]==0 and t[-1]==620 and
                all(i<k for i,k in zip(t,t[1:])) and
                all(a>=b for a,b in zip(v,v[1:])) and
                all(abs(v[t.index(m)]-float(r['after%d_V'%m]))<1e-7 for m in (10,40,50)),
                'U154 waveform')
        if r['kind']=='bounded':
            require(float(r['after50_V'])>=float(r['floor50_V'])>3.52 and
                    float(r['min100_us'])>464 and
                    (float(r['to100_us'])<0 or float(r['to100_us'])>=float(r['min100_us'])),
                    'U154 shelf bound')
            good.append(r)
    require(len(good)==96 and any(r['kind']=='open' and float(r['to100_us'])<50.
                                  and float(r['to100_us'])>0 for r in rc),'U154 controls')
    return good


def main(update=False):
    rows=[]
    input_shelf.evaluate(False)
    enable_margin.quick()
    run_filter.evaluate(update)
    import port_path,sensor_port,sensor_bank,gps_loop,gps_clock,gps_late
    port_path.check()
    import port_cold,sensor_line,sensor_options,sensor_aperture
    port_cold.check()
    sensor_line.check()
    import sensor_edge
    sensor_edge.check()
    import sensor_rectifier
    sensor_rectifier.check(update)
    sensor_options.check()
    sensor_aperture.check(update)
    sensor_port.evaluate(update)
    sensor_bank.evaluate(update)
    gps_loop.quick()
    gps_clock.check(update)
    gps_late.quick()
    import sensor_trim
    sensor_trim.check()
    import sensor_magnetics
    sensor_magnetics.check(update)
    rc=table(HERE,'shelf')
    traces=table(HERE,'shelf-wave')
    levels=shelf(rc,traces)
    rows.append(manifest(HERE,'watch-','shelf',rc,levels,None))
    rows.append(manifest(HERE,'watch-','shelf-wave',traces,None,None))
    for bad,v in (([dict(rc[0],floor50_V='3.50'),*rc[1:]],traces),
                  (rc,[dict(traces[0],case='1'),*traces[1:]])):
        try:shelf(bad,v)
        except ValueError:continue
        require(False,'U154 mutation')
    valid=static(HERE)
    hold=list(decay())
    vs=[r for r in hold if r['design']]
    require(len(hold)==48 and len(vs)==2 and
        min(r['MR_to_EN_spare_us'] for r in vs)>.153 and
        min(r['depletion_pC'] for r in vs)>1.367 and
        close(vs[0]['Vdivider_min_V'],min(float(r['EN_V']) for r in valid['supervised'])) and
        any(not r['within'] and r['Cen_pF']==50. and r['R1405_error']==.0125
            and r['internal_us']==1. and r['observed_initial_limit_V']==1.30 for r in hold),
            'coupled EN timing')
    compare('MR-to-EN',hold,update)
    rows.append(manifest(HERE,'pwm-','MR-to-EN',get('MR-to-EN',prefix='pwm-'),
        [r for r in get('MR-to-EN',prefix='pwm-') if r['design']=='True']))
    for study,q in valid.items():
        rows.append(manifest(HERE,'watch-',study,table(HERE,study),q,
                            'safe'if study=='partial'else'within'))
    for tag in ('foil','cap','zero','frequency','steps','compare'):
        k='oil-'+tag
        trial=table(HERE,k)
        model(trial,tag)
        rows.append(manifest(HERE,'watch-',k,trial,None,'with_5mV_reserve'if tag in ('steps','compare')
                    else 'within' if tag in ('cap','zero')else None))
    q=list(duration())
    cases([{k:str(v)for k,v in a.items()} for a in q],(48,8))
    compare('handoff',q,update)
    for prefix in ('pwm-','pwm80-'):
        high=get('burden',prefix=prefix)
        rows.append(manifest(HERE,prefix,'burden',high,burden.inspect(high),'conditional_screen'))
        for tag in (*SEQUENCES,'refill','rebound','resistance'):
            r=get(tag,prefix=prefix)
            digital=tag in SEQUENCES
            q=sequence(tag,r)if digital else linked(r) if tag=='resistance'else recharge(r,tag=='rebound')
            rows.append(manifest(HERE,prefix,tag,r,q,'conditional_screen' if digital else 'within'))
    compare('handoff-manifest',rows,update)
    print('Re-arm, sensor drive, charge, decay and dynamic overlap. External timing and converter stability HOLD.')


if __name__=='__main__':
    require(sys.argv[1:]in ([],['--write']),'command')
    main(bool(sys.argv[1:]))

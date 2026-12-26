"""Validate the measured route and TPS57112C-Q1/U1402 overlay independently of replay."""
from collections import Counter
import math
from itertools import combinations
from pathlib import Path
import csv
import io
import sys
import installed
from inlet import HERE,require
from input_check import sha,close,positive,read,get,demand,ELECTRICAL,electrical

E=HERE.parent
PREVIOUS=E/'controls/117/buck/pwm-manifest-HOLD.csv'
MESH=dict(native=1,seam=2,c123=16,routes=12,supervisor=2,mesh=300,terminals=704,returns=274)
WAVES={'budgets':172,'network':5060,'launch':142,'storage':240,'tps':282,
        'mix':112,'recovery':144,'bias':384}
PROGRAMS=('launch','storage','tps','mix','recovery')
LIMITS=MESH|WAVES


def measure(s,geom,width):
    q=s['native'][0]
    require(geom['filled_K9_copper_sha256']==q['geometry']and
            float(q['width'])==width and int(q['fast_zones'])==1,'native map')
    for r in s['seam']:
        require(float(r['native_gap_mm'])==float(r['joined_erosion_gap_mm'])==0 and
                float(r['individual_erosion_gap_mm'])>.09,'GND seam')
    for r in s['c123']:
        require(float(r['center_break_mm'])==0 and float(r['reference_break_mm'])==0 and
            float(r['wide_nH'])<=float(r['image_nH'])<=float(r['narrow_nH']),'C123 plane')
    via=[q for q in s['c123']if q['source']=='C123.1' and q['variant']=='native']
    for lead in via:
        ctrl=next(r for r in s['c123']if r['source']==lead['source']and r['stack']==lead['stack']
            and r['steps']==lead['steps'] and r['variant']=='omit-fast-zone')
        require(float(lead['image_nH'])<float(ctrl['image_nH']),'bypass challenge')
    for r in s['supervisor']:
        require(float(r['reference_break_mm'])==float(r['GND_break_mm'])==0 and
            close(r['VDD_mm'],1.54324334)and float(r['package_excluded_native_nH'])<5.,'U123 return')
    for r in s['routes']:
        require(float(r['short_nH'])<=float(r['total_nH'])<=float(r['long_nH'])and
                close(r['total_nH'],float(r['image_track_nH'])+float(r['nearest_via_nH'])),
                'lead envelope '+r['pin'])
    for name in ('mesh','terminals','returns'):
        require(all(float(r['residual_A'])<1.e-8 and int(r['iterations'])>0 for r in s[name]),'PCG '+name)
    for r in s['budgets']:
        val=float(r['value'])
        high=float(r['maximum'])-val
        low=val-float(r['minimum'])
        require(close(r['spare'],min(low,high))and str(min(low,high)>=0)==r['within'],
                'copper arithmetic')
    require(any(r['within']=='False'and r['path']=='Y remote plus 59.0'for r in s['budgets']),
            'remote ESR control')


def loops(q):
    base=[r for r in q if r['stress']=='base']
    require(len(base)==3394 and len({(r['matrix'],r['index'])for r in base})==3394,
            'loop coverage')
    swapped=[r for r in q if r['stress']=='swapped-C408']
    require(len(swapped)==1024 and len({r['index'] for r in swapped})==1024,'AC C408 coverage')
    require({float(r['direct_uF']) for r in swapped}=={7.777,34.6632}
        and {float(r['C408_uF']) for r in swapped}=={7.7,34.32},'isolated GPS capacitor')
    require(all(installed.passes(r)for r in swapped),'GPS AC opposing bank')
    require(all(str(installed.passes(r))==r['within']for r in q),'recomputed AC')
    require(any(r['within']=='False'and r['stress']=='excess-ESR'for r in q),'ESR negative')
    return base


def bias(q):
    require(positive(q,'EN_op_mV EN_shift_mV monitor_floor_mV rec_low_spare rec_high_spare VGS_spare'),
            'U123 DC')
    require(all(close(r['spare_to_1_V_us'],1.-float(r['VDD_V_us']))and float(r['load_A'])==.93 and
        float(r['C133_nF'])==35 and float(r['VDD_lo'])>1.8 and float(r['VDD_hi'])<36 for r in q),
        'U123 filter')
    require(Counter(r['control']for r in q)==dict(short=64,fitted=128,surface=64,wide=64,bypass=64)
           and any(float(r['spare_to_1_V_us'])<0 for r in q if r['control']=='wide'),'bias controls')


def activation(rows,storage=False,wear=False,charge=34.788):
    demand(rows,storage,charge)
    for r in rows:
        f=lambda k:float(r[k])
        charger=f('R413_extra_uA')if wear else 600.
        require(r['source_clock']=='internal' and f('feed_R')==f('feed_C')==0 and
                f('oilPeak_A')==.480 and f('extra_uA')==1470.+charger and
                close(f('backupExtra'),(charger+4.)*1.e-6,1.e-12)
                and f('unresolved')==0 and f('sampled_write_us')>=999.,'drive activation')
        require(f('idle_loss_mA')==23 and (f('start_load_mA'),f('start_loss_mA'))==
                {'light4':(4,35),'light20':(20,35),'light71':(71,23)}.get(r['style'],(253,3)),
                'secondary cost')
        require(f('C408_uF')==f('C411_uF') in (7.7,34.32) and
                f('R415_total')in (3.,3.70) and f('ESR408')in (.002,.120) and
                f('ESR411')in (.002,.180) and f('L411_uH')in (.002,.016) and
                min(f('A2us415'),f('disabled415_A'),f('peak415_A'),f('peak411_A'))>0 and
                f('peak415_A')>=f('disabled415_A') and f('charge_arm_us')>f('CORE_ms')*1.e3,
                'GPS activation branch')
        delay=f('U1402_us')
        require(delay in (12000,28000) and delay-1.e-5<=f('oil_timer_us')<delay+2.274 and
                f('oilWait_us')>=0. and abs(f('oil_arm_after_pg_us')+f('oil_timer_us')-f('oilWait_us'))<.01 and
                f('sensor_to_cpu_us')>=180000.-2.275 and f('raw_to_cpu_us')<=420000.+2.275 and
                str(f('oil_arm_after_pg_us')>=0.)==r['arm_after_pg'],'sensor timing')
        require(f('pgAge')>0 and f('doneAge')>0 and f('CORE_ms')>f('RUN_ms')>f('PG5_ms')
                and f('peakCharge3')>0. and f('peakPulse')>0.,'tracking')
        for ref in ('C131','C136','C162','C175'):
            require(0<f(ref+'_write_RMS_A')<f(ref+'_peak_A')<5 and f(ref+'_stepped_A2s')>=
                    f(ref+'_write_RMS_A')**2*f('sampled_write_us')*1.e-6-1.e-8,'RMS '+ref)
        require(close(f('C175_peak_A'),f('peak175_A')),'remote current')
        if 'starts'in r:
            require(delay-1.e-5<=f('minimum_us')<=f('maximum_us')<delay+2.274 and
                    f('starts')>=2 and f('resets')>=1 and f('CPU_rises')>=2,'restart timer')


def wear_check(q):
    activation(q,True,True)
    service('wear',q)
    require(len(q)==64 and len({tuple(r[k]for k in ('matrix','profile','pwm','U1402_us',
                'R413_extra_uA','additional_3V3_mA'))for r in q})==64,'life permutations')
    for r in q:
        x=lambda c:float(r[c])
        require(x('R413_extra_uA')in (1000.,1500.) and
            close(x('R413_floor'),1./(1./171.+x('R413_extra_uA')*1.e-6/3.83))and
            x('R413_floor')<=163.8 and x('additional_3V3_mA')in (0.,1.)and
            x('pwm')in (570.,1090.) and x('ye')==.080 and x('yu')==376. and
            r['matrix']in ('cold','hot') and x('CT_installed_pF')==9212 and
            r['profile']in ('ft1V8','ftRetry')and launch_ok(r)and
            x('attempts')==(3 if r['profile']=='ftRetry'else 1),'R413 conditions')
    return q


def launch_ok(r):
    x=lambda k:float(r[k])
    return r['contact_installed']=='True' and .1<=x('host_ms')<=35 and x('dwell_ms')>=20 and \
        x('t90_ms')<=75.72640001 and x('expected_rush_mA')<=34.632*3.46*1000/6627+1.e-6


def installed_case(k,r):
    if k=='tps':
        return (570<=float(r['pwm'])<=1090 and r['style']not in ('excess','aggressive')
              and launch_ok(r))
    if k=='storage':
        return float(r['ye'])<=.080 and float(r['additional_3V3_mA'])==0
    if k=='launch':
        return launch_ok(r)
    if k=='recovery':
        return float(r['dump_ohm'])!=5.15
    return True


def service(k,rows):
    for r in rows:
        if not installed_case(k,r):continue
        x=lambda c:float(r[c])
        require(r['conditional_screen']=='True' and r['electrical_screen']=='True',
                ('converter limits',k,r['profile'],r.get('index'),x('shunt_spare_mA'),
                 x('winding_spare_mA'),x('minimum_guard_mV')))
        require(2.72<=x('GPS_fill_min') and 4.62<=x('GPS_valid_min')<=x('GPS_peak')<=5.11,
                ('GPS input',k,r.get('index'),x('GPS_fill_min'),x('GPS_valid_min'),x('GPS_peak')))
        require(x('Y_enable_floor')>=4.67 and x('Y_enable_ceiling')<=5.10 and
                x('chargingFloor')>=4.58 and x('startup_Y')>=4.58 and x('serviceFloor')>=4.70 and
                x('startCeiling')<=5.10 and x('activeCeiling')<=5.10,
                ('local Y',k,r.get('index'),x('serviceFloor'),x('startCeiling')))
        require(570<=x('pwm')<=1090 and x('primary_kHz')in (440,560),
                'installed clocks')


def socket(q):
    for r in q:
        x=lambda k:float(r[k])
        design=(r['contact_installed']=='True' and .1<=x('host_ms')<=35 and
                x('dwell_ms')>=20 and x('t90_ms')<=75.72640001 and
                x('expected_rush_mA')<=34.632*3.46*1000/6627+1.e-6)
        require(str(design)==r['profile_ok'] and close(r['dose_uC'],34.788*3.46*x('attempts'))
            and close(r['expected_rush_mA'],r['rush_mA'],1.e-4)and close(x('stable_ms')+x('dwell_ms'),110)
            and x('CT_installed_pF')in (9212,9588) and
            close(x('expected_rush_mA'),34.788*3.46*1000*x('front')/x('full_us'),1.e-5),
            'socket dose')
    require(sum(r['profile_ok']=='True'for r in q)==110 and
            any(r['conditional_screen']=='False'and r['profile']=='peak'for r in q),
            'socket adverse')


def crossing(q):
    edges=[r for r in q if r['target']=='pairwise']
    fields=[k for k in edges[0]if k.startswith('set_')]
    require(len(fields)==33 and len(edges)==64 and len(set(r['index']for r in q))==112,'pair count')
    for a,b in combinations(fields,2):
        counts=Counter((r[a],r[b])for r in edges)
        require(len(counts)==4 and set(counts.values())=={16},'pairs '+a+' '+b)
    for r in q:
        require(all(close(r['set_'+k],r[k])for k in ('xu','yu','yy','by','pe','ye','eff',
            'sensorFactor','cap175','gpsC','anaC','phase'))and
            close(r['set_switch'],r['pwm'])and close(r['set_volts'],r['VIN']) and
            close(r['set_loadC'],r['cap3_high_uF'])and close(r['set_digital_duty'],r['duty'])
            and r['set_topology']==r['matrix']and r['set_filter']==r['AC'],
            ('mixed overlay',r['index']))
    controls=[r for r in q if r['target']=='directed']
    require(len(controls)==48 and all(float(r['xu'])==16.44 and float(r['P_uF'])==28
            for r in controls)and any(float(r['VIN'])==15.713 for r in controls),
            'independent shunt challenge')


def verify(s,geom,width):
    require({k:len(v)for k,v in s.items()}==LIMITS,'native PWM coverage')
    measure(s,geom,width)
    loops(s['network'])
    bias(s['bias'])
    for k in PROGRAMS:
        activation(s[k],k=='storage')
        service(k,s[k])
    socket(s['launch'])
    crossing(s['mix'])
    require(Counter(r['dump_ohm']for r in s['recovery'])=={'3.41':64,'5.15':64,'2.162':16}and
            all(float(q['freewheel_us'])==295 and float(q['extra_shutdown_us'])==30
                for q in s['recovery']if installed_case('recovery',q)),
            'R165 parallel R184')
    q=s['tps']
    require(all((float(r['R125_ohm']),float(r['R133_ohm']),float(r['R134_ohm']),float(r['R135_ohm']),
                 float(r['C132_pF']),float(r['C134_pF']),float(r['C135_pF']),float(r['C141_pF']),
                 float(r['R812_ohm']),float(r['R185_ohm']),float(r['R819_ohm']),float(r['R821_ohm']))==
                 (19100,33200,2870,20.e6,1500,5100,150,2200,100000,10000,10000,14.3)
                 for r in q),'supervisor installation')
    require({float(r['ss_uA'])for r in q}=={1.,2.,2.2,3.,4.,6.} and
        {float(r['cap3_high_uF'])for r in q}=={173.362,197.992,198.136,208.618,233.392} and
        {float(r['pwm'])for r in q}=={385.,400.,500.,560.,570.,580.,600.,625.,800.,950.,1060.,1090.}
        and any(r['conditional_screen']=='False'and r['style']=='aggressive'for r in q),
        'downstream transfer controls')
    require({float(r['additional_3V3_mA'])for r in s['storage']}=={0.,1.,10.}
        and {float(r['ye'])for r in s['storage']}=={.001,.04,.072,.08,.1,.12},'capacitor coverage')


def refuse(s,geom,width):
    for name,key,v in [('native','geometry','old'),('seam','joined_erosion_gap_mm','.1'),
            ('mesh','residual_A','.01'),('supervisor','VDD_mm','8.2'),('budgets','spare','-1'),
            ('network','PM_deg','44.9'),('launch','dose_uC','0'),('tps','oilPeak_A','.04287'),
            ('storage','start_loss_mA','0'),('mix','set_xu','0'),('tps','R134_ohm','11000'),
            ('launch','Y_enable_floor','4.66'),('mix','serviceFloor','4.69'),
            ('recovery','freewheel_us','150'),('recovery','starts','1'),('bias','load_A','.869'),
            ('tps','source_clock','legacy'),('storage','C162_write_RMS_A','5')]:
        altered=[dict(s[name][0],**{key:v}),*s[name][1:]]
        try:verify(dict(s,**{name:altered}),geom,width)
        except ValueError:continue
        raise ValueError('accepted '+key)


def summary(s,width):
    def line(tag,data,fields,decision='conditional_screen',reverse=()):
        row=dict(width=width,study=tag,count=len(data),
                 misses=sum(q[decision]=='False' for q in data)if decision else '')
        for field in fields.split():
            f=max if field in reverse else min
            i=f((n for n,q in enumerate(data)if q[field]!=''),key=lambda n:float(data[n][field]))
            yield dict(**row,measure=field,statistic=f.__name__,value=data[i][field],
                       row_in_subset=i,detail=data[i].get('path',data[i].get('packet','')))
    for kind in ('base','old-C139','excess-ESR','remote-under','swapped-C408'):
        yield from line('loop '+kind,[q for q in s['network']if q['stress']==kind],
                'PM_deg clockwise_dB fc_over_fsw','within',('fc_over_fsw',))
    for kind in ('design','adverse'):
        control=('analog plus 0.94','Y remote plus 59.0')
        rows=[q for q in s['budgets']if (q['path']in control)==(kind=='adverse')]
        for unit in sorted({r['unit']for r in rows}):
            yield from line('trace '+kind+' '+unit,[q for q in rows if q['unit']==unit],'spare','within')
    metrics='shunt_spare_mA winding_spare_mA minimum_guard_mV X_spare_mV Y_spare_mV ' \
            'Y_enable_floor startup_Y chargingFloor serviceFloor startCeiling oil_timer_us C162_write_RMS_A GPS_valid_min GPS_fill_min peak415_A disabled415_A'
    for k in PROGRAMS:
        for wanted in (True,False):
            rows=[q for q in s[k]if installed_case(k,q)==wanted]
            if rows:
                yield from line(k+(' fitted'if wanted else ' adverse'),rows,metrics,
                    reverse=('startCeiling','C162_write_RMS_A','peak415_A','disabled415_A'))
    for tag in ('directed','pairwise'):
        yield from line(tag,[q for q in s['mix']if q['target']==tag],metrics,
                        reverse=('startCeiling','C162_write_RMS_A','peak415_A','disabled415_A'))
    for k in ('short','fitted','surface','wide','bypass'):
        yield from line('filter '+k,[q for q in s['bias']if q['control']==k],
                     'spare_to_1_V_us VDD_pp_mV rec_low_spare rec_high_spare',None,('VDD_pp_mV',))


def compare(name,q,update):
    p=HERE/('pwm-'+name+'-HOLD.csv')
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=list(q[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(q)
    if update:p.write_text(buf.getvalue())
    require(p.read_text()==buf.getvalue(),name+' stale')


def main(update=False):
    geom=read(E/'thermal/geometry-HOLD.csv')[0]
    require(geom['solver']=='K9.0.9'and sha(E/'cad/GR86_Rev1.kicad_pcb')==geom['pcb_sha256'],'PCB stale')
    electrical()
    out=[]
    import ct_pair
    stress=[]
    paths=[PREVIOUS,E/'thermal/geometry-HOLD.csv',HERE/'bindings-HOLD.csv']
    paths.extend(HERE/('pwm-'+k+'-HOLD.csv')for k in ELECTRICAL)
    for width,prefix in ((.90,'pwm-'),(.80,'pwm80-')):
        d={k:get(k,prefix=prefix)for k in LIMITS}
        verify(d,geom,width)
        refuse(d,geom,width)
        out.extend(summary(d,width))
        stress.extend(ct_pair.summary(prefix,width))
        media=ct_pair.media(get('cards',prefix=prefix))
        paths.append(HERE/(prefix+'cards-HOLD.csv'))
        for field,value in [('card_uF','34.788'),('medium','x'),('profile_ok','True'),
                            ('rush_mA','18.'),('shunt_spare_mA','-1')]:
            try:ct_pair.media([dict(media[0],**{field:value}),*media[1:]])
            except ValueError:continue
            raise ValueError('accepted media '+field)
        paths.extend(HERE/(prefix+'wide-'+k+'-HOLD.csv')for k in ct_pair.WAVES)
        paths.extend(HERE/(prefix+k+'-HOLD.csv')for k in LIMITS)
        paths.append(HERE/(prefix+'shape-HOLD.csv'))
        paths.append(HERE/(prefix+'ft-HOLD.csv'))
        wear=wear_check(get('wear',prefix=prefix))
        paths.append(HERE/(prefix+'wear-HOLD.csv'))
        for key,val in (('backupExtra',.000604),('R413_extra_uA',600.),('R413_floor',167.)):
            try:wear_check([dict(wear[0],**{key:str(val)}),*wear[1:]])
            except ValueError:continue
            raise ValueError('accepted drift '+key)
    paths.extend([HERE/'ft-life-HOLD.csv',HERE/'ft-ramp-HOLD.csv'])
    for k,t in [('ct-comparison',stress),('ct-endpoints',list(ct_pair.sweeps()))]:
        compare(k,t,update)
        paths.append(HERE/('pwm-'+k+'-HOLD.csv'))
    compare('summary',out,update)
    paths.append(HERE/'pwm-summary-HOLD.csv')
    compare('manifest',[dict(path=p.relative_to(E),sha256=sha(p))for p in paths],update)
    print('Both geometry corners',2*(sum(LIMITS.values())+64+1040+96),'rows, 112 mutation refusals. HOLD.')
    primary={k+' fitted'for k in PROGRAMS}|{'loop base','trace design mOhm'}
    failed=[(q['width'],q['study'])for q in out if q['misses']and q['study']in primary]
    for q in out:
        if q['misses']and q['measure']in ('shunt_spare_mA','PM_deg','spare'):
            print('misses',q['width'],q['study'],q['misses'],'of',q['count'])
    require(not failed,('new primary failures',sorted(set(failed))))


if __name__=='__main__':main(sys.argv[1:]==['--write'])

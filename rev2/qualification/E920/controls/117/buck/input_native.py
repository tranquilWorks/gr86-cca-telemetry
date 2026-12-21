"""Validate the measured route and U156/U1402 overlay independently of replay."""
from collections import Counter
from pathlib import Path
import csv
import io
import sys
import installed
from inlet import HERE,require
from input_check import sha,close,positive,read,get,demand,first,warning,ELECTRICAL,electrical

E=HERE.parent
PACKETS=E/'auxiliary/sync-train-HOLD.csv'
MESH=dict(native=1,seam=2,c123=16,routes=12,supervisor=2,mesh=300,terminals=576,returns=172)
WAVES={'budgets':144,'network':4036,'launch':142,'sync':56,'sync-loss':50,
       'sync-warning':500,'pfm':436,'recovery':32,'bias':384}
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
            close(r['VDD_mm'],1.54)and float(r['package_excluded_native_nH'])<5.,'U123 return')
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


def activation(rows):
    demand(rows)
    for r in rows:
        f=lambda k:float(r[k])
        require(f('oilPeak_A')==.4287 and f('extra_uA')==2070 and f('backupExtra')==.000604
                and f('unresolved')==0 and f('vclock')>=2.25,'drive activation')
        delay=f('U1402_us')
        if 'oilWait_us'in r:
            t=f('oilWait_us')
            require(delay-1.e-5<=t<delay+2.274 if delay>=0. else t>11.e3,'sensor timing')
        else:
            require(delay-1.e-5<=f('minimum_us')<=f('maximum_us')<delay+2.274 and
                    f('starts')>=2 and f('resets')>=1 and f('CPU_rises')>=2,'restart timer')


def socket(q):
    for r in q:
        x=lambda k:float(r[k])
        design=(r['contact_installed']=='True' and .1<=x('host_ms')<=35 and
                x('dwell_ms')>=20 and x('t90_ms')<=75.72640001 and
                x('expected_rush_mA')<=34.632*3.46*1000/6627+1.e-6)
        require(str(design)==r['profile_ok'] and close(r['dose_uC'],34.632*3.46*x('attempts'))
            and close(r['expected_rush_mA'],r['rush_mA'],1.e-4)and close(x('stable_ms')+x('dwell_ms'),110)
            and x('CT_installed_pF')in (8836,9964) and
            close(x('expected_rush_mA'),34.632*3.46*1000*x('front')/x('full_us'),1.e-5),
            'socket dose')
    require(sum(r['profile_ok']=='True'for r in q)==106 and
            any(r['conditional_screen']=='False'and r['profile']=='peak'for r in q),
            'socket adverse')


def train(q):
    inventory=read(PACKETS)
    packet={r['case']:r for r in inventory}
    primary=[r for r in q if r['kind']=='train']
    require(Counter(r['kind']for r in q)==dict(train=256,latest=64,prior=64,alternate=12,cap=40)
            and len(packet)==256 and {r['packet']for r in primary}==set(packet)
            and sum(r['simulated']=='regular 253mA' for r in primary)==16,'packet coverage')
    for r in q:
        source=packet[r['packet']]
        require(all(close(r[k],source[col],1.e-6)for k,col in [('burst_peak_A','peak_A'),
            ('burst_load_A','load_A'),('directed_V','Y_V'),('L_uH','L_uH'),('start_kHz','kHz'),
            ('repeat_us','repeat_us')])and r['ccm']==source['ccm'],'packet identity')
        if r['kind']in ('prior','latest','train'):
            require(float(r['U1402_us'])==dict(prior=0,latest=28000,train=12000)[r['kind']]
                and float(r['startup_uF'])==(173.206 if r['kind']=='prior'else 173.362),
                'delay controls')
    for kind in ('latest','prior'):
        require({r['packet']for r in q if r['kind']==kind}=={r['packet']for r in primary
                if float(r['burst_peak_A'])==1.},'directed peak controls')
    require(any(r['kind']=='prior'and float(r['shunt_spare_mA'])<0 for r in q)and
            any(float(r['startup_uF'])==198.136 and float(r['shunt_spare_mA'])<0 for r in q),
            'packet negatives')


def verify(s,geom,width):
    require({k:len(v)for k,v in s.items()}==LIMITS,'native PWM coverage')
    measure(s,geom,width)
    loops(s['network'])
    bias(s['bias'])
    for k in ('pfm','launch','sync','recovery'):activation(s[k])
    train(s['pfm'])
    socket(s['launch'])
    require({float(q['target_kHz'])for q in s['sync']}=={560.,620.347395,690.}and
        {float(q['initial_kHz'])for q in s['sync']}=={490.,775.}and
        {float(q['lock_us'])for q in s['sync']}=={5000.,11000.}and
        positive(s['sync'],'age_over_typical_us')and
        all(float(q['clockMax'])<5.5 for q in s['sync']),'clock')
    first(s['sync-loss'])
    warning(s['sync-warning'],s['sync-loss'])
    require(all(float(q['run_min_clock_V'])>=2.25 and (float(q['clock_below225_us'])<0 or
            float(q['clock_below225_us'])>=float(q['first_us'])) for q in s['sync-loss']),
            'early sync collapse')


def refuse(s,geom,width):
    for name,key,v in [('native','geometry','old'),('seam','joined_erosion_gap_mm','.1'),
            ('mesh','residual_A','.01'),('supervisor','VDD_mm','8.2'),('budgets','spare','-1'),
            ('network','PM_deg','44.9'),('launch','dose_uC','0'),('sync','oilPeak_A','.04287'),
            ('sync-loss','first_us','0'),('sync-warning','trigger_us','0'),
            ('pfm','U1402_us','0'),('recovery','starts','1'),('bias','load_A','.869')]:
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
    for kind in ('base','old-C139','excess-ESR','remote-under'):
        yield from line('loop '+kind,[q for q in s['network']if q['stress']==kind],
                'PM_deg clockwise_dB fc_over_fsw','within',('fc_over_fsw',))
    for kind in ('design','adverse'):
        control=('analog plus 0.94','Y remote plus 59.0')
        rows=[q for q in s['budgets']if (q['path']in control)==(kind=='adverse')]
        for unit in sorted({r['unit']for r in rows}):
            yield from line('trace '+kind+' '+unit,[q for q in rows if q['unit']==unit],'spare','within')
    for tag in ('train','latest','prior','alternate','cap'):
        subset=[q for q in s['pfm']if q['kind']==tag]
        if tag=='cap':
            for cap in sorted({float(q['startup_uF'])for q in subset}):
                yield from line('startup '+str(cap),[q for q in subset if float(q['startup_uF'])==cap],
                            'shunt_spare_mA winding_spare_mA minimum_guard_mV chargingFloor')
        else:
            yield from line('pulse '+tag,subset,'shunt_spare_mA winding_spare_mA minimum_guard_mV '
                     'X_spare_mV Y_spare_mV chargingFloor idleFloor postMax vclock',reverse=('postMax',))
    metrics='shunt_spare_mA winding_spare_mA minimum_guard_mV X_spare_mV Y_spare_mV vclock'
    for k in ('sync','recovery'):yield from line(k,s[k],metrics)
    for design in ('True','False'):
        yield from line('dwell '+design,[q for q in s['launch']if q['profile_ok']==design],metrics)
    for k in ('1.3','2.2','2.45','3','10'):
        yield from line('warning '+k,[q for q in s['sync-warning']if float(q['delay_us'])==float(k)
              and float(q['warning_V'])>6.38],'spare_us to6_raw_us to6_mean_us',None)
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
    paths=[PACKETS,E/'thermal/geometry-HOLD.csv',HERE/'bindings-HOLD.csv']
    paths.extend(HERE/('pwm-'+k+'-HOLD.csv')for k in ELECTRICAL)
    for width,prefix in ((.90,'pwm-'),(.80,'pwm80-')):
        d={k:get(k,prefix=prefix)for k in LIMITS}
        verify(d,geom,width)
        refuse(d,geom,width)
        out.extend(summary(d,width))
        paths.extend(HERE/(prefix+k+'-HOLD.csv')for k in LIMITS)
    compare('summary',out,update)
    paths.append(HERE/'pwm-summary-HOLD.csv')
    compare('manifest',[dict(path=p.relative_to(E),sha256=sha(p))for p in paths],update)
    print('Both geometry corners',2*sum(LIMITS.values()),'rows, 26 mutation refusals. HOLD.')
    primary={'pulse train','pulse latest','startup 162.736','startup 173.362','sync','recovery',
             'dwell True','loop base'}
    failed=[(q['width'],q['study'])for q in out if q['misses']and q['study']in primary]
    for q in out:
        if q['misses']and q['measure']in ('shunt_spare_mA','PM_deg','spare'):
            print('misses',q['width'],q['study'],q['misses'],'of',q['count'])
    require(not failed,('new primary failures',sorted(set(failed))))


if __name__=='__main__':main(sys.argv[1:]==['--write'])

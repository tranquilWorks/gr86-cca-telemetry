"""Independent event time arithmetic, KCL, debit checks and signed rollups."""
from math import isfinite
from itertools import groupby
from operator import itemgetter
from dataclasses import asdict

from retention import check
from simulate import trials

BASE=('idx attempt age_us hold_us gap_us lag_us injection_uC extra_A '
      'inspect_us C409_uF pre_ldo_V path').split()


def check_row(row,item,s):
    for k,v in zip(BASE,item,strict=True):
        expected=format(v,'.9g') if type(v)==float else v
        if type(v)==str:
            check(row[k]==v,'event class')
        else:
            check(float(row[k])==float(expected),'event schedule '+k)
    check(row['name']==s.name,'profile')
    a={k:float(v) for k,v in row.items() if k not in ('name','path') and v!=''}
    check(all(isfinite(x) for x in a.values()),'finite fields')
    age=item[2]
    hold=item[3]
    start=10363.5
    spent=max(0.,min(age+hold,start+s.duration)-max(age,start))
    expected=3.46*34.788*spent/s.duration
    check(abs(a['SD_uC']-expected)<2.e-6 and abs(a['actual_hold_us']-hold)<2.e-6,'energy overlap')
    check(abs(a['delivered_uC']-a['injection_uC'])<2.e-6 and
        .0<a['delivered_uC']<=27.72001,'injected dose')
    check(a['span_us']+1e-5>=a['inspect_us'] and
          a['span_us']<a['inspect_us']+1./s.primary+.001,'end time')
    check(abs(a['spare_mA']-(.93-a['shunt_A'])*1.e3)<.000006 and
          a['shunt_A']>=a['raw_A'] and a['error_A']<1.e-8,'signed path')
    check(abs(a['corrected_A']-a['old_A']-.0006)<2e-7,'direct X debit')
    if s.rms:
        check(abs(a['t162_us']-a['span_us'])<.00005 and
            a['peak162_A']>=a['rms162_A']>0.,'C162 exposure')
    full=a['span_us']>2000.+a['gap_us']
    if full:
        check(a['recovered_V']<10. and a['late_V']<10. and a['done_V']<10.,
                'missing 2ms suffix')
    active_max=max(a['shunt_A'],a['corrected_A'])
    a['margin_mA']=(.930-active_max)*1e3
    a['current_miss']=active_max>.930
    a['rail_gap']=min(a['X_V']-4.870,a['Y_V']-4.70,a['band_V'],5.10-a['Ymax_V'],
        a['gnss_V']-4.83,a['sensor_V']-4.68,a['analog_V']-4.65,
        a['local_V']-2.72,a['recovered_V']-4.62,a['late_V']-4.62,a['done_V']-4.62)
    a['rail_miss']=a['rail_gap']<=0.
    a['controller_miss']=a['winding_A']>1.25 or min(a['off_us'],a['min_A'])<=0. or any(
                a[k]!=0. for k in ('cuts','blocks','floors','shorts','unmatched'))
    # The voltage estimate is meaningful only during a charge from residual
    # at most .10 V. The 40 mV uplift is a deterministic phase challenge.
    a['card_proxy_V']=min(3.46,.10+.040+3.46*max(0.,age-start)/s.duration)
    a['preselect']=a['card_proxy_V']<3.243570672 and start<=age<=start+s.duration
    a['phase']=a['gap_us']+a['lag_us']-a['hold_us']
    a['path']=row['path']
    return a


def reduce_rows(a):
    peak=min(a,key=itemgetter('margin_mA'))
    count=lambda k:sum(1 for r in a if r[k])
    result=dict(samples=len(a),worst_index=int(peak['idx']),
        shunt_over=sum(r['shunt_A']>.93 for r in a),
        demand_over=sum(r['corrected_A']>.93 for r in a),
        prior_over=sum(r['old_A']>.93 for r in a),
        raw_over=sum(r['raw_A']>.93 for r in a),
        current_miss=count('current_miss'),rail_miss=count('rail_miss'),
        controller_miss=count('controller_miss'),preselect_proxy=count('preselect'),
        long_suffix=sum(d['done_V']<10 for d in a),
        target_path=peak['path'],hold_us=peak['hold_us'],gap_us=peak['gap_us'],
        lag_us=peak['lag_us'],delivered_uC=peak['delivered_uC'],
        i2t162_A2us=max((r['rms162_A']**2*r['t162_us'] for r in a if 'rms162_A' in r),default=''))
    for k in ('raw_A shunt_A corrected_A old_A avg_A winding_A Ymax_V peak415_A peak151_A '
              'peak175_A e128_uJ e151_uJ e175_uJ e415_uJ error_A peak162_A rms162_A').split():
        result[k]=max((r[k] for r in a if k in r),default='')
    for k in ('margin_mA rail_gap min_A X_V Y_V previous_V local_V recovered_V late_V done_V '
              'sensor_V gnss_V analog_V off_us band_V').split():
        value=min(r[k] for r in a)
        result[k]=value if value<1e8 else ''
    return result


def membership(rows):
    yield 'all',rows
    for label,items in groupby(sorted(rows,key=itemgetter('path')),itemgetter('path')):
        yield 'test-'+label,list(items)
    for label,predicate in (
         ('early',lambda q:q['phase']<0.),
         ('after',lambda q:q['phase']>=0.),
         ('off10',lambda q:q['hold_us']<=10.),
         ('off15',lambda q:q['hold_us']<=15.),
         ('off20',lambda q:q['hold_us']<=20.),
         ('prior358',lambda q:q['pre_ldo_V']>=3.58),
         ('prior368',lambda q:q['pre_ldo_V']>=3.68),
         ('prior374',lambda q:q['pre_ldo_V']>=3.74),
         ('lag25',lambda q:q['lag_us']>=25.),
         ('delay25',lambda q:q['phase']>=0. and q['hold_us']==25.),
         ('warm',lambda q:q['preselect'] and q['C409_uF']==7.332 and
            q['pre_ldo_V']==3.42 and q['gap_us']<=5.),
         ('upper5',lambda q:q['C409_uF']==5.148),
         ('upper4992',lambda q:q['C409_uF']==4.992),
         ('upper3432',lambda q:q['C409_uF']==3.432)):
        v=[q for q in rows if q['path'] not in ('empty','amplitude') and predicate(q)]
        if v:yield label,v


def aggregate(panel,s,raw):
    items=[check_row(v,t,s) for v,t in zip(raw,trials(s),strict=True)]
    roll=[dict(panel=panel,name=s.name,scope=label,**reduce_rows(subset))
             for label,subset in membership(items)]
    state=dict(panel=panel,**asdict(s))
    summary=dict(state,**{k:v for k,v in roll[0].items() if k not in ('panel','name','scope')})
    return summary,roll

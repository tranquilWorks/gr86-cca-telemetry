"""Engineering dispositions computed independently from the numeric traces."""
import csv
import math
from pathlib import Path
import sys
from inlet import HERE,require,write

REGULATED={'charge','idle','step','write','release','reload'}
POSITIVE={'service_study','submitted','K100ppm500','K100ppm500_solder','priorK100ppm500',
          'lead','cross','sense','real3','staged'}


def table(name,folder=HERE):
    with (folder/(name+'-HOLD.csv')).open() as f:
        rows=list(csv.DictReader(f))
    require(rows and all(None not in row and None not in row.values() for row in rows),name)
    return rows


def calculate(folder=HERE):
    runs=table('runs',folder)
    stages=table('phases',folder)
    byname={r['case']:{} for r in runs}
    for phase in stages:
        case,tag=phase['case'],phase['phase']
        require(tag not in byname[case],'duplicate phase')
        byname[case][tag]=phase
    rows=[]
    for r in runs:
        phases=byname[r['case']]
        regulated=[phases[k] for k in sorted(REGULATED)]
        w=phases['write']
        row=dict(case=r['case'],study=r['study'])
        for node in 'PAST':
            for side in ('low','high'):
                key=node+'_'+side+'_mV'
                row[key]=min(float(p[key]) for p in regulated)
        row.update(raw128_spare_mA=930-float(r['peak128_A'])*1000,
                   inclusive128_spare_mA=930-float(r['all128_A'])*1000,
                   cycle128_spare_mA=930-float(r['cycle_probe_A'])*1000,
                   write128_spare_mA=930-float(r['write_probe_A'])*1000,
                   rail_mV=min(float(p['rail_spare_mV']) for p in regulated),
                   core_mV=float(r['core_spare_mV']),
                   IL_spare_mA=1250-1e3*float(r['peak_A']),
                   HS_spare_mA=3200-1e3*float(r['peak_A']),
                   mean_spare_mA=min(float(p['IL_spare_mA']) for p in regulated),
                   peak_spare_mA=min(float(p['load_spare_mA']) for p in regulated),
                   avg25_spare_mA=930-max(float(p['avg25_load_peak_mA']) for p in regulated),
                   legacy_FB_spare_mV=float(w['FBpp_mV'])-13,
                   X_spare_mV=1000*(min(float(p['X_min']) for p in regulated)-4.65),
                   U405_spare_mV=1000*(float(r['U405_line_floor_V'])-4.60),
                   period_spare_ns=float(r['min_pair_ns'])-1001-2*float(r['dt_max_ns']),
                   off_spare_ns=float(r['minimum_effective_off_spare_ns']),
                   strict_misses=int(r['strict_misses']),write=r['recording'],
                   elapsed_ms=float(r['traffic_ms'])+7,
                   restore_ms=float(r['traffic_after_return_ms']),restored_us=float(r['return_valid_us']))
        # The final column reports a conditional switched-study result only.
        # Preserve every failed stress, including startup failures that can
        # precede an otherwise eligible write.
        fails=[k for k in ('raw128_spare_mA','inclusive128_spare_mA',
                           'cycle128_spare_mA','write128_spare_mA','rail_mV','core_mV','IL_spare_mA','HS_spare_mA','mean_spare_mA',
                           'peak_spare_mA','avg25_spare_mA','X_spare_mV','U405_spare_mV',
                           'period_spare_ns','off_spare_ns') if row[k]<0]
        if row['write']!='eligible' or row['strict_misses'] or float(r['write_valid_us'])<999.999:
            fails.append('write')
        if float(r['dip_V'])>0 and row['restored_us']<999.999:
            fails.append('return')
        if float(r['max_shutdown3V3_V'])>.3:
            fails.append('decay')
        if float(r['avg25_fall_mV'])>0:
            fails.append('start_reverse')
        if any(int(r[k]) for k in ('pre_CORE_violations','limit_hits','blocked','HS_off_floor','short_pairs')):
            fails.append('control')
        row['switched_screen']=' '.join(fails) or 'within modeled limits'
        rows.append(row)
    return rows


def cross_solver(folder):
    deltas=[];history=[]
    # Preserve both historical comparisons in the immutable E918 archive.
    for revision,base,prefix in [('E920','inlet','inlet')]:
        first=table(base,folder)
        first_edges=table(base+'-edges',folder)
        for label,ver in [('39',base),('44.2',prefix+'44'),('45.2',prefix+'45')]:
            other=table(ver,folder)
            edges=table(ver+'-edges',folder)
            require(len(first)==len(other)==26,'case count')
            for a,b in zip(first,other):
                i=int(a['row'])
                require(a['row']==b['row'],'case order')
                for key in a:
                    if a[key]==b[key]:
                        continue
                    x,y=float(a[key]),float(b[key])
                    changed=not math.isclose(x,y,abs_tol=1e-7,rel_tol=1e-7)
                    if changed:
                        deltas.append(dict(revision=revision,solver=label,row=i,key=key,
                                  ng39=x,shared=y,delta=y-x,changed_margin_sign=int(
                                  ('spare' in key or 'terminal' in key) and (x>=0)!=(y>=0))))
                before=[e['edge'] for e in first_edges if e['row']==a['row']]
                now=[e['edge'] for e in edges if e['row']==a['row']]
                require((before,a['starts'],a['stops'])==(now,b['starts'],b['stops']),'event order')
                if i in (16,24,25):
                    e=next(e for e in edges if e['row']==a['row'] and e['edge']=='down')
                    history.append(dict(revision=revision,solver=label,step_us=e['step_us'],
                                off_sample=e['sample_V'],EN_at_off=e['EN_at_switch'],
                                interp_us=e['cross_us'],interp_V=e['VIN_cross'],
                                sample_lead_ns=-float(e['switch_lag_ns']),order=' '.join(now)))
            if label!='45.2':
                for r in table('refine'+label[:2],folder):
                    if r['revision']==revision:
                        history.append(dict(revision=revision,solver=label,step_us=r['maxstep_us'],
                                off_sample=r['off_sample_V'],EN_at_off=r['EN_sample'],
                                interp_us=r['interp_us'],interp_V=r['interp_V'],
                                sample_lead_ns=-float(r['sample_minus_cross_ns']),order='saved fall only'))
    return deltas,history


if __name__=='__main__':
    dest=Path(sys.argv[1])
    write(dest/'comparison-HOLD.csv',calculate())
    errors,summary=cross_solver(HERE)
    write(dest/'solver-deltas-HOLD.csv',errors)
    write(dest/'key16-HOLD.csv',summary)

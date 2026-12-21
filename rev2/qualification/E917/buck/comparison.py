"""Independent summary against retained thresholds. No automatic acceptance."""
import argparse
from pathlib import Path
from inlet import HERE,require,write
from verify import read


def label(c):
    if c['trim_ohm']!='15':
        return 'old trim'
    if c['R173_path']=='0':
        return 'retained bank'
    if c['U405_route']!='0':
        return 'old LDO feed'
    if not 20.9<=float(c['Cff_pF'])<=23.1:
        return 'CFF comparison'
    if c['glitch']=='1':
        return 'forced interruption'
    if float(c['prebias_V'])>5.02:
        return 'full prebias'
    if float(c['slope_A_per_us'])<.1:
        return 'slope stress'
    if float(c['command_A'])>.822:
        return 'ceiling challenge'
    if float(c['command_A'])<.821:
        return 'idle'
    return 'service study'


def calculate():
    rows=[]
    runs={q['case']:q for q in read('runs-HOLD.csv')}
    phases=read('phases-HOLD.csv')
    for c in read('stimuli.csv'):
        name=c['case']
        r=runs[name]
        all_phases=[p for p in phases if p['case']==name]
        regulated=[p for p in all_phases if p['phase'] in ('charge','idle','step','write','release','reload')]
        current=next(p for p in regulated if p['phase']=='write')
        require(len(regulated)==6,'phase inventory')
        row=dict(case=name,study=label(c))
        for node in 'PAST':
            for side in ('low','high'):
                key=node+'_'+side+'_mV'
                row[key]=min(float(p[key]) for p in regulated)
        row.update(first_guard_to_reload_spare_mV=min(float(p['rail_spare_mV']) for p in regulated),
                   core_spare_mV=float(r['core_spare_mV']),
                   all_phase_spare_mV=min(float(p['rail_spare_mV']) for p in all_phases),
                   all_IL_legacy_spare_mA=1250-1e3*float(r['peak_A']),
                   all_IL_HS24_spare_mA=3200-1e3*float(r['peak_A']),
                   mean_IL_spare_mA=min(float(p['IL_spare_mA']) for p in regulated),
                   peak_transfer_spare_mA=min(float(p['load_spare_mA']) for p in regulated),
                   avg25_transfer_spare_mA=930-max(float(p['avg25_load_peak_mA']) for p in regulated),
                   write_FB_spare_mV=float(current['FBpp_mV'])-13,
                   period_spare_ns=float(r['min_pair_ns'])-1001-2*float(r['dt_max_ns']),
                   off_spare_ns=float(r['minimum_effective_off_spare_ns']),
                   storage_spare_mV=2-float(r['max_mismatch_mV']),
                   strict_misses=int(r['strict_misses']))
        rows.append(row)
    return rows


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path)
    args=p.parse_args()
    rows=calculate()
    service=[q for q in rows if q['study']=='service study']
    require(len(service)==32,'service inventory')
    for k in ('P_low_mV','P_high_mV','A_low_mV','A_high_mV','S_low_mV','S_high_mV',
              'T_low_mV','T_high_mV','mean_IL_spare_mA','peak_transfer_spare_mA',
              'period_spare_ns','off_spare_ns','write_FB_spare_mV','storage_spare_mV'):
        low=min(service,key=lambda r:r[k])
        print(k,format(low[k],'.6g'),low['case'])
    require(all(q['strict_misses']>0 for q in rows),'expected old gate mismatch')
    if args.out:
        write(args.out,rows)
    else:
        archived=read('comparison-HOLD.csv')
        require(len(archived)==len(rows),'count')
        for old,new in zip(archived,rows):
            require(old=={k:format(v,'.9g') if isinstance(v,float) else str(v) for k,v in new.items()},new['case'])
        print('Comparison preserved. HOLD.')


if __name__=='__main__':
    main()

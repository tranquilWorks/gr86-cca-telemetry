"""Check a supplementary PG-only interruption during the socket ramp.

These are reductions from one authorized A08 acquisition. This tool
cannot create observations, validate instrumentation or release a unit.
"""
import argparse
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
E=HERE.parent
sys.path.insert(0,str(E/'operator'))
import interlock as archive

MARKERS=('core75_ns','on_ns','clock_open_ns','bus_open_ns')
FIELDS=('edge_error_ns switch_error_ns arm_ns recovery_ns switch_idle_ns '
        'sg_low_ns sg_high_ns sg_high_uv sg_low_uv sg_error_uv rise_error_uv u801_pre_min_ua '
        'tx_uohm tx_error_uohm shunt_upper_uohm tx_error_nv winding_error_ua '
        'divider_upper_ua demand_error_ua u801_error_ua u405_error_ua '
        'r415_error_ua c409_error_uv rail_error_uv').split()
INTERVAL=('begin_ns end_ns tx_peak_nv demand_peak_ua winding_peak_ua u801_peak_ua '
          'u405_peak_ua r415_peak_ua c409_min_uv c409_max_uv past_min_uv past_max_uv').split()
TEMPLATE=E/'bench/first-article/run-template.json'


def require(flag,why):
    if not flag:
        raise ValueError('overlap '+why)


def natural(row,keys):
    require(all(type(row[k]) is int and 0<=row[k]<2**63 for k in keys),
            'expected nonnegative integer')


def event(d):
    require(type(d) is dict and d.keys()==set(MARKERS)|set(FIELDS)|{
            'raw_sha256','intervals','unresolved'},'event columns')
    require(d['unresolved'] is False,'incomplete or clipped acquisition')
    natural(d,FIELDS)
    # During a ramp CMD, CLK and DAT may already be disconnected. In
    # that case the corresponding *opening* must be absent, never a
    # fabricated later crossing. CORE and U801 ON are always required.
    for k in MARKERS:
        if k in MARKERS[:2] or d[k] is not None:
            natural(d,[k])
    require(archive.digest(d['raw_sha256']),'raw identity')
    te,ts=d['edge_error_ns'],d['switch_error_ns']
    require(all(d[k]>0 for k in FIELDS if '_error_' in k),'zero uncertainty')
    first=min(d[k] for k in MARKERS if d[k] is not None)
    arm,off,idle=d['arm_ns'],d['on_ns'],d['switch_idle_ns']
    require(arm>te and arm+2*te<first and idle-ts>=arm+te and
            first-te<=idle+ts and d['core75_ns']+te<idle+ts,'inconsistent activation')
    # The 25 us current tail is separate from completing isolation.
    # Require every observed opening, not just the earliest. Measure
    # from the first marker on this PG-only challenge and oppose errors.
    clock,bus=d['clock_open_ns'],d['bus_open_ns']
    require(clock is None or bus is None or clock+2*te<=bus,'clock order unproven')
    last=max(d[k] for k in MARKERS if d[k] is not None)
    require(last-first+2*te<=1300,'late PG isolation')
    require(off-te<=idle+ts,'withdrawal after sustained idle')
    tail=idle+ts+te-first
    require(tail<=25000,'switch extinction')
    require(d['recovery_ns']>d['core75_ns']+2*te,'PG withdrawal')
    # Adjacent socket readings define an actual rise around the cut.
    # Both readings must precede the cut including uncertainty.
    dv=d['sg_high_uv']-d['sg_low_uv']-2*d['sg_error_uv']-d['rise_error_uv']
    require(arm+2*te<d['sg_low_ns'] and d['sg_low_ns']+2*te<d['sg_high_ns'] and
            d['sg_high_ns']+2*te<first and dv>0 and d['sg_high_uv']+d['sg_error_uv']<=3600000 and
            d['u801_pre_min_ua']>100+d['u801_error_ua'],'socket ramp witness')
    # Local screening resolution. Use consecutive samples in the last
    # 101 us, with the second within 1 us of the first possible cut.
    require(d['sg_high_ns']-d['sg_low_ns']+2*te<=100000 and
            first-d['sg_high_ns']+2*te<=1000,'stale or sparse ramp')
    rlo=d['tx_uohm']-d['tx_error_uohm']
    rhi=d['tx_uohm']+d['tx_error_uohm']
    require(36660<=rlo<rhi<=45340 and 0<d['shunt_upper_uohm']<=43240 and
            d['shunt_upper_uohm']<=rhi and d['divider_upper_ua']>0,'transfer bound')
    # Extremal bins, never isolated voltage samples. Cover the entire
    # rail measurement through the sustained off-current observation.
    end=0
    peak=demand=coil=charge=quiet=branch_low=0
    found=False
    cut_seen=False
    require(type(d['intervals']) is list and d['intervals'],'no envelope')
    for w in d['intervals']:
        require(type(w) is dict and w.keys()==set(INTERVAL),'envelope columns')
        natural(w,INTERVAL)
        start=w['begin_ns']
        require(end==start<w['end_ns'],'gap, double count or reversal')
        end=w['end_ns']
        span=end-start
        # |V| [nV] x 1000 / minimum R [micro-ohm] -> microampere.
        # No premature rounding and no credit for a favorable divider sign.
        raw=(w['tx_peak_nv']+d['tx_error_nv'])*1000
        peak=max(peak,(raw+rlo-1)//rlo+d['divider_upper_ua'])
        demand=max(demand,w['demand_peak_ua']+d['demand_error_ua'])
        coil=max(coil,w['winding_peak_ua']+d['winding_error_ua'])
        require(peak<=930000,'R128 peak')
        require(w['u801_peak_ua']+d['u801_error_ua']<=244000,'U801 feed peak')
        require(demand<=930000,'independent demand')
        require(coil<=1250000,'L121 winding')
        err=d['rail_error_uv']
        require(4900500+err<=w['past_min_uv']<=w['past_max_uv']<=5099500-err,
                'regulated primary rails')
        err=d['c409_error_uv']
        require(w['c409_min_uv']<=w['c409_max_uv'] and w['c409_max_uv']+err<=3780000,
                'charger voltage envelope')
        # No unobserved collapse or lossy recovery between arm and
        # withdrawal can be credited as a warm recharge. A bin straddling
        # the earliest possible cut must be split or pass in full.
        if start<first-te and arm-te<end:
            require(w['c409_min_uv']-err>=3420000,'charger not continuously regulating')
        if start<idle+ts and end>idle-ts:
            # If the candidate transition is inside a wide bin the entire
            # bin must satisfy the residual, or it must be split.
            found=True
        if end>idle-ts:
            quiet=max(quiet,w['u801_peak_ua']+d['u801_error_ua'])
            require(quiet<=100,'switch residual or rebound')
        if end>d['sg_low_ns']-te and start<first-te:
            require(w['u801_peak_ua']>=d['u801_pre_min_ua'],'missing charging current')
        if start<=first-te<end:
            cut_seen=True
        delivered=w['u405_peak_ua']+d['u405_error_ua']
        require(delivered<=500000,'charger peak')
        # Positive excess above the charged baseline. The bins include
        # time alignment uncertainty at both ends. Microampere ns = fC.
        charge+=max(0,delivered-24106)*span
        branch_low=max(branch_low,w['r415_peak_ua']-d['r415_error_ua'])
    require(0<branch_low<=peak,'R415 branch peak')
    require(charge<=27720*1000000,'charger excess charge')
    require(found and cut_seen and end>=off+te+140000000+ts and
            end>=d['recovery_ns']+te+2000000,'short observation')
    return dict(r128_spare_ua=930000-peak,demand_spare_ua=930000-demand,
                coil_spare_ua=1250000-coil,tail_spare_ns=25000-tail,
                quiet_spare_ua=100-quiet,charge_spare_fC=27720*1000000-charge,
                rise_spare_uv=dv,status='HOLD')


def load(run,folder,index):
    require(archive.digest(index),'external index digest required')
    meta=archive.read(run.parent,run.name)
    template=json.loads(TEMPLATE.read_bytes())
    for k in ('board_sha','logger_sha','design_sha256'):
        require(meta[k]==template[k] and archive.digest(meta[k]),'different candidate')
    acq=meta['artifacts']['interruption_review']['acquisition_id']
    identity=archive.identify(meta,acq,'socket-ramp')
    require(all(type(v) is str and v.strip() for v in identity.values()),'unbound unit')
    report=archive.read(folder,index+'.json',index)
    require(type(report) is dict and report.keys()=={'identity','events'} and
            report['identity']==identity,'wrong acquisition')
    traces=report['events']
    require(type(traces) is list and traces,'missing traces')
    unique={index}
    results=[]
    for d in traces:
        results.append(event(d))
        key=d['raw_sha256']
        require(key not in unique,'duplicated raw data')
        unique.add(key)
        archive.read(folder,key+'.bin',key,True)
    return results


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('run',type=Path,help='existing run metadata')
    p.add_argument('index',help='independently retained 64-hex SHA-256')
    args=p.parse_args()
    run=args.run.resolve(strict=True)
    print(json.dumps(load(run,archive.vault(run.parent),args.index),indent=2))

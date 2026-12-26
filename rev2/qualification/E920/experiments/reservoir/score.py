"""Guarded charge envelopes for the reservoir comparisons."""
import csv
from decimal import Decimal
from math import sqrt
from panel import HERE,require
import physical,recorder
import retention
def read(path):
    with path.open() as f: return list(csv.DictReader(f))
import responses as fr
ROOT=HERE.parents[1]

def single(d):
    row,=read(d)
    return row

def startup(d):
    run=single(d/'runs-HOLD.csv');case=single(d/'test.csv')
    events=read(d/'transitions-HOLD.csv')
    ph=read(d/'phases-HOLD.csv')
    phases=[n for n in ph if n['phase'] in ('charge','idle','step','write','release','reload')]
    require(len(phases)==6,'phases')
    def times(label,state='1'):
        return [float(x['us'])*.001 for x in events if x['event']==label and x['state']==state]
    def n(k):return float(run[k])
    cpu,=times('CPU')
    on=times('SD_POWER')
    off=times('SD_POWER','0')
    valid,=times('TRAFFIC')
    require(len(on)==3 and len(off)==2,'3 attempts')
    # Compare textual times before conversion. Subtracting 2 s-scale
    # binary floats can turn an exact 180 ms interval into 179.99999999999977.
    exact=lambda state:[Decimal(x['us']) for x in events if x['event']=='SD_POWER' and x['state']==state]
    dwell=float(min(a-b for a,b in zip(exact('1')[1:],exact('0'),strict=True))/1000)
    release,=[float(x['Y']) for x in events if x['event']=='RUN' and x['state']=='1']
    wait=float(case['settle'])/1000.
    pmax=max(float(x['load_peak_mA']) for x in phases)
    high=max(float(x['iL_max_A']) for x in ph)
    rmin=min(float(x['rail_spare_mV']) for x in phases)
    result=dict(minimum_socket_wait_ms=round(valid-on[-1],9),wait_ms=wait,t90_spare_ms=wait-75.7264,
        ns=float(case['maxstep_us'])*1000.,IL_high_A=n('peak_A'),eligible=run['recording'],
        qualified_us=n('write_valid_us'),reg_peak_mA=pmax,minimum_guard_mV=rmin,core_mV=n('core_spare_mV'),
        sd_IL_A=n('sd_peak'),sd_peak_mA=n('sd_load_mA'),sd_rail_mV=n('sd_rail_mV'),sd_X=n('sd_X'),sd_Y=n('sd_Y'),
        blocked=n('blocked'),cuts=n('limit_hits'),CPU_off_3V=n('max_shutdown3V3_V'),remaining_ms=5000.-valid-8.,
        recovered=True,min_off_spare_ms=dwell-140.,powerModel=6)
    for k in ('HS_off_floor','minimum_effective_off_spare_ns','max_resid_nA','avg25_fall_mV','pre_CORE_violations',
              'strict_misses','write_fault_us','short_pairs','min_pair_ns','negative_A','peak151_A','peak175_A'):
        result[k]=n(k)
    for k,src in zip(('raw128_A','inclusive128_A','cycle128_A','sd128_A','write128_A','core128_A','demand_minX',
       'demand_minY','regulated_X','GPS_min','U1401_min','startup_Y','KCL_nA','analog_min'),('peak128_A','all128_A',
       'cycle_probe_A','aux128_A','write_probe_A','core_probe_A','minX','minY','minRegX','minGps','minU1401','minStartY','maxKCL','minAnalog'),strict=True):
        result[k]=n(src)
    # Same converter decision and independent terminal gates. Add the 600 uA
    # X ledger only to computed instantaneous demand, never the shunt.
    charge=n('rush_mA')
    margins=(release-4.67,5.10-release,n('chargingFloor')-4.58,n('minStartY')-4.58,n('serviceFloor')-4.70,
             5.10-n('activeCeiling'),5.10-n('startCeiling'),n('GPS_fill_min')-2.72,
             n('GPS_valid_min')-4.62,5.11-n('GPS_peak'))
    spare=930.-max(pmax+.6,n('sd_load_mA')+.6,1000.*n('all128_A'))
    require(abs(n('dose_uC')-3*3.46*34.788)<1e-4 and
            abs(charge*float(case['sd_edge'])/1000.-3.46*34.788)<1e-4,'card charge')
    return dict(decision=physical.decision(result),electrical=recorder.good(result),
        y_gps_margin_mV=1000.*min(margins),parent_spare_mA=spare,
        parent_winding_A=high,load_peak_mA=pmax,parent_shunt_A=n('all128_A'),branch151_A=n('peak151_A'),
        minimum_guard_mV=rmin,Y_RUN=release,Y_service=n('serviceFloor'),X_service=n('minX'),
        Y_charging=n('chargingFloor'),Y_ceiling=max(n('activeCeiling'),n('startCeiling')),
        GPS_fill=n('GPS_fill_min'),GPS_held=n('GPS_valid_min'),GPS_peak=n('GPS_peak'),
        peakC162_A=n('C162_peak'),writeC162_A=sqrt(n('C162_write_A2us')/n('sampled_write_us')),
        disabled415_A=n('disabled415_A'),peak415_A=n('peak415_A'),sd_mA=charge,
        t_CPU_ms=cpu,t_RUN_ms=n('RUN_ms'),t_oil_ms=times('OIL')[0],min_off_ms=dwell,traffic_ms=valid,
        model5s_ms=result['remaining_ms'],guarded=physical.decision(result) and min(margins)>=0.
          and spare>=0. and charge<=18.081594)

"""Read-only review of measured evidence. This tool never authorizes release."""
import csv,datetime,hashlib,json,math,re,sys
from pathlib import Path
root=Path(__file__).resolve().parents[2]
def check(ok,msg):
    if not ok:raise ValueError(msg)
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1<<20),b''):h.update(chunk)
    return h.hexdigest()
def finite(*xs):
    check(all(type(x) in (float,int) and math.isfinite(x) for x in xs),'invalid numeric data')
def retention(rows,mode,err):
    finite(err)
    check(0<err<.1,'missing uncertainty or range')
    charge,duration=(2,10) if mode=='first' else (300,1800)
    cursor=-charge-.01
    worst=10
    count=0
    for r in rows:
        a,b,vmin,vmax,bmin,bmax=map(float,(r[k] for k in ('start_s','end_s','vin_min_V','vin_max_V','backup_min_V','backup_max_V')))
        finite(a,b,vmin,vmax,bmin,bmax)
        check(abs(cursor-a)<1e-6 and b>a and b-a<=(.010001 if mode=='first' or abs(a)<=1 or a< -charge+.01 else 1.000001),'trace gap or excessive interval')
        check(-.1<=vmin<=vmax<=3.6-err and -.1<=bmin<=bmax<=4.3-err,'voltage extrema')
        if count==0:
            check(abs(b+charge)<1e-7 and vmax+err<=.10 and bmax+err<=.10,'not discharged at start')
            cursor=b
            count+=1
            continue
        if a>=0:
            check((a==0 and vmax+err<=3.465 and vmin+err<=.1) or vmax+err<=.1,'input still present')
            worst=min(worst,bmin-err)
        else:
            check(b<=0 and (vmin-err>=3.15 or (a==-charge and vmax-err>=3.15)) and vmax+err<=3.465,'charge voltage or unsplit transition')
        count+=1
        cursor=b
    check(abs(duration-cursor)<1e-6 and count>0,'incomplete interval')
    if mode=='retained':check(worst>=2,f'below 2 V at {worst:.5f} V with uncertainty')
    return round(worst,6)
def limits(m):
    for k,lim in [('can_s',2),('oil_s',3),('sd_s',5),('ble_s',5),('cold_fix_s',60),('hot_fix_s',5)]:
        v=m[k];finite(v);check(0<v<=lim,k)
    for k in ('can1_tx','can1_ack','can1_active_errors','steady_resets','hidden_loss','stale_healthy',
              'manual_restarts','unmarked_reboots','loaded_j401','sd_during_bulk_ramp'):
        check(type(m[k]) is int and m[k]==0,k)
    for k,lo,hi in [('crank_resets',0,1),('junction_upper_C',-40,125),('oil_board_min_V',4.90,5.10),
                    ('oil_board_max_V',4.90,5.10),('remote_min_V',4.75,5.25),('remote_max_V',4.75,5.25),
                    ('harness_drop_mV',0,95),('sensor_load_mA',0,75),
                    ('rs485_min_guard_us',200,12000),('rs485_wire_Hz',20,1000),('visible_Hz',20,1000),
                    ('u121_total_peak_A',.001,.93),('main_fuse_A',.001,.8),('screen_peak_A',.001,1),
                    ('u151_efficiency',.8,1),('u1401_efficiency',.8,1),('enclosure_ambient_C',-40,60),
                    ('thermal_resistance_C_per_W',.01,43.4),('usb_min_ohm',81,99),
                    ('usb_max_ohm',81,99),('ratio_error',0,.006),
                    ('reset_delay_min_ms',180,420),('reset_delay_max_ms',180,420),
                    ('c206_settle_ms',.001,180),('bulk_at_write_mA',.001,3.44),
                    ('F1_combined_peak_A',.001,1.8),('display_recovery_s',.001,float('inf'))]:
        finite(m[k]);check(lo<=m[k]<=hi,k)
    for stem,unit in [('oil_board','V'),('remote','V'),('usb','ohm')]:
        check(m[f'{stem}_min_{unit}']<=m[f'{stem}_max_{unit}'],'inverted extrema')
    check(m['reset_delay_min_ms']<=m['reset_delay_max_ms'],'reset delay extrema')
    check(m['c206_settle_ms']<m['reset_delay_min_ms'],'C206 still charging at reset release')
    check(max(m['main_fuse_A'],m['screen_peak_A'])<=m['F1_combined_peak_A']<=m['main_fuse_A']+m['screen_peak_A'],
          'inconsistent F1 branch peaks')
    finite(m['presentation_latency_ms'])
    check(m['presentation_latency_ms']>0,'presentation_latency_ms')
    finite(m['combined_drain_upper_uA'])
    check(m['combined_drain_upper_uA']>0 and m['sensor_load_mA']>0,'missing load')
    check(type(m['crank_resets']) is int,'crank reset count')
required='first retained cold_recovery repeated_crank leakage canalyzer scope_power scope_spi tdr_both_usb power_cuts thermal phone lcd display_wire presentation branch_currents reset_and_bulk restart_timeline antenna_current loom pressure imu pps reference camera assembly reviewer'.split()
def inspect(folder):
    f=folder/'run.json'
    report={'automatic_release':False,'source':'operator input required','results':{}}
    if not f.is_file():return dict(report,status='BLOCKED',reason='no per-unit run.json')
    meta=json.loads(f.read_text())
    check(meta.get('kind')=='physical','synthetic input')
    for key in ('unit','harness','operator','calibration_crc','media','environment','logger_board','backup_part','decoder','instrument_record'):
        check(isinstance(meta.get(key),str) and meta[key].strip() and not meta[key].startswith('<'),key+' missing')
    check(meta['display_sku']=='28141','wrong display SKU')
    check(meta['logger_board']=='B3-E9' and meta['backup_part']=='FMR0H104ZF','wrong board or backup part')
    for key,file in [('logger_sha','cca_telemetry.ino.bin'),('display_sha','dash.ino.bin')]:
        check(meta[key]==digest(root/'checks/images'/file),'wrong image '+key)
    date=datetime.date.fromisoformat(meta['utc_date'])
    check(date<=datetime.datetime.now(datetime.timezone.utc).date(),'future date')
    paths={}
    for k in required:
        d=meta['artifacts'][k]
        p=(folder/d['file']).resolve()
        check(p.is_relative_to(folder.resolve()) and p.is_file() and p.stat().st_size>0 and digest(p)==d['sha256'],k+' raw artifact')
        check(p not in paths.values(),'duplicate evidence file')
        paths[k]=p
    for key in ('first','retained'):
        with paths[key].open() as f:
            report['results'][key+'_lower_V']=retention(csv.DictReader(f),key,meta['uncertainty_V'])
    report['results']['first_crank']='characterization only'
    limits(meta['measured_bounds'])
    return dict(report,status='MANUAL REVIEW REQUIRED',unit=meta['unit'])
if __name__=='__main__':
    try:report=inspect(Path(sys.argv[1]))
    except (OSError,ValueError,TypeError,KeyError,csv.Error) as e:
        report=dict(status='REJECT',reason=str(e),automatic_release=False)
    print(json.dumps(report,indent=2))
    sys.exit(0 if report['status']=='MANUAL REVIEW REQUIRED' else 1)

"""Read-only review of measured evidence. This tool never authorizes release."""
from decimal import Decimal, InvalidOperation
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
def D(x):
    try:y=Decimal(str(x))
    except InvalidOperation:raise ValueError('bad decimal')
    check(y.is_finite(),'nonfinite decimal')
    return y

def retention(rows,mode,err):
    finite(err)
    check(0<D(err)<D(".1"),'missing uncertainty or range')
    charge,duration=(2,10) if mode=='first' else (300,1800)
    cursor=-charge-D(".01")
    err=D(err)
    worst=10
    count=0
    for r in rows:
        a,b,vmin,vmax,bmin,bmax=map(D,(r[k] for k in ('start_s','end_s','vin_min_V','vin_max_V','backup_min_V','backup_max_V')))
        fine=mode=="first" or (a<1 and b>-1) or a< -charge+D(".01")
        check(cursor==a and b>a and b-a<=(D(".01") if fine else 1),'trace gap or excessive interval')
        check(D("-.1")<=vmin<=vmax<=D("3.6")-err and D("-.1")<=bmin<=bmax<=D("4.3")-err,'voltage extrema')
        if count==0:
            check(b==-charge and vmax+err<=D(".10") and bmax+err<=D(".10"),'not discharged at start')
            cursor=b
            count+=1
            continue
        if a>=0:
            check((a==0 and vmax+err<=D("3.465") and vmin+err<=D(".1")) or vmax+err<=D(".1"),'input still present')
            worst=min(worst,bmin-err)
        else:
            check(b<=0 and (vmin-err>=D("3.15") or (a==-charge and vmax-err>=D("3.15"))) and vmax+err<=D("3.465"),'charge voltage or unsplit transition')
        count+=1
        cursor=b
    check(duration==cursor and count>0,'incomplete interval')
    if mode=='retained':check(worst>=2,f'below 2 V at {worst:.5f} V with uncertainty')
    return float(round(worst,6))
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
                    ('c206_settle_ms',.001,420),('bulk_at_write_mA',.001,5),
                    ('time_uncertainty_ms',.000001,1),('dwell_ms',20,420),
                    ('bleed_upper_mA',.001,3.496),('leak_upper_mA',.000001,.5),
                    ('charge_upper_mA',0,.5),('branch_error_mA',.000001,.5),
                    ('sense_run_margin_mV',.001,500),('sense_release_margin_mV',.001,500),
                    ('sd_peak_mA',.001,180),('esp_ble_peak_mA',.001,360),
                    ('F1_combined_peak_A',.001,1.8),('display_recovery_s',.001,float('inf'))]:
        finite(m[k]);check(lo<=m[k]<=hi,k)
    for stem,unit in [('oil_board','V'),('remote','V'),('usb','ohm')]:
        check(m[f'{stem}_min_{unit}']<=m[f'{stem}_max_{unit}'],'inverted extrema')
    check(m['reset_delay_min_ms']<=m['reset_delay_max_ms'],'reset delay extrema')
    u=D(m['time_uncertainty_ms'])
    check(D(m['reset_delay_min_ms'])-u>=180 and D(m['reset_delay_max_ms'])+u<=420,'reset delay uncertainty')
    end=D(m['c206_settle_ms'])+u
    check(end<D(m['reset_delay_min_ms'])-u,'C206 still charging at reset release')
    check(end<180,'unit ordering only, misses 180 ms design guard')
    check(sum(D(m[key]) for key in ('bleed_upper_mA','leak_upper_mA','charge_upper_mA','branch_error_mA'))<=D(m['bulk_at_write_mA']),'branch bound lacks allocation')
    a,b,c=[D(m[k]) for k in ('main_fuse_A','screen_peak_A','F1_combined_peak_A')]
    check(max(a,b)<=c<=a+b,'inconsistent F1 branch peaks')
    check(D(m['dwell_ms'])<=D(m['c206_settle_ms']),'invalid settling dwell')
    check(D(m['visible_Hz'])<=D(m['rs485_wire_Hz']),'more visible changes than batches')
    finite(m['presentation_latency_ms'])
    check(m['presentation_latency_ms']>0,'presentation_latency_ms')
    finite(m['combined_drain_upper_uA'])
    check(m['combined_drain_upper_uA']>0 and m['sensor_load_mA']>0,'missing load')
    check(type(m['crank_resets']) is int,'crank reset count')
def aligned(paths,m,meta):
    def rows(name):
        with paths[name].open() as f:
            data=list(csv.DictReader(f))
        check(len(data)>=2 and all(D(a['t_us'])<D(b['t_us']) for a,b in zip(data,data[1:])),name+' timestamps')
        return data
    def same(k,x):
        check(D(m[k])==x,'unreconciled '+k)
    bulk=rows('reset_and_bulk')
    # Times relative to the rising SENSE crossing. Include every observed
    # maximum through first write, no last-point-only settling decision.
    tick=D(m['time_uncertainty_ms'])
    end=D(m['c206_settle_ms'])
    dwell=D(m['dwell_ms'])
    start=end-dwell
    check(start>=0 and D(bulk[0]['t_us'])<=0,'incomplete settling capture')
    first_write=None
    last=None
    for r in bulk:
        t=D(r['t_us'])/1000
        if last is not None:check(t-last<=1,'bulk capture gap')
        last=t
        check(r['sd'] in ('0','1') and r['write'] in ('0','1'),'logic state')
        if r['sd']=='1':check(t-tick>end+tick,'early SD enable')
        if r['write']=='1':
            check(r['sd']=='1','write with SD off')
            if first_write is None:first_write=t
        if t>=start:
            b,l,c,u=(D(r[k]) for k in ('bleed_mA','leak_mA','residual_mA','error_mA'))
            check(min(b,l,c)>=0 and u>0 and b<=D(m['bleed_upper_mA']) and l<=D(m['leak_upper_mA'])
                  and c<=D(m['charge_upper_mA']) and u<=D(m['branch_error_mA'])
                  and abs(D(r['total_mA'])-b-l-c)<=u and D(r['total_mA'])+u<=D(m['bulk_at_write_mA']),
                  'bulk residual, uncertainty or renewed charging')
    check(first_write is not None and first_write>D(m['reset_delay_min_ms']) and
          any(D(r['t_us'])==start*1000 for r in bulk),'missing dwell or first write')
    amps=[]
    for r in rows('branch_currents'):
        a,b,ea,eb=map(D,[r[k] for k in ('main_A','screen_A','main_error_A','screen_error_A')])
        check(min(a,b)>=0 and min(ea,eb)>0,'current polarity or uncertainty')
        amps.append((a+ea,b+eb,a+b+ea+eb))
    for k,x in zip(('main_fuse_A','screen_peak_A','F1_combined_peak_A'),zip(*amps)):same(k,max(x))
    oil=[]
    for r in rows('loom'):
        b,v,d,g,u,i,ei=[D(r[k]) for k in ('board_V','remote_V','supply_mV','return_mV','error_mV','load_mA','load_error_mA')]
        check(min(u,i,ei)>0 and min(d,g)>=0 and abs((b-v)*1000-d-g)<=4*u,'inconsistent simultaneous loom readings')
        oil.append((b-u/1000,b+u/1000,v-u/1000,v+u/1000,max(d+g,(b-v)*1000)+2*u,i+ei))
    for k,x in zip(('oil_board_min_V','oil_board_max_V','remote_min_V','remote_max_V','harness_drop_mV','sensor_load_mA'),zip(*oil)):
        same(k,min(x) if '_min_' in k else max(x))
    t0,t1=map(D,meta['window_us'])
    check(t1-t0>=60000000,'short camera window')
    batch={}
    for row in rows('display_wire'):
        key=row['id']
        src,t,v=map(D,(row['source_us'],row['t_us'],row['pressure']))
        check(key and key not in batch and src<=t,'duplicate batch or source time')
        batch[key]=(src,t,v)
    visible=[]
    last=None
    used=set()
    for row in rows('presentation'):
        t=D(row['t_us'])
        key=row['id']
        src,wire,value=batch[key]
        check(wire<=t and value==D(row['pressure']),'camera does not match batch')
        if last is not None:check(wire>=last[0],'screen regression')
        if (last is None or value!=last[1]) and key not in used and t0<=wire<=t<t1:
            visible.append((t,t-src))
        used.add(key)
        last=wire,value
    count=sum(t0<=x[1]<t1 for x in batch.values())
    check(visible,'no visible changes')
    for k,n in [('rs485_wire_Hz',count),('visible_Hz',len(visible))]:
        check(D(m[k])*(t1-t0)<=n*1000000 and n*1000000-D(m[k])*(t1-t0)<(t1-t0)/1000,'unreconciled '+k)
    latency=sorted(v[1] for v in visible)
    same('presentation_latency_ms',latency[-1]/1000)
    times=[t0]+[v[0] for v in visible]+[t1]
    return dict(batches=count,changes=len(visible),missed=count-len(visible),
                max_gap_us=float(max(b-a for a,b in zip(times,times[1:]))),
                latency_us=[float(latency[i]) for i in (len(latency)//2,len(latency)*95//100,-1)])

required='instruments station power_cycle first retained cold_recovery repeated_crank leakage canalyzer scope_power scope_spi tdr_both_usb power_cuts thermal phone lcd display_wire presentation branch_currents reset_and_bulk restart_timeline antenna_current loom pressure imu pps reference camera assembly reviewer'.split()
def inspect(folder):
    f=folder/'run.json'
    report={'automatic_release':False,'source':'operator input required','results':{}}
    if not f.is_file():return dict(report,status='BLOCKED',reason='no per-unit run.json')
    meta=json.loads(f.read_text())
    check(meta.get('kind')=='physical','synthetic input')
    for key in ('serial','lot','run_id','reviewer_id','unit','harness','operator','calibration_crc','media','environment','logger_board','backup_part','decoder','instrument_record'):
        check(isinstance(meta.get(key),str) and meta[key].strip() and not meta[key].startswith('<'),key+' missing')
    check(meta['display_sku']=='28141','wrong display SKU')
    check(meta['logger_board']=='B3-E9' and meta['backup_part']=='FMR0H104ZF','wrong board or backup part')
    for key,file in [('logger_sha','cca_telemetry.ino.bin'),('display_sha','dash.ino.bin')]:
        check(meta[key]==digest(root/'checks/images'/file),'wrong image '+key)
    check(meta['board_sha']==digest(root/'cad/GR86_Rev1.kicad_pcb'),'wrong board hash')
    date=datetime.date.fromisoformat(meta['utc_date'])
    check(date<=datetime.datetime.now(datetime.timezone.utc).date(),'future date')
    paths={}
    for k in required:
        d=meta['artifacts'][k]
        p=(folder/d['file']).resolve()
        check(p.is_relative_to(folder.resolve()) and p.is_file() and p.stat().st_size>0 and digest(p)==d['sha256'],k+' raw artifact')
        check(p not in paths.values(),'duplicate evidence file')
        paths[k]=p
    check(meta['instrument_record']==meta['artifacts']['instruments']['file'],'instrument record')
    check(re.fullmatch(r'(?:[A-F0-9]{2}:){5}[A-F0-9]{2}',meta['unit']) and re.fullmatch('[0-9A-F]{8}',meta['calibration_crc']),'MAC or CRC')
    check(0<D(meta['time_error_us'])<=1000,'time uncertainty')
    check(meta['reviewer_id']!=meta['operator'],'independent reviewer')
    for k in ('branch_currents','loom','display_wire','presentation','first','retained','reset_and_bulk'):
        check(meta['channels'][k].strip(),'missing channel')
    station=json.loads(paths['station'].read_text())
    check(station['mode']=='fixture' and station['verdict']=='electrical sweep only' and station['outputs_off'] is True and
          station['unit']==meta['unit'] and station['crc']==meta['calibration_crc'] and
          station['equipment']['firmware_sha256']==meta['logger_sha'] and station['equipment']['profile']==7 and
          station['power_trace']==meta['artifacts']['power_cycle']['file'] and
          all(re.fullmatch('[A-F0-9]{16}',station[k]) and int(station[k],16) for k in ('before_boot','after_boot')) and
          station['before_boot']!=station['after_boot'],'station identity or retention')
    for key in ('first','retained'):
        with paths[key].open() as f:
            report['results'][key+'_lower_V']=retention(csv.DictReader(f),key,meta['uncertainty_V'])
    report['results']['first_crank']='characterization only'
    limits(meta['measured_bounds'])
    report['results']['display']=aligned(paths,meta['measured_bounds'],meta)
    return dict(report,status='MANUAL REVIEW REQUIRED',unit=meta['unit'])
if __name__=='__main__':
    try:report=inspect(Path(sys.argv[1]))
    except (OSError,ValueError,TypeError,KeyError,csv.Error) as e:
        report=dict(status='REJECT',reason=str(e),automatic_release=False)
    print(json.dumps(report,indent=2))
    sys.exit(0 if report['status']=='MANUAL REVIEW REQUIRED' else 1)

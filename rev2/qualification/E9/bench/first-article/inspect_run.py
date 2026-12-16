"""Read-only review of measured evidence. This tool never authorizes release."""
from decimal import Decimal, InvalidOperation
import csv,datetime,hashlib,json,math,re,sys
from pathlib import Path
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'station'))
sys.path.insert(0,str(root/'bench'))
from strict_records import loads,records
import acquisitions
import utc_time as utc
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
                    ('u121_total_peak_A',.001,.93),('main_fuse_A',.001,.8),('screen_peak_A',.001,.90),('c206_case_upper_C',-55,105),
                    ('u151_efficiency',.8,1),('u1401_efficiency',.8,1),('enclosure_ambient_C',-40,60),
                    ('thermal_resistance_C_per_W',.01,43.4),('usb_min_ohm',81,99),
                    ('usb_max_ohm',81,99),('ratio_error',0,.006),('installed_error_psi',0,150),
                    ('installed_limit_psi',.001,150),('max_visible_gap_ms',.001,250),
                    ('reset_delay_min_ms',180,420),('reset_delay_max_ms',180,420),
                    ('c206_settle_ms',.001,420),('bulk_at_write_mA',.001,5),
                    ('time_uncertainty_ms',.000001,1),('dwell_ms',20,420),
                    ('bleed_upper_mA',.001,3.496),('leak_upper_mA',.000001,.5),
                    ('charge_upper_mA',0,.5),('branch_error_mA',.000001,.5),
                    ('sense_run_margin_mV',.001,500),('sense_release_margin_mV',.001,500),
                    ('sd_peak_mA',.001,180),('esp_ble_peak_mA',.001,240),
                    ('F1_combined_peak_A',.001,1.8),('display_recovery_s',.001,float('inf'))]:
        finite(m[k]);check(lo<=m[k]<=hi,k)
    for stem,unit in [('oil_board','V'),('remote','V'),('usb','ohm')]:
        check(m[f'{stem}_min_{unit}']<=m[f'{stem}_max_{unit}'],'inverted extrema')
    check(m['installed_error_psi']<=m['installed_limit_psi'],'installed accuracy')
    check(m['reset_delay_min_ms']<=m['reset_delay_max_ms'],'reset delay extrema')
    u=D(m['time_uncertainty_ms'])
    check(D(m['reset_delay_min_ms'])-2*u>=180 and D(m['reset_delay_max_ms'])+2*u<=420,'reset delay uncertainty')
    end=D(m['c206_settle_ms'])+u
    check(end<D(m['reset_delay_min_ms'])-u,'C206 still charging at reset release')
    check(end<180,'unit ordering only, misses 180 ms design guard')
    check(sum(D(m[key]) for key in ('bleed_upper_mA','leak_upper_mA','charge_upper_mA','branch_error_mA'))<=D(m['bulk_at_write_mA']),'branch bound lacks allocation')
    a,b,c=[D(m[k]) for k in ('main_fuse_A','screen_peak_A','F1_combined_peak_A')]
    check(max(a,b)<=c<=a+b,'inconsistent F1 branch peaks')
    check(D(m['dwell_ms'])<=D(m['c206_settle_ms']),'invalid settling dwell')
    check(D(m['visible_Hz'])<=D(m['rs485_wire_Hz']),'more visible changes than batches')
    finite(m['presentation_latency_ms'])
    check(0<m['presentation_latency_ms']<=250,'presentation_latency_ms')
    finite(m['combined_drain_upper_uA'])
    check(m['combined_drain_upper_uA']>0 and m['sensor_load_mA']>0,'missing load')
    check(type(m['crank_resets']) is int,'crank reset count')
def aligned(paths,m,meta):
    def rows(name):
        with paths[name].open() as f:
            data=list(records(f))
        check(len(data)>=2 and all(D(a['t_us'])<D(b['t_us']) for a,b in zip(data,data[1:])),name+' timestamps')
        return data
    def same(k,x):
        check(D(m[k])==x,'unreconciled '+k)
    from input_path import d101_ok
    # Every transition is timestamped. Sustain power beyond BOTH the first
    # verified data sync and radio service. Never time startup to trace end.
    from itertools import groupby
    tick=D(m['time_uncertainty_ms'])
    check(tick*1000>=D(meta['time_error_us']),'timestamp bound')
    dwell=D(m['dwell_ms'])
    recovery=rows('ble_events')
    check([r['cycle'] for r in recovery]==meta['cycle_ids'],'missing BLE cycle')
    ble=[]
    delays=[]
    startup=[]
    kinds=set()
    settles=[]
    maxima=[]
    cycles=[]
    histories=loads(paths['attempts'].read_text())
    check(set(histories)==set(meta['cycle_ids']),'missing worker history')
    from sd_start import verify_cycle
    startup_uart=loads(paths['startup_uart'].read_bytes())
    check(set(startup_uart)==set(meta['cycle_ids']),'SD UART cycle coverage')
    station=loads(paths['station'].read_bytes())
    seen={station['before_boot'],station['after_boot'],meta['installed_boot']}
    previous_end=None
    for key,group in groupby(rows('reset_and_bulk'),lambda r:r['cycle']):
        check(key.strip() and key not in cycles,'repeated cycle')
        cycles.append(key)
        edge={}
        contacts=[]
        lost_at=None
        aborted=[]
        prev=None
        last=None
        stable=None
        for r in group:
            t=D(r['t_us'])/1000
            signals='ignition gate input_good sense reset_n worker detect sd io_seen card_ready write recording_ready'.split()
            if prev is None:kind=r['kind']
            check(kind in ('cold','restored') and kind==r['kind'],'cycle type')
            kinds.add(kind)
            check((r['input_good']=='1')==(D(r['F1_lower_V'])>=12 and r['ignition']=='1'),'F1 threshold')
            check(all(r[k] in ('0','1') for k in signals),'logic state')
            if r['input_good']=='1' or r['gate']=='1':
                # Include independent voltage uncertainty in each bound.
                f1=D(r['F1_lower_V'])
                drop=D(r['D101_upper_V'])
                check(d101_ok(f1,drop,prev is not None and prev['gate']=='1',r['sense']=='1'),
                      'unsupported cold path drop')
                if r['sense']=='1':
                    check(D(r['U121_lower_V'])>=8 and D(r['U121_lower_V'])<=f1,'local input floor')
            if prev is None:
                check(previous_end is None or t-previous_end>2*tick,'ambiguous cycle boundary')
                check(all(r[k]=='0' for k in signals if k!='detect'),'missing initial state')
            else:
                check(t-last<=1,'bulk capture gap')
            if r['detect']=='1' and (not prev or prev['detect']=='0'):
                contacts.append([t,None])
            if prev and prev['detect']=='1' and r['detect']=='0':
                contacts[-1][1]=t
                if prev['sd']=='1':
                    check(lost_at is None,'repeated powered contact loss')
                    lost_at=t
            # Preserve a failed powered attempt. The trace must show the
            # actual off edge and the restart guard before the next try.
            if prev and prev['sd']=='1' and r['sd']=='0':
                check('recording_ready' not in edge and
                      all(r[k]=='0' for k in ('io_seen','card_ready','write','recording_ready')),
                      'inconsistent SD abort')
                aborted.append((dict(edge),t,lost_at))
                lost_at=None
                for k in ('sd','io_seen','card_ready','write'):edge.pop(k,None)
            for k in signals:
                if r[k]=='1' and (not prev or prev[k]=='0'):
                    check(k not in edge or k=='detect','repeated edge')
                    edge[k]=t
                if prev and r[k]=='0' and prev[k]=='1':
                    check(k=='detect' or
                          (k in ('sd','io_seen','write','card_ready') and aborted and aborted[-1][1]==t),
                          'early pulse or contact loss')
                    edge.pop(k,None)
            if 'gate' in edge:
                check('ignition' in edge and edge['gate']-edge['ignition']>=2*tick,'gate before ignition')
            if 'sense' in edge:
                check('gate' in edge and edge['sense']-edge['gate']>=2*tick,'missing gate or sense history')
            if 'reset_n' in edge:
                check('sense' in edge and edge['reset_n']-edge['sense']-2*tick>=180 and
                      edge['reset_n']-edge['sense']+2*tick<=420,'reset release')
            if 'worker' in edge:
                check('reset_n' in edge and edge['worker']-edge['reset_n']>=2*tick,'worker before reset')
            if 'sd' in edge and edge['sd']==t:
                check('worker' in edge and 'detect' in edge and
                      edge['sd']-max(edge['detect'],edge['worker']+600)-2*tick>=30,'early SD enable')
            if 'write' in edge:
                check('sd' in edge and edge['write']-edge['sd']-2*tick>=20,'early first write')
            if lost_at is not None:
                check(t-lost_at+2*tick<=5 and not {'io_seen','card_ready','write','recording_ready'} & edge.keys(),
                      'powered contact loss or later I/O')
            if 'card_ready' in edge:
                check('sd' in edge and edge['card_ready']-edge['sd']-2*tick>=20,'early card ready')
            if 'io_seen' in edge:
                check('sd' in edge and edge['io_seen']-edge['sd']-2*tick>=20,'early SD traffic')
            if 'write' in edge:
                check('card_ready' in edge and edge['write']-edge['card_ready']>=2*tick,'write before card')
            if 'recording_ready' in edge:
                check('write' in edge and edge['recording_ready']-edge['write']>=2*tick,'sync before write')
            b,l,c,u,total=(D(r[k]) for k in ('bleed_mA','leak_mA','residual_mA','error_mA','total_mA'))
            check(min(b,l,c,total)>=0 and u>0 and abs(total-b-l-c)<=u,'bulk residual')
            ok=(b<=D(m['bleed_upper_mA']) and l<=D(m['leak_upper_mA']) and
                c<=D(m['charge_upper_mA']) and u<=D(m['branch_error_mA']) and total+u<=5)
            if 'sense' in edge:
                if not ok:
                    check(stable is None or t-stable<dwell,'renewed charging')
                    stable=None
                else:
                    if stable is None:stable=t
                    if t-stable>=dwell:
                        maxima.append((b,l,c,u,total+u))
            prev,last=r,t
        check(set(edge)==set(signals) and stable is not None and lost_at is None,'missing edge or write')
        synced=edge['recording_ready']
        check(edge['input_good']+2*tick<synced,'missing input crossing')
        startup.append((synced-edge['input_good']+2*tick)/1000)
        check(startup[-1]<=5,'late recording')
        radio=recovery[len(ble)]
        linked=D(radio['t_us'])/1000
        check(radio['cycle']==key and radio['automatic']=='1'
              and linked>max(edge['reset_n'],edge['input_good'])+2*tick
              and linked-edge['input_good']+2*tick<=5000,'late or unsupported BLE recovery')
        check(last>=max(synced,linked)+2*tick,'missing powered BLE or sync coverage')
        previous_end=last
        ble.append((linked-edge['input_good']+2*tick)/1000)
        delays.append(edge['reset_n']-edge['sense'])
        settles.append(stable-edge['sense']+dwell+2*tick)
        check(settles[-1]+2*tick<min(180,delays[-1]),'late bulk settling')
        # Cross-check absolute common-clock stamps. A retry never gets a
        # fresh five seconds. Failed attempts stay present with null suffixes.
        history=histories[key]
        check(0<len(history)<=8,'attempt capture lost')
        prior=edge['worker']+600+2*tick
        retry=dict(slower=0,seated=0,ceiling=20000,interrupted=0,errno=None)
        seated_retry=False
        mounted_retry=False
        failures=iter(aborted)
        for i,a in enumerate(history,1):
            check(type(a['attempt']) is type(a['lost']) is int and a['attempt']==i and a['lost']==0 and D(a['worker'])==edge['worker']*1000,'worker history')
            stages=['detect','enable','access','mount','write','sync']
            check(set(a)-{'abort','media_error'}=={'attempt','lost','worker',*stages},'worker stamp fields')
            times=[D(a[k])/1000 if a[k] is not None else None for k in stages]
            present=[x for x in times if x is not None]
            check(present and present==times[:len(present)] and all(b>=a for a,b in zip(present,present[1:])),
                  'stale attempt')
            check(present[0]>=prior,'worker guard or early retry')
            if len(present) not in (4,5):
                check(a.get('media_error') is None,'unexpected media error')
            if len(present)>1:check(present[1]-present[0]-2*tick>=30,'attempt seating')
            if len(present)>2:check(present[2]-present[1]-2*tick>=20,'attempt access')
            closed=[(start,end) for start,end in contacts if start<=present[0]+2*tick and
                    (end is None or end>=present[-1]+2*tick)]
            check(len(closed)==1,'worker contact history')
            closure,opening=closed[0]
            if len(present)<3:
                retry['interrupted']+=1
            else:
                retry['ceiling']=10000 if seated_retry else 20000
                retry['slower']+=int(seated_retry)
            if i<len(history):
                check(len(present)<6 and D(a['abort'])/1000>=present[-1],'stale retry')
                abort=D(a['abort'])/1000
                if len(present)==1:
                    check(opening is not None and abs(abort-opening)<=2*tick,
                          'interrupted contact history')
                    prior=max(abort,opening)
                    seated_retry=False
                    continue
                else:
                    failed,off,loss=next(failures,({},None,None))
                    check(off is not None and abs(off-abort)<=2*tick and
                          all((k in failed)==(len(present)>j) and
                              (k not in failed or abs(failed[k]-present[j])<=2*tick)
                              for k,j in [('sd',1),('card_ready',3),('write',4)]),
                          'unmatched failed SD pulse')
                # A new detect must follow the measured off edge even when
                # the entered abort stamp is slightly earlier within tolerance.
                prior=max(off,abort)+150+2*tick
                if len(present)==2:
                    check(loss is not None and opening==loss and 'io_seen' not in failed and
                          loss-max(failed['sd'],present[1])>=2*tick and
                          off-loss>=2*tick and off-loss+2*tick<=5,
                          'pre-access opening, response or I/O')
                    seated_retry=False
                else:
                    check(loss is None and (opening is None or opening>=off+2*tick)
                          and off>=present[-1]+2*tick,'failed mount contact or shutdown')
                    io=failed.get('io_seen')
                    check(io is not None and io+2*tick>=present[2] and
                          (len(present)<4 or io<=present[3]+2*tick),'failed mount bus activity')
                    next_detect=D(history[i]['detect'])/1000
                    removed=opening is not None and opening<next_detect
                    if len(present)==3:
                        # SD_MMC.begin failed. The normal clock can get one
                        # slower retry. Failure at the slower clock reaches
                        # the removal loop with fd=-1 and cleared errno.
                        if seated_retry:
                            check(removed,'second mount failure needs removal')
                            prior=max(prior,opening+150+2*tick)
                        seated_retry=not removed
                    else:
                        # Only a mounted file operation can claim the separate
                        # 500 ms timeout/busy recovery. UART retains last_errno.
                        cause=a.get('media_error')
                        check(isinstance(cause,str) and re.fullmatch('E[A-Z0-9]+',cause),
                              'missing media error')
                        recoverable=not mounted_retry and cause in ('ETIMEDOUT','EAGAIN')
                        if not removed:
                            check(recoverable,'unauthorized seated media retry')
                            prior=max(off,abort)+500+2*tick
                            retry['seated']+=1
                            retry['errno']=cause
                            mounted_retry=seated_retry=True
                        elif not recoverable:
                            prior=max(prior,opening+150+2*tick)
                    if removed:
                        seated_retry=mounted_retry=False
            else:
                check(opening is None and next(failures,None) is None,'worker contact history or missing attempt')
                check(len(present)==6 and a.get('abort') is None and all(
                    abs(edge[k]-present[j])<=2*tick for k,j in
                    [('sd',1),('card_ready',3),('write',4),('recording_ready',5)]),'stale retry stamps')
                check(present[2]-2*tick<=edge['io_seen']<=present[3]+2*tick,'SD access or missing bus activity')
                check(max(present[5],synced)-edge['input_good']+2*tick<=5000,'late recording')
        projected,console_end=verify_cycle(startup_uart[key],meta,key,history,
            {k:t*1000 for k,t in edge.items()},tick*1000,seen,retry)
        check(last*1000>=projected+2*tick*1000,'missing power coverage of UART sync')
        previous_end=max(previous_end,console_end/1000)
        startup[-1]=(projected-edge['input_good']*1000+2*tick*1000)/1000000
    check(len(cycles)>=2 and cycles==meta['cycle_ids'],'cycle coverage')
    check(kinds=={'cold','restored'},'missing cold or restored cycle')
    same('sd_s',max(startup))
    same('ble_s',max(ble))
    same('reset_delay_min_ms',min(delays))
    same('reset_delay_max_ms',max(delays))
    same('c206_settle_ms',max(settles))
    check(maxima,'missing settled capture')
    for k,v in zip(('bleed_upper_mA','leak_upper_mA','charge_upper_mA','branch_error_mA'),zip(*maxima)):
        same(k,max(v))
    same('bulk_at_write_mA',sum(D(m[k]) for k in ('bleed_upper_mA','leak_upper_mA','charge_upper_mA','branch_error_mA')))
    check(max(v[-1] for v in maxima)<=D(m['bulk_at_write_mA']),'branch error')
    amps=[]
    for r in rows('branch_currents'):
        a,b,ea,eb=map(D,[r[k] for k in ('main_A','screen_A','main_error_A','screen_error_A')])
        check(min(a,b)>=0 and min(ea,eb)>0,'current polarity or uncertainty')
        amps.append((a+ea,b+eb,a+b+ea+eb))
    for k,x in zip(('main_fuse_A','screen_peak_A','F1_combined_peak_A'),zip(*amps)):same(k,max(x))
    # Synchronized, calibrated peak envelopes including bandwidth and
    # uncertainty. All of the loads must be present in the stress captures.
    peaks=[]
    config=loads(paths['instruments'].read_text())['power']
    probe=config['probe']
    date=datetime.date.fromisoformat(meta['utc_date'])
    check(probe.strip() and config['certificate'].strip() and
          datetime.date.fromisoformat(config['cal'])<=date<datetime.date.fromisoformat(config['due']) and
          D(config['bandwidth_Hz'])>=D(config['required_Hz'])>0 and
          D(config['sample_Hz'])>=2*D(config['bandwidth_Hz']) and
          config['clock']==meta['channels']['power_peaks'],'probe calibration or bandwidth')
    windows=rows('sd_activity')
    required_phases={'boot','mount','write','sync','retry','reconnect','droop','steady'}
    check(len(windows)==8 and {w['phase'] for w in windows}==required_phases,'missing load case')
    check(windows[0]['phase']=='boot','missing boot ramp')
    u=2*D(meta['time_error_us'])
    zero=rows('probe_zero')
    check(len(zero)==2 and D(zero[0]['t_us'])+u<=D(windows[0]['t_us']) and
          D(zero[1]['t_us'])-u>=D(windows[-1]['end_us']),'probe zero timing')
    allowance=0
    for r in zero:
        check(r['probe']==probe and r['clock']==config['clock'] and r['clipped']=='0' and
              r.get('offset_mA') and r.get('offset_u'),'probe zero evidence')
        offset,bound=abs(D(r['offset_mA'])),D(r['offset_u'])
        check(offset<=bound and 0<D(config['floor_mA'])<=bound and
              offset+bound<D(config['range_mA']),'probe zero or drift')
        allowance=max(allowance,offset+bound)
    groups={w['phase']:[] for w in windows}
    for r in rows('power_peaks'):
        check(r['phase'] in groups,'unknown phase')
        groups[r['phase']].append(r)
        check(r['probe']==probe and r['clock']==config['clock'] and r['clipped']=='0','probe, clock or clipping')
        check(0<D(r['sd_u']) and abs(D(r['sd_mA']))+D(r['sd_u'])<D(config['range_mA']) and
              D(r['sd_u'])>=D(config['floor_mA'])>0,'probe range or uncertainty')
        check(D(r['sd_u'])>=allowance,'probe zero uncertainty not budgeted')
        levels=[D(r[k]) for k in ('esp_mA','sd_mA','u121_mA','c206_C','tj_C')]
        errors=[D(r[k]) for k in ('esp_u','sd_u','u121_u','c206_u','tj_u')]
        check(min(errors)>0 and (levels[1]>=0 or r['phase']=='boot') and levels[0]>errors[0] and levels[2]>errors[2],'power uncertainty')
        check(r['rf_dBm']=='0' and r['media']==meta['media'] and r['load']=='CAN+BLE+SD+display',
              'power profile')
        check(D(r['v3_floor_V'])>=D('3.28') and D(r['v3_peak_V'])<=D('3.46') and
              D(r['v3_floor_V'])<=D(r['v3_peak_V']) and D(r['v3_ripple_mV'])<=30 and D(r['v3_ripple_mV'])>=0,'3V3 envelope')
        # Use the same isolated-state test throughout the ramp. A small
        # reading inside the error band is compatible with a real open switch.
        boot=r['phase']=='boot'
        if boot:
            check(r.get('sd_enabled')=='0' and r.get('sd_traffic')=='0' and
                  abs(levels[1])<=errors[1],'boot isolation or switch evidence')
        else:
            check(r.get('sd_enabled')=='1' and r.get('sd_traffic') in ('0','1'),
                  'unresolved load or switch evidence')
        bulk,charge=D(r['bulk_upper_mA']),D(r['charge_upper_mA'])
        check(bulk>=0 if boot else 0<bulk<=5,'write overlap')
        check(0<=charge<=bulk and (boot or charge<=D('.5')),'renewed charging during traffic')
        peaks.append([v+u for v,u in zip(levels,errors)])
    prior=None
    dt=D(1000000)/D(config['sample_Hz'])
    off_upper=[]
    active_lower=[]
    for w in windows:
        phase=w['phase']
        group=groups[phase]
        start,end,event=map(D,[w[k] for k in ('t_us','end_us','event_us')])
        check(w['media']==meta['media'] and w['clock']==config['clock'] and
              (prior is None or start>prior) and start+u<=event<=end-u,'activity alignment')
        prior=end
        check(len(group)>=3 and D(group[0]['t_us'])==start and D(group[-1]['t_us'])==end and
              all(D(b['t_us'])-D(a['t_us'])<=dt for a,b in zip(group,group[1:])),'power window coverage')
        if phase=='boot':
            off_upper.extend(abs(D(r['sd_mA']))+D(r['sd_u']) for r in group)
            check(w.get('enabled')=='0' and w.get('traffic')=='none' and w.get('bytes')=='0',
                  'boot isolation')
        else:
            # Resolve current throughout the possible event interval. The
            # sample period bounds coverage, not the allowed clock error.
            # Window coverage and sorted timestamps guarantee both brackets.
            left=max(i for i,r in enumerate(group) if D(r['t_us'])<=event-u)
            right=next(i for i,r in enumerate(group) if D(r['t_us'])>=event+u)
            # The bracket is a minimum. Keep every additional decoded
            # traffic sample in the same separation test, even outside it.
            active=[r for i,r in enumerate(group) if left<=i<=right or r['sd_traffic']=='1']
            active_lower.extend(D(r['sd_mA'])-D(r['sd_u']) for r in active)
            check(w['enabled']=='1' and w['traffic']=={'mount':'init','sync':'fsync','retry':'retry'}.get(phase,'write')
                  and int(w['bytes'])>0 and any(r['sd_traffic']=='1' for r in group[left:right+1])
                  and all(D(r['sd_mA'])>D(r['sd_u']) for r in active),
                  'unresolved load or SD activity')
    check(max(off_upper)<min(active_lower),'boot isolation overlaps resolved traffic')
    for k,values in zip(('esp_ble_peak_mA','sd_peak_mA','u121_total_peak_A','c206_case_upper_C','junction_upper_C'),zip(*peaks)):
        same(k,max(values)/(1000 if k.endswith('_A') else 1))
    oil=[]
    installed=[]
    electronic=[]
    conditions=set()
    plan=loads(paths['pressure_plan'].read_text())
    check(plan['serial']==meta['serial'] and plan['harness']==meta['harness'] and
          plan['approved_by']==meta['reviewer_id'] and plan['limit_psi']==m['installed_limit_psi'] and
          datetime.date.fromisoformat(plan['approved_on'])<=datetime.date.fromisoformat(meta['utc_date']),
          'installed target or plan identity')
    # Bind each measured row to one explicitly authorized Cartesian step.
    from itertools import product
    axes=[list(map(D,plan[k])) for k in ('loads_mA','temperatures_C','pressures_psi')]
    bands=list(map(D,plan['bands']))
    check(len(bands)==3 and all(0<b<=limit for b,limit in zip(bands,(2,2,2))),'plan bands')
    for axis,band in zip(axes,bands):
        check(len(axis)>=2 and all(b-a>2*band for a,b in zip(axis,axis[1:])),'ambiguous steps')
    check(axes[2][0]==0 and axes[2][-1]==150,'incomplete pressure span')
    steps={f'L{i}T{j}P{k}':(x,y,z) for (i,x),(j,y),(k,z) in product(*(enumerate(a) for a in axes))}
    check(plan['calibration_sha256']==meta['calibration_sha256'],'planned calibration')
    station=loads(paths['station'].read_text())
    def correct(raw,k):
        a,z,x,y=map(D,station['fits'][k])
        check(0<=raw<=D('5.25'),'raw ADC')
        return x+(raw-a)*(y-x)/(z-a)
    from pressure import read_pressure
    samples=rows('loom')
    publications=read_pressure(paths['pressure'],{D(r['t_us']) for r in samples},station,meta['installed_boot'])
    previous=None
    for r in samples:
        b,v,d,g,u,i,ei=[D(r[k]) for k in ('board_V','remote_V','supply_mV','return_mV','error_mV','load_mA','load_error_mA')]
        check(min(u,i,ei)>0 and min(d,g)>=0 and abs((b-v)*1000-d-g)<=4*u,'inconsistent simultaneous loom readings')
        bs,rs,adc,ref,ref_err,temp=map(D,[r[k] for k in
            ('board_sig_V','remote_sig_V','logger_ratio','reference_psi','reference_error_psi','temp_C')])
        err=u/1000
        check(0<bs<b and b>err and 0<rs<v and v>err and 0<=adc<=1 and
              abs((bs-rs)*1000-g)<=3*u and 0<=ref<=150 and ref_err>0,'loom signal or reference')
        # Compare digitization to board terminals and end-to-end indication
        # separately to a calibrated pressure reference at the sensor.
        electronic.append(max(abs(adc-(bs-err)/(b+err)),abs(adc-(bs+err)/(b-err))))
        acq=D(r['acquisition_us'])
        age=D(r['t_us'])-acq
        skew=2*D(meta['time_error_us'])
        check(skew<=age<=25000-skew and (previous is None or previous<acq),'stale pressure sample')
        previous=acq
        sig=correct(D(r['signal_adc_V']),'SIG')
        exc=correct(D(r['exc_adc_V']),'EXC')
        es,ee=(D(station['bounds'][k]) for k in ('SIG','EXC'))
        check(exc-ee>=D('4.845') and exc+ee<=D('5.25') and
              abs(sig/exc-adc)<=D('.000002') and (es+adc*ee)/(exc-ee)<=D('.006'),'fitted ADC or excitation')
        check(r['validity']=='1' and r['quality']=='0' and r['oil_flags']=='0'
              and D('.08')<=adc<=D('.92') and D('.08')<=sig/exc<=D('.92'),'invalid logger pressure')
        check(abs(sig-bs)<=es+err and abs(exc-b)<=ee+err,'ADC channels disagree with board terminals')
        unclamped=(adc-D('.1'))*D('187.5')
        psi=D(r['indicated_psi'])
        # Use the unfiltered GW1 for the transfer curve, then the actual
        # filtered GO1 for the installed indication. Do not invent missing IIR steps.
        group=publications[D(r['t_us'])]
        w=group['filter']
        raw_exc=D(w['reference_code'])/4000
        raw_sig=D(w['signal_code'])*raw_exc/32768
        check(group['inputs']['signal_us']==acq and
              abs(raw_sig-D(r['signal_adc_V']))<=D('.0000005') and
              abs(raw_exc-D(r['exc_adc_V']))<=D('.0000005'),'pressure acquisition or codes')
        check(abs(D(w['raw_psi'])-max(0,min(150,unclamped)))<=D('.001'),'instantaneous pressure')
        check(0<=psi<=150 and psi==D(group['psi'])
              and abs(D(r['unclamped_residual_psi'])-(unclamped-ref))<=D('.001'),'indication or residual')
        installed.append(abs(psi-ref)+ref_err)
        key=r['step_id']
        check(key in steps and key not in conditions and r['calibration_sha256']==meta['calibration_sha256'],
              'duplicate, unknown step or calibration')
        errors=(ei,D(r['temp_error_C']),ref_err)
        check(min(errors)>0 and all(abs(x-y)+u<=band for x,y,u,band in zip(
              (i,temp,ref),steps[key],errors,bands)),'step outside band')
        conditions.add(key)
        oil.append((b-u/1000,b+u/1000,v-u/1000,v+u/1000,max(d+g,(b-v)*1000)+2*u,i+ei))
    for k,x in zip(('oil_board_min_V','oil_board_max_V','remote_min_V','remote_max_V','harness_drop_mV','sensor_load_mA'),zip(*oil)):
        same(k,min(x) if '_min_' in k else max(x))
    check(conditions==steps.keys(),'loom plan coverage')
    from decimal import ROUND_CEILING
    same('ratio_error',max(electronic).quantize(D('.000001'),rounding=ROUND_CEILING))
    same('installed_error_psi',max(installed))
    wires=rows('display_wire')
    frames=rows('presentation')
    result=display_acceptance(wires,frames,m,meta)
    from rs485 import receiver_evidence
    result.update(receiver_evidence(wires,frames,rows('receiver'),rows('bus_turns'),rows('analyzer'),meta,m))
    from box_runs import assess
    return assess(paths,rows,meta,result)

def display_acceptance(wires,frames,m,meta,derive=False):
    def same(k,x):
        if derive:m[k]=str(x)
        check(D(m[k])==x,'unreconciled '+k)
    t0,t1=map(D,meta['window_us'])
    check(t1-t0>=60000000,'short camera window')
    check(meta['concurrent_load'] is True,'concurrent load')
    uncertainty=D(meta['time_error_us'])
    check(0<uncertainty<=1000,'display time uncertainty')
    batch={}
    recent={}
    last_src=previous_glyph=last_pa=last_time=None
    total=distinct=0
    wire_changes=[]
    for row in wires:
        key=row['id']
        src,t,pa=map(D,(row['source_us'],row['t_us'],row['pressure_Pa']))
        repeat=src==last_src
        check(row['validity']=='1' and row['quality']=='0','invalid pressure or quality')
        check((last_time is None or last_time<t) and t-src+2*uncertainty<=250000,'wire age or ordering')
        check(key.strip() and key not in batch and pa==int(pa) and 0<=pa<=round(150*6894.757293168) and
              src+2*uncertainty<=t and (last_src is None or src>last_src+2*uncertainty or (repeat and pa==last_pa)),'batch ID or source time')
        if t0<=t<t1:
            total+=1
            distinct+=int(not repeat)
        last_src,last_pa,last_time=src,pa,t
        glyph=format(int(pa)/6894.757,'.1f')
        check(repeat or glyph not in recent or src-recent[glyph]>250000+2*uncertainty,'ambiguous rendered stimulus')
        recent[glyph]=src
        if previous_glyph is not None and glyph!=previous_glyph and t0<=t<t1:
            wire_changes.append(t)
        previous_glyph=glyph
        batch[key]=(src,t,glyph)
    visible=[]
    last=None
    check(D(wires[0]['t_us'])<t0,'wire pre-roll')
    check(D(frames[0]['t_us'])<t0 and D(frames[-1]['t_us'])>=t1,'camera coverage or pre-roll')
    frame=last_frame_time=None
    for row in frames:
        t=D(row['t_us'])
        n=int(row['frame'])
        check(frame is None or (n==frame+1 and t>last_frame_time),'camera frame sequence')
        last_frame_time=t
        frame=n
        src,wire,glyph=batch[row['id']]
        check(wire+2*uncertainty<=t and glyph==row['glyph_psi'].strip(),'camera does not match batch')
        check(t-src+2*uncertainty<=250000,'stale camera sample')
        if last is not None:
            check(wire>=last[0],'screen regression')
            if glyph!=last[1] and t0<=wire<=t<t1:
                visible.append((t,t-src+2*uncertainty))
        last=wire,glyph
    count=len(wire_changes)
    check(visible,'no visible changes')
    from collections import Counter
    buckets=Counter((t-t0)//1000000 for t,_ in visible)
    check(all(buckets[sec]>=20 for sec in range(int((t1-t0)//1000000))),'sustained visible rate')
    wire_bins=Counter((t-t0)//1000000 for t in wire_changes)
    check(all(wire_bins[sec]>=20 for sec in range(int((t1-t0)//1000000))),'sustained wire rate')
    for k,n in [('rs485_wire_Hz',count),('visible_Hz',len(visible))]:
        check(n*1000000>=20*(t1-t0),'overall rate')
        if derive:m[k]=str(D(n)*1000000/(t1-t0))
        check(D(m[k])*(t1-t0)<=n*1000000 and n*1000000-D(m[k])*(t1-t0)<(t1-t0)/1000,'unreconciled '+k)
    latency=sorted(v[1] for v in visible)
    same('presentation_latency_ms',latency[-1]/1000)
    times=[t0]+[v[0] for v in visible]+[t1]
    same('max_visible_gap_ms',(max(b-a for a,b in zip(times,times[1:]))+2*uncertainty)/1000)
    check(latency[-1]<=250000 and D(m['max_visible_gap_ms'])<=250,'display delay')
    return dict(batches=total,acquisitions=distinct,wire_changes=count,repeats=total-distinct,changes=len(visible),missed=count-len(visible),
                max_gap_us=float(D(m['max_visible_gap_ms'])*1000),
                latency_us=[float(latency[i]) for i in (len(latency)//2,len(latency)*95//100,-1)])

required='display_runs trace_binary trace_wire trace_oil issued_analyzer issued_bus_turns issued_display_wire issued_presentation issued_camera issued_recovery startup_uart probe_zero analyzer lot_review receiving continuity rails qualification interface_review can_review interruption_review phase ble_events bus_turns configuration sd_activity attempts calibration_pre power_peaks calibration_readback record.csv instruments station power_cycle first retained cold_recovery repeated_crank leakage canalyzer scope_power scope_spi tdr_both_usb power_cuts thermal phone lcd display_wire receiver presentation branch_currents reset_and_bulk restart_timeline antenna_current loom pressure_plan pressure imu pps reference camera assembly reviewer'.split()
def population(meta):
    refs=meta['owner_refs'].split()
    check(refs==sorted(set(refs)) and 'U401' in refs and len(refs)<=3 and
          set(refs)<={'U401','R122','R123','C407'},'invalid owner split')
    return dict(owner_refs=meta['owner_refs'],factory_qty=str(367-len(refs)),
        factory_power='PROHIBITED - feedback incomplete' if set(refs)&{'R122','R123'} else 'requires approved procedure')

def artifact_paths(folder,meta,partial_run=False):
    check(not folder.is_symlink() and not (folder/'run.json').is_symlink(),'run link')
    items=meta['artifacts']
    check(set(items)<=set(required) if partial_run else set(items)==set(required),'evidence scope')
    paths={}
    seen=set()
    for k,obj in items.items():
        name=Path(obj['file'])
        why='partial evidence' if partial_run else k+' raw artifact'
        check(not name.is_absolute() and '..' not in name.parts and name.parts,why)
        p=folder
        for component in name.parts:
            p=p/component
            check(not p.is_symlink(),why)
        check(p.resolve().is_relative_to(folder.resolve()) and p.is_file() and p.stat().st_size>0
              and digest(p)==obj['sha256'],why)
        token=p.stat().st_dev,p.stat().st_ino
        check(token not in seen,'duplicate evidence file')
        seen.add(token)
        paths[k]=p
    return paths

def traveler_rows(folder,meta,station,template,partial_run=False):
    """Check the same record identity and instructions at every generation."""
    check(meta['inspection']=='E9.10' and meta['decoder']=='E9.9','inspection or decoder identity')
    record=folder/'record.csv'
    doc=meta['artifacts']['record.csv']
    check(doc['file']=='record.csv' and digest(record)==doc['sha256'],'traveler digest')
    with record.open() as f:
        reader=csv.DictReader(f,strict=True)
        check(reader.fieldnames==list(template[0]),'traveler schema')
        rows=list(reader)
    check(len(rows)==len(template),'traveler row count')
    check(meta['operator'].strip() and meta['instrument_record']==meta['artifacts']['instruments']['file'],
          'traveler operator or instrument record')
    expected={k:meta[k] for k in ('lot','serial','run_id','board_sha','logger_sha','display_sha')}
    expected.update(population(meta),parent_run=meta['parent_run'] or '',parent_sha256=meta['parent_sha256'] or '')
    details={k:meta[k] for k in ('unit','operator','utc_date','instrument_record')}
    details['installed_boot']=meta.get('installed_boot','')
    details.update(boot_before=station.get('before_boot',''),boot_after=station.get('after_boot',''))
    if not partial_run:
        check(station['serial']==meta['serial'] and station['unit']==meta['unit'] and
              station['date']==meta['utc_date'] and station['equipment']['firmware_sha256']==meta['logger_sha'] and
              all(re.fullmatch('[A-F0-9]{16}',station[k]) and int(station[k],16) for k in ('before_boot','after_boot')) and
              station['before_boot']!=station['after_boot'],'traveler station identity')
    else:
        # An unpowered stop may precede the MAC read or station test.
        for k,v in [('serial',meta['serial']),('unit',meta['unit']),('date',meta['utc_date'])]:
            check(k not in station or station[k]==v,'partial station identity')
    for r,base in zip(rows,template):
        check(None not in r and None not in r.values() and
              all(r[k]==base[k] for k in ('test_id','step','acceptance')) and
              all(r[k]==v for k,v in expected.items()) and
              all(r[k]==v or (partial_run and r[k]=='') for k,v in details.items()),
              'traveler identity, split or step')
    return rows

def partial(folder,meta):
    # Retain an unpowered failure even when a MAC cannot yet be read.
    check(meta['kind']=='physical' and meta['run_id']==folder.name and
          re.fullmatch('[A-Za-z0-9_-]+',folder.name),'partial identity')
    check(all(meta[k].strip() and not meta[k].startswith('<') for k in
          ('serial','lot','operator','instrument_record','reason')),'partial metadata')
    check(datetime.date.fromisoformat(meta['utc_date'])<=utc.now().date(),'partial date')
    check(meta['partial'] in ('FAIL','BLOCKED') and meta['instrument_record']==meta['artifacts']['instruments']['file'],
          'partial disposition')
    check({'record.csv','assembly','instruments'}<=meta['artifacts'].keys()<=set(required),'missing partial evidence')
    paths=artifact_paths(folder,meta,True)
    check(meta['artifacts']['record.csv']['file']=='record.csv','partial record')
    with Path(__file__).with_name('record.csv').open() as f:template=list(csv.DictReader(f))
    station=loads(paths['station'].read_text()) if 'station' in paths else {}
    rows=traveler_rows(folder,meta,station,template,partial_run=True)
    stopped=False
    unperformed=[]
    performed=[]
    # Form order groups ITP and ATP. Physical order completes ATP
    # before the lot qualification and independent unit dispositions.
    from dispositions import ORDER as order
    for r in sorted(rows,key=lambda row:order.index(row['test_id'])):
        step=r['test_id']
        if step=='A09':
            check(r['result']=='PENDING' and not any(r[k] for k in
                  ('sign_date','reviewer','acquisition_id','captured_utc','recorder','measured')),
                  'independent disposition required separately')
        if step=='I07':
            check(r['first_pass'] in ('','no'),'partial first-pass claim')
        if step==meta['stop_step']:
            check(step!='A09' and r['result']==meta['partial'],'partial stop')
            stopped=True
        elif not stopped and r['result']=='PASS':pass
        else:
            check(r['result'] in ('BLOCKED','PENDING','UNPERFORMED') and not r['measured'].strip(),'unperformed step')
            unperformed.append(step)
            continue
        check(r['scope'].strip() and (r['result']=='BLOCKED' or r['measured'].strip()) and
              r['evidence'].strip() and all(k in meta['artifacts'] and k!='record.csv' for k in r['evidence'].split()),'partial observation')
        if r['result']=='BLOCKED':unperformed.append(step)
        else:performed.append(step)
    check(stopped,'missing stop step')
    return dict(last_completed=performed[-1] if performed else None,unperformed=unperformed)

def full_traveler(folder,meta,station,template,*,retest_date=None):
    rows=traveler_rows(folder,meta,station,template)
    # Failures remain part of the history. Do not require an old run to
    # pass today's measurements, or silently drop its identity checks.
    allowed=('PASS','FAIL') if retest_date is not None else ('PASS',)
    last_date=retest_date or utc.now().date()
    for r in rows:
        if r['test_id']=='A09':
            check(r['result']=='PENDING' and not any(r[k] for k in
                  ('sign_date','reviewer','acquisition_id','captured_utc','recorder','measured')),'independent disposition required separately')
            continue
        check(r['result'] in allowed and all(r[k].strip() and not r[k].startswith('<') for k in
              ('measured','uncertainty','scope','evidence')),'failed or incomplete traveler')
        check(all(k in required and k!='record.csv' for k in r['evidence'].split()),'unknown traveler evidence')
        if r['test_id']=='I07':
            check(r['first_pass']!='yes' or r['rework_cause'].strip().casefold()=='none',
                  'first-pass claim with rework cause')
            check(r['reviewer']==meta['reviewer_id'] and r['reviewer'].strip() and
                  r['reviewer'].strip().casefold()!=meta['operator'].strip().casefold() and
                  datetime.date.fromisoformat(meta['utc_date'])<=datetime.date.fromisoformat(r['sign_date'])<=last_date and
                  D(r['operator_minutes'])>0 and 0<=D(r['owner_minutes'])<=D(r['operator_minutes']) and
                  0<=D(r['rework_minutes'])<=D(r['operator_minutes']) and
                  r['first_pass'] in ('yes','no') and r['rework_cause'].strip() and
                  (r['first_pass']=='no' or D(r['rework_minutes'])==0),'unit review')
    return rows

def traveler(folder,meta,station,*,defer_reviews=False):
    with Path(__file__).with_name('record.csv').open() as f:template=list(csv.DictReader(f))
    rows=full_traveler(folder,meta,station,template)
    return ancestry(folder,meta,template,rows,defer_reviews=defer_reviews)

def ancestry(folder,meta,template,rows=None,*,defer_reviews=False):
    seen={meta['run_id']}
    child=meta
    paths=artifact_paths(folder,meta,'partial' in meta)
    if rows is None:
        if 'partial' in meta:
            with paths['record.csv'].open() as f:rows=list(records(f))
        else:
            station=loads(paths['station'].read_bytes())
            rows=full_traveler(folder,meta,station,template,
                               retest_date=utc.now().date())
    generations=[(meta,rows,paths)]
    def first_claim(items):
        return next(r for r in items if r['test_id']=='I07')['first_pass']=='yes'
    claimed=first_claim(rows)
    while child['parent_run'] is not None:
        name=child['parent_run']
        check(re.fullmatch('[A-Za-z0-9_-]+',name) and name not in seen,'retest cycle or invalid ID')
        seen.add(name)
        prior=folder.parent/name
        old=prior/'run.json'
        check(not prior.is_symlink() and not old.is_symlink() and digest(old)==child['parent_sha256'],'parent hash')
        child_date=datetime.date.fromisoformat(child['utc_date'])
        child=loads(old.read_text())
        check(child['run_id']==name and child['kind']=='physical' and datetime.date.fromisoformat(child['utc_date'])<=child_date and
              all(child[k]==meta[k] for k in ('serial','lot')) and
              (child['unit']==meta['unit'] or (child.get('partial') and not child['unit'])),'retest ancestry')
        if 'partial' in child:
            check(child['completion']==partial(prior,child),'partial ancestor')
            paths=artifact_paths(prior,child,True)
            with paths['record.csv'].open() as f:history=list(records(f))
        else:
            paths=artifact_paths(prior,child)
            station=loads(paths['station'].read_text())
            history=full_traveler(prior,child,station,template,retest_date=child_date)
        # Carry every downstream first-pass claim back to the first run.
        # A BLOCKED observation alone is not a failed unit.
        review=next(r for r in history if r['test_id']=='I07')
        lost=any(r['result']=='FAIL' for r in history) or review['first_pass']=='no' or D(review['rework_minutes'] or 0)>0
        check(not ((claimed or first_claim(history)) and lost),'first-pass claim after failure or rework')
        generations.append((child,history,paths))
        claimed=claimed or first_claim(history)
    check(child['parent_sha256'] is None,'unexpected parent digest')
    acquisitions.history(generations)
    if len(generations)>1 or 'partial' in meta:
        from phase import verify_history
        verify_history(generations)
    if not defer_reviews:
        from dispositions import chronology
        chronology(generations)
    return generations

def inspect(folder):
    f=folder/'run.json'
    report={'automatic_release':False,'source':'operator input required','results':{}}
    if not f.is_file():return dict(report,status='BLOCKED',reason='no per-unit run.json')
    meta=loads(f.read_text())
    check(meta.get('kind')=='physical','synthetic input')
    if 'partial' in meta:
        check(meta['completion']==partial(folder,meta),'partial scope')
        with Path(__file__).with_name('record.csv').open() as f:template=list(csv.DictReader(f))
        ancestry(folder,meta,template)
        return dict(report,status=meta['partial'],reason=meta['reason'],**meta['completion'])
    for key in ('serial','lot','run_id','reviewer_id','qualification_lead','unit','harness','operator','calibration_crc','media','environment','logger_board','backup_part','decoder','instrument_record'):
        check(isinstance(meta.get(key),str) and meta[key].strip() and not meta[key].startswith('<'),key+' missing')
    check(meta['serial']==meta['serial'].strip() and folder.name==meta['run_id'],'run folder identity')
    check(meta['decoder']=='E9.9','decoder identity')
    check(meta['display_sku']=='28141','wrong display SKU')
    check(meta['logger_board']=='B3-E9' and meta['backup_part']=='FMR0H104ZF','wrong board or backup part')
    for key,file in [('logger_sha','cca_telemetry.ino.bin'),('display_sha','dash.ino.bin')]:
        check(meta[key]==digest(root/'checks/images'/file),'wrong image '+key)
    check(meta['board_sha']==digest(root/'cad/GR86_Rev1.kicad_pcb'),'wrong board hash')
    date=datetime.date.fromisoformat(meta['utc_date'])
    check(date<=utc.now().date(),'future date')
    paths=artifact_paths(folder,meta)
    check(meta['instrument_record']==meta['artifacts']['instruments']['file'],'instrument record')
    check(re.fullmatch(r'(?:[A-F0-9]{2}:){5}[A-F0-9]{2}',meta['unit']) and re.fullmatch('[0-9A-F]{8}',meta['calibration_crc']),'MAC or CRC')
    check(0<D(meta['time_error_us'])<=1000,'time uncertainty')
    check(meta['reviewer_id'].strip().casefold()!=meta['operator'].strip().casefold(),'independent reviewer')
    for k in ('analyzer','power_peaks','branch_currents','loom','display_wire','presentation','first','retained','reset_and_bulk','receiver','bus_turns','ble_events'):
        check(meta['channels'][k].strip(),'missing channel')
    from routine import configuration
    configuration(meta,loads(paths['configuration'].read_text()),paths)
    station=loads(paths['station'].read_text())
    check(station['mode']=='fixture' and station['verdict']=='electrical sweep only' and station['outputs_off'] is True and
          station['unit']==meta['unit'] and station['crc']==meta['calibration_crc'] and
          station['equipment']['firmware_sha256']==meta['logger_sha'] and station['equipment']['profile']==7 and
          station['power_trace']==meta['artifacts']['power_cycle']['file'] and
          all(re.fullmatch('[A-F0-9]{16}',station[k]) and int(station[k],16) for k in ('before_boot','after_boot')) and
          station['before_boot']!=station['after_boot'],'station identity or retention')
    text=paths['calibration_readback'].read_bytes()
    check(station['version']==5 and station['serial']==meta['serial'] and
          digest(paths['calibration_readback'])==meta['calibration_sha256']==station['readback_sha256'] and
          digest(paths['calibration_pre'])==station['pre_sha256'] and
          paths['calibration_pre'].read_bytes()==station['pre_cycle'].encode('ascii') and
          text==station['post_cycle'].encode('ascii'),'calibration digest')
    from calibrate import parse_final,audit
    check(parse_final(station['pre_cycle'],meta['unit'])==parse_final(station['post_cycle'],meta['unit']),
          'changed maps')
    audit(station,date)
    from phase import verify
    installed=verify(paths,meta,'installed')
    check(meta['installed_boot']==installed,'installed boot mismatch')
    report['results']['installed_boot']=installed
    check(re.fullmatch('[A-Za-z0-9_-]+',meta['run_id']),'run ID')
    generations=traveler(folder,meta,station,defer_reviews=True)
    for key in ('first','retained'):
        with paths[key].open() as f:
            report['results'][key+'_lower_V']=retention(records(f),key,meta['uncertainty_V'])
    report['results']['first_crank']='characterization only'
    limits(meta['measured_bounds'])
    report['results']['display']=aligned(paths,meta['measured_bounds'],meta)
    # Preserve specific acquisition faults before reporting a stale approval.
    from dispositions import chronology
    chronology(generations)
    return dict(report,status='MANUAL REVIEW REQUIRED',unit=meta['unit'])
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description='Read-only E9.10 first-article inspection. Never grants release.')
    parser.add_argument('folder',type=Path,help='sealed traveler directory containing run.json')
    args=parser.parse_args()
    try:report=inspect(args.folder)
    except (OSError,ValueError,TypeError,KeyError,csv.Error,ArithmeticError,AttributeError,IndexError) as e:
        report=dict(status='REJECT',reason=str(e),automatic_release=False)
    print(json.dumps(report,indent=2))
    sys.exit(0 if report['status']=='MANUAL REVIEW REQUIRED' else 1)

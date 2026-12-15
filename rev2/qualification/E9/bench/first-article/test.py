import copy,datetime,sys,tempfile
from pathlib import Path
from inspect_run import *
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'procurement'))
import quote

def reject(call):
    try:call()
    except (ValueError,KeyError):return
    raise AssertionError('accepted bad input')
def artificial(mode):
    charge,off=(2,10) if mode=='first' else (300,1800)
    n=-charge*100
    yield dict(start_s=-charge-.01,end_s=-charge,vin_min_V=0,vin_max_V=.01,backup_min_V=0,backup_max_V=.01)
    while n<off*100:
        step=1 if mode=='first' or -100<=n<=100 or n==-charge*100 else min(100,(-100-n if n<-100 else off*100-n))
        power=3.3 if n<0 else 0
        volts=.01 if n==-charge*100 else 2.15
        yield dict(start_s=n/100,end_s=(n+step)/100,vin_min_V=power,vin_max_V=power,backup_min_V=volts,backup_max_V=volts+.01)
        n+=step
for mode in ('first','retained'):
    rows=list(artificial(mode))
    assert retention(rows,mode,.01)==2.14
    for change in [dict(backup_min_V=-.3),dict(backup_min_V=float('nan')),dict(vin_max_V=3.3),dict(end_s=0)]:
        fail=rows.copy()
        fail[-1]=dict(fail[-1],**change)
        reject(lambda:retention(fail,mode,.01))
    reject(lambda:retention(rows[1:],mode,.01))
    reject(lambda:retention(rows[:-1],mode,.01))
    rows[-1].update(backup_min_V=.088,backup_max_V=.09)
    if mode=='first':assert retention(rows,mode,.01)==.078
    else:reject(lambda:retention(rows,mode,.01))
print('PASS first crank characterized, 30-minute floor enforced, 13 rejected faults')
with tempfile.TemporaryDirectory() as d:
    assert inspect(Path(d))['status']=='BLOCKED'
    (Path(d)/'run.json').write_text('{"kind":"synthetic"}')
    reject(lambda:inspect(Path(d)))
m=dict(manual_restarts=0,unmarked_reboots=0,loaded_j401=0,sd_during_bulk_ramp=0,
       reset_delay_min_ms=190,reset_delay_max_ms=395,c206_settle_ms=110,bulk_at_write_mA=4.5,
       bleed_upper_mA=3.496,leak_upper_mA=.32,charge_upper_mA=.4,branch_error_mA=.2,
       dwell_ms=20,time_uncertainty_ms=.01,sense_release_margin_mV=8,sense_run_margin_mV=13,
       sd_peak_mA=175,esp_ble_peak_mA=350,
       F1_combined_peak_A=1.68,display_recovery_s=3,can_s=1,oil_s=2,sd_s=4,ble_s=4,cold_fix_s=50,hot_fix_s=4,can1_tx=0,can1_ack=0,can1_active_errors=0,
       steady_resets=0,crank_resets=1,hidden_loss=0,stale_healthy=0,junction_upper_C=119,oil_board_min_V=4.91,
       oil_board_max_V=5.09,remote_min_V=4.821,remote_max_V=5.07,harness_drop_mV=91,sensor_load_mA=74,
       combined_drain_upper_uA=75,rs485_min_guard_us=220,rs485_wire_Hz=20,visible_Hz=20,presentation_latency_ms=30,
       u121_total_peak_A=.92,main_fuse_A=.75,screen_peak_A=.95,u151_efficiency=.83,u1401_efficiency=.81,
       enclosure_ambient_C=59,thermal_resistance_C_per_W=43,usb_min_ohm=84,usb_max_ohm=98,ratio_error=.005)
limits(m)
for key in m:reject(lambda:limits(dict(m,**{key:0 if key in ('combined_drain_upper_uA','presentation_latency_ms','display_recovery_s') else 99999})))
for key in ('logger_sha','display_sha'):assert key not in m
print('PASS empty and synthetic evidence blocked and all',len(m),'limit breaches rejected')
limits(dict(m,main_fuse_A=.71,screen_peak_A=.9,F1_combined_peak_A=1.61))
for change in [dict(c206_settle_ms=195,reset_delay_min_ms=300),dict(c206_settle_ms=180),dict(c206_settle_ms=179.99),
               dict(visible_Hz=30),dict(bulk_at_write_mA=3.44),dict(charge_upper_mA=.501)]:
    reject(lambda:limits(dict(m,**change)))
a=list(artificial('retained'))
i=next(i for i,r in enumerate(a) if r['start_s']==0)
for tick in (-.0000001,.0000001):
    reject(lambda:retention(a[:i]+[dict(a[i],start_s=tick)]+a[i+1:],'retained',.01))
reject(lambda:retention(a[:i]+a[i-1:],'retained',.01))
reject(lambda:retention(a[:i-100]+[dict(a[i-100],end_s=-.1)]+a[i-10:],'retained',.01))
cross=a[:i-100]+a[i-10:]
cross[-len(a[i-10:])-1]=dict(a[i-101],end_s=-1.1)
cross.insert(i-100,dict(a[i-100],start_s=-1.1,end_s=-.1))
reject(lambda:retention(cross,'retained',.01))
assert retention(a[:-1]+[dict(a[-1],backup_min_V=2.01)],'retained',.01)==2
reject(lambda:retention(a[:-1]+[dict(a[-1],backup_min_V=2.0099999)],'retained',.01))
print('PASS exact limits, 100 ns gaps, coarse crossing, retention boundary, design versus unit guard')
template=dict(serial='',board_sha=digest(root/'cad/GR86_Rev1.kicad_pcb'),lot='',run_id='',reviewer_id='',time_error_us=None,window_us=[None,None],
              channels=dict.fromkeys('branch_currents loom display_wire presentation first retained reset_and_bulk'.split(),''),
              kind='physical',display_sku='28141',logger_board='B3-E9',backup_part='FMR0H104ZF',unit='',harness='',operator='',calibration_crc='',
              media='',environment='',decoder='',utc_date='',instrument_record='',uncertainty_V=None,
              logger_sha=digest(root/'checks/images/cca_telemetry.ino.bin'),display_sha=digest(root/'checks/images/dash.ino.bin'),
              measured_bounds=dict.fromkeys(m),artifacts={k:dict(file='',sha256='') for k in required})
if '--template' in sys.argv:Path(__file__).with_name('run-template.json').write_text(json.dumps(template,indent=2)+'\n')
for n in (25,50):
    r=quote.requests(n)
    t=datetime.date(2026,12,14)
    reject(lambda:quote.audit(r,n,t))
    for a in r:
        a.update(issuer='SIM',quote_id='S',quote_date=t.isoformat(),valid_through=t.isoformat(),lifecycle='active',
                 allocated=a['required'],moq=1,loss=0,buy=a['required'],unit_usd='1',lead_days=14,approved_route='SIM')
    for change in [dict(mpn='wrong'),dict(allocated=0),dict(valid_through='2025-01-01'),dict(loss=1),dict(unit_usd='NaN')]:
        reject(lambda:quote.audit([dict(r[0],**change)]+r[1:],n,t))
    import io,contextlib
    with contextlib.redirect_stdout(io.StringIO()):assert quote.audit(r,n,t)==367*n+len(quote.services)
print('PASS synthetic 25 and 50 quote checks and 12 rejected incomplete or invalid returns')

for bad in [['U401'],['U152'],['C407','C407'],['C407','R122','R123']]:
    reject(lambda:quote.selection(bad))
reject(lambda:quote.audit(r,n,t,quote.selection(['R122'])))
print('PASS owner cap, restricted exceptions, duplicate and wrong quote rejected')

# Exercise the actual manifest path in scratch space. Never persist mock measurements.
with tempfile.TemporaryDirectory() as d:
    folder=Path(d)
    run=copy.deepcopy(template)
    for key,v in run.items():
        if v=='':run[key]='TEST'
    run.update(unit='02:00:00:00:00:09',calibration_crc='ABCDEF12',instrument_record='instruments',reviewer_id='independent',time_error_us=4,window_us=[0,60000000],
               channels={k:'test_'+k for k in template['channels']},utc_date='2026-01-01',uncertainty_V=.01,measured_bounds=m)
    for key,meta in run['artifacts'].items():
        path=folder/key
        if key in ('first','retained'):
            rows=list(artificial(key))
            if key=='first':rows[-1].update(backup_min_V=.088,backup_max_V=.09)
            with path.open('w',newline='') as f:
                w=csv.DictWriter(f,fieldnames=list(rows[0]))
                w.writeheader()
                w.writerows(rows)
        elif key=='reset_and_bulk':
            path.write_text('t_us,sd,write,bleed_mA,leak_mA,residual_mA,error_mA,total_mA\n'+
                ''.join(f'{i*1000},{int(i>=810)},{int(i==850)},3.3,.15,.2,.1,3.65\n' for i in range(851)))
        elif key=='branch_currents':
            path.write_text('t_us,main_A,screen_A,main_error_A,screen_error_A\n0,.74,.92,.01,.01\n10,.71,.94,.01,.01\n')
        elif key=='loom':
            path.write_text('t_us,board_V,remote_V,supply_mV,return_mV,error_mV,load_mA,load_error_mA\n0,4.911,4.822,59,30,1,73,1\n10,5.089,5.069,10,10,1,73,1\n')
        elif key in ('display_wire','presentation'):
            offset=10000 if key=='display_wire' else 30000
            path.write_text('t_us,id,pressure,source_us\n'+''.join(f'{i*50000+offset},{i},{i%100},{i*50000}\n' for i in range(1200)))
        elif key=='station':
            path.write_text(json.dumps(dict(mode='fixture',verdict='electrical sweep only',outputs_off=True,unit=run['unit'],crc=run['calibration_crc'],
                equipment=dict(profile=7,firmware_sha256=run['logger_sha']),power_trace='power_cycle',before_boot='A'*16,after_boot='B'*16)))
        else:path.write_text('synthetic test '+key)
        meta.update(file=key,sha256=digest(path))
    def review():
        (folder/'run.json').write_text(json.dumps(run))
        return inspect(folder)
    result=review()
    assert result['status']=='MANUAL REVIEW REQUIRED' and not result['automatic_release']
    assert result['results']['first_lower_V']==.078
    import subprocess
    def cli(accepted,why=''):
        (folder/'run.json').write_text(json.dumps(run))
        p=subprocess.run([sys.executable,str(Path(__file__).with_name('inspect_run.py')),str(folder)],capture_output=True,text=True)
        assert p.returncode==int(not accepted) and why in p.stdout,(p.stdout,p.stderr)
    cli(True,'MANUAL REVIEW REQUIRED')
    for k,old,new,why in [('loom','4.911,4.822','5.10,4.75','loom readings'),
                          ('branch_currents','.74,.92','.74,.94','combined_peak'),
                          ('presentation','80000,1,1','80000,1,0','camera'),
                          ('reset_and_bulk','200000,0,0,3.3,.15,.2','200000,0,0,3.3,.15,8','bulk residual'),
                          ('station','B'*16,'A'*16,'retention')]:
        path=folder/k
        raw=path.read_text()
        assert old in raw
        path.write_text(raw.replace(old,new))
        run['artifacts'][k]['sha256']=digest(path)
        cli(False,why)
        path.write_text(raw)
        run['artifacts'][k]['sha256']=digest(path)
    run['display_sku']='27848'
    reject(review)
    run['display_sku']='28141'
    run['backup_part']='RB1'
    reject(review)
    run['backup_part']=template['backup_part']
    (folder/'leakage').write_text('changed')
    reject(review)
print('PASS scratch manifest, no automatic approval, rejected wrong hardware and altered evidence')

leads=quote.read(quote.here/'leads.csv')
quote.verify_leads(leads)
for change in [dict(listing_manufacturer='Vishay'),dict(listing_mpn='TNPW0805200KBYEN'),
               dict(public_quantity='217'),dict(evidence_url='https://example.org/other')]:
    reject(lambda:quote.verify_leads([dict(a,**change) if a['ref']=='R513 R523' else a for a in leads]))
print('PASS TE identity, incorrect manufacturer, MPN, quantity and URL rejected')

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
       reset_delay_min_ms=190,reset_delay_max_ms=395,c206_settle_ms=110,bulk_at_write_mA=3.3,
       F1_combined_peak_A=1.68,display_recovery_s=3,can_s=1,oil_s=2,sd_s=4,ble_s=4,cold_fix_s=50,hot_fix_s=4,can1_tx=0,can1_ack=0,can1_active_errors=0,
       steady_resets=0,crank_resets=1,hidden_loss=0,stale_healthy=0,junction_upper_C=119,oil_board_min_V=4.91,
       oil_board_max_V=5.09,remote_min_V=4.81,remote_max_V=5.08,harness_drop_mV=91,sensor_load_mA=74,
       combined_drain_upper_uA=75,rs485_min_guard_us=220,rs485_wire_Hz=20,visible_Hz=20,presentation_latency_ms=90,
       u121_total_peak_A=.92,main_fuse_A=.75,screen_peak_A=.95,u151_efficiency=.83,u1401_efficiency=.81,
       enclosure_ambient_C=59,thermal_resistance_C_per_W=43,usb_min_ohm=84,usb_max_ohm=98,ratio_error=.005)
limits(m)
for key in m:reject(lambda:limits(dict(m,**{key:0 if key in ('combined_drain_upper_uA','presentation_latency_ms','display_recovery_s') else 99999})))
for key in ('logger_sha','display_sha'):assert key not in m
print('PASS empty and synthetic evidence blocked and all',len(m),'limit breaches rejected')
template=dict(kind='physical',display_sku='28141',logger_board='B3-E9',backup_part='FMR0H104ZF',unit='',harness='',operator='',calibration_crc='',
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
    run.update(utc_date='2026-01-01',uncertainty_V=.01,measured_bounds=m)
    for key,meta in run['artifacts'].items():
        path=folder/key
        if key in ('first','retained'):
            rows=list(artificial(key))
            if key=='first':rows[-1].update(backup_min_V=.088,backup_max_V=.09)
            with path.open('w',newline='') as f:
                w=csv.DictWriter(f,fieldnames=list(rows[0]))
                w.writeheader()
                w.writerows(rows)
        else:path.write_text('synthetic test '+key)
        meta.update(file=key,sha256=digest(path))
    def review():
        (folder/'run.json').write_text(json.dumps(run))
        return inspect(folder)
    result=review()
    assert result['status']=='MANUAL REVIEW REQUIRED' and not result['automatic_release']
    assert result['results']['first_lower_V']==.078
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

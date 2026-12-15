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
    charge,off=(2,10) if mode=='first' else (600,1800)
    n=-charge*100
    while n<off*100:
        step=1 if mode=='first' or -100<=n<100 or n==-charge*100 else min(100,(-100-n if n<-100 else 100))
        power=3.3 if n<0 else 0
        volts=.01 if n==-charge*100 else 2.15
        yield dict(start_s=n/100,end_s=(n+step)/100,vin_min_V=power,vin_max_V=power,backup_min_V=volts,backup_max_V=volts+.01)
        n+=step
for mode in ('first','retained'):
    rows=list(artificial(mode))
    assert retention(rows,mode,.01)==2.14
    for change in [dict(backup_min_V=2.001),dict(backup_min_V=float('nan')),dict(vin_max_V=3.3),dict(end_s=0)]:
        fail=rows.copy()
        fail[-1]=dict(fail[-1],**change)
        reject(lambda:retention(fail,mode,.01))
    reject(lambda:retention(rows[1:],mode,.01))
    reject(lambda:retention(rows[:-1],mode,.01))
print('PASS synthetic first and retained traces, 12 rejected faults')
with tempfile.TemporaryDirectory() as d:
    assert inspect(Path(d))['status']=='BLOCKED'
    (Path(d)/'run.json').write_text('{"kind":"synthetic"}')
    reject(lambda:inspect(Path(d)))
m=dict(can_s=1,oil_s=2,sd_s=4,ble_s=4,cold_fix_s=50,hot_fix_s=4,can1_tx=0,can1_ack=0,can1_active_errors=0,
       steady_resets=0,crank_resets=1,hidden_loss=0,stale_healthy=0,junction_upper_C=119,oil_board_min_V=4.91,
       oil_board_max_V=5.09,remote_min_V=4.81,remote_max_V=5.08,harness_drop_mV=91,sensor_load_mA=74,
       combined_drain_upper_uA=75,rs485_min_guard_us=220,rs485_view_Hz=20,usb_min_ohm=84,usb_max_ohm=98,ratio_error=.005)
limits(m)
for key in m:reject(lambda:limits(dict(m,**{key:99999})))
for key in ('logger_sha','display_sha'):assert key not in m
print('PASS empty and synthetic evidence blocked and all',len(m),'limit breaches rejected')
template=dict(kind='physical',logger_board='B3-E9',fixture='RB1',unit='',harness='',operator='',calibration_crc='',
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
    with contextlib.redirect_stdout(io.StringIO()):assert quote.audit(r,n,t)==367*n+8
print('PASS synthetic 25 and 50 quote checks and 12 rejected incomplete or invalid returns')

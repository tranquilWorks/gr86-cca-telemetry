"""Conditional current budget. Compare every old stress with the proposed radio load."""
from pathlib import Path
from itertools import product
import csv,math
from bulk import caps,branch,rail
home=Path(__file__).resolve().parents[1]
def read(p):
    with (home/p).open() as f:return list(csv.DictReader(f))
def save(name,rows):
    with (home/'checks/234'/name).open('w',newline='') as f:
        w=csv.DictWriter(f,list(rows[0]))
        w.writeheader()
        for row in rows:w.writerow({k:round(v,7) if type(v)==float else v for k,v in row.items()})

sketch=(home/'firmware-source/firmware/rev1/cca_telemetry/cca_telemetry.ino').read_text()
assert 'NimBLEDevice::setPower(0)' in sketch and sketch.count('NimBLEDevice::getPower(NimBLETxPowerType::')==3
# Both CAN transceivers, controller, terminated driver and other 3V3 devices.
aux=40+40+40+65+45
backup=max(float(r['peak_mA']) for r in read('bench/retention/results.csv'))
fixed=.078*5.10/(.80*4.65)+.045+.002+backup/1000+.010+.010+.008
loads=[]
for cpu,sd,cap,eta,theta,vin,stack in product([240,360],[0,180],[0,*caps],[.75,.80,.85],[43.4,70],[8,12,16],['E9','7628B']):
    paths='checks/paths.csv' if stack=='E9' else 'checks/routing/catalog-paths.csv'
    r={row['load']:float(row['mOhm'])/1000 for row in read(paths)}
    bulk=branch(cap) if cap else 5
    digital=(cpu+sd+bulk+aux)/1000
    buck=digital*rail/(eta*4.55)
    amps=fixed+buck
    loss=(amps**2+.65**2/12)*(.6+.6*(5+.6*amps)/(vin-.6*amps))+.20
    tj=60+theta*loss
    main=(5.1*amps+loss+.1)/vin+.010
    root=4.90-(amps-.008)*(r['R128.1']+.05)-.030
    buckin=root-(amps-.008)*r['R151.1']-buck*(.05+r['U152.1']+.05+r['U151.12'])
    sensor=root-(amps-.008)*r['U1401.12']
    v3=3.20-digital*(r['R153.1']+.012)-.030
    esp=v3-digital*r['U201.2']
    card=v3-digital*r['U801.1']-sd*.001*(.15+r['J801.4'])
    # 10 mA separate U121 measurement allowance. The component limits
    # themselves include individual instrument error. No antenna on J401.
    ok=(amps+.010<=.930 and main<=.80 and main+.9<=1.80 and tj<=125 and
        buckin>=4.55 and sensor>=4.65 and min(esp,card)>=3)
    envelope=cpu==240 and eta>=.80 and theta<=43.4
    if envelope:assert ok,(cpu,cap,vin,amps,main,tj,buckin,sensor,esp,card)
    loads.append(dict(stack=stack,local_V=vin,efficiency=eta,theta=theta,esp_ble_mA=cpu,sd_mA=sd,
        ramp_uF=cap,bulk_mA=bulk,U121_mA=amps*1000,margin_mA=930-amps*1000,
        remaining_after_10mA_mA=920-amps*1000,esp_limit_for_920_mA=(.920-fixed)*1000*eta*4.55/rail-sd-bulk-aux,
        junction_C=tj,main_A=main,F1_A=main+.90,U151_V=buckin,U1401_V=sensor,esp_V=esp,card_V=card,
        electrical_screen=ok,proposed_envelope=envelope,
        operation_permitted_by_model=envelope and ok and not (cap and sd)))
save('load.csv',loads)
for cpu in (360,240):
    cases=[r for r in loads if r['esp_ble_mA']==cpu and r['sd_mA']==180 and r['local_V']==8 and
           r['efficiency']==.8 and r['theta']==43.4 and r['stack']=='E9']
    values={r['ramp_uF']:round(r['U121_mA'],2) for r in cases}
    if cpu==360:
        assert [values[c] for c in [0,544,680,816,1432.08]]==[925.17,954.68,962.30,969.91,1004.42]
    else:
        assert [values[c] for c in (0,816,1432.08)]==[811.10,855.85,890.35]
    print('U121 mA at 8 V, 80%, ESP+BLE',cpu,'mA by ramp uF, 0 settled',values)
assert any(not r['electrical_screen'] and r['efficiency']==.75 for r in loads)
assert all(not r['operation_permitted_by_model'] for r in loads if r['ramp_uF'] and r['sd_mA'])
accepted=[r for r in loads if r['proposed_envelope']]
print('PASS',len(accepted),'of',len(loads),'in-profile current and rail screens including forced overlaps, highest Tj',
      round(max(r['junction_C'] for r in accepted),2),'C, min remaining after 10 mA',
      round(min(r['remaining_after_10mA_mA'] for r in accepted),2),'mA. Overlap still fails ATP.')

# Independent lower-bound screen. 3.28 V DC lower bound, then separately
# debit ripple, common and distributed copper and 5 mV return. Do not erase
# the conditional failures under the superseded 3.20 V sensitivity.
sense=[]
for row in read('checks/46c/sense.csv'):
    if not row['phase'].startswith(('E95','pre-release')):continue
    rising=row['phase'].startswith('pre-release')
    old=float(row['rising_mV' if rising else 'falling_mV'])
    threshold=3070*1.015*(1.025 if rising else 1)
    margin=3280-sum(float(row[k]) for k in ('common_mV','shared_mV','ripple_mV','return_mV'))-threshold
    assert abs(margin-old-80)<1e-6 and margin>0
    sense.append(dict(stack=row['stack'],phase=row['phase'],distribution=row['distribution'],
        trip='rising' if rising else 'falling',sensitivity_3200_mV=old,sensitivity_3250_mV=old+50,margin_3280_mV=margin))
assert len(sense)==48 and any(r['sensitivity_3200_mV']<0 for r in sense)
save('sense.csv',sense)
print('PASS 48 conditional 3.28 V source screens. Minimum release and run margins mV',
      *(round(min(r['margin_3280_mV'] for r in sense if r['trip']==t),3) for t in ('rising','falling')))

"""P1 simultaneous current, loss and end-point screens. Limits are test allocations."""
from pathlib import Path
import csv,json,itertools,math
home=Path(__file__).resolve().parents[1]
out=home/'checks'
def rows(p):
    with p.open() as f:return list(csv.DictReader(f))
def save(name,data):
    with (out/name).open('w',newline='') as f:
        w=csv.DictWriter(f,list(data[0]))
        w.writeheader()
        w.writerows([{k:round(v,7) if isinstance(v,float) else v for k,v in row.items()} for row in data])
r={a['load']:float(a['mOhm'])/1000 for a in rows(out/'paths.csv')}
pins=json.loads((out/'pins.json').read_text())
for a in rows(out/'paths.csv'):
    for k in ['source','load']:
        part,pad=a[k].split('.')
        assert pins[part][pad]==a['net']
assert 'PMTK220,100' in (home/'firmware-source/firmware/rev1/cca_telemetry/cca_telemetry.ino').read_text()
peak=max(float(a['peak_mA']) for a in rows(home/'bench/retention/results.csv'))
# Five named 3V3 consumers then driver, remaining digital, switched bulk, GNSS,
# antenna, 5V housekeeping, analog, display input demand on its own branch.
loads=[
 ('recording',240,100,35,30,30,60,40,0,45,0,10,10,.32),
 ('start_write',360,180,40,40,40,65,45,20,45,0,10,10,1.0),
 ('all_peaks',500,250,50,50,50,65,50,50,55,20,10,10,1.0)]
cols='case ESP_BLE SD CAN2_controller CAN1 CAN2 RS485 other_digital switched_bulk GPS10Hz antenna housekeeping5 analog5 display_A'.split()
save('allocations.csv',[dict(zip(cols,x)) for x in loads])
budget=[]
for row,vin,ta,theta,eta in itertools.product(loads,[8,12,16],[60,85],[43.4,70],[.75,.80,.85,.90]):
    name,*numbers,display=row
    cpu,sd,mcp,can1,can2,driver,other,bulk,gnss,antenna,house,analog=[a*.001 for a in numbers]
    digital=sum(numbers[:8])*.001
    gps=gnss+antenna+.002+(peak/1000 if name!='recording' else 0)
    # Worst specified rail power at minimum local input floors. Reject if floors do not hold.
    buck=digital*3.4/(eta*4.55)
    sensor=.078*5.10/(.80*4.65)
    i5=buck+sensor+gps+analog+house
    i=i5+.008
    duty=(5+.60*i)/(vin-.60*i)
    heat=(i*i+.65**2/12)*(1.2*duty+.60*(1-duty))+.20
    tj=ta+theta*heat
    root=4.90-i5*(r['R128.1']+.05)-.030
    analog_min=root-i5*r['R906.1']-analog*(1.01+max(r[k] for k in ['U905.12','U502.8','U903.8','U904.8']))
    gpsin=root-i5*r['R401.1']-gps*(.05+r['U403.1'])
    sensorin=root-i5*r['U1401.12']
    buckin=root-i5*r['R151.1']-buck*(.05+r['U152.1']+.05+r['U151.12'])
    digital_min=3.20-digital*(r['R153.1']+.012)-.030
    cpu_min=digital_min-digital*r['U201.2']
    sd_min=digital_min-digital*r['U801.1']-sd*(.15+r['J801.4'])
    remote_min=digital_min-digital*max(r[k] for k in ['U301.3','U1001.14','U1002.3','U1102.8','U905.13','U1301.12','U601.16'])
    gpsmin=3.15-gps*r['U401.1']-.030
    # 8/12/16 V is LOCAL to U121. Calculate required vehicle terminal voltage.
    main=(5.1*i+heat+.1)/vin+.010
    common=main+display
    feed=vin+main*.25+common*.10
    terminal=feed-common*.10-display*(.20+.30)
    checks=dict(current=i<=1 and i5<=.99,thermal=tj<=125,main_fuse=main<=.80,
        endpoints=buckin>=4.55 and sensorin>=4.65 and analog_min>=4.5 and min(cpu_min,remote_min,sd_min,gpsmin)>=3,
        screen=terminal>=7 and display<=1)
    proposed=ta<=60 and theta<=43.4 and eta>=.80 and i<=.93 and all(checks.values())
    budget.append(dict(proposed_test=proposed,case=name,local_V=vin,ambient_C=ta,theta=theta,efficiency=eta,
        digital_A=digital,buck_in_A=buck,sensor_in_A=sensor,gps_A=gps,analog_A=analog,house_A=house,
        external_A=i5,total_A=i,loss_W=heat,junction_C=tj,main_A=main,display_A=display,
        F1_A=common,required_feed_V=feed,display_V=terminal,buck_V=buckin,sensor_V=sensorin,
        analog_V=analog_min,gps_in_V=gpsin,gps_V=gpsmin,cpu_V=cpu_min,sd_V=sd_min,other3V3_V=remote_min,
        excluded=' '.join(k for k,v in checks.items() if not v) or 'screen only'))
save('concurrent.csv',budget)
for x in budget:
    if x['local_V']==8 and x['theta']==43.4 and x['efficiency']==.80 and x['ambient_C']==85:
        print(x['case'],*[round(x[k],4) for k in ['external_A','total_A','junction_C','main_A','F1_A','required_feed_V','buck_V','other3V3_V']],x['excluded'])
assert all(x['excluded']!='screen only' for x in budget if x['case']=='all_peaks')
assert len(budget)==144
assert sum(x['proposed_test'] for x in budget)==18
assert not any(x['proposed_test'] for x in budget if x['ambient_C']>=85 or x['case']=='all_peaks')

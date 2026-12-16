"""P1 simultaneous current, loss and end-point screens. Limits are test allocations."""
from pathlib import Path
import csv,json,itertools,math,sys
home=Path(__file__).resolve().parents[1]
out=home/'checks'
catalog=sys.argv[1:]==['--catalog']
if sys.argv[1:] and not catalog:raise SystemExit('expected --catalog or no arguments')
paths=out/('routing/catalog-paths.csv' if catalog else 'paths.csv')
def rows(p):
    with p.open() as f:return list(csv.DictReader(f))
def save(name,data):
    if catalog:
        if name!='concurrent.csv':return
        name='routing/catalog-concurrent.csv'
    with (out/name).open('w',newline='') as f:
        w=csv.DictWriter(f,list(data[0]))
        w.writeheader()
        w.writerows([{k:round(v,7) if isinstance(v,float) else v for k,v in row.items()} for row in data])
r={a['load']:float(a['mOhm'])/1000 for a in rows(paths)}
pins=json.loads((out/'pins.json').read_text())
for a in rows(paths):
    for k in ['source','load']:
        part,pad=a[k].split('.')
        assert pins[part][pad]==a['net']
assert 'PMTK220,100' in (home/'firmware-source/firmware/rev1/cca_telemetry/cca_telemetry.ino').read_text()
peak=max(float(a['peak_mA']) for a in rows(home/'bench/retention/results.csv'))
# Five named 3V3 consumers then driver, remaining digital, switched bulk, GNSS,
# antenna, 5V housekeeping, analog, display input demand on its own branch.
loads=[
 ('recording',240,100,35,30,30,60,40,3.44,45,0,10,10,.32),
 ('start_write',360,180,40,40,40,65,45,20,45,0,10,10,1.0),
 ('all_peaks',500,250,50,50,50,65,50,50,55,20,10,10,1.0)]
# U153, C166 and C206. TI SLVSGK4A Eq 4 uses pF and us/V.
# Treat the slope scale and enable offsets as sensitivities, never guaranteed limits.
assert pins['C206']['1']==pins['R158']['2']==pins['R168']['1']=='3V3_BULK_DAMPED'
assert pins['U153']['6']==pins['C166']['1']=='3V3_BULK_CT'
assert pins['U202']['4']==pins['R204']['2']=='SUP_RESET_DELAY'
assert pins['U401']['11']==pins['L406']['1'] and pins['L406']['2']==pins['J401']['1']
from bulk import caps,branch,rail
bulk=[]
for ct,cap,scale,enable in itertools.product((64600,68000,71400),caps,(.75,1,1.25),(0,100,200,400)):
    slope=(.35*ct+20)*scale
    finish=enable+rail*slope/1000
    bulk.append(dict(ct_pF=ct,cap_uF=cap,slope_scale=scale,enable_offset_ms=enable,
                     charge_mA=1000*cap/slope,bleed_mA=rail/.99,rail_V=rail,leak_mA=.5,finish_ms=finish,
                     overlaps_earliest_reset=finish>180,misses_worker_guard=finish+20>=600,overlaps_legacy_sd=finish>360))
save('bulk-timing.csv',bulk)
# Keep the original 20 mA allocation for comparison. Explicitly replace
# it in the physically separated and overlapping scenarios, without adding it twice.
# Keep the published 3.4 V / 816 uF historical comparison unchanged.
peak_bulk=max(x['charge_mA']+3.4/.99 for x in bulk if x['cap_uF']<=816)
for case,bulk_ma,ant in [('settled',3.44,0),('settled_active20',3.44,20),('write_active20',20,20),
                         ('charge_overlap',peak_bulk,0),('charge_active31',peak_bulk,31)]:
    loads.append((case,*loads[1][1:8],bulk_ma,45,ant,10,10,1.0))
cols='case ESP_BLE SD CAN2_controller CAN1 CAN2 RS485 other_digital switched_bulk GPS10Hz antenna housekeeping5 analog5 display_A'.split()
save('allocations.csv',[dict(zip(cols,x)) for x in loads])
budget=[]
for row,vin,ta,theta,eta in itertools.product(loads,[8,12,16],[60,85],[43.4,70],[.75,.80,.85,.90]):
    name,*numbers,display=row
    cpu,sd,mcp,can1,can2,driver,other,bulk_load,gnss,antenna,house,analog=[a*.001 for a in numbers]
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
    # 8/12/16 V is LOCAL to U121. Resistance sensitivity only. See front.py for startup.
    main=(5.1*i+heat+.1)/vin+.010
    common=main+display
    feed=vin+main*.25+common*.10
    terminal=feed-common*.10-display*(.20+.30)
    checks=dict(current=i<=1 and i5<=.99,thermal=tj<=125,main_fuse=main<=.80,
        endpoints=buckin>=4.55 and sensorin>=4.65 and analog_min>=4.5 and min(cpu_min,remote_min,sd_min,gpsmin)>=3,
        screen_current=display<=1)
    proposed=name in ("recording","settled") and ta<=60 and theta<=43.4 and eta>=.80 and i<=.93 and all(checks.values())
    budget.append(dict(historical_local_screen=proposed,case=name,local_V=vin,ambient_C=ta,theta=theta,efficiency=eta,
        digital_A=digital,buck_in_A=buck,sensor_in_A=sensor,gps_A=gps,analog_A=analog,house_A=house,
        external_A=i5,total_A=i,loss_W=heat,junction_C=tj,main_A=main,display_A=display,
        F1_A=common,resistive_only_V=feed,resistive_screen_only_V=terminal,buck_V=buckin,sensor_V=sensorin,
        analog_V=analog_min,gps_in_V=gpsin,gps_V=gpsmin,cpu_V=cpu_min,sd_V=sd_min,other3V3_V=remote_min,
        headroom_mA=(.93-i)*1000,
        excluded=' '.join(k for k,v in checks.items() if not v) or ('over test current' if i>.93 else 'screen only')))
save('concurrent.csv',budget)
for x in budget:
    if x['local_V']==8 and x['theta']==43.4 and x['efficiency']==.80 and x['ambient_C']==85:
        print(x['case'],*[round(x[k],4) for k in ['external_A','total_A','junction_C','main_A','F1_A','resistive_only_V','buck_V','other3V3_V']],x['excluded'])
assert all(x['excluded']!='screen only' for x in budget if x['case']=='all_peaks')
assert len(budget)==384
corner={x['case']:x for x in budget if (x['local_V'],x['efficiency'],x['theta'],x['ambient_C'])==(8,.8,43.4,60)}
assert abs(corner['write_active20']['total_A']-corner['start_write']['total_A']-.020)<1e-10
assert corner['settled']['total_A']<.93<corner['settled_active20']['total_A']
assert corner['charge_overlap']['total_A']>.93 and not corner['charge_overlap']['historical_local_screen']
assert all(not x['overlaps_earliest_reset'] for x in bulk if x['enable_offset_ms']==0)
assert any(x['overlaps_legacy_sd'] for x in bulk)
assert all(not x['historical_local_screen'] for x in budget if x['case'] not in ('recording','settled'))
assert sum(x['historical_local_screen'] for x in budget)==18
assert not any(x['historical_local_screen'] for x in budget if x['ambient_C']>=85 or x['case']=='all_peaks')
# Baseline sensitivities above remain frozen. Envelope below is conditional on
# qualifying BOTH the card and radio, including retry, reconnect and media flush.
for k,v in [('recording',684.87),('settled',910.94),('charge_overlap',955.84),('all_peaks',1213.27)]:
    assert abs(corner[k]['total_A']*1000-v)<.01
assert corner['all_peaks']['total_A']-.02>1 and max(x['finish_ms'] for x in bulk)+20<600
assert 3.44-3.4/.99<.006
# Include 30 mV positive ripple on top of the upper feedback bound in sense.py.
peak_bulk=max(x['charge_mA']+rail/.99 for x in bulk)
assert abs(peak_bulk+.5-branch(max(caps)))<1e-9
assert len(bulk)==180 and not any(x['misses_worker_guard'] for x in bulk)
print('Stacked bulk maximum mA',branch(max(caps)),'delayed ramp + dwell ms',max(x['finish_ms'] for x in bulk)+20)
phases=[]
for name,window,cpu,sd,bulk_ma,display,antenna in [
    ('charging','until settled, SD isolated',360,0,peak_bulk+.5,0,0),
    ('BLE initial','first 600 ms of worker guard',360,0,5,.90,0),
    ('mount','after guard and 30 ms detect',360,180,5,.90,0),
    ('recording','sustained',240,100,5,.90,0),
    ('write and reconnect','continuous worst allocation',360,180,5,.90,0),
    ('retry','every remount after discharge',360,180,5,.90,0),
    ('display stress','protection only',360,180,5,1,0),
    ('renewed charging','reject during write',360,180,branch(max(caps)),.90,0),
    ('active antenna excluded','accessory',360,180,5,.90,20),
    ('card outside allocation','fault',360,250,5,.90,0),
    ('radio outside allocation','fault',500,180,5,.90,0)]:
    # Include C407 from empty, both CAN PHYs, MCP, terminated driver,
    # remaining digital, GNSS acquisition, U403, analog and four sensors.
    digital=(cpu+sd+bulk_ma+40+40+40+65+45)/1000
    fixed=.045+.002+peak/1000+antenna/1000+.010+.010+.008+sensor
    for eta,theta,vin in itertools.product([.8,.75],[43.4,70],[8,12,16]):
        i=fixed+digital*rail/(eta*4.55)
        loss=(i*i+.65**2/12)*(.6+.6*(5+.60*i)/(vin-.60*i))+.20
        main=(5.1*i+loss+.1)/vin+.010
        tj=60+theta*loss
        limit=i<=.93 and main<=.8 and main+display<=1.8 and tj<=125 and eta>=.80 and theta<=43.4 and not antenna and display<=.90
        phases.append(dict(phase=name,window=window,rail_V=rail,local_V=vin,esp_mA=cpu,sd_mA=sd,bulk_mA=bulk_ma,
            antenna_mA=antenna,eta=eta,theta=theta,U121_A=i,main_A=main,display_A=display,F1_A=main+display,
            Tj_C=tj,within_conditional_limits=limit))
save('46c/phases.csv',phases)
assert all(r['within_conditional_limits']==(r['esp_mA']<=360 and r['sd_mA']<=180 and not r['antenna_mA'] and r['phase'] not in ('display stress','renewed charging'))
           for r in phases if r['theta']==43.4 and r['eta']==.8)
for phase in ('charging','renewed charging','display stress'):
    print(phase,next(r['U121_A'] for r in phases if r['phase']==phase))
print('Conditional write at 8V',next(r for r in phases if r['phase']=='write and reconnect'))

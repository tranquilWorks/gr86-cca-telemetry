"""Time-weighted terminal observables for the paired converters."""
from math import sqrt
from inlet import require
import recorder

CAPS=('C131','C136','C162','C175')


def tap(program):
    def edit(old,new):
        nonlocal program
        require(program.count(old)==1,'instrument '+old)
        program=program.replace(old,new)
    # Stamp the actual branch currents used by the implicit capacitor solver.
    edit('double v175=0','double currents[4]{}; double v175=0')
    edit('double i=(pin-v)/(r+h/c); v+=i*h/c; residual-=i;',
         '''double i=(pin-v)/(r+h/c);
            if(&v==&vr)currents[0]=i;
            if(&v==&vu)currents[1]=i;
            if(&v==&vy)currents[2]=i;
            v+=i*h/c; residual-=i;''')
    edit('v175+=i175*h/c175;', 'currents[3]=i175;v175+=i175*h/c175;')
    edit('double peakCharge=0','''double allPeak[4]{},writeAA[4]{},writeTime=0,accum[4]{};
    double serviceFloor=100.,activeFloor=100.,activeCeiling=0.,startCeiling=0.;
    double peakCharge=0''')
    edit('peak175=max(peak175,abs(w.i175));','''peak175=max(peak175,abs(w.i175));
                if(writing || resumed)writeTime+=h;
                for(int b=0;b<4;++b){
                    double magnitude=abs(w.currents[b]);
                    allPeak[b]=max(allPeak[b],magnitude);
                    if(writing||resumed)writeAA[b]+=h*magnitude*magnitude;
                    accum[b]+=h*magnitude*magnitude;
                }
                if(run && three>=c.rise3 && charge==0.){
                    if(elapsed<10000 || (recover>=0 && t>=recover))serviceFloor=min(serviceFloor,w.Y);
                    activeFloor=min(activeFloor,w.Y);activeCeiling=max(activeCeiling,w.Y);
                }
                if(run)startCeiling=max(startCeiling,w.Y);''')
    headings=','.join(key+'_'+tag for key in CAPS for tag in ('peak','write_A2us','stepped_A2us'))
    columns=''.join(f"<<allPeak[{j}]<<','<<writeAA[{j}]<<','<<accum[{j}]<<','" for j in range(4))
    edit('skipped_cycles,dose_uC','skipped_cycles,serviceFloor,activeFloor,activeCeiling,startCeiling,sampled_write_us,'+headings+',dose_uC')
    edit("<<fastForward<<','<<", "<<fastForward<<','<<serviceFloor<<','<<activeFloor<<','<<activeCeiling<<','<<startCeiling<<','<<writeTime<<','"+columns+"<<")
    return program


def measurements(d,row):
    raw=recorder.table('runs',d)[0]
    q={k:float(raw[k]) for k in ('pgAge','doneAge','peakCharge3','peakPulse','vclock','clockMax',
        'beforeShunt','beforePeak','beforeFloor','chargingShunt','chargingFloor','idleShunt',
        'C408_uF','C411_uF','R415_total','ESR408','ESR411','L411_uH','peak411_A','disabled415_A','charge_arm_us','peak415_A','A2us415','GPS_fill_min',
        'GPS_valid_min','GPS_dip_min','GPS_peak','idleFloor','postMax','oilWait_us','oilPeak_A','dose_uC','rush_mA','feedPeak','gateExit',
        'sampled_write_us','serviceFloor','activeFloor','activeCeiling','startCeiling','PG5_ms','RUN_ms','CORE_ms')}
    transitions=recorder.table('transitions',d)
    arm=next(float(a['us'])for a in transitions if a['event']=='OIL_ARM')
    oil=next(float(a['us'])for a in transitions if a['event']=='OIL')
    earliest=next(float(a['us'])for a in transitions if a['event']=='CORE'and a['state']=='1')
    processor=next(float(a['us'])for a in transitions if a['event']=='CPU' and a['state']=='1')
    q.update(oil_arm_after_pg_us=arm-earliest,oil_timer_us=oil-arm,
             sensor_to_cpu_us=processor-oil,raw_to_cpu_us=processor-arm,
             arm_after_pg=arm>=earliest)
    starts=[float(r['Y'])for r in recorder.table('transitions',d)
            if r['event']=='RUN'and r['state']=='1']
    q.update(Y_enable_floor=min(starts),Y_enable_ceiling=max(starts))
    require(q['sampled_write_us']>=999. and abs(float(raw['C175_peak'])-float(row['peak175_A']))<1.e-7,
            'instrument duration or detector')
    for ref in CAPS:
        peak=float(raw[ref+'_peak'])
        rms=sqrt(float(raw[ref+'_write_A2us'])/q['sampled_write_us'])
        event=float(raw[ref+'_stepped_A2us'])*1e-6
        require(0<rms<peak<5 and event>0,'storage ripple '+ref)
        q.update({ref+'_peak_A':peak,ref+'_write_RMS_A':rms,ref+'_stepped_A2s':event})
    return q

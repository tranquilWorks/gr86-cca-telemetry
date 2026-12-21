"""Observe actual modeled shunt and polymer branch currents during the U121 replay."""
from pathlib import Path
from itertools import product
import math,sys
from common import HERE,E,require,compare
sys.path.insert(0,str(E/'buck'))
import physical,recorder,y_route

CAPS=('C131','C136','C162','C175')


def tap(original,leak=False):
    model=y_route.harness(original)
    def edit(old,new):
        nonlocal model
        require(model.count(old)==1,'ripple anchor '+old)
        model=model.replace(old,new)
    edit('double v175=0', '''double currents[4]{};
    double v175=0''')
    # The state update is the numerical current stamp of the backward
    # Euler branch. Measure before each capacitor's state advances.
    edit('double i=(pin-v)/(r+h/c); v+=i*h/c; residual-=i;',
         '''double i=(pin-v)/(r+h/c);
            if(&v==&vr)currents[0]=i;
            if(&v==&vu)currents[1]=i;
            if(&v==&vy)currents[2]=i;
            v+=i*h/c; residual-=i;''')
    edit('v175+=i175*h/c175;', 'currents[3]=i175;v175+=i175*h/c175;')
    edit('double peakCharge=0','double allPeak[4]{},writeAA[4]{},writeTime=0,accum[4]{}; double peakCharge=0')
    edit('peak175=max(peak175,abs(w.i175));','''peak175=max(peak175,abs(w.i175));
                if(writing || resumed)writeTime+=h;
                for(int b=0;b<4;++b){
                    double magnitude=abs(w.currents[b]);
                    allPeak[b]=max(allPeak[b],magnitude);
                    if(writing||resumed)writeAA[b]+=h*magnitude*magnitude;
                    accum[b]+=h*magnitude*magnitude;
                }''')
    headings=','.join(key+'_'+tag for key in CAPS for tag in ('peak','write_A2us','stepped_A2us'))
    columns=''.join(f"<<allPeak[{j}]<<','<<writeAA[{j}]<<','<<accum[{j}]<<','" for j in range(4))
    edit('skipped_cycles,termination','skipped_cycles,sampled_write_us,'+headings+',termination')
    edit("<<fastForward<<','<<", "<<fastForward<<','<<writeTime<<','"+columns+"<<")
    if leak:
        # Secondary control only. Duplicate the entire 470 uA at Y
        # and two 300 uA limits at X in addition to the local budget.
        edit('w.step((il+next)/2,sensorLoad,digitalLoad,h,imax,imin);',
             'w.step((il+next)/2,sensorLoad+.0006*norm(w.X),digitalLoad+.00047*norm(w.Y),h,imax,imin);')
    return model


def jobs(leak):
    candidates=list(y_route.cases())
    # Compare the extreme measured geometries, U151 ripple clocks,
    # independent Y storage and ESR and two relative phases. Choose
    # fastest socket and slowest U121 PWM as in the published Y replay.
    grid=(.001,.040,.072,.080) if leak else (.001,.040,.072,.080,.100,.120)
    for n,clock,bulk,esr,phase in product((0,24,48,72),(490,775),
                          (376.,564.),grid,(0.,.5)):
        q=candidates[n]
        require(q['group']=='guarded','Y selection')
        yield dict(q,changes=dict(q['changes'],pwm_kHz=clock,phase_cycles=phase),
               group='extra leakage' if leak else 'polymer ESR overrun' if esr>.080 else 'guarded',
               network=dict(q['network'],yu=bulk,ye=esr))


def simulate(dest,leak,write=False):
    original=recorder.harness
    try:
        recorder.harness=lambda:tap(original,leak)
        rows=physical.solve(dest,list(jobs(leak)))
        for i,row in enumerate(rows):
            q=recorder.table('runs',dest/str(i))[0]
            write_us=float(q['sampled_write_us'])
            require(write_us>999. and abs(float(q['C175_peak'])-float(row['peak175_A']))<1.e-7,
                    'instrumented duration or detector')
            row['sampled_write_us']=write_us
            if row['min_off_spare_ms'] is None:row['min_off_spare_ms']=''
            for ref in CAPS:
                peak=float(q[ref+'_peak'])
                rms=math.sqrt(float(q[ref+'_write_A2us'])/write_us)
                event=float(q[ref+'_stepped_A2us'])*1e-6
                require(0<rms<peak<5 and event>0,'storage ripple '+ref)
                row.update({ref+'_peak_A':peak,ref+'_write_RMS_A':rms,ref+'_stepped_A2s':event})
        compare('polymer-leak-HOLD.csv' if leak else 'ripple-HOLD.csv',rows,write)
    finally:
        recorder.harness=original


def run(dest,write=False):
    simulate(dest/'base',False,write)
    simulate(dest/'excess',True,write)


if __name__=='__main__':
    run(Path(sys.argv[1]),sys.argv[2:]==['--write'])

"""Independent U152 volume/rate tracking challenge. No hardware authority."""
from itertools import product
from pathlib import Path
import sys
from inlet import write,require
import physical,recorder,y_route


def shape(s):
    def change(a,b):
        nonlocal s
        require(s.count(a)==1,'ISO anchor '+a)
        s=s.replace(a,b)
    change('using namespace std;', '''using namespace std;
static int tracker;
static double RC,Caux,ext,leak;''')
    change('Files logs(argv[2]);','''Files logs(argv[2]);
    ifstream config(string(argv[2])+"/feed");
    if(!(config>>tracker>>RC>>Caux>>ext>>leak))throw runtime_error("Y feed");''')
    change('double worker=-1;','''double vclock=0,clockFloor=100,feedPeak=0,gateExit=0;
    bool lastSlew=false;
    double worker=-1;''')
    # Solve series-feed RC at converter period T with a bounded sink. Add
    # excess charger separately only after actual U405 activation. The
    # always-on direct 2.07 mA control is retained in input_clock.py.
    change('        const bool slew=iso', '''        double clk=0.;
        if(ext>0 && RC>0){
            double g=Caux/T;
            double numerator=vclock*g+w.Y/RC;
            double full=(numerator-ext)/(g+1./RC);
            vclock=full>.30?full:numerator/(g+1./RC+ext/.30);
            clk=(w.Y-vclock)/RC;
        } else{
            vclock=w.Y;
            clk=ext*norm(w.Y/.30);
        }
        if(core)clockFloor=min(clockFloor,vclock);
        feedPeak=max(feedPeak,clk);
        const double extra=clk+leak*norm(w.Y);
        iy+=extra;
        const bool slew=iso''')
    change('        double imin=(iso', '''        if(slew && xage>=500.){
            if(tracker==0)imax-=extra;
            if(tracker==2){
                // Charge feedback against the programmed CT voltage.
                // This aggregate target is a sensitivity, not an IC macromodel.
                double ref=(xage-500.)/stretch;
                double error=(w.cy*(ref-w.vy)+w.cerY*(ref-w.vyC)+w.c175*(ref-w.v175))/T;
                imax=max(0.,iy+error);
            }
        }
        if(lastSlew && !slew)gateExit=max(gateExit,w.X-w.Y);
        lastSlew=slew;
        double imin=(iso''')
    change('w.step((il+next)/2,sensorLoad,digitalLoad,h,imax,imin);',
           'w.step((il+next)/2,sensorLoad+.0006*norm(w.X),digitalLoad,h,imax,imin);')
    change('skipped_cycles,termination','skipped_cycles,vclock,feedPeak,gateExit,termination')
    change("<<fastForward<<','<<","<<fastForward<<','<<clockFloor<<','<<feedPeak<<','<<gateExit<<','<<")
    return s


def cases():
    model=list(y_route.cases())
    options=[
        ('U405',0.,0.,0.,.00047,.0006),
        ('direct',0.,.156,.001,.00047,.0006),
        ('series',330.,.156,.001,.00047,.0006),
        ('late',350.,.035,.001,.00047,.0006),
        ('immediate',0.,.156,.0016,.00047,0.)]
    for tag,rc,cap,ext,leak,extra in options:
        for i,track in product((0,72),(0,1,2)):
            for late in (0,1):
                q=model[i]
                yy=q['network']['yy']+(cap if rc==0 else 0)
                net=dict(q['network'],yy=yy,backupExtra=.000004+extra,
                    ye=.001 if i==0 else .08,yu=376. if i==0 else 564.)
                change=dict(q['changes'],pwm_kHz=490. if i==0 else 775.,late=late)
                yield dict(q,group=tag,network=net,changes=change),dict(tracker=track,series=rc,
                     cap_uF=cap,clock_A=ext,leak_A=leak,U405_extra=extra,late=late,sample=i)


def run(dest,folder):
    original=recorder.harness
    jobs=[]
    for i,(q,c) in enumerate(cases()):
        d=folder/str(i); d.mkdir(parents=True,exist_ok=True)
        (d/'feed').write_text(' '.join(map(str,list(c.values())[:5])))
        jobs.append(q)
    try:
        recorder.harness=lambda:shape(y_route.harness(original))
        rows=physical.solve(folder,jobs)
        for i,((q,c),r) in enumerate(zip(cases(),rows,strict=True)):
            r.update(c)
            raw=recorder.table('runs',folder/str(i))[0]
            r.update({k:raw[k]for k in ('vclock','feedPeak','gateExit')})
            print(i,c['tracker'],q['group'],q['changes']['late'],r['shunt_spare_mA'],r['minimum_guard_mV'],raw['gateExit'],r['conditional_screen'])
        write(dest/'pwm-iso-HOLD.csv',rows)
    finally:
        recorder.harness=original


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))

"""Audit charge through R128 independently of the switch model's own KCL.
Use the private output of launch.py and the published unmodified reference.
"""
from pathlib import Path
import os,sys,csv,io,tempfile
import numpy as np
P=Path(__file__).resolve().parent
sys.path.insert(0,str(P.parents[1]/'E920/experiments/pulse'))
import simulate as sim

def instrument(builder):
    def revise(ports):
        src=builder(ports)
        def insert(needle,text):
            nonlocal src
            assert src.count(needle)==1
            src=src.replace(needle,text+needle)
        insert('void prebias(double v)',r'''
        // Post-R128 states. Include every Y reservoir and both X buffers.
        // The charging currents are obtained by differencing Q, independent
        // of every current reported by the companion models.
        double charge128=0.,sumLoad=0.,qBefore=0.,qAfter=0.,worst=0.,worstStep=0.;
        double postQ()const{
            return pulse.stored(vx,cin)+cGPS*vGPS+cAna*vAna+cy*vy+
                cerY*vyC+cap408*v408+cap411*v411+c175*v175;
        }
        ''')
        insert('w.step((il+next)/2,sensorLoad+.0006*norm(w.X),digitalLoad,h,imax,imin);',r'''
                const double prior=w.postQ();
                const double predicted=sensorLoad+.0006*norm(w.X)+digitalLoad;
                ''')
        insert('subtime+=h; il=next;',r'''
                if(excite){
                    if(!pulse.count)w.qBefore=prior;
                    w.sumLoad+=h*predicted;
                    w.charge128+=h*w.physical128;
                    w.qAfter=w.postQ();
                    w.worst=max(w.worst,abs((w.charge128-w.sumLoad)-(w.qAfter-w.qBefore)));
                    w.worstStep=max(w.worstStep,abs(w.physical128-predicted-(w.qAfter-prior)/h));
                }
                ''')
        insert("file<<count<<",r'''
        for(double val:{w.charge128,w.sumLoad,w.qAfter-w.qBefore,w.worst,w.worstStep})file<<val<<' ';
        ''')
        return src
    return revise

def generate(home,signals):
    sim.instrument=instrument(sim.instrument)
    assert sim.OUTPUT.pop()=='steps'
    sim.OUTPUT+='shunt_uC postload_uC poststorage_uC worst_uC worst_A steps'.split()
    inputs,raw=sim.prepare(home,['nominal'])
    assert abs(raw[0]['clock_max_A']-.644106)<1e-6 and abs(raw[0]['sliding_A']-.535969)<1e-6
    for tag in [pre+line+str(b) for pre in ('depleted','retained') for line in ('Fine','Hot100') for b in (0,1)]:
        with np.load(signals/(tag+'.npz'),allow_pickle=False) as z:
            t=z['s']*1e6
            amp=z['amp']
            assert t[0]==0. and abs(t[-1]-110)<1.e-6 and np.diff(t).min()>0 and np.abs(amp).max()<10
            q=np.trapezoid(amp,t)
            path=home/(tag+'.txt')
            np.savetxt(path,np.column_stack((t,amp)),fmt='%.17g')
            inputs[tag]=dict(path=path,amount=q,clk=z['clock'][:2]*1e6,stop=t[-1])
    # Independent prefixes and two discretizations. 100 ns smoothing would
    # hide the adverse cycle. Use the actual pin waveform without filtering.
    states=[(80,.56,0.),(90,.44,.5)]
    def worker(state):
        width,fs,phase=state
        folder=home/str(width)
        folder.mkdir()
        binary=sim.compile_sim(folder,width)
        cases=[sim.trial(source=tag,width=width,MHz=fs,phase=phase,step_ns=step)
               for tag in inputs for step in (1.,.5)]
        return list(sim.replay(binary,folder,cases,inputs))
    out=[row for g in map(worker,states) for row in g]
    for row in out:
        assert abs(row['shunt_uC']-row['postload_uC']-row['poststorage_uC'])<1e-6
        assert row['worst_uC']<1e-6 and row['worst_A']<1e-5, row['worst_A']
    return out

if __name__=='__main__':
    if not __debug__ or sys.argv[1:] not in ([],['--write']):raise SystemExit('enable assertions')
    with tempfile.TemporaryDirectory() as d:
        data=generate(Path(d),Path(os.environ['GR86_PULSES']))
    buf=io.StringIO()
    w=csv.DictWriter(buf,list(data[0]),lineterminator='\n')
    w.writeheader()
    for r in data:w.writerow({k:format(v,'.10g') if isinstance(v,float) else v for k,v in r.items()})
    path=P/'shunt-HOLD.csv'
    if sys.argv[1:]:path.write_text(buf.getvalue())
    assert path.read_text()==buf.getvalue()
    for tag in dict.fromkeys(r['source'] for r in data):
        group=[r for r in data if r['source']==tag]
        print(tag,'max demand / min reserve mA',max(r['peak128_A'] for r in group)*1e3,
              min(r['r128_spare_mA']for r in group),'KCL uC',max(r['worst_uC']for r in group))

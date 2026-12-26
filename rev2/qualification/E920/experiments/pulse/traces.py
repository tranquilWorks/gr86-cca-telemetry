"""Substep witness at the first forced internal clock period."""
import numpy as np
import simulate as sim

FIELDS='end_us dt_us imposed_A sensor_A C1408_A C1402_A branch_A shunt_A guarded_A U121_A X_V Y_V pin_V'.split()
ANCHOR='double a=t-first;'
EXTRA='''
        static ofstream wave(out+"-substeps");
        if(a-h<1.5){
            if(!wave)throw runtime_error("missing scope output");
            wave<<setprecision(17);
            for(double v:{a,h,imposed,w.iSense,I[1],I[2],local,w.physical128,guard,il,w.X,w.Y,w.u1401})
                wave<<v<<' ';
            wave<<'\\n';
        }else if(wave.is_open()){
            wave.close();
            if(!wave)throw runtime_error("failed scope output");
        }
'''


def trials():
    return [sim.trial(src,window_ns=win)for src,win in
            [('nominal',0.),('nominal',10.),('nominal',25.),('high',0.),('high',25.)]]


def sample(home,inputs):
    program=sim.instrument(sim.ports(80))
    sim.require(program.count(ANCHOR)==1,'scope hook')
    base=sim.recorder.harness
    try:
        sim.recorder.harness=lambda:program.replace(ANCHOR,ANCHOR+EXTRA)
        binary=sim.recorder.compile_sim(home/'scope')
    finally:
        sim.recorder.harness=base
    records=trials()
    group=home/'scope-run'
    data=list(sim.replay(binary,group,records,inputs))
    traces=[]
    for index,r in enumerate(data):
        wave=np.loadtxt(group/str(index)/'reply-substeps')
        sim.require(len(wave)>=1500 and wave.shape[1]==len(FIELDS),'scope length')
        for point in wave:
            traces.append(dict(source=r['source'],window_ns=r['window_ns'],**dict(zip(FIELDS,point))))
    return data,traces

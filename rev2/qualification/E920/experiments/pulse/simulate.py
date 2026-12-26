"""Experimental short launch replay using the issued U121 switch and Y network."""
import csv
import hashlib
import os
from functools import lru_cache
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
E = HERE.parents[1]
BUCK = E / 'buck'
sys.path.insert(0, str(BUCK))
import input_stroke as stroke
import input_tps as tps
from input_watch import alarm, LEGS
import sensor_line
import recorder
from inlet import require, write

OUTPUT = """oil_us exposure_us imposed_uC bin_lo_A bin_hi_A branch_lo_A branch_hi_A
 near_peak_A far_peak_A shunt_lo_A first1_A first10_A peak128_A peak_after_clock_us
 before_A vin_min_V vin_max_V below468_us above510_us X_min_V Y_min_V GPS_min_V
 analog_min_V P_min_V P_max_V U121_peak_A kcl_A line_kcl_A load_uC feed_uC
 stored_uC debit_error_uC raw128_A vin_low_at_us vin_high_at_us pre_low_V pre_high_V steps""".split()


class Tables:
    def __init__(self, width):
        require(width in (80,90),'copper width')
        self.prefix = 'pwm80-' if width==80 else 'pwm-'

    def __truediv__(self,key):
        require(key in ['pwm-'+tag+'-HOLD.csv' for tag in ('native','terminals','returns')], key)
        return BUCK / key.replace('pwm-',self.prefix)


@lru_cache(maxsize=2)
def ports(width):
    return tps.ports(Tables(width),'hot')


def instrument(p):
    program=tps.instrument(p,recorder.harness)
    def edit(old,new):
        nonlocal program
        require(program.count(old)==1,'solver anchor '+old)
        program=program.replace(old,new)
    edit('struct Network {',(HERE/'pulse.hpp').read_text()+'\nstruct Network {')
    edit('    Files logs(argv[2]);','    pulse.plan(argv[2]);\n    Files logs(argv[2]);')
    edit('    w.prebias(c.prebias);','''    w.prebias(c.prebias);
    pulse.V[0]=pulse.V[1]=c.prebias;''')
    edit('''            oil.cap(vx,cin,.003,h);oil.b-=iSense;
            inst.join(oil,xESR);x.b+=iSense;''','''            if(pulse.split){
                pulse.stamp(oil,iSense,h);
                inst.join(oil,0.);
            }else{
                oil.cap(vx,cin,.003,h);oil.b-=iSense;
                inst.join(oil,xESR);
            }
            x.b+=iSense;''')
    edit('''        advance(vp,P,c1401,rP); u1401=remote?oil.node(instV,xESR):X;
        if(remote)maxSense=max(maxSense,abs((instV-u1401)/xESR));
        advance(vx,u1401,cin,remote?.003:xESR); advance(vy,Y,cy,rbulk);''','''        advance(vp,P,c1401,rP);
        if(pulse.split&&remote){
            u1401=pulse.recover(instV,h,residual);
            vx=pulse.stored(0,0)/(pulse.C[0]+pulse.C[1]);
        }else{
            u1401=remote?oil.node(instV,xESR):X;
            pulse.feed=(instV-u1401)/xESR;
            advance(vx,u1401,cin,remote?.003:xESR);
        }
        maxSense=max(maxSense,abs(pulse.feed));
        advance(vy,Y,cy,rbulk);''')
    edit('double oil=oilPower*min(norm(oilAge/400.),norm((2300-oilAge)/400.));',
         'double oil=0.*oilPower; // Replaced by imposed current at each network substep.')
    edit('int n=max(1,int(ceil(duration/requestedStep)));','''if(excite&&oilAge+T>=pulse.first+pulse.offset)
                requestedStep=min(requestedStep,pulse.step);
            int n=max(1,int(ceil(duration/requestedStep)));''')
    old='w.step((il+next)/2,sensorLoad+.0006*norm(w.X),digitalLoad,h,imax,imin);'
    edit(old,'''const double tauPulse=oilAge-T+subtime-pulse.offset;
                const double trial=excite?pulse.average(tauPulse,h):0.;
                if(excite&&!pulse.count)pulse.initial=pulse.stored(w.vx,w.cin);
                if(!w.remote||settling||port!=0.||cpu)throw runtime_error("unexpected overlap");
                w.iSense+=trial;sensorLoad+=trial;
                '''+old)
    old='double measured=abs(shunt)+pos(w.S)/w.dividerR;'
    edit(old,old+'''
                if(excite)pulse.record(w,tauPulse,h,trial,measured,il,pulse.feed,t);
                else pulse.startupMax=max(pulse.startupMax,measured);''')
    edit('xage+=jump;if(excite)oilAge+=jump;',
         'if(excite)throw runtime_error("skip during injection");\n                xage+=jump;')
    edit('if(excite&&oilStart<0.)oilStart=t;','if(excite&&oilStart<0.){pulse.fan();oilStart=t;}')
    return program


def compile_sim(home,width):
    base=recorder.harness
    try:
        code=instrument(ports(width))
        recorder.harness=lambda:code
        return recorder.compile_sim(home)
    finally:
        recorder.harness=base


@lru_cache(maxsize=64)
def path(width,near,far,esr_mohm,esl_nh,mode):
    p=ports(width)
    mat=sensor_line.coefficients(sensor_line.read('matrix'),'hot')
    # Preserve measured common-path resistance in the parent. Match the
    # total R128.2->IC self-resistance of the selected full-width solve.
    r,l=mat
    rho=p.d('U1401.12')/r[0,0]
    shared=p.r['U1401.12','R906.1']
    R=r*rho-shared
    net=sensor_line.Network((R,l),(near,far),(esr_mohm*.001,esl_nh),mode)
    require(abs(R[0,0]+shared-p.d('U1401.12'))<1e-12,'route offset')
    return net


def config(d,width,fs,phase,vfeed):
    p=ports(width)
    old=stroke.input_launch.PROFILES
    try:
        stroke.input_launch.PROFILES=dict(old,**stroke.input_ft.TESTS)
        with alarm(LEGS):
            case=('ft1V8',True,phase,vfeed,570.,'resonant',3.,25.,'none')
            job,_=tps.build(p,d,case,'hot',235.,0,fs)
    finally:
        stroke.input_launch.PROFILES=old
    job['network'].update(yu=376.,ye=.08,logicExtra=.0043)
    require(abs(job['network']['xe']-p.d('U1401.12')+p.r['U1401.12','R906.1'])<1e-10,
            'unexpected shared path')
    require(job['network']['currentError']==.010 and job['changes']['route_scale']==1.,'guard')
    with (BUCK/'stimuli.csv').open()as f:
        cases={r['case']:r for r in csv.DictReader(f)}
    q=dict(cases[job['source']],**job['changes'])
    q['study']=str(job['attempts'])+job['mode']
    q.update(sd_edge=job['edge']*job['ct']*(1-job['tol']*.01),
             settle=job['wait']*1000,defer=job['defer']*.001,fast=job['fast'],card=job['card'])
    write(d/'test.csv',[dict(q,**job['network'])])


SHARED='width MHz phase main_V near_uF far_uF ESR_mOhm ESL_nH mode split'.split()


def replay(binary,d,records,inputs):
    r=records[0]
    width,fs,phase=r['width'],r['MHz'],r['phase']
    config(d,width,fs,phase,r["main_V"])
    net=path(width,r["near_uF"],r["far_uF"],r["ESR_mOhm"],r["ESL_nH"],r["mode"]) if r["split"] else path(width,4.7,3.5,12.,.8,"split")
    files=[]
    for j,trial in enumerate(records):
        require(all(r[k]==trial[k] for k in SHARED),'divergent prefix')
        child=d/str(j)
        child.mkdir()
        files.append(child)
        source=inputs[trial['source']]
        delta=trial['offset']/fs
        q=[int(r['split']),delta,trial['step_ns']*.001,trial['window_ns']*.001,
           *source['clk'],source['stop'],trial['factor'],*net.c,*net.R.flat,*net.L.flat]
        sig=os.path.relpath(source['path'],child)
        require(len(sig.split())==1,'signal path')
        (child/'forcing').write_text(' '.join(format(v,'.17g')for v in q)+'\n'+sig+'\n')
    (d/'branches').write_text('\n'.join(f.name for f in files)+'\n')
    subprocess.run([binary,d/'test.csv',d],check=True,cwd=d,timeout=900)
    for f,trial in zip(files,records,strict=True):
        vals=list(map(float,(f/'reply').read_text().split()))
        require(len(vals)==len(OUTPUT)and np.isfinite(vals).all(),'incomplete output')
        row=dict(trial,**dict(zip(OUTPUT,vals)))
        require(abs(row['imposed_uC']-trial['factor']*inputs[trial['source']]['amount'])<1.e-8,
                'programmed charge')
        row.update(r128_spare_mA=930.-row['peak128_A']*1000.,X_spare_mV=1000.*(row['X_min_V']-4.87),
                   Y_spare_mV=1000.*(row['Y_min_V']-4.70))
        yield row


def prepare(home,tags):
    from profiles import describe
    inputs={}
    results=[]
    for tag in tags:
        result,a,clk=describe(tag)
        p=home/(tag+'.txt')
        np.savetxt(p,a[:,(0,4)],fmt='%.17g')
        inputs[tag]=dict(path=p,clk=clk[:2],stop=a[-1,0],amount=result['charge_uC'])
        results.append(result)
    # Two controlled rectangular loads use a 10ns rise and a 100us
    # plateau. They are not estimates of either TPS63070 waveform.
    first,second=inputs['nominal']['clk']
    for name,value in [('held480',.480),('held600',.600)]:
        path=home/(name+'.txt')
        np.savetxt(path,[(0.,0.),(first,0.)]+[(first+.010+j,value) for j in range(101)],fmt='%.17g')
        inputs[name]=dict(path=path,clk=(first,second),stop=first+100.010,amount=100.005*value)
    return inputs,results


def trial(source='nominal',width=80,MHz=.56,phase=0.,main_V=16.,near_uF=4.7,far_uF=3.5,
          ESR_mOhm=12.,ESL_nH=.8,mode='split',offset=0.,step_ns=1.,window_ns=0.,split=1,factor=1.):
    return locals()


def groups():
    """One prehistory per electrical state and U121/U151 phase relationship."""
    from profiles import TAGS
    for width in (80,90):
        for phase in (0.,.5):
            state=dict(width=width,MHz=.56 if not phase else .44,phase=phase)
            rows=[]
            def add(source, **opts):
                q=trial(source,**state,**opts)
                if q not in rows:
                    rows.append(q)
            for tag in TAGS:
                for win in (0.,10.,25.):
                    add(tag,window_ns=win)
                if tag!='trap':
                    for shift in (.25,.50,.75):
                        for win in (0.,10.):
                            add(tag,offset=shift,window_ns=win)
            for tag in ('held480','held600'):
                add(tag)
            add('nominal',factor=0.)
            if not phase:
                for tag in ('nominal','high'):
                    for step in (.5,.25,.125):
                        for win in (0.,10.,25.):
                            add(tag,step_ns=step,window_ns=win)
                    for win in (2.,5.,15.,20.,40.):
                        add(tag,step_ns=.25,window_ns=win)
                    add(tag,window_ns=10.,factor=1.2)
            yield 'route',rows
    for label,alter in (
            ('scalar',dict(split=0,near_uF=6.65,far_uF=0.,ESR_mOhm=3.,ESL_nH=0.,mode='scalar')),
            ('small',dict(near_uF=3.5,far_uF=3.5)),
            ('near',dict(near_uF=7.,far_uF=3.5)),
            ('remote',dict(near_uF=4.7,far_uF=10.)),
            ('cold_parts',dict(ESR_mOhm=1.,ESL_nH=.2,mode='direct')),
            ('high_loss',dict(ESR_mOhm=30.,ESL_nH=2.,mode='paired')),
            ('return',dict(ESR_mOhm=12.,ESL_nH=.8,mode='penalty')),
            ('low_supply',dict(main_V=8.)),
            ('slow_phase',dict(MHz=.44,phase=0.)),
            ('fast_phase',dict(MHz=.56,phase=.5))):
        yield label,[trial(tag,**alter,window_ns=win) for tag in ('nominal','high','lower')
                     for win in (0.,10.,25.)]
    # This unbatched control must match the corresponding batched row.
    yield 'isolated',[trial()]


def generate(home):
    from profiles import TAGS
    inputs,summaries=prepare(home,TAGS)
    binaries={width:compile_sim(home/str(width),width)for width in (80,90)}
    data=[]
    for n,(name,tests)in enumerate(groups()):
        rows=list(replay(binaries[tests[0]['width']],home/('batch'+str(n)),tests,inputs))
        data.extend(dict(panel=name,**r)for r in rows)
        print(n,name,len(rows),f"R128 max {max(r['peak128_A']for r in rows):.7f} A",flush=True)
    return summaries,data

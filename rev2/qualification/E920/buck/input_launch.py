"""Use native P, X and Y paths in the waveform-coupled SD and startup study."""
from pathlib import Path
from itertools import product
import sys

import physical
import probe
import recorder
import y_route
import extracted
import input_coupled
import input_iso
from inlet import require,write
from input_network import ports


def overlay(p,source):
    # Keep the earlier production model untouched. Use the measured positive
    # matrix and include diagonal estimates of the corresponding return drops.
    z=dict(p.r)
    for upper,ground in (('C140.1','C140.2'),('C1401.1','C1401.2')):
        z[upper,upper]+=p.high[ground]
    for a,b in (('C140.1','C1401.1'),('C1401.1','C140.1')):
        z[a,b]+=p.plan[a[:-1]+'2',b[:-1]+'2']
    positive=extracted.resistance
    reservoir=y_route.resistances
    try:
        extracted.resistance=lambda:z
        y_route.resistances=lambda:p.y(full=True)
        code=input_iso.shape(input_coupled.patch(source,False))
    finally:
        extracted.resistance=positive
        y_route.resistances=reservoir
    def edit(old,new,n=1):
        nonlocal code
        require(code.count(old)==n,'launch anchor '+old)
        code=code.replace(old,new)
    for cap,ret,num in (('C127.2','va','A'),('C128.2','vb','S')):
        value=f'(.004+{p.high[cap]}*rwire)'
        edit('cap('+ret+',cc/2,.004,h)','cap('+ret+',cc/2,'+value+',h)')
        edit('advance('+ret+','+num+',cc/2,.004)','advance('+ret+','+num+',cc/2,'+value+')')
    edit('+.00083)*rwire;',f'+{p.arm1+p.high["R131.2"]})*rwire;')
    edit('+.00096)*rwire;',f'+{p.arm2+p.high["R136.2"]})*rwire;')
    edit('static int tracker;', '''static int tracker;
static double latency,front,firstRequest,oilDelay;''')
    edit('    Files logs(argv[2]);','''    ifstream profile(string(argv[2])+"/charge");
    if(!(profile>>latency>>front>>firstRequest>>oilDelay))throw runtime_error("card charge");
    Files logs(argv[2]);''')
    edit('earliest=630000.', 'earliest=firstRequest',2)
    edit('double oilAge=0,','bool oilArmed=false; double oilStart=-1,oilPeak=0,oilGate=0,oilAge=0,')
    edit('        oilAge=core?oilAge+T:0.;','''        // MR follows the original CORE level. A low sense or a
        // manual reset restarts the full timer. Separately test CPU
        // gating and the original immediate connection as controls.
        if(!core || three<3.11605){oilGate=0.;oilArmed=false;}
        else if(three>=3.19395125 || oilArmed){
            if(oilArmed)oilGate+=T;
            oilArmed=true;
        }
        bool excite=core && (oilDelay<0?cpu:oilGate>=oilDelay);
        oilAge=excite?oilAge+T:0.;
        if(excite&&oilStart<0.)oilStart=t;''')
    edit('        double sensor=(.085','        oilPeak=max(oilPeak,oil);\n        double sensor=(.085')
    edit('            double tag=boundary>0?', '''            // Do not skip the delayed excitation load step.
            if(core && oilDelay>0. && oilGate<oilDelay+3000. && boundary>0.)
                boundary=oilGate>0.?min(boundary,oilDelay-oilGate):0.;
            double tag=boundary>0?''')
    edit('xage+=jump;oilAge+=jump;','xage+=jump;if(excite)oilAge+=jump;if(oilGate>0)oilGate+=jump;')
    edit('double worker=-1;', 'double cardDose=0,peakRush=0;double worker=-1;')
    edit('double rush=settling&&since<c.edge_us?c.card*3.46/c.edge_us:0.;','''auto charged=[&](double age){
            const double x=norm((age-latency)/c.edge_us);
            return x<.10?x*front:.10*front+(x-.10)*(1.-.1*front)/.90;
        };
        double rush=settling?c.card*3.46*(charged(since+T)-charged(since))/T:0.;
        if(since>latency+c.edge_us)rush=0.;
        peakRush=max(peakRush,rush);
        cardDose+=rush*T;''')
    edit('if(since<c.edge_us)boundary=min(boundary,c.edge_us-since);',
         'if(since<latency+c.edge_us)boundary=0.;')
    edit('skipped_cycles,vclock','skipped_cycles,dose_uC,rush_mA,vclock')
    edit("<<fastForward<<','<<clockFloor","<<fastForward<<','<<cardDose<<','<<peakRush*1000<<','<<clockFloor")
    edit('rush_mA,vclock','rush_mA,oilWait_us,oilPeak_A,vclock')
    edit("<<peakRush*1000<<','<<clockFloor","<<peakRush*1000<<','<<oilStart-coretime<<','<<oilPeak<<','<<clockFloor")
    return code


PROFILES={
    # CT (pF), fractional time coefficient, ton, tr, front ratio,
    # firmware request time in us, attempts, tail after rise in ms.
    'immediate':(9212.,.5,0.,1.2,1.,630000.,1,0.),
    '1V8':(9212.,.5,3.6,1.2,1.,630000.,1,0.),
    '3V6':(9212.,.5,3.8,1.6,1.,630000.,1,0.),
    'slow':(9588.,2.,3.8,1.6,1.,630000.,1,0.),
    'detuned':(9212.,.5,3.6,1.2,1.,630000.,1,0.),
    'release':(9212.,.5,3.6,1.2,1.,630000.,1,0.),
    'retry':(9212.,.5,3.6,1.2,1.,630000.,3,0.),
    'early':(9212.,.5,3.6,1.2,1.,30000.,1,0.),
    'power':(9212.,.4,3.6,1.2,1.,630000.,1,0.),
    'front':(9212.,.5,3.6,1.2,2.,630000.,1,0.),
    'peak':(9212.,.5,3.6,1.2,3.,630000.,1,0.),
    'tail':(9588.,2.,3.8,1.6,1.,630000.,1,1.),
}


def clock_input(selector):
    if selector=='none':return 0.,0.,0.
    if selector=='series':return 363.,.156,.001
    if selector=='thin':return 297.,.035,.001
    if selector=='lowR':return 297.,.156,.001
    if selector=='highR':return 363.,.035,.001
    if selector=='center':return 330.,.100,.001
    if selector=='direct':return 0.,.156,.001
    raise ValueError(selector)


def launches(label,clock):
    for isolator,phase in product((False,True),(0.,.5)):
        for name in PROFILES:
            if name in ('detuned','release'):continue
            if label in ('cold','fine','shift') and name not in ('immediate','1V8','3V6','front'):continue
            if name=='retry' and phase:continue
            yield name,isolator,phase,16.,490. if not phase else 775.,'resonant',3.,25.,clock
    if label=='hot':
        for vin,tracker in product((8.,10.,15.713,16.),('short','middle','resonant')):
            yield 'immediate',True,.25,vin,620.,tracker,3.,10.,clock
        for name,phase in product(('immediate','1V8','front'),(0.,.25,.50,.75)):
            yield name,True,phase,16.,775.,'long',10.,25.,clock


        for freq,phase,select in product((560.,620.34739454,690.),(0.,.5),('thin','series')):
            yield '1V8',True,phase,16.,freq,'resonant',3.,25.,select
        for select,freq in product(('thin','series','lowR','highR'),(490.,775.)):
            yield 'slow',True,.5,16.,freq,'middle',10.,25.,select
        for freq,phase in product((490.,560.,775.),(0.,.5)):
            yield 'detuned',True,phase,16.,freq,'long',3.,25.,'series'
            yield 'release',False,phase,16.,freq,'short',3.,25.,'thin'


def build(p,case):
    name,hi,phase,vin,frequency,shape,edge,step,clock=case
    ct,factor,ton,tr,front,first,attempts,tail=PROFILES[name]
    rc,cy,external=clock_input(clock)
    duration=factor*ct*tr/.8
    delay=ct*factor*(ton-.9*tr/.8) if ton else 0.
    r=p.r
    y=p.y(full=True)
    shared=r['R151.1','R401.1']
    tx=p.d('R128.1')-r['R128.1','C128.1']+shared+(.04324 if hi else .03666)
    xy=p.d('R151.1')-shared+p.d('U152.1')+y['common']+(.182 if hi else .141)
    sensor=p.d('U1401.12')-r['U1401.12','R906.1']
    gps=p.d('R401.1')-r['R401.1','U1401.12']+p.d('U403.1')+(.05 if hi else .001)
    analog=p.d('R906.1')-r['R906.1','U1401.12']+(1.06 if hi else .94 if name=='release' else .96)
    cap=7.777+(cy if not rc else 0.)
    job=probe.trial(name,line=vin,charge=173.362,fs=.56 if frequency==560. else .44,arm=.091,pair=13.2,poly=128.,local=28.,ct=9400,tol=6,
          x=6.65,y=376.,z=cap,leg=tx,xy=xy,xf=sensor,gf=gps,ratio=analog,
          gps=3.5,analog=2.135,pe=.008 if hi else .001,ye=.08 if hi else .001,
          by=.010 if hi else .001,damp=.059 if name=='detuned' else .055 if hi else .033,remote=16 if hi else 2,
          n=attempts,dt=step,phase=phase,clock=frequency)
    # Keep the actual 9400 pF population and both installed tolerance endpoints.
    require(ct in (8836.,9212.,9588.,9964.),'CT envelope')
    job['tol']=2 if ct in (9212.,9588.) else 6
    # 34.476 uF previous bound, C806 through D802 and direct C812
    # each at +56% above 100 nF. Include both even if C806 is precharged.
    job['card']=34.788
    job['edge']=duration/(9400*(1.-job['tol']*.01))
    job['network']['backupExtra']=.000604
    speed=3.46*34.788*1000/duration
    half=.5/3.46
    reach=half/front if half<=.1*front else .1+.9*(half-.1*front)/(1.-.1*front)
    tHost=(1.-reach)*duration*.001+tail
    tStable=(delay+duration)*.001+tail
    total=p.distance(p.vin,'C175.1')+p.d('R176.1')+p.high['R176.2']+job['network']['ohm175']
    meta=dict(matrix=p.label,profile=name,branch_hi=hi,VIN=vin,AC=shape,edge_ns=edge,
         source_clock=clock,feed_R=rc,feed_C=cy,extra_uA=2070 if external else 1070,
         initial_wait_ms=first*.001,contact_installed=first>=630000.,
         CT_installed_pF=ct,factor=factor,front=front,delay_us=delay,full_us=duration,
         expected_rush_mA=speed*front,stable_ms=tStable,host_ms=tHost,tail_ms=tail,
         dwell_ms=110-tStable,t90_ms=(delay+.9*duration)*.001,C175_mOhm=total*1000)
    td=28000. if phase else 12000.
    meta.update(U1402_us=td)
    return job,meta,(2,rc,cy,external,.00047),(delay,front,first,td)


def batch(dest,folder,label,clock):
    p=ports(dest,label)
    jobs=[];meta=[]
    for i,case in enumerate(launches(label,clock)):
        job,r,feed,charge=build(p,case)
        child=folder/str(i)
        input_coupled.put(child,r['AC'],.35,round(job['changes']['fs_MHz']*1000),r['edge_ns'],0.,1,16384)
        (child/'feed').write_text(' '.join(map(str,feed)))
        (child/'charge').write_text(' '.join(map(str,charge)))
        jobs.append(job)
        meta.append(r)
    original=recorder.harness
    try:
        recorder.harness=lambda:overlay(p,original)
        rows=physical.solve(folder,jobs)
    finally:
        recorder.harness=original
    for i,(r,row) in enumerate(zip(meta,rows,strict=True)):
        raw=recorder.table('runs',folder/str(i))[0]
        r.update({k:raw[k]for k in ('vclock','feedPeak','gateExit','dose_uC','rush_mA','oilWait_us','oilPeak_A')})
        r.update(input_coupled.read_stats(folder/str(i)))
        r.update(row)
        dose=34.788*3.46*float(row['attempts'])
        require(abs(float(r['dose_uC'])-dose)<1e-5,'full load charge')
        require(abs(float(r['rush_mA'])-r['expected_rush_mA'])<1e-4,'rush envelope')
        r['profile_ok']=(r['contact_installed'] and .1<=r['host_ms']<=35 and
              r['dwell_ms']>=20 and r['t90_ms']<=75.72640001 and r['expected_rush_mA']<=34.632*3.46*1000/6627+1.e-11)
    return meta


def run(dest,folder,clock):
    rows=[]
    for label in ('hot','fine','shift','cold'):
        rows.extend(batch(dest,folder/label,label,clock))
    write(dest/'pwm-launch-HOLD.csv',rows)
    print(len(rows),'early card tests',sum(not a['conditional_screen']for a in rows),'electrical misses')


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3] if len(sys.argv)>3 else 'none')

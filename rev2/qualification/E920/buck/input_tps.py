"""Guarded U121 transfer with a TPS57112C-Q1 secondary power stage.

This file challenges startup charge and current presented at the primary
regulator. It does not solve the downstream controller's compensation.
"""
from itertools import product
from pathlib import Path
import sys

import recorder
import input_lineage
import input_gpsrc
from input_pair import simple
import input_samples
import physical
import input_sync as sync
from input_watch import alarm,LEGS
from input_coupled import kernel,read_stats
from input_network import ports
from input_launch import overlay
from inlet import require,write


def fitted(program,r125=19100.,c134=5100.,c141=2200.):
    def edit(old,new):
        nonlocal program
        require(program.count(old)==1,'supervisor '+old)
        program=program.replace(old,new)
    edit('1/18000.+.001/h; q.b+=release*.001/h;',
         f'1/{r125}+{c141*1.e-6}/h; q.b+=release*{c141*1.e-6}/h;')
    edit('1/180000.+1/11000.+.001/h; b.b=v/180000.+sense*.001/h;',
         f'1/43200.+1/2870.+{c134*1.e-6}/h; b.b=v/43200.+sense*{c134*1.e-6}/h;')
    edit('double g=1/1500000.+.000022/h;','double g=1/20000000.+.000150/h;')
    edit('double k=(release-sense)*.000022/h;', 'double k=(release-sense)*.000150/h;')
    # TPS57112C-Q1 winding, switch and bias sensitivity. At 253 mA
    # add 3 mA, at 71 mA add 23 mA from Y on top of the 80% budget.
    edit('double clk=0.;', '''if(run&&!cpu)iy+=.003;
        if(run&&cpu&&!settling&&!traffic)iy+=.023;
        double clk=0.;''')
    return program


def instrument(p,base,falling=False,r125=19100.,c134=5100.,c141=2200.,explicit_uv=True):
    s=fitted(sync.prelock(overlay(p,base),falling),r125,c134,c141)
    def edit(a,b):
        nonlocal s
        require(s.count(a)==1,a)
        s=s.replace(a,b)
    edit('static double earlyK','''static double ssCap,ssPull,ssV,ssOffset,SSdone,pgFraction,knee1,knee2;
static double startL,preCPU,lossCPU,pgAge,doneAge,peakCharge3,peakPulse,phase3;
static double earlyK''')
    edit('    ifstream pre(string(argv[2])+"/pre");','''    ifstream pre(string(argv[2])+"/pre");
    ifstream tps(string(argv[2])+"/tps");
    if(!(tps>>ssCap>>ssPull>>ssV>>ssOffset>>SSdone>>pgFraction>>knee1>>knee2>>startL>>preCPU>>lossCPU))
        throw runtime_error("TPS57112C profile");
    pgAge=doneAge=-1.; peakCharge3=peakPulse=phase3=0.;''')
    edit('double ramp3=c.late?2200.:1000.;','''// 1 nF * 1 V / 1 uA = 1000 us. Nominal mismatch and a steeper
        // no-handoff control keep the same 3.46 V conservative endpoint.
        double ramp3=1000.*ssV*ssCap/ssPull;''')
    edit('        if(run&&runtime3>delay3)three=min(c.rise3,three+T*c.rise3/ramp3);','''        if(run&&runtime3>delay3){
            double rampVoltage=(runtime3-delay3)*ssV/ramp3;
            double knee=.85*ssV;
            double track=pos(rampVoltage-ssOffset);
            if(SSdone>0 && rampVoltage>knee){
                // Only a tracking point at 0.4 V and an end point
                // of 98% at 1.1 V are characterized. Interpolate,
                // then resume at the maximum initial slope.
                double a=knee-ssOffset;
                track=rampVoltage>SSdone?.98*ssV+(rampVoltage-SSdone):
                      a+(.98*ssV-a)*(rampVoltage-knee)/(SSdone-knee);
            }
            three=max(three,c.rise3*norm(track/ssV));
            if(three>=c.rise3 && doneAge<0.)doneAge=runtime3;
        }''')
    edit('''        // U151 RESET clears after 2 to 5 ms following the FB threshold.
        bool nextCore=run && runtime3>delay3+.93*ramp3+(c.late?5000.:2000.) && three>3.19 && pg;''',
        '''        // PWRGD is a direct open drain. Take no internal delay.
        bool nextCore=run && three>=pgFraction*c.rise3 && pg;
        peakCharge3=max(peakCharge3,charge);
        if(nextCore&&pgAge<0.)pgAge=runtime3;''')
    edit('        const double pulseFreq=runtime3<widthK?earlyK:c.pwm;', '''        // Typical frequency foldback is 1/4 then 1/2. Challenge the
        // unknown shift boundaries separately. Accumulate phase without
        // adding or removing charge at a change in frequency.
        const double fraction=three/c.rise3;
        const double pulseFreq=c.pwm*(fraction<knee1?.25:fraction<knee2?.50:1.);
        if(!sequence)phase3=0.;''')
    edit('''        auto startIntegral=[&](double u){
            double i=floor(u);
            return min(startupDuty,u-i)+i*startupDuty;
        };''', '''        const double ripple3=startL>0.?pos(w.Y-three)*startupDuty/(Fstart*startL):0.;
        if(sequence)peakPulse=max(peakPulse,startOut+.5*ripple3);
        auto startIntegral=[&](double u){
            double i=floor(u),x=min(startupDuty,u-i);
            return startOut*(x+i*startupDuty)+.5*ripple3*x*(x/startupDuty-1.);
        };
        const double phaseNow=phase3;
        if(sequence)phase3=fmod(phase3+T*Fstart,1.);''')
    edit('''                    const double a=fmod((t+subtime)*Fstart+c.phase,1.);
                    digitalLoad+=startOut*((startIntegral(a+Fstart*h)-startIntegral(a))/(Fstart*h)
                        -startupDuty);''','''                    const double a=fmod(phaseNow+subtime*Fstart+c.phase,1.);
                    digitalLoad+=(startIntegral(a+Fstart*h)-startIntegral(a))/(Fstart*h)
                        -startOut*startupDuty;''')
    edit('        bool excite=core &&','''        if(oilArmed && oilGate==0.)event("OIL_ARM",true,v);
        bool excite=core &&''')
    edit('        if(excite&&oilStart<0.)oilStart=t;', '''        if(excite&&oilStart<0.)oilStart=t;
        if(excite&&oilAge<=T)event("OIL",true,v);''')
    edit('gateExit,enableClock','gateExit,pgAge,doneAge,peakCharge3,peakPulse,enableClock')
    edit("<<gateExit<<','<<enableClock","<<gateExit<<','<<pgAge<<','<<doneAge<<','<<peakCharge3<<','<<peakPulse<<','<<enableClock")
    edit('if(run&&!cpu)iy+=.003;','if(run&&!cpu)iy+=lossCPU;')
    # Light-load alternatives only apply between RUN and CPU release.
    # Include high-side pulses with triangular ripple even where the
    # forced-PWM low-side interval sinks current below zero.
    require(s.count('.250+c.logicExtra')==3,'startup current anchors')
    s=s.replace('.250+c.logicExtra','(preCPU+c.logicExtra-.003)')
    return input_gpsrc.apply(input_lineage.adapt(input_samples.tap(simple(s,c134*1.e-6) if explicit_uv else s)))


# nF, uA, Vref, mismatch, handoff, PG threshold, quarter and half
# boundaries, minimum L. Nominal and maximum component assumptions are
# independent of clock, display, startup delay and status timing.
STYLES={
    'light4':(9.4,3.,.79,.054,1.10,.91,.4,.8,4.352),
    'light20':(9.4,3.,.79,.054,1.10,.91,.4,.8,4.352),
    'light71':(9.4,3.,.79,.054,1.10,.91,.4,.8,4.352),
    'datasheet':(10.,2.,.8,.054,1.10,.93,.25,.5,6.8),
    'application':(10.,2.2,.8,.054,1.10,.93,.25,.50,6.8),
    'flat':(9.4,3.,.79,0.,0.,.91,.25,.50,4.352),
    'hot':(9.4,3.,.79,.054,1.10,.91,.4,.8,4.352),
    'early':(9.4,3.,.79,.054,1.10,.89,0.,0.,4.352),
    'cold':(10.6,1.,.811,.054,1.10,.97,.40,.8,8.16),
    'unfolded':(9.4,3.,.79,.054,1.10,.91,0.,0.,0.),
    'quarter':(9.4,3.,.79,.054,1.10,.91,1.01,1.01,4.352),
    'excess':(8.8,4.,.79,0.,0.,.91,.4,.8,4.352),
    'aggressive':(7.,6.,.79,0.,0.,.91,.40,.80,4.352),
}


def trials(pilot=False):
    if pilot:
        for f,style,c in product((570.,1090.),('datasheet','application','hot','cold','flat','quarter'),
                        (173.362,233.392)):
            yield ('1V8',True,.5,16.,f,'resonant',3.,25.,'none'),style,c,0,0.44
        return
    for line,f,phase,k,style in product((8.,16.),(570.,580.,800.,950.,1060.,1090.),(0.,.5),(.44,.56),
                                ('hot','cold')):
        yield ('1V8',True,phase,line,f,'resonant',3.,25.,'none'),style,208.618,int(phase>0),k
    for f,style,c in product((570.,1090.),tuple(STYLES),(173.362,197.992,198.136,208.618,233.392)):
        yield ('1V8',True,.5,16.,f,'resonant',3.,25.,'none'),style,c,0,.44
    for f,style in product((385.,400.,500.,560.,600.,625.),('datasheet','hot','flat','quarter')):
        yield ('1V8',True,.5,16.,f,'resonant',3.,25.,'none'),style,233.392,0,.44
    for profile,f,phase in product(('retry','early','slow','power','front','peak','release','tail'),(570.,1090.),(0.,.5)):
        yield (profile,profile!='release',phase,16.,f,'resonant',3.,25.,'none'),'hot',208.618,1,.44


def build(p,folder,case,style,c,late,fs):
    q,r,feed,charge=sync.build(p,case)
    # The fitted B converter has no separately supplied oscillator.
    # Challenge the extra enable load continuously, not only when RUN
    # releases. Keep 470 uA C162 plus 600 uA R413 life controls.
    feed=(2,0.,0.,.001,.00047)
    r.update(source_clock='internal',feed_R=0.,feed_C=0.,extra_uA=2070.)
    q['changes'].update(fs_MHz=fs,late=late,cap3_uF=c)
    span=16000.
    sync.put(folder,r['AC'],.35,round(fs*1000),r['edge_ns'],0.,1,16384)
    trial_load={'light4':(.004,.035),'light20':(.020,.035),'light71':(.071,.023)}
    amperes,loss=trial_load.get(style,(.253,.003))
    args=STYLES[style]+(amperes,loss)
    for name,vals in [('feed',feed),('charge',charge),('pre',(case[4],span,span,1)),('tps',args)]:
        (folder/name).write_text(' '.join(map(str,vals)))
    r.update(style=style,start_load_mA=amperes*1000,start_loss_mA=loss*1000,idle_loss_mA=23,cap3_high_uF=c,late=late,primary_kHz=fs*1000,
             ss_nF=args[0],ss_uA=args[1],ref3=args[2],mismatch_V=args[3],handoff=args[4],
             pg_frac=args[5],quarter=args[6],half=args[7],Lstart_uH=args[8])
    return q,r


def simulate(dest,scratch,pilot=False,r125=19100.,c134=5100.,c141=2200.):
    p=ports(dest,'hot')
    base=recorder.harness
    jobs=[];out=[]
    with alarm(LEGS):
        kernel.cache_clear()
        for i,(test,style,c,late,fs)in enumerate(trials(pilot)):
            d=scratch/str(i)
            q,r=build(p,d,test,style,c,late,fs)
            jobs.append(q)
            out.append(dict(R125_ohm=r125,R133_ohm=33200,R185_ohm=10000,R134_ohm=2870,R135_ohm=20.e6,C132_pF=1500,C135_pF=150,C134_pF=c134,C141_pF=c141,R812_ohm=100000,R819_ohm=10000,R821_ohm=14.3,**r))
        kernel.cache_clear()
    try:
        recorder.harness=lambda:instrument(p,base,False,r125,c134,c141)
        results=physical.solve(scratch,jobs)
    finally:
        recorder.harness=base
    for i,(meta,row)in enumerate(zip(out,results,strict=True)):
        d=scratch/str(i)
        meta.update(input_samples.measurements(d,row))
        meta.update(read_stats(d))
        meta.update(row)
    write(dest/'pwm-tps-HOLD.csv',out)
    for style in sorted({r['style']for r in out}):
        q=[r for r in out if r['style']==style]
        print('TPS57112C',style,len(q),sum(not a['conditional_screen']for a in q),
              min(r['shunt_spare_mA']for r in q),min(float(r['minimum_guard_mV'])for r in q),
              min(float(r['startup_Y'])for r in q))


if __name__=='__main__':simulate(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3:]==['pilot'])

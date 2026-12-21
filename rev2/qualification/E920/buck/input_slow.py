"""Hold full traffic through slow input loss and a second edge after a plateau."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from itertools import product
import os
from pathlib import Path
import subprocess
import sys

from inlet import HERE,write,require
from input_check import read
from input_coupled import read_stats,kernel
from input_watch import alarm,warning,LEGS,LEGACY
from input_network import ports
import recorder,input_tps
from input_pair import divider,simple,errors
import input_sync as sync


def loss(s,stress):
    def edit(old,new):
        nonlocal s
        require(s.count(old)==1,'loss '+old)
        s=s.replace(old,new)
    edit('7200.+c.glitch*.75','7200.+c.phase*1.50')
    edit('if(elapsed>=10000 && c.dip==0)break;','')
    edit('bool request=elapsed>=6000 && (elapsed<8000||elapsed>=9000);',
         'bool request=elapsed>=6000;')
    edit('        if(core!=nextCore) {','''        if(ageLoss>=0&&!nextCore&&firstCore<0)firstCore=ageLoss;
        if(core!=nextCore) {''')
    edit('    c.dip=0;c.glitch=false;','''    c.dip=0;c.glitch=false;
    double firstEnable=-1.,firstSense=-1.,plateau=0.,lastInput=0.;
    ifstream plateauFile(fileDir+"/plateau");
    if(!(plateauFile>>plateau))throw runtime_error("plateau");'''.replace('fileDir','profileFolder'))
    edit('static int tracker;', 'static int tracker; static string profileFolder;')
    edit('    Files logs(argv[2]);','    profileFolder=string(argv[2]); Files logs(argv[2]);')
    edit('        v=max(0.,v-fall*pos(ageLoss));','''        // The full-rate request starts 1200 us before the second
        // edge. The monitor is deliberately held inactive in this
        // measurement of time to the first electrical hazard.
        if(plateau>0. && elapsed>=0.)v=max(plateau,v-.001*elapsed);
        v=max(0.,v-fall*pos(ageLoss));''')
    edit('max(0.,c.line-fall*(ageLoss+subtime+.5*h))',
         'max(0.,(plateau>0?plateau:c.line)-fall*(ageLoss+subtime+.5*h))')
    edit('''        if(t<5000 || (elapsed>=9900 && elapsed<30000)) {
            int n=int(ceil(T/.1));
            for(int i=0;i<n;++i)uv.step(v,T/n,c.late);
        } else uv.step(v,T,c.late);''','''        if(ageLoss>=-10. || (plateau>0 && elapsed>=0)){
            int n=int(ceil(T/.025));
            for(int i=1;i<=n;++i){
                double time=ageLoss-T+i*(T/n);
                double sample=lastInput+(v-lastInput)*(i/double(n));
                uv.step(sample,T/n,c.late);
                if(time>=0.){
                    if(firstSense<0.&&!uv.out)firstSense=time;
                    if(firstEnable<0.&&(uv.en<EN_FALL||sample<3.5))firstEnable=time;
                }
            }
        } else if(t<5000) {
            int n=int(ceil(T/.1));
            for(int i=0;i<n;++i)uv.step(v,T/n,c.late);
        } else uv.step(v,T,c.late);
        lastInput=v;'''.replace('EN_FALL','1.25'if stress else'1.10'))
    edit("<<peakY<<'\\n';", "<<peakY<<' '<<firstEnable<<' '<<firstSense<<'\\n';")
    if stress:
        # Signed first loss of U123 sense and independent Q121 gate
        # extrema. The 60 pF control uses the entire specified Ciss
        # as gate-to-drain, well beyond the 6 pF Crss test point.
        edit('double high=late?.413:.400, low=late?.401:.397;',
             'double high=.413, low=.403; (void)late;')
        edit('bool out=false;', 'bool out=false; double vinOld=0.;')
        edit('if(age<155 || (out&&filter>=9.9))','if(age<155 || (out&&sense<=low))')
        edit('double j=.000011;','double j=.000012;')
        edit('p.g=1/4700.+.1/h; p.b=v/4700.+vdd*.1/h-j;',
             'p.g=1/4888.+.035/h; p.b=v/4888.+vdd*.035/h-j;')
        a,b=errors()
        s=divider(s,'b.g=1/43200.+1/2870.+0.0050999999999999995/h; b.b=v/43200.+sense*0.0050999999999999995/h;',
             'b.g+=1/2857.8025+.004998/h; b.b+=sense*.004998/h-50.e-9;',
             str(33200.+a),str(10000.+b),'1.e-6')
        edit('double g=1/20000000.+.000150/h;', 'double g=1/20800000.+.000153/h;')
        edit('k=(release-sense)*.000150/h;', 'k=(release-sense)*.000153/h;')
        edit('q.g+=1/19100.0+0.0021999999999999997/h; q.b+=release*0.0021999999999999997/h;', '''q.g+=1/18966.3+(.002068+.000060)/h;
        q.b+=(release*.002068+(release+v-vinOld)*.000060)/h-.000000375;
        vinOld=v;''')
        edit('t.join(p,10000);','t.join(p,10024);')
        edit('p.node(release,10000)','p.node(release,10024)')
        edit('double vgs=late?2.:.8;','double vgs=2.430;')
        edit('bool allowed=uv.en>=(on?1.10:1.25)','bool allowed=uv.en>=1.25')
    return s


def source(p,base,mode):
    if mode=='prior':
        return loss(sync.prelock(sync.overlay(p,base),True),False)
    s=loss(input_tps.instrument(p,base,True,explicit_uv=False),mode in ('stack','interpolated'))
    if mode=='candidate':s=simple(s)
    if mode=='interpolated':return s
    # The comparison with cycle-endpoint interpolation is retained. The
    # commanded post-plateau corner is discontinuous in slope. Interpolating
    # *across* it starts the loss before the stated marker.
    key='double sample=lastInput+(v-lastInput)*(i/double(n));'
    require(s.count(key)==1,'terminal interpolation')
    return s.replace(key,key+"""
                if(ageLoss>=-10.)sample=max(0.,(plateau>0.?plateau:c.line)-fall*pos(time));""")



def scenarios(mode,level,pilot):
    if mode=='prior':
        for rate,late in product((.00025,.0005,.001,.002,.005,.010,.015),(0,1)):
            if pilot and rate not in (.00025,.005):continue
            yield 8.,rate,.5,late,0.,sync.LOCK,.44
        return
    if mode=='interpolated':
        for phase in (0.,.25,.5,.75):
            yield 8.,.25,phase,0,level,570.,.44
        return
    if pilot:
        for rate,plateau in ((.00025,0.),(.02,0.),(.25,0.),(.25,level)):
            yield 8.,rate,.5,0,plateau,570.,.44
        return
    for rate,phase in product((.00025,.0005,.001,.002,.005,.01,.015,.02,.05,.1,.20225,.25),(0.,.5)):
        yield 8.,rate,phase,0,0.,570.,.44
    for line,rate,phase,frequency in product((8.,16.),(.02,.1,.25),(0.,.5),(580.,950.,1090.)):
        yield line,rate,phase,0,0.,frequency,.56 if phase else .44
    for phase,frequency,rate in product((0.,.25,.5,.75),(570.,1090.),(.02,.10,.25)):
        yield 8.,rate,phase,0,level,frequency,.44


def simulate(dest,scratch,mode,level,pilot=False,paired=False):
    p=ports(dest,'hot')
    base=recorder.harness
    try:
        recorder.harness=lambda:source(p,base,mode)
        binary=recorder.compile_sim(scratch)
    finally:
        recorder.harness=base
    origins={q['case']:q for q in read(HERE/'stimuli.csv')}
    jobs=[]
    kernel.cache_clear()
    with nullcontext()if mode=='prior'else alarm(LEGS):
        if paired:
            cases=((name,line,rate,phase,int(origins[name]['late']),0.,570.,float(origins[name]['fs_MHz']))
                   for name,line,rate,phase in product(('hot16','upperLowC16','lowerDuty','upper16'),
                                            (8.,10.,12.,16.),(.02,.10,.20225,.25),(0.,.5)))
        else:cases=(('hot16',*x)for x in scenarios(mode,level,pilot))
        for i,(name,line,rate,phase,late,v0,f,fs)in enumerate(cases):
            d=scratch/str(i)
            if mode=='prior':
                case=(line,490.,f,phase,'series',late,11000.,11000.,1,25.,0)
                q,_=sync.build_case(p,d,case)
            else:
                case=('1V8',True,phase,line,f,'resonant',3.,25.,'none')
                q,_=input_tps.build(p,d,case,'hot',232.456,late,fs)
            if paired:
                q['source']=name
                for key in ('divider_extreme','reference_V','fs_MHz','L_uH','SS_us','loop_factor',
                            'TDK_uF','Cff_pF','digital_duty'):
                    q['changes'][key]=float(origins[name][key])
                q['changes']['Rpoly_plus_link_ohm']=.098
            q['changes'].update(glitch=int(phase*2),dip_V=rate)
            entry=dict(origins[q['source']],**q['changes'])
            entry.update(study='1X',sd_edge=q['edge']*q['ct']*(1-q['tol']*.01),
                    settle=q['wait']*1000,defer=0,fast=1,card=q['card'],**q['network'])
            (d/'plateau').write_text(str(v0))
            write(d/'test.csv',[entry])
            m=dict(network=mode,source=name,initial=line,VIN=line,fall_V_us=rate,offset_us=phase*1.5,
                   initial_V=v0 or line,plateau=bool(v0),phase=phase,kHz=f,primary_kHz=1000.*fs,late=late)
            jobs.append((d,m))
    kernel.cache_clear()
    def run(job):
        d,r=job
        proc=subprocess.run([binary,d/'test.csv',d],check=True,capture_output=True,text=True,timeout=300)
        values=list(map(float,proc.stdout.split()))
        labels=('PAST','XY','CORE','overcurrent','guardedXY','Yfall','clock_below225',
                'clock_min','Y_peak','EN','sense')
        for k,v in zip(labels,values,strict=True):
            r[k+('_V'if k in ('clock_min','Y_peak')else'_us')]=v
        r.update(read_stats(d))
        require(len(values)==11 and min(values[:3])>=0 and min(values[-2:])>=0,'no loss')
        t,k=min((v,labels[i])for i,v in enumerate(values)if i in(0,1,2,3,4,9,10)and v>=0)
        r.update(first_us=t,cause=k,first_line_V=r['initial_V']-t*r['fall_V_us'])
        return r
    with ThreadPoolExecutor(max_workers=min(int(os.environ.get('SD_JOBS','2')),4))as pool:
        rows=list(pool.map(run,jobs))
    return rows


def timings(rows,lag):
    for i,r in enumerate(rows):
        legacy=r['network']=='prior'
        for logic,delay in product((3.,3.11605),(1.3,2.2,2.45,3.,10.)):
            trigger=warning(LEGACY if legacy else LEGS,logic,.001 if legacy else .002)[1]
            delta=.035 if legacy else lag
            crossed=trigger-.008-delta
            t=max(0.,(r['initial_V']-crossed)/r['fall_V_us'])
            # The supervisor uses individual 25 ns intervals, each step
            # first resolves its comparator from the preceding sample.
            # A converter-domain event retains the full switching period
            # plus the 25 ns integration step as an independent deduction.
            switch=min(float(r[k+'_us'])for k in ('PAST','XY','CORE','guardedXY','overcurrent')
                       if float(r[k+'_us'])>=0)-1000./r['primary_kHz']-.025
            bias=min(r['EN_us'],r['sense_us'])-.05
            risk=min(switch,bias)
            yield dict(case=i,network=r['network'],logic_V=logic,line_V=r['initial_V'],
                   plateau=r['plateau'],rate_V_us=r['fall_V_us'],late_warning_V=trigger,
                   tap_penalty_mV=8.,lag_mV=1000.*delta,threshold_V=crossed,
                   delay_us=delay,trigger_us=t,first_us=r['first_us'],cause=r['cause'],
                   earliest_switch_us=switch,earliest_enable_us=bias,
                   spare_us=risk-t-delay,guarded_raw_period_us=r['first_us']-t-delay-.025-1/.44,
                   six_V_us=(crossed-6.)/r['fall_V_us']-delay)


def execute(dest,scratch,pilot=False):
    pulses=read(dest/'watch-ripple-HOLD.csv')
    lag=max(float(a['lag_mV'])for a in pulses if float(a['VIN'])<=7.)*.001
    lag=max(lag,.040)
    level=warning(LEGS)[1]-.008-lag
    out=[]
    for mode in ('prior','interpolated','candidate','stack'):
        rows=simulate(dest,scratch/mode,mode,level,pilot)
        print(mode,len(rows),min(r['first_us']for r in rows),flush=True)
        out+=rows
    warnings=list(timings(out,lag))
    for mode in ('prior','interpolated','candidate','stack'):
        for delay in (1.3,2.2,2.45,3.,10.):
            z=[r for r in warnings if r['network']==mode and r['logic_V']==3.11605 and
                r['delay_us']==delay]
            a=min(z,key=lambda q:q['spare_us'])
            print(mode,delay,sum(r['spare_us']<0 for r in z),a['spare_us'],a['cause'],a['case'])
    write(dest/'watch-slow-HOLD.csv',out)
    write(dest/'watch-time-HOLD.csv',warnings)
    if not pilot:
        rows=simulate(dest,scratch/'paired','candidate',level,paired=True)
        write(dest/'watch-collapse-HOLD.csv',rows)


if __name__=='__main__':
    execute(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3:]==['pilot'])

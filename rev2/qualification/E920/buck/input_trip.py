"""Falling U123 delay and full-load duty-floor crossings at the latest disconnect."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import os
from input_pair import spread,divider,errors
from pathlib import Path
import subprocess
import sys
from inlet import HERE,write,require
from input_check import read
from input_network import ports
import recorder,input_tps
from input_watch import alarm,LEGS
from input_coupled import kernel


def late(source):
    def edit(anchor,replacement):
        nonlocal source
        require(source.count(anchor)==1,'trip '+anchor)
        source=source.replace(anchor,replacement)
    edit('static int tracker;', '''static int tracker;
static double lagTrip,topR,tailR,midC,bottomR,parR,capF,capB,capG,biasA,offsetTrip;
static int exactTrip;''')
    edit('    Files logs(argv[2]);','''    Files logs(argv[2]);
    ifstream trip(string(argv[2])+"/corner");
    if(!(trip>>lagTrip>>topR>>tailR>>midC>>bottomR>>parR>>capF>>capB>>capG>>biasA>>offsetTrip>>exactTrip))
        throw runtime_error("trip challenge");''')
    edit('if(recover>=0 && t>recover+6000)break;','if(elapsed>11300 || (recover>=0&&t>recover+6000))break;')
    edit('double z=elapsed-10000;', 'double z=pos(elapsed-10000-offsetTrip);')
    edit('filter>=9.9','filter>=lagTrip')
    edit('double j=.000011;','double j=0.;')
    edit('p.g=1/4700.+.1/h; p.b=v/4700.+vdd*.1/h-j;',
         'p.g=1/4512.+.156/h; p.b=v/4512.+vdd*.156/h-j;')
    source=divider(source,'b.g=1/43200.+1/2870.+0.0050999999999999995/h; b.b=v/43200.+sense*0.0050999999999999995/h;',
         'b.g+=1/bottomR+capF/h; b.b+=sense*capF/h+25.e-9+biasA;', 'topR','tailR','midC')
    edit('double g=1/20000000.+.000150/h;','double g=1/parR+capB/h;')
    edit('double k=(release-sense)*.000150/h;','double k=(release-sense)*capB/h;')
    edit('q.g+=1/19100.0+0.0021999999999999997/h; q.b+=release*0.0021999999999999997/h;',
         'q.g+=1/19233.7+.002332/h; q.b+=release*.002332/h+350.e-9+biasA;')
    edit('t.join(p,10000);','t.join(p,9976);')
    edit('p.node(release,10000)','p.node(release,9976)')
    edit('double floor=v*2000./682000.;', 'double floor=(v/652800.+.2e-6)/(1/2080.+1/652800.);')
    edit('h/(.0015/(1/2000.+1/680000.))','h/(capG/(1/2080.+1/652800.))')
    edit('for(int i=0;i<n;++i)uv.step(v,T/n,c.late);','''for(int i=1;i<=n;++i) {
                double x=elapsed-10000.-offsetTrip-T+i*T/n;
                double sample=(exactTrip&&elapsed>9900)?c.line-(c.line-c.dip)*norm(x/1000.):v;
                uv.step(sample,T/n,c.late);
            }''')
    edit('on=allowed; event("PWM_ENABLE",on,v);','''on=allowed; event("PWM_ENABLE",on,v);
            if(!on)cout<<setprecision(12)<<v<<" "<<uv.sense<<" "<<uv.release<<" "<<uv.en<<endl;''')
    return source


def cases(pilot):
    # U123 IN and OUT leakage take their later polarities. Additional
    # surface contamination is independent of IC and board tolerances.
    for name,c132,c134,c135,span,drift,top,bottom,extra,lag in (
            ('rated',1500.,5100.,150.,.02,.04,spread(),.00425,25.,20.),
            ('extendedKOA',1500.,5100.,150.,.02,.04,spread(.0035),.00425,25.,20.),
            ('abuseKOA',1500.,5100.,150.,.02,.04,spread(.0045),.00425,25.,20.),
            ('mid00',1500.,5100.,150.,.02,.04,spread(),.00425,25.,20.),
            ('mid15',1500.,5100.,150.,.02,.04,spread(),.00425,25.,20.),
            ('8kh',1500.,5100.,150.,.02,.04,spread(),.00220,25.,20.),
            ('previous',820.,5600.,220.,.06,.04,spread(),.00425,25.,20.),
            ('loose',1500.,5100.,150.,.06,.04,spread(),.00425,25.,20.),
            ('extra drift',1500.,5100.,150.,.03,.05,spread(),.00425,25.,20.),
            ('long',1500.,5100.,150.,.02,.04,spread(),.00425,25.,25.),
            ('surface',1500.,5100.,150.,.02,.04,spread(),.00425,100.,20.),
            ('alternate',1500.,5600.,150.,.02,.04,spread(),.00425,25.,20.),
            ('typical',1500.,5100.,150.,.02,.04,spread(),.00425,25.,9.9)):
        variations=[(16.,.1,0.,'upperLowC16',570.,.56,1)]
        if name in ('rated','extendedKOA'):
            variations=list(product((16.,),(.1,5.),(0.,.5,1.,1.5),
                       ('upperLowC16','upper16','hot16'),(570.,1090.),(.56,),(1,)))
            variations+=list(product((16.,),(.1,),(0.,.5,1.,1.5),('upperLowC16',),(570.,1090.),(.44,),(1,)))
            variations+=list(product((16.,),(.1,),(0.,),('upperLowC16','upper16'),(570.,),(.56,),(0,)))
        for line,dip,phase,tag,f,fs,exact in variations:
            if pilot and (phase or tag!='upperLowC16'or f!=570. or dip>1. or fs!=.56):continue
            yield dict(name=name,line=line,dip=dip,phase_us=phase,case=tag,kHz=f,primary=fs,
                    exact_input=exact,delay_us=lag,IN_nA=25.+extra,OUT_nA=350.+extra,
                    R133=33200.-errors(.0045 if name=="abuseKOA" else .0035 if name=="extendedKOA"else .002)[0],R185=10000.-errors()[1],R133_total=43200.*(1.-top),mid_pF=0 if name=="mid00"else 15 if name=="mid15"else 1,R134=2870.*(1.+bottom),R135=20.e6*(1.-drift),
                    C134_pF=c134*(1.+span),C135_pF=c135*(1.-span),C132_pF=c132*1.02)


def run(dest,scratch,pilot):
    p=ports(dest,'hot')
    base=recorder.harness
    try:
        recorder.harness=lambda:late(input_tps.instrument(p,base,explicit_uv=False))
        binary=recorder.compile_sim(scratch)
    finally:
        recorder.harness=base
    origins={q['case']:q for q in read(HERE/'stimuli.csv')}
    jobs=[]
    kernel.cache_clear()
    with alarm(LEGS):
        for i,r in enumerate(cases(pilot)):
            d=scratch/str(i)
            case=('1V8',True,0.,r['line'],r['kHz'],'resonant',3.,25.,'none')
            q,_=input_tps.build(p,d,case,'hot',207.682,0,r['primary'])
            for k in ('divider_extreme','reference_V','L_uH','SS_us','loop_factor','TDK_uF','Cff_pF','digital_duty'):
                q['changes'][k]=float(origins[r['case']][k])
            q['changes']['dip_V']=r['dip']
            entry=dict(origins[q['source']],**q['changes'])
            entry.update(study='1X',sd_edge=q['edge']*q['ct']*(1-q['tol']*.01),
                    settle=q['wait']*1000,defer=0,fast=1,card=q['card'],**q['network'])
            write(d/'test.csv',[entry])
            args=[r['delay_us'],r['R133'],r['R185'],r['mid_pF']*1.e-6,r['R134'],r['R135'],r['C134_pF']*1.e-6,r['C135_pF']*1.e-6,
                  r['C132_pF']*1.e-6,(r['IN_nA']-25.)*1.e-9,r['phase_us'],r['exact_input']]
            (d/'corner').write_text(' '.join(map(str,args)))
            jobs.append((d,r))
    kernel.cache_clear()
    def event(job):
        d,r=job
        x=subprocess.run([binary,d/'test.csv',d],check=True,capture_output=True,text=True,timeout=300)
        off,sense,release,en=map(float,x.stdout.split())
        raw=read(d/'runs-HOLD.csv')[0]
        require(raw['disables']=='1'and 0<en<1.10 and 0<sense<.403,'falling edge')
        r.update(cut_V=off,sense_V=sense,release_V=release,en_V=en)
        for k in ('HS_off_floor','minimum_effective_off_spare_ns','first_floor_us','first_floor_S',
                  'first_floor_CORE','limit_hits','peak_A','min_off_ns','raw_fall_mV'):
            r[k]=float(raw[k])
        r.update(clear=r['HS_off_floor']==0 and r['minimum_effective_off_spare_ns']>=0)
        print(r['name'],r['case'],r['phase_us'],off,r['clear'],flush=True)
        return r
    with ThreadPoolExecutor(max_workers=min(int(os.environ.get('SD_JOBS','2')),4))as pool:
        results=list(pool.map(event,jobs))
    write(dest/'watch-trip-HOLD.csv',results)


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3:]==['pilot'])

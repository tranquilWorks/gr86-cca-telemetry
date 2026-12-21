"""Map every independently integrated U151 start packet into the U121 simulation."""
from collections import defaultdict
from itertools import product
from pathlib import Path
import math
import sys
import physical
import recorder
from input_sync import LOCK,build_case,prelock,read
from input_launch import overlay
from input_network import ports
from input_coupled import read_stats
from inlet import HERE,require,write

SOURCE=HERE.parent/'auxiliary/sync-train-HOLD.csv'
PACKET=r"""
struct Packet {
    struct Piece { double a,b,x,y,q; };
    Piece p[16]{};
    int count=0,skip=0;
    double period=0.,load=0.,q=0.;
    void read(const std::string& path){
        std::ifstream input(path+"/packet");
        if(!(input>>count>>skip>>period>>load>>q) || count<1 || count>16 || period<=0)
            throw std::runtime_error("packet header");
        double total=0.;
        for(int j=0;j<count;++j){
            auto &k=p[j];
            if(!(input>>k.a>>k.b>>k.x>>k.y>>k.q) || k.a<0 || k.a>=k.b || k.q<=0.)
                throw std::runtime_error("packet segment");
            total+=k.q;
        }
        if(std::abs(total-q)>1.e-6)throw std::runtime_error("packet charge");
    }
    double integral(double t) const{
        double base=std::floor(t/period);
        double time=t-period*base;
        double sum=base*q;
        for(int j=0;j<count;++j){
            const auto &k=p[j];
            if(time<=k.a)break;
            if(time>=k.b)sum+=k.q;
            else{
                double u=(time-k.a)/(k.b-k.a);
                sum+=k.q*u*(2*k.x+u*(k.y-k.x))/(k.x+k.y);
                break;
            }
        }
        return sum;
    }
    double current(double t,double h) const{
        return (integral(t+h)-integral(t))/h;
    }
};
static Packet packet;
"""


def inject(p,original):
    s=prelock(overlay(p,original))
    def edit(a,b):
        nonlocal s
        require(s.count(a)==1,'burst anchor '+a)
        s=s.replace(a,b)
    edit('static int tracker;',PACKET+'\nstatic int tracker;')
    edit('    ifstream pre(', '    packet.read(argv[2]);\n    ifstream pre(')
    # Keep the full 253 mA and charged-rail rise intact. Downshift only
    # once the rail has reached the final voltage. Restart phase at that
    # instant, never replay two overlapping packets as one waveform.
    edit('                if(sequence&&startupWave){', '''                if(sequence&&charge<=0.&&!packet.skip){
                    const double age=runtime3-delay3-ramp3-T+subtime;
                    digitalLoad+=(packet.load-.250-c.logicExtra)*3.46/(.8*4.55)
                       +packet.current(age+c.phase*packet.period,h)-packet.q/packet.period;
                }else if(sequence&&startupWave){''')
    return s


def packets():
    groups=defaultdict(list)
    for q in read(SOURCE):groups[q['case']].append(q)
    require(len(groups)==256,'PFM train inventory')
    for case,rows in groups.items():
        q=rows[0]
        f=lambda k:float(q[k])
        period,load,total,zero=(f(k)for k in ('repeat_us','load_A','packet_uC','zero_us'))
        ccm=q['ccm']=='True'
        require(period>0 and load>0 and abs(period*load-f('output_uC'))<1.e-6 and
                ccm==(period<zero)and abs(sum(float(r['high_uC'])for r in rows)-total)<1.e-6,
                'packet conservation '+case)
        require(total/period<load*3.46/(.8*4.55),'missing DC loss allowance')
        data=[f'{len(rows)} {int(ccm)} {period} {load} {total}']
        prev=0.
        for i,r in enumerate(rows):
            fields='on_start_us on_end_us IL_begin_A IL_end_A high_uC'.split()
            a,b,x,y,du=map(float,(r[k]for k in fields))
            require(int(r['interval'])==i and a>=prev and b>a and x>=0 and y>x and du>0 and
                    b<=zero and r['ccm']==q['ccm'],'interval '+case)
            data.append(' '.join(r[k]for k in fields))
            prev=b
        meta=dict(packet=case,burst_peak_A=f('peak_A'),burst_load_A=load,
                  directed_V=f('Y_V'),L_uH=f('L_uH'),start_kHz=f('kHz'),ccm=ccm,
                  repeat_us=period,idle_us=f('idle_us'),mean_A=total/period,
                  simulated='regular 253mA' if ccm else 'packet')
        yield meta,'\n'.join(data)+'\n'


def caps():
    for c,v,late,f in product((162.736,173.362,180.,185.,198.136),(8.,16.),(0,1),(490.,775.)):
        yield (v,f,560. if f==490. else 690.,.5,'series',late,11000.,11000.,1,25.,0),c


def produce(dest,scratch):
    from input_check import sha
    require(sha(SOURCE)!='af97f0cf31b415a204981b420cc36bf5a2f1aebde7b1d3dab1a6d32d551d8fb7',
            'adverse control from earlier routing, need current auxiliary packet')
    p=ports(dest,'hot')
    waveforms=list(packets())
    tests=[]
    for i,(info,wave)in enumerate(waveforms):
        test=(16.,info['start_kHz'],LOCK,.5,'series',0,11000.,11000.,1,25.,0)
        tests.append((test,info,wave,173.362,'train',12000.))
        if info['burst_peak_A']==1.:
            tests.append((test,info,wave,173.362,'latest',28000.))
            tests.append((test,info,wave,173.206,'prior',0.))
            if info['packet'] in ('B194','B210','B227','B243'):
                for lag in (-1.,15000.,80000.):
                    tests.append((test,info,wave,173.362,'alternate',lag))
    # Keep the late sequence including C162 at 564 uF and both high banks.
    for test,c in caps():
        info,wave=next((x,w)for x,w in waveforms if x['ccm'] and x['start_kHz']==test[1])
        tests.append((test,info,wave,c,'cap',28000. if test[5] else 12000.))
    jobs=[]
    out=[]
    for i,(test,info,wave,c,mode,lag)in enumerate(tests):
        d=scratch/str(i)
        q,r=build_case(p,d,test)
        q['changes']['cap3_uF']=c
        r['U1402_us']=lag
        charge=d/'charge'
        charge.write_text(' '.join(charge.read_text().split()[:3]+[str(lag)]))
        (d/'packet').write_text(wave)
        jobs.append(q)
        out.append(dict(kind=mode,startup_uF=c,**info,**r))
    base=recorder.harness
    try:
        recorder.harness=lambda:inject(p,base)
        results=physical.solve(scratch,jobs)
    finally:
        recorder.harness=base
    for i,(r,row)in enumerate(zip(out,results,strict=True)):
        d=scratch/str(i)
        raw=recorder.table('runs',d)[0]
        r.update({k:raw[k]for k in ('vclock','chargingShunt','chargingFloor','idleShunt',
                                    'idleFloor','postMax','clockMax','beforePeak','oilWait_us','oilPeak_A')})
        r.update(read_stats(d))
        r.update(row)
    write(dest/'pwm-pfm-HOLD.csv',out)
    print(len(out),'burst and startup charge trials',sum(not r['conditional_screen']for r in out),'misses')


if __name__=='__main__':
    produce(Path(sys.argv[1]),Path(sys.argv[2]))

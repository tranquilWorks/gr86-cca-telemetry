"""Connected host transition with every derived switch and socket terminal active."""
import csv
import subprocess
from pathlib import Path
import opening
from routes import m,h

BANDS=('entry','plateau','host-fall','stationary')
FIELDS=('id band count first_us last_us gap_mV gap_at_us R814_mV CPU_mV max_feed_mA'
        ' max_at_us min_feed_mA min_at_us host_min_V host_max_V socket_min_V socket_max_V').split()


def source():
    text=opening.code()
    # Same loaded history, with U801 kept connected. Never turn on the
    # isolated fault draws. Keep the load at 183.67 mA during host release.
    a=text.index('            if(init){\n                while(slot')
    b=text.index('            const double cmd=',a)
    text=text[:a]+text[b:]
    text=text[:text.index('                if(!init){\n                    if(!isolated)gap')]
    a=text.index('                if(!init){\n                    if(t<when-eps)')
    b=text.index('                double h=min(dt,stop-t);',a)
    text=text[:a]+text[b:]
    text=text.replace('const double interval=hold+45.,when=first+hold+off;',
                      'const double interval=hold+45.,when=first+hold+off; (void)when;')
    a=text.index('        size_t slot=0;')
    b=text.index('        while(t<until){',a)
    text=text[:a]+r'''
        struct Peak{
            double gap=-1.,tg=0.,ref=-1.,cpu=-1.,peak=-1.e6,high=0.,low=0.,trough=1.e6;
            double b0=99.,b1=-99.,s0=99.,s1=-99.,first=1.e6,last=-1.e6;
            int nsteps=0;
            void add(const State &p,const Sample &q,double us){
                ++nsteps;
                first=min(first,us);last=max(last,us);
                double g=1000.*abs(q.u[3]-q.v[K_card]);
                double amps=1000.*(p.i[4]+p.i[16]);
                if(g>gap){gap=g;tg=us;}
                if(amps>peak){peak=amps;high=us;}
                if(amps<trough){trough=amps;low=us;}
                ref=max(ref,1000.*abs(q.v[K_ref]-q.v[K_card]));
                cpu=max(cpu,1000.*abs(q.v[K_cpu]-q.v[K_card]));
                b0=min(b0,q.u[3]);b1=max(b1,q.u[3]);
                s0=min(s0,q.v[K_card]);s1=max(s1,q.v[K_card]);
            }
            void emit(ostream &out)const{
                out<<','<<nsteps<<','<<first<<','<<last<<','<<gap<<','<<tg<<','<<ref<<','<<cpu
                   <<','<<peak<<','<<high<<','<<trough<<','<<low<<','<<b0<<','<<b1<<','<<s0<<','<<s1<<'\n';
            }
        };
        array<Peak,4> stages{};
        if(!init)throw runtime_error("continuous path only");
''' + text[b:]
    text+=r'''
                const double rel0=t-first-hold,rel1=rel0+h;
                if(rel1>=-hold-25.){
                    auto counts=[&](Peak &p){p.add(x,startv,rel0);p.add(next,endv,rel1);};
                    if(rel0<=-1180.)counts(stages[0]);
                    if(rel1>=-1180. && rel0<=-edge)counts(stages[1]);
                    if(rel1>=-edge && rel0<=50.)counts(stages[2]);
                    if(rel1>=50.)counts(stages[3]);
                }
                t+=h;
                x=next;
            }
            t=origin+period;
        }
        if(limits||shorts||isolated||!pinned||abs(base[4]-.18367)>1e-8)
            throw runtime_error("connected load sequence");
        for(int i=0;i<4;++i){
            out<<name<<','<<i;
            stages[i].emit(out);
        }
    }
};
int main(int argc,char **argv){
    if(argc!=3)return 2;
    ifstream in(argv[1]);ofstream out(argv[2]);
    if(!in || !out)return 3;
    out<<setprecision(13);
    for(;;){
        Model m;
        if(!m.read(in))break;
        try{m.run(out);}
        catch(const exception &e){cerr<<m.name<<" "<<e.what()<<'\n';return 4;}
    }
    return in.eof() && out?0:5;
}
'''
    return text


def run(job):
    exe,line=job
    with m.TemporaryDirectory(dir=exe.parent) as tmp:
        d=Path(tmp)
        (d/'load').write_text(line+'\n')
        subprocess.run([exe,'load','result'],cwd=d,check=True,timeout=180)
        with (d/'result').open() as f:
            rows=list(csv.DictReader(f,fieldnames=FIELDS))
        h.check(len(rows)==4,'four feed phases')
        for i,row in enumerate(rows):
            h.check(row['id']==line.split()[0] and int(row['band'])==i and
                    int(row['count'])>0 and None not in row,'connected feed labels')
        return rows


def charge_stress(inputs):
    # Only change actual storage at the physical C803 port. Retain all
    # branch and load laws, including bank ESR and ESL. Tests that extend
    # the load amplitude use the inherited 101% host command.
    for line in inputs:
        z=line.split()
        assert len(z)>200 and float(z[32])>0. and float(z[44])>0.
        tag=z[0].split('_')[-1]
        if tag not in ('minimum','upper','near'):
            continue
        if tag=='upper':
            h.check(abs(float(z[32])+float(z[44])-31.668)<1.e-8,'upper socket')
            options=(('filled',34.788),('large',54.632))
        elif tag=='near':
            h.check(float(z[32])+float(z[44])==8.,'small fixture')
            options=(('mid',12.),('independent',34.788))
        else:
            h.check(12.<float(z[32])+float(z[44])<13.,'small socket')
            options=(('seated',float(z[32])+float(z[44])+3.12),
                     ('five',float(z[32])+float(z[44])+5.))
        for label,target in options:
            out=z.copy()
            out[0]=out[0].split('_')[0]+'_'+label
            out[32]=str(target-float(z[44]))
            yield ' '.join(out)


def records(data,jobs):
    with m.TemporaryDirectory() as tmp,m.ProcessPoolExecutor(jobs) as pool:
        exe=m.s.build(tmp,source())
        inputs=list(opening.inputs(data,False))+list(opening.inputs(data,True))
        h.check(len(inputs)==36,'feed stimuli')
        control=set(inputs)
        inputs.extend(list(charge_stress(inputs)))
        h.check(len(set(inputs))==len(inputs)==60,'charge exposures')
        for cmd,rows in zip(inputs,pool.map(run,((exe,x) for x in inputs)),strict=True):
            tr=cmd.split()
            bank=float(tr[32])+float(tr[44])
            for i,r in enumerate(rows):
                row={k:float(v) for k,v in r.items() if k not in ('id','band')}
                peak=max(row['max_feed_mA'],-row['min_feed_mA'])
                spare=50.-row['gap_mV']
                yield dict(id=r['id'],scene=r['id'].split('_')[-1],matched=cmd in control,
                           socket_uF=bank,phase=BANDS[i],**row,feed_guard_mA=244.-peak,
                           nominal_guard_mV=spare,paired1_guard_mV=spare-2.,
                           max_each_uV=spare*500.,stress=i==0,
                           stimulus=m.sha256(cmd.encode()).hexdigest())


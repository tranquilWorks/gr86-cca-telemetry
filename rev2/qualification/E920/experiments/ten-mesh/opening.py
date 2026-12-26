"""Independent 17-state U801 loss with the prior four signed host profiles."""
import meshing as h
from routes import m,np
import routes as r
import integrator as ig
import profiles
import mixed
import tens as t
from pathlib import Path
from collections import defaultdict
import csv,subprocess
from itertools import product,islice

SLOTS=(-180,-55,-15,-10,-7,-5,-4,-3,-2,-1.5,-1,-.75,-.5,-.25,-.1,0,.1,.25,.5,.75,1,1.5,2,4,8,15,25,75,250)
NAMES=('V11920','V11960','V11965','V12009')
HEADER=('id offset_us taper_us dt_us cap_uF card_A slope_mV_us demand_ramp_us before_A '
        'ref_us local_returns family ppm dT life top_ohm gain beta pole_us '
        'host_min_V host_max_V pre_gap_V crossing_us Jtrip_V trip_gap_V OD800_mV to300_ns '
        'to298_ns spare300_mV spare2700_mV R814_spare_mV U201_spare_mV '
        'R815_uV R817_uV triggers rebound_mV split_error_A error800_uV error820_uV').split()

def code(fine=False):
    text=ig.core(m.s.cpp())
    def patch(old,new):
        nonlocal text
        h.check(text.count(old)==1,old)
        text=text.replace(old,new)
    text='#include <vector>\n'+text
    text=text[:text.index('                if(t>=first-25.){')]
    end=text.index('        Vec lo{},hi{};')
    text=text[:end]+text[text.index('        const int before=',end):]
    patch('    void run(ostream &out,ostream &waves){',(h.HERE/'trip.inc').read_text()+'\n    void run(ostream &out){')
    patch('for(int j=0;j<n;++j)for(int k=0;k<n;++k)z.i[j]+=inv[j][k]*w[k];',
          '''for(int j=0;j<n;++j)for(int k=0;k<n;++k)z.i[j]+=inv[j][k]*w[k];
        double reaction=0.;
        if(isolated){
            reaction=-imposed;
            for(int k=0;k<n;++k)reaction+=normal[k]*w[k];
            reaction/=den;
            for(int k=0;k<n;++k)z.i[k]-=normal[k]*reaction;
        }''')
    patch('double e=ref-m.pick;', '''m.v[K_card]-=reaction;
        m.v[K_mon]-=reaction;
        double e=ref-m.pick;''')
    patch('const double until=first+(pulses-1)*interval+hold+300.;\n        double nextSample=first-10;',r'''
        if(n!=17 || abs(base[4]+delta[4]-.18367)>1e-8 || pulses!=1 || hold<1000.)
            throw runtime_error("loaded fixture");
        Memory q;
        q.u[0]=q.u[1]=x.v[3];
        advance(out,x,first,0.,q,true,0.,0.,0.,0.);
    }
    void advance(ostream &out,State x,double first,double t,Memory mem,bool init,
                 double off,double taper,double current,double width){
        const double interval=hold+45.,when=first+hold+off;
        const double until=init?first+hold+SLOTS.back()+1.:when+12.+.42*(c[4]+c[16])/current;
        bool pinned=!init;
        if(pinned)keep_card();
        int shorts=0,limits=0;
        size_t slot=0;
        vector<Reading> trace;
        double gap=0.,pre=0.,peak=0.,splitError=0.;
        bool done=false;
        double after=when+taper;
        constexpr double eps=1.e-9;
        ''')
    patch('const double interval=hold+45.;','')
    patch('void advance(ostream &out,State', 'const vector<double> SLOTS={'+','.join(map(str,SLOTS))+'};\n    void advance(ostream &out,State')
    patch('double origin=t;',r'''double origin=t;
            if(init && !pinned && t>=first+hold-215.){
                keep_card();
                pinned=true;
            }
            if(init){
                while(slot<SLOTS.size() && t>=first+hold+SLOTS[slot]-9.){
                    // Clone once from a common, already clocked history.
                    // Both copies have the card load held independently.
                    for(double tau:{TAPERS})for(double target:{CURRENTS}){
                        Model q=*this;
                        q.advance(out,x,first,t,mem,false,SLOTS[slot],tau,target,DEMAND);
                    }
                    ++slot;
                }
            }''')
    patch('double h=min(dt,stop-t);', r'''if(!init){
                    if(t<when-eps)stop=min(stop,when);
                    else{
                        if(!isolated){
                            pre=x.i[4]+x.i[16];
                            constrain(x,taper);
                        }
                        if(t<after-eps)stop=min(stop,after);
                        else{
                            if(!done){
                                if(abs(x.i[4]+x.i[16])>1.e-7)
                                    throw runtime_error("isolation taper");
                                imposed=0.;
                                done=true;
                            }
                            // Start changing the external draw only after
                            // both switch terminals have separated.
                            if(t<after+width-eps){
                                stop=min(stop,after+width);
                                sdSlope=(current-.18367)/width;
                                sdExtra=max(0.,t-after)*sdSlope;
                            }else{
                                sdSlope=0.;
                                sdExtra=current-.18367;
                            }
                        }
                    }
                }
                double h=min(dt,stop-t);''')
    patch('double ontime=0;','')
    patch('on=false;ontime=u;','on=false;')
    patch('double cycle_sum=0;','')
    text+=r'''
                if(!isfinite(next.i[0]) || abs(next.i[0])>30.)
                    throw runtime_error("unstable open model "+name);
                if(!init){
                    if(!isolated)gap=max({gap,abs(startv.u[3]-startv.v[K_card]),abs(endv.u[3]-endv.v[K_card])});
                    else{
                        const double expected=taper>0.?pre*max(0.,1.-(t+h-when)/taper):0.;
                        splitError=max(splitError,abs(next.i[4]+next.i[16]-expected));
                    }
                    if(t>=when-6.-eps)trace.emplace_back(startv,mem,t-when);
                }
                mem.update(startv,endv,h);
                if(!init && t>=when-6.-eps)trace.emplace_back(endv,mem,t+h-when);
                t+=h;
                x=next;
            }
            t=origin+period;
        }
        if(limits||shorts)throw runtime_error("converter limit in joint interruption");
        if(!init){
            if(!done || !isolated || splitError>1.e-7)
                throw runtime_error("loss of card current constraint");
            evaluate(out,trace,off,taper,pre,gap,current,width,splitError);
        }else if(slot!=SLOTS.size())throw runtime_error("incomplete offsets");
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
    patch('double gap=0.,pre=0.,peak=0.,splitError=0.;','double gap=0.,pre=0.,splitError=0.;')
    patch('TAPERS','0.,.02,.10')
    patch('CURRENTS','.248' if fine else '.088,.18367,.244,.248')
    patch('DEMAND','.02' if fine else '.10')
    return text


def selected():
    cases=product((4.55,5.1),(-40,125),(4.352,8.16),(570.,1090.),(.001,.01),(.00025,.002),(-1,1),
                  (8.,12.,34.632,34.788),(.05,.5),
                  ((53.,38.),(53.,94.848),(53.,m.s.CBMAX),(m.s.CSMAX,m.s.CBMAX),(m.s.CSMAX,38.)))
    for i,(v,temp,L,cf,es,el,dc,card,shift,coords) in enumerate(cases):
        name=f'V1{i:04d}'
        if name in NAMES:
            yield name,dict(temp=temp,sg=dc,f=cf,v=v,L=L,bank=card,age=.002,
                          esr=es,esl=el,phase=shift,shape='sheet',k=2.,
                          copper=.542 if temp<0 else 1.1,transfer=True)


def inputs(data,fine):
    groups={b.name:b for b in mixed.trials(data)}
    tests=list(selected())
    h.check(tuple(n for n,_ in tests)==NAMES,'four inherited profiles')
    for key,bval,amp,rise,dt,places,band in variants(fine):
        for ident,kw in tests:
            b=groups['mixedUpper' if key=='upper' else 'mixed']
            cap=bval or b.t.cap[7]
            # Retain the COMP & VSENSE upper shunt trial for the new geometry.
            row,cmd=m.s.sample(ident,**kw,cs=sum(b.t.cap[:4]),cb=sum(b.t.cap[4:7]),
                               cap_split=tuple(v/sum(b.t.cap[:4]) for v in b.t.cap[:4]))
            tr=cmd.split()
            h.check(float(tr[32])==8 and float(tr[25])==1000. and
                      abs(float(tr[45])-.23)<1.e-8 and abs(float(tr[46])-.22793)<1.e-8,'boundary lineage')
            cp,cz,cg=m.tracks()
            rc,zero,pole,ff=m.s.FITTED
            row,cmd=m.s.sample(ident,**kw,setting=(rc,zero+cz+5.,pole+cp+5.,ff),
                      cs=sum(b.t.cap[:4]),cb=sum(b.t.cap[4:7]),
                      cap_split=tuple(v/sum(b.t.cap[:4]) for v in b.t.cap[:4]))
            tr=cmd.split()
            row.update(SD_uF=cap)
            row['feedback_scale']/=1.+(cg+5.)/ff
            tr[180]=str(row['feedback_scale'])
            tr[0]=ident+'_'+key
            tr[15]=str(rise)
            tr[17]=str(dt)
            tr[25]='1250.'
            tr[32]=str(cap)
            for j in (45,46):
                tr[j]=str(float(tr[j])*amp)
            _,txt=ig.pack(data,b,band,(row,' '.join(tr)),places)
            yield txt


def variants(fine):
    # Keep the C201 / C204 fixture nodes. The alternate cpu row moves
    # the processor draw to its receiving pad without changing the load.
    fixture=r.Assumptions(cpu=False)
    options=[
        ('fixture',8.,1.,.10,.01,fixture,t.BASE),
        ('fixtureFine',8.,1.,.10,.005,fixture,t.BASE),
        ('near',8.,1.01,.09,.01,fixture,t.BASE),
        ('far',8.16,.99,.11,.01,fixture,t.BASE),
        ('cpu',8.,1.01,.09,.01,r.STOCK,t.BASE),
        ('minimum',0.,1.,.10,.01,fixture,t.BASE),
        ('upper',0.,1.,.10,.01,fixture,t.BASE),
        ('loss',0.,1.01,.09,.01,fixture,t.CROSS)]
    if fine:
        return [('rapid',8.,1.01,.09,.005,fixture,t.BASE)]
    return options



def run(job):
    exe,line=job
    with m.TemporaryDirectory(dir=exe.parent) as directory:
        home=Path(directory)
        (home/'in.txt').write_text(line+'\n')
        subprocess.run([exe,'in.txt','raw.csv'],cwd=home,check=True,timeout=1800)
        rows=[]
        with (home/'raw.csv').open() as f:
            for x in csv.DictReader(f,fieldnames=HEADER):
                h.check(x['id']==line.split(' ',1)[0] and len(x)==len(HEADER),'trace labels')
                rows.append({k:v if k in ('id','family') else float(v) for k,v in x.items()})
    return rows


def corners(data,workers,subset=False):
    compare={}
    for fine in (False,True):
        with m.TemporaryDirectory() as tmp,m.ProcessPoolExecutor(workers) as pool:
            exe=m.s.build(tmp,code(fine))
            cases=list(inputs(data,fine))
            if subset:
                cases=cases[:1]+cases[4:5]
            for text,rows in zip(cases,pool.map(run,((exe,l)for l in cases)),strict=True):
                name=text.split(' ',1)[0]
                values=defaultdict(list)
                for v in rows:
                    family=v['family'],v['dT'],v['life']
                    phase='high' if v['offset_us']==-180 else 'low' if v['offset_us']==250 else 'stepped'
                    values[v['card_A'],*family,phase].append(v)
                h.check(len(values)==(15 if fine else 60),'veto populations')
                print('opening',name,len(rows),round(min(x['spare300_mV'] for x in rows),5),
                      round(min(x['R814_spare_mV'] for x in rows),5),round(min(x['U201_spare_mV'] for x in rows),5),
                      max(x['triggers'] for x in rows),flush=True)
                for label,group in sorted(values.items()):
                    count=18 if label[-1] in ('high','low') else 18*(len(SLOTS)-2)
                    h.check(len(group)==count,'delay coverage')
                    low=lambda k:min(x[k] for x in group)
                    high=lambda k:max(x[k] for x in group)
                    row=min(group,key=lambda x:x['spare300_mV'])
                    controls=tuple((v['offset_us'],v['taper_us'],v['ref_us'],v['local_returns']) for v in group)
                    h.check(len(set(controls))==count and set(x[1] for x in controls)=={.0,.02,.1} and
                            set(x[2] for x in controls)=={3.60,4.25} and set(x[3] for x in controls)=={0.,1.,2.},
                            'opening identifiers')
                    lag=min(x['crossing_us']-x['taper_us'] for x in group)
                    h.check(lag>0 and high('split_error_A')<1.e-7,'charge conservation')
                    key=(name.split('_')[0],label)
                    change=''
                    if name.endswith('_fixture'):
                        compare[key]={key:v['spare300_mV'] for key,v in zip(controls,group)}
                    if name.endswith('_fixtureFine'):
                        other=compare.pop(key)
                        change=max(abs(other[key]-v['spare300_mV']) for key,v in zip(controls,group))
                    ok=(low('triggers')==high('triggers')==1 and low('OD800_mV')>=5. and
                        low('host_min_V')>=3.11605 and high('host_max_V')<=3.46 and high('pre_gap_V')<=.05 and
                        low('spare2700_mV')>0. and low('spare300_mV')>2. and low('to298_ns')>800. and
                        low('R814_spare_mV')>0.)
                    current=label[0]
                    band={.088:(10.,11.),.244:(30.,31.),.248:(30.,31.)}.get(current)
                    targeted='' if not band else band[0]<=row['slope_mV_us']<=band[1]
                    yield row|dict(scene=label[-1],cases=count,min_marker_us=lag,
                           dt_delta_mV=change,max_pre_gap_mV=1e3*high('pre_gap_V'),
                           earliest_298_ns=low('to298_ns'),earliest_300_ns=low('to300_ns'),
                           worst_2700_mV=low('spare2700_mV'),worst_R814_mV=low('R814_spare_mV'),
                           worst_U201_mV=low('U201_spare_mV'),min_hold_V=low('host_min_V'),
                           max_hold_V=high('host_max_V'),max_R815_uV=high('R815_uV'),
                           max_R817_uV=high('R817_uV'),od_min_mV=low('OD800_mV'),
                           max_markers=high('triggers'),max_rebound_mV=high('rebound_mV'),
                           max_split_error_A=high('split_error_A'),
                           min_error800_uV=low('error800_uV'),min_error820_uV=low('error820_uV'),
                           actual_810_mV=min(x['spare300_mV'] for x in group if x['local_returns']==2.),
                           actual_810_uV=min(x['error820_uV'] for x in group if x['local_returns']==2.),
                           in_slew_band=targeted,dynamic=ok,stimulus=m.sha256(text.encode()).hexdigest(),
                           trace_sha256=m.b_sweep.digest(group))
    h.check(not compare,'step refinement')


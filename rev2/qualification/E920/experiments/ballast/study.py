"""Conditional host shunt response to asynchronous load changes. HOLD."""
import csv
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
TABLE = HERE.parent
MESH = TABLE/'ten-mesh'
sys.path.insert(0,str(MESH))
import transfer as t
from transfer import h


def code(n):
    # Only change the load constitutive law. Preserve U151 and both
    # pressure events, the independent before/after cut duty and samples.
    source=t.code(n)
    def change(old,new):
        nonlocal source
        if source.count(old)!=1:
            raise ValueError('controller mismatch '+old)
        source=source.replace(old,new)

    change('Vec i={},v={};','''Vec i={},v={};
    double ac=0.,sense=0.,sink=0.,q=0.;''')
    change('next.feed+=h*y.feed;','''next.feed+=h*y.feed;
        next.ac+=h*y.ac;
        next.sense+=h*y.sense;
        next.sink+=h*y.sink;
        next.q+=h*y.q;''')
    change('string name;', '''string name;
    int mode=0,port=3;
    double tau=0.,limit=0.,tauLP=0.,tauAC=0.,gain=0.,offset=0.;''')
    change('if(!(in>>name))return false;', '''if(!(in>>name))return false;
        if(!(in>>mode>>port>>gain>>offset>>tauAC>>tauLP>>tau>>limit) ||
           mode<0||mode>2||port<0||port>=4||tauAC<=0.||tauLP<=0.||tau<=0.||gain<0.||limit<0.)
            throw runtime_error("invalid shunt");''')
    change('Vec u={},w={};','''Vec u={},w={};
        z.sink=(clamp(gain*(x.sense-offset),0.,limit)-x.sink)/tau;
        z.q=x.sink;''')
    change('double ic=-base[j]', 'double ic=-(j==port?x.sink:0.)-base[j]')
    change('u[j]=x.v[j]+r[j]*ic-l[j]*','u[j]=x.v[j]+r[j]*ic-(j==port?l[j]*z.sink:0.)-l[j]*')
    change('m.pre=m.u[0];','''z.ac=(m.u[3]-x.ac)/tauAC;
        double sig=mode==1?FEED:(mode==2?m.u[3]-x.ac:0.);
        z.sense=(sig-x.sense)/tauLP;
        m.pre=m.u[0];'''.replace('FEED','(x.i[4]+x.i[16])' if n==17 else 'x.i[4]'))
    change('bool held=false;', '''x.ac=x.v[3];
        double maxSink=0.,later=0.,steady=0.,imax=0.,imin=50.,i0max=0.,i0min=50.;
        bool held=false;''')
    change('double a0=t-first-hold, a1=a0+h;', '''double a0=t-first-hold, a1=a0+h;
                if(a1>=-hold-25.){
                    maxSink=max(maxSink,next.sink);
                    if(a1>200.)later=max(later,next.sink);
                    if(a1< -200.&&a1>100.-hold)steady=max(steady,next.sink);
                    // Compare with the unmodified host transient amplitude.
                    double load=next.sink+(delta[1]+delta[2])*(a+da*h);
                    imax=max(imax,load);
                    imin=min(imin,load);
                    i0max=max(i0max,next.i[0]);
                    i0min=min(i0min,next.i[0]);
                }''')
    change("<<ip<<'\\n';", r"""<<ip<<','<<maxSink<<','<<later<<','<<steady<<','<<x.q<<','<<imax<<','<<imin<<','<<i0max<<','<<i0min<<'\n';""")
    return source

MORE='sink_A tail_A plateau_A through_uC load_peak_A load_min_A inductor_high_A inductor_low_A'.split()
SETTINGS='type port gain threshold tau_ac_us tau_sense_us tau_out_us max_A'.split()


def groups():
    import routes as r
    import mixed
    import tens
    data=r.m.load_bias(TABLE/'bias-HOLD.csv')|tens.read_ten(TABLE)
    units={i:mixed.make(data,i,temp=v) for i,v in (('minimum',-55),('cold',-40),('room',25),('hot',125))}
    units['upper']=mixed.make(data,'upper',delta=1.608)
    return data,units


def solve(n,events):
    import mixed
    data,units=groups()
    with TemporaryDirectory() as f:
        exe=mixed.m.s.build(f,code(n))
        for tag,kw,item,params,settings,key in events(n,units):
            cmd,meta=t.command(n,data,tag,kw,item,params,key)
            token,tail=cmd.split(' ',1)
            txt=token+' '+' '.join(map(str,settings))+' '+tail
            (Path(f)/'input').write_text(txt+'\n')
            subprocess.run([exe,'input','result'],cwd=f,check=True,timeout=125)
            with (Path(f)/'result').open() as a:
                row,=csv.DictReader(a,fieldnames=t.FIELDS+MORE)
            if row['id']!=token or row['samples']!='27':
                raise ValueError('timing')
            out={k:float(v) for k,v in row.items() if k!='id'}
            yield dict(id=token,**meta,**dict(zip(SETTINGS,settings)),command=sha256(txt.encode()).hexdigest(),**out)


# The host-only switch checks are repeated at the exact service inputs.
# The 185.5067 mA setting belongs only to the 101% challenge.
BANK={
 'off':(0,3,0.,0.,1.,.1,.1,0.),
 'feed':(1,3,18.,.208,1.,.08,.08,.55),
 'near':(2,3,95.,.002,10.,.12,.06,.43),
 'far':(2,1,95.,.002,10.,.12,.06,.43),
 'short':(2,3,80.,.002,6.8,.12,.06,.43),
 'slow':(2,3,95.,.002,10.,.08,.45,.43),
}
def survey(n,units):
    import supply
    data,_=groups()
    for j,(tag,kw,item,p) in enumerate(supply.inputs(data,n)):
        for mode in ('off','near','short','slow'):
            yield tag,kw,item,p,BANK[mode],f's{n}x{j:03d}-{mode}'
    j=0
    for tag,kw,item,p in t.scenarios(n,units):
        if tag!='V11960' or p['case']!='paired' or p['name'] not in ('near','mid','independent','filled'):
            continue
        for ch in (.09,.16,.20):
            for mode,opt in BANK.items():
                yield tag,kw,item,p|{'amp':1.01,'rise':.09,'current':.1855067,
                                    'ohm':ch+(.0065 if n==8 else 0.)},opt,f'c{n}x{j:03d}-{mode}'
            j+=1


def export(path,gen):
    with path.open('w',newline='') as f:
        for i,row in enumerate(gen):
            row.update(extra_load_mA=1e3*max(0.,row['load_peak_A']-.45793*row['step_fraction']),
                       port_mV=1e3*min(row['host_min_V']-3.005,3.455-row['host_max_V'],
                                       row['card_min_V']-3.005,3.455-row['card_max_V']),
                       spare_mA=244.-max(row['peak_feed_mA'],-row['trough_mA']),
                       spare_mV=50.-row['peak_drop_mV'],status='HOLD')
            if not i:
                out=csv.DictWriter(f,fieldnames=list(row),lineterminator='\n')
                out.writeheader()
            out.writerow(row)
            if i%25==0:
                print(path.name,i,row['id'],round(row['spare_mA'],3),flush=True)
                f.flush()

def pick(n,units):
    import supply
    data,_=groups()
    base={i:r for i,r in enumerate(supply.inputs(data,n))}
    worst=next((tag,kw,item,p)for tag,kw,item,p in t.scenarios(n,units)
               if tag=='V11960' and p['case']=='paired' and p['name']=='independent')
    tag,kw,it,p=worst
    k=0
    for g,tau in ((80.,6.8),(100.,6.8),(90.,8.2),(95.,10.),(110.,10.),(110.,13.)):
        for ts,to in ((.12,.06),(.08,.45)):
            for os in (.0025,.003,.0035,.004,.0045,.005):
                opt=(2,3,g,os,tau,ts,to,.43)
                for key,row in (('u',(tag,kw,it,p|{'current':.1855067,'ohm':.09+(.0065 if n==8 else 0.)})),
                                ('v',base[67])):
                    yield *row,opt,f'{key}{n}h{k:03d}'
                k+=1

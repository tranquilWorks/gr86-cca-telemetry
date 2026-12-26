"""Independent U801 current and loss during continuous socket demand."""
import argparse
import csv
from itertools import product
from pathlib import Path
import os
from tempfile import TemporaryDirectory
from hashlib import sha256
import subprocess
import meshing as h

FIELDS=('id quiet_drop_mV quiet_feed_mA peak_drop_mV drop_at_us peak_feed_mA feed_at_us '
        'trough_mA host_min_V host_max_V card_min_V card_max_V time_above244_us '
        'time_above50_us max_abs_mV first_10_charge_uC release_uC sampled_drop_mV '
        'sampled_mA samples release_abs_mV recovery_drop_mV feed_at_drop_mA').split()
TARGETS=(-55,-15,-10,-7,-5,-4,-3,-2,-1.5,-1,-.75,-.5,-.25,-.1,0,.1,.25,.5,.75,1,1.5,2,4,8,15,25,75)


def code(n):
    import integrator as ig
    h.check(n in (8,17),'number of branches')
    src=ig.m.s.cpp()
    if n==17:
        src=ig.core(src)
    split=src.index('    void run(ostream &out,ostream &waves){')
    before=src[:split]
    if n==17:
        text=(h.HERE/'trip.inc').read_text()
        before+=text[text.index('    void keep_card'):text.index('    static double lp')]
    else:
        before+='\n    void keep_card(){base[4]+=delta[4];delta[4]=0.;}\n'
    before+='    void run(ostream &out,bool simultaneous){\n'
    before+=src[src.index('        State x;',split):src.index('        Vec lo{},hi{};',split)]
    before+=r'''
        bool held=false;
        double quietG=-99.,quietI=-99.,gMax=-99.,tMax=-99.,peak=-99.,pTime=-99.,neg=99.;
        double tRise=0.,tHigh=0.,gAbs=0.,Q10=0.,Qall=0.,targets=-99.,targetI=-99.;
        double h0=99.,h1=-99.,j0=99.,j1=-99.,relg=0.,recovered=-99.,ip=0.;
        int count=0;
        double t=0.;
        int limits=0,shorts=0;
'''
    fragment=src[src.index('        const int before=',split):src.index('                if(t>=first-25.){',split)]
    fragment=fragment.replace('            double origin=t;',r'''
            double origin=t;
            if(!held && t>=first+hold-215.){
                if(!simultaneous)keep_card();
                held=true;
            }
''')
    for old in ('double nextSample=first-10;','double ontime=0;','ontime=u;','double cycle_sum=0;'):
        h.check(fragment.count(old)==1,'release instrument '+old)
        fragment=fragment.replace(old,'')
    before+=fragment
    # Use the unmodified integrator and event schedule. Do not alter a step
    # to align it with any probe or sampled cut time.
    tail=r'''
                double a0=t-first-hold, a1=a0+h;
                if(a1>=-hold-25.){
                    double i0=AMPS(x)*1e3, i1=AMPS(next)*1e3;
                    double d0=(startv.u[3]-CARD(startv))*1e3,d1=(endv.u[3]-CARD(endv))*1e3;
                    auto visit=[&](double rel,double current,double drop,double host,double card){
                        if(rel>=-195. && rel< -155.){
                            quietG=max(quietG,drop);
                            quietI=max(quietI,current);
                        }
                        if(rel>100.)recovered=max(recovered,drop);
                        if(rel>=-edge-1e-8)relg=max(relg,abs(drop));
                        if(drop>gMax){gMax=drop;tMax=rel;ip=current;}
                        if(current>peak){peak=current;pTime=rel;}
                        neg=min(neg,current);gAbs=max(gAbs,abs(drop));
                        h0=min(h0,host);h1=max(h1,host);
                        j0=min(j0,card);j1=max(j1,card);
                    };
                    visit(a0,i0,d0,startv.u[3],CARD(startv));
                    visit(a1,i1,d1,endv.u[3],CARD(endv));
                    auto fraction=[](double lo,double hi,double bound){
                        if(lo>hi)swap(lo,hi);
                        if(lo>bound)return 1.;
                        if(hi<=bound)return 0.;
                        return (hi-bound)/(hi-lo);
                    };
                    tRise+=h*fraction(i0,i1,244.);
                    tHigh+=h*fraction(d0,d1,50.);
                    auto charge=[&](double end){
                        double l=max(a0,0.),r=min(a1,end);
                        if(l>=r)return 0.;
                        return (r-l)*.001*(i0+(.5*(l+r)-a0)*(i1-i0)/h);
                    };
                    Q10+=charge(10.);
                    Qall+=charge(50.);
                    if(a1>=-55. && a0<75.){
                        constexpr double probes[]={OFFSETS};
                        for(double p:probes)if(a0<p && p<=a1){
                            targets=max(targets,d0+(p-a0)/h*(d1-d0));
                            targetI=max(targetI,i0+(p-a0)/h*(i1-i0));
                            ++count;
                        }
                    }
                }
                t+=h;
                x=next;
            }
            t=origin+period;
        }
        if(limits||shorts||!held||count!=27||pulses!=1||!isfinite(x.i[0]))
            throw runtime_error("U801 timings, controller limit or number of windows: "+name+" "+to_string(count));
        out<<name<<','<<quietG<<','<<quietI<<','<<gMax<<','<<tMax<<','<<peak<<','<<pTime
           <<','<<neg<<','<<h0<<','<<h1<<','<<j0<<','<<j1<<','<<tRise<<','<<tHigh<<','<<gAbs
           <<','<<Q10<<','<<Qall<<','<<targets<<','<<targetI<<','<<count<<','<<relg<<','<<recovered<<','<<ip<<'\n';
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
        try{m.run(out,m.name.back()=='S');}
        catch(const exception &e){cerr<<m.name<<" "<<e.what()<<'\n';return 4;}
    }
    return in.eof() && out?0:5;
}
'''
    for key in ('x','next'):
        amps=key+'.i[4]'+('+'+key+'.i[16]' if n==17 else '')
        tail=tail.replace('AMPS('+key+')','('+amps+')')
    tail=tail.replace('CARD(startv)','startv.'+('v[K_card]' if n==17 else 'u[4]'))
    tail=tail.replace('CARD(endv)','endv.'+('v[K_card]' if n==17 else 'u[4]'))
    return before+tail.replace('OFFSETS',','.join(map(str,TARGETS)))


def scenarios(n,units):
    # Capacitor labels are independent of the switch and path temperature.
    # 'same' uses a common capacitor temperature and the listed copper tuple.
    from opening import selected
    tests=list(selected())
    for tag,kw in tests:
        for label,sw,span in (('minimum',12.62458,0.),('upper',31.668,0.),
                              ('loss',12.62458,0.),('fixture',8.,0.),('near',8.,0.),
                              ('seated',0.,3.12),('five',0.,5.),('independent',34.788,0.),
                              ('filled',34.788,0.),('mid',12.,0.)):
            item=units['upper'] if label in ('upper','filled') else units['minimum']
            amp=1.01 if label in ('near','loss','independent','mid') else 1.
            if label in ('minimum','loss'):
                sw=item.t.cap[7]
            if span:
                sw=item.t.cap[7]+span
            yield tag,kw,item,dict(case='paired',name=label,amp=amp,switch=sw)
        # Unchanged component values and port grouping for the issued controls.
        if n==8:
            for cap in (8.,12.,34.788):
                for mode in (False,True):
                    yield tag,kw,None,dict(case='issued',name='fitted',amp=1.,switch=cap,both=mode,
                                          hold=1000.)
        # Every temperature uses both wire and part resistance. The switch
        # output-voltage table has no specified minimum RON.
        for label,temp,copper in (('cold',-40,.542),('room',25,.78),('hot',125,1.1)):
            item=units[label]
            for wire in ((.125,.200) if temp==-40 else (.09,.155) if temp==25 else (.16,.200,.2065)):
                for extra in (0.,3.12):
                    yield tag,kw|dict(temp=temp,copper=copper),item,dict(case='same',name=label,
                         amp=1.01,ohm=wire,switch=item.t.cap[7]+extra,extra=extra)
        if tag!='V11960':
            continue
        for label in ('minimum','upper','hot'):
            item=units[label]
            for cap in (8.,item.t.cap[7],34.788):
                for drop in (.06,.090,.125,.16,.180,.19,.2,.2065,.225):
                    yield tag,kw,item,dict(case='ron',name=label,amp=1.01,ohm=drop,switch=cap)
        # E919 inside the old 206.5 mOhm allowance vs additional route uncertainty.
        for label in ('minimum','upper','hot'):
            item=units[label]
            for cap in (item.t.cap[7],34.788):
                for mode in (True,False):
                    for duration in (1000.,1250.):
                        yield tag,kw,item,dict(case='prehistory',name=label,amp=1.,switch=cap,
                                               hold=duration,both=mode)
        # Direct small change at R816. Higher resistance reduces the draw.
        for part in (40200.,40700.,41200.):
            for label in ('minimum','hot'):
                item=units[label]
                debit=(1./(part+10000.)-1./50700.)*3.46
                yield tag,kw,item,dict(case='R816',name=label,amp=1.,
                    switch=item.t.cap[7],current=.18367+debit,part=part)


def command(n,data,tag,kw,item,params,token):
    import routes as r,integrator as ig, tens as t, opening
    m=r.m
    amp=params.get('amp',1.)
    switch=params['switch']
    target=params.get('current',.18367)
    both=params.get('both',False)
    hold=params.get('hold',1250.)
    rise=params.get('rise',.09 if amp>1. else .10)
    ohm=params.get('ohm',.2065)
    opts=kw|dict(bank=switch)
    if item is None:
        opts.update(cs=137.436 if tag=='V12009' else 53.,cb=38.)
    if item is not None:
        a,b,c,d,e,f,g,j=item.t.cap
        cp,cz,cg=(x+5. for x in m.tracks())
        rc,zero,pole,ff=m.s.FITTED
        opts.update(setting=(rc,zero+cz,pole+cp,ff),cs=a+b+c+d,cb=e+f+g,
                    cap_split=tuple(v/(a+b+c+d) for v in (a,b,c,d)))
    name=f"{token}_{tag}"+('_S' if both else '_H')
    row,txt=m.s.sample(name,**opts)
    tr=txt.split()
    if item is not None:
        row['feedback_scale']/=1.+cg/ff
        tr[180]=str(row['feedback_scale'])
        tr[29:32]=map(str,(e,f,g))
    h.check(abs(float(tr[40])+float(tr[48])-.18367)<1.e-9,'plateau current')
    tr[15],tr[25],tr[24]=str(rise),str(hold),str(ohm)
    if target!=.18367:
        tr[48]=str(float(tr[48])+(target-.18367))
    for k in (45,46):
        tr[k]=str(float(tr[k])*amp)
    row['series_SD_ohm']=ohm
    local=sum(float(tr[x])for x in (28,33,34,35))
    remote=sum(map(float,tr[29:32]))
    cmd=' '.join(tr)
    if n==17:
        # Extra media charge in the feeder study is parallel with C803.
        # Retain the actual split ratio otherwise.
        band=t.CROSS if params['name']=='loss' else t.BASE
        ratio=abs(switch-item.t.cap[7])>1.e-8 and switch>item.t.cap[7]
        if ratio:
            row['SD_uF']=item.t.cap[7]
            tr[32]=str(item.t.cap[7])
        _,cmd=ig.pack(data,item,band,(row,' '.join(tr)),r.Assumptions(cpu=False))
        if ratio:
            w=cmd.split()
            w[32]=str(switch-float(w[44]))
            cmd=' '.join(w)
    sig=sha256(cmd.encode()).hexdigest()
    meta=dict(panel=params['case'],scene=params['name'],controller=tag,
              sequence='together' if both else 'host only',hold_us=hold,slew_us=rise,
              step_fraction=amp,path_C=kw['temp'],caps_C=item.t.temp if item else '',
              U801_mOhm=ohm*1.e3,branches=n,local_uF=local,remote_uF=remote,socket_uF=switch,
              setpoint_mA=target*1.e3,R816_ohm=params.get('part',40700.),
              stimulus=sig)
    return cmd,meta


def generate(n,data,fn=scenarios):
    import mixed
    units={t:mixed.make(data,t,temp=v) for t,v in (('minimum',-55),('cold',-40),('room',25),('hot',125))}
    units['upper']=mixed.make(data,'upper',delta=1.608)
    with TemporaryDirectory() as f:
        exe=mixed.m.s.build(f,code(n))
        for i,(tag,kw,item,params) in enumerate(fn(n,units)):
            cmd,meta=command(n,data,tag,kw,item,params,f'{n}x{i:04d}')
            (Path(f)/'input').write_text(cmd+'\n')
            subprocess.run([exe,'input','result'],cwd=f,check=True,timeout=75)
            with (Path(f)/'result').open() as a:
                row,=csv.DictReader(a,fieldnames=FIELDS)
            h.check(row['id']==cmd.split()[0] and row['samples']=='27','slot observation count')
            out={k:float(v)for k,v in row.items()if k!='id'}
            peak=max(-out['trough_mA'],out['peak_feed_mA'])
            yield dict(id=row['id'],**meta,**out,
                margin244_mA=244.-peak,margin50_mV=50.-out['max_abs_mV'],
                previous_guard_mV=50.-peak*.2065,
                threshold_current_mA=meta['setpoint_mA']-peak+244.)


AUX=('transfer8','transfer17','remedy8','remedy17')


def read(key):
    with (h.HERE/(key+'-HOLD.csv')).open() as f:
        rows=list(csv.DictReader(f))
    h.check(len(rows)==len({x['id'] for x in rows}) and all(
        r['status']=='HOLD' and None not in r and int(r['samples'])==len(TARGETS)
        and len(r['stimulus'])==64 for r in rows),key)
    return rows


def allowances(plate,rows):
    from collections import defaultdict
    grouped=defaultdict(list)
    variable={'fall':'fall_us','host':'effective_host_mA','socket':'socket_uF','card':'setpoint_mA'}
    for x in rows:
        panel=x['panel']
        if panel not in variable:
            continue
        key=panel,x['scene'],x['U801_mOhm'],('varied' if panel=='socket' else x['socket_uF'])
        grouped[key].append(x)
    for key,values in sorted(grouped.items()):
        panel,scene,res,cap=key
        descending=panel!='fall'
        x=variable[panel]
        # Favor smaller fall time or larger allowed load. Flag non-monotone
        # crossings rather than reporting an interpolated global guarantee.
        curve=sorted(values,key=lambda r:float(r[x]),reverse=descending)
        for column in ('joint','historic'):
            passes=[(i,p)for i,p in enumerate(curve)if p[column]=='True']
            first,ok=passes[0]if passes else (len(curve),None)
            bad=curve[first-1]if first else None
            yield dict(branches=plate,panel=panel,scene=scene,U801_mOhm=res,socket_uF=cap,
                       criterion=column,variable=x,points=len(curve),passing=len(passes),
                       first_accepted=ok[x] if ok else '',next_adverse=bad[x] if bad else '',
                       monotonic=first+len(passes)==len(curve),
                       feed_margin_mA=ok['margin244_mA']if ok else '',
                       loss_margin_mV=ok['margin50_mV']if ok else '',
                       limiting_run=ok['id']if ok else '',first_failed=bad['id']if bad else '')


def deltas(first,second):
    keys=('controller','scene','sequence','hold_us','slew_us','step_fraction','U801_mOhm',
          'path_C','caps_C','socket_uF','local_uF','remote_uF','setpoint_mA','R816_ohm')
    def key(x):return tuple(x[k]for k in keys)
    lookup={(x['panel'],*key(x)):x for x in first}
    h.check(len(lookup)==len(first),'eight-port attribution')
    for new in second:
        old=lookup.pop((new['panel'],*key(new)))
        a=dict(old=old['id'],trial=new['id'],panel=new['panel'])|{k:new[k]for k in keys}
        for k in ('peak_feed_mA','peak_drop_mV','sampled_mA','sampled_drop_mV','time_above244_us','time_above50_us'):
            a['old_'+k]=old[k]
            a['new_'+k]=new[k]
            a['difference_'+k]=float(new[k])-float(old[k])
        yield a
    h.check(len(lookup)==24 and {x[0]for x in lookup}=={'issued'},'common controls')


def verify(rows,n,rem,service=False):
    h.check(len(rows)==(72 if service else (8==n)*28+529 if rem else (8==n)*24+207),'scenario coverage')
    for q in rows:
        a=lambda k:float(q[k])
        peak=max(a('peak_feed_mA'),-a('trough_mA'))
        gap=a('max_abs_mV')
        h.check(int(q['branches'])==n and 0.<gap<300. and
            peak>=a('sampled_mA')-1.e-6 and gap>=a('sampled_drop_mV')-1.e-6 and
            abs(244.-peak-a('margin244_mA'))<1.e-6 and
            abs(50.-gap-a('margin50_mV'))<1.e-6 and
            abs(50.-peak*.2065-a('previous_guard_mV'))<1.e-6 and
            (a('time_above244_us')>0)==(peak>244.) and
            (a('time_above50_us')>0)==(a('peak_drop_mV')>50.),
            ('U801 peak identity',q['id']))
        if rem:
            h.check(abs(a('socket_uF')*(a('slope244_mV_us')-a('slope_mV_us'))-a('margin244_mA'))<1.e-6,
                    'capacitor slope demand')
            state=(peak<244. and gap<50.)
            h.check(str(state)==q['joint'] and str(state and peak*.2065<50.)==q['historic'],'loss and current')
    if rem or service:
        return
    for x in rows:
        if x['sequence']=='together':
            h.check(float(x['margin244_mA'])>0. and float(x['margin50_mV'])>0.,'simultaneous control')
        if x['panel']=='same':
            h.check(x['caps_C']==x['path_C']and float(x['margin244_mA'])<0.,'coincident exposure')
    if n==8:
        table={(x['controller'],x['sequence'],x['socket_uF']):x for x in rows if x['panel']=='issued'}
        for name in ('V11920','V11960','V11965','V12009'):
            for cap in ('8','12','34.788'):
                a,b=(table[name,k,cap]for k in ('host only','together'))
                h.check(a['local_uF']==('137.436' if name=='V12009' else '53') and
                        float(a['peak_feed_mA'])>float(b['peak_feed_mA']),'matched 256 current')
                if name in ('V11960','V11920'):
                    h.check((float(a['sampled_drop_mV'])>50.)==(cap!='8')and
                            (float(a['sampled_mA'])>244.)==(cap!='8'),'missed asynchronous exposure')
    else:
        with (h.HERE/'feed-HOLD.csv').open()as f:
            base=list(csv.DictReader(f))
        for x in rows:
            if x['panel']=='paired':
                subset=[r for r in base if r['id']==x['controller']+'_'+x['scene']]
                changed=x['scene']in ('independent','mid')
                for a,b,bound in (('peak_feed_mA','max_feed_mA',.100),('max_abs_mV','gap_mV',.025)):
                    diff=float(x[a])-max(float(r[b])for r in subset)
                    h.check(abs(diff)<(bound if changed else 1.e-6),'separate switched reconstruction')


def receipt(write):
    links=('record-HOLD.csv','remedy.py','transfer.py','supply.py','slew.py',*(k+'-HOLD.csv'for k in
          AUX+('transfer-limits','transfer-paired','transfer-service8','transfer-service17','transfer-slew8','transfer-slew17')))
    h.emit('transfer-record',(dict(file=f,sha256=sha256((h.HERE/f).read_bytes()).hexdigest())
                              for f in links),write)


def check(write=False):
    import supply,slew
    old,new,first,second=(read(name)for name in AUX)
    for n,pair,challenge in ((8,old,first),(17,new,second)):
        verify(pair,n,False)
        verify(challenge,n,True)
        supply.check(n)
        slew.check(n)
        print(n,'ports, feed tests',len(pair),'conditional screens',len(challenge),
             'exceeded 244 mA',sum(float(x['margin244_mA'])<0 for x in pair),
             'exceeded 50 mV',sum(float(x['margin50_mV'])<0 for x in pair))
    h.emit('transfer-paired',deltas(old,new),write)
    h.emit('transfer-limits',list(allowances(8,first))+list(allowances(17,second)),write)
    receipt(write)


def replay(job):
    import remedy,supply,slew
    import routes as r
    import tens
    n,table=job
    data=r.m.load_bias(table/'bias-HOLD.csv')|tens.read_ten(table)
    h.emit('transfer'+str(n),generate(n,data),False)
    h.emit('remedy'+str(n),remedy.output(n,data),False)
    h.emit('transfer-service'+str(n),supply.results(n,data),False)
    h.emit('transfer-slew'+str(n),slew.produce(n,data),False)


def main():
    import verify as core
    from concurrent.futures import ProcessPoolExecutor
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--full',action='store_true')
    p.add_argument('--table',type=Path,default=h.HERE.parent)
    p.add_argument('--jobs',type=int,choices=(1,2),default=2)
    args=p.parse_args()
    if hasattr(os,'nice'):
        os.nice(max(0,6-os.nice(0)))
    core.receipt(args.table,False)
    check()
    if args.full:
        with ProcessPoolExecutor(args.jobs)as pool:
            list(pool.map(replay,[(n,args.table)for n in (8,17)]))
    print('Host-only response reproduced, engineering HOLD.')


if __name__=='__main__':
    main()


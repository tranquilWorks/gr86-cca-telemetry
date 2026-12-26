"""C1415, R831 backfeed and signed RUN switching tails.

Solve the two-node RC network independently of the coupled dropout traces.
Source, R827/R829 junction and comparator input voltages have different
time histories. No valid output is inferred from a partially powered part.
"""
from itertools import product
from math import exp,log,sqrt
import csv
import hashlib
from pathlib import Path
import sys
from inlet import HERE,require,write

# Each group changes only R829, R830 and R831 or a single capacitance.
PARTS={'control247':(110.,31.6,750.),'bias':(110.,31.6,680.),
       'bias_low':(110.,31.6,620.),'fast':(68.1,19.6,430.),
       'issued':(68.1,19.6,470.),'low_Z':(64.9,18.7,402.),
       'weak':(110.,31.6,1.e10),'open':(124.,31.6,1.e10)}
CAPS=(5.,25.,26.46,27.54,32.54,40.,50.,52.54,53.54,78.5)
KINDS=('issued','bias','bias_low','fast','control247','low_Z','weak','open')


def corners(parts):
    for index,(a,b,c,d,e) in enumerate(product((-1.,1.),repeat=5)):
        yield index,1.+.0125*a,parts[0]*(1.+.0125*b),parts[1]*(1.+.0125*c),parts[2]*(1.+.025*d),e


def point(source,vdd,corner):
    key,r1,r2,rb,rw,current=corner
    eq=1./(1./(r1+r2)+1./rb+1./rw)
    y=eq*(source/(r1+r2)+vdd/rw+.001*current)
    raw=1.e3*(source-y)/(r1+r2)
    boost=1.e3*(vdd-y)/rw
    down=1.e3*y/rb
    x=source-.001*raw*r1
    require(abs(down-(boost+current+raw))<1.e-10 and abs(raw-1.e3*(x-y)/r2)<1.e-9,
            'DC node mismatch')
    return x,y,raw,boost,down,eq


def wave(source,vdd,corner,cs,cd,rise):
    key,r1,r2,rb,rw,current=corner
    x,y,raw,boost,down,eq=point(source,vdd,corner)
    x0,y0,target=(0.,0.,.610) if rise else (5.18,1.5,.3704)
    a=1.e3*(1./r1+1./r2)/cs
    b=1.e3/(cs*r2)
    c=1.e3/(cd*r2)
    d=1.e3*(1./r2+1./rw+1./rb)/cd
    rapid=.5*(a+d+sqrt((a-d)**2+4*b*c))
    slow=(a*d-b*c)/rapid
    slope=c*(x0-x)-d*(y0-y)
    m=(slope+rapid*(y0-y))/(rapid-slow)
    n=y0-y-m
    require(abs(-m*slow-n*rapid-slope)<1.e-8 and 0.<slow<rapid,'pole fit')
    def value(t):
        return y+m*exp(-slow*t)+n*exp(-rapid*t)
    tpeak=0.
    if m*n<0.:
        tpeak=max(0.,log(-n*rapid/(m*slow))/(rapid-slow))
    sign=1. if rise else -1.
    if sign*(y-target)<=0.:
        return (-1.,-1.,tpeak,value(tpeak),y,raw,boost,slow,rapid)
    # The first crossing must be on the monotone tail after any
    # reversal, even if the supply was withdrawn while the node rose.
    lo=tpeak
    hi=200.
    require(sign*(target-value(lo))>0 and sign*(target-value(hi))<0.,'step bracket')
    for _ in range(39):
        mid=.5*(lo+hi)
        if sign*(value(mid)-target)>0.:hi=mid
        else:lo=mid
    ideal=eq*.001*cd*log((y0-y)/(target-y))
    return hi,ideal,tpeak,value(tpeak),y,raw,boost,slow,rapid


def history():
    for tag,pf,volts,rise in product(KINDS,CAPS,(1.70,1.8,3.,3.11605,3.46),(False,True)):
        inp=3.001-.08 if rise else .3+.08
        rail=volts-.03 if rise else volts+.03
        values=[]
        data=hashlib.sha256()
        for case,cs in product(corners(PARTS[tag]),(5.,60.)):
            h=wave(inp,rail,case,cs,pf,rise)
            data.update((' '.join(format(f,'.12g')for f in (*case,cs,*h))+'\n').encode())
            values.append((h,case,cs))
        chosen=max(values,key=lambda v:(v[0][0]<0.,v[0][0]))
        (t,ideal,tr,vr,y,raw,boost,slow,rapid),(idx,r1,r2,rb,rw,current),line=chosen
        missed=sum(not 0.<q[0][0]<1.75 for q in values)
        worst=min(1.e3*(q[0][4]-.61 if rise else .3704-q[0][4]) for q in values)
        qual=tag=='issued' and 26.46<=pf<=52.54 and (not rise or volts>=3.)
        yield dict(model=tag,rise=rise,VDD=volts,source_V=inp,rail_V=rail,
              Cin_pF=pf,corner_count=len(values),sha256=data.hexdigest(),
              misses_1p75=missed,no_crossing=sum(q[0][0]<0. for q in values),
              corner=idx,R827_k=r1,R829_k=r2,R830_k=rb,R831_k=rw,
              injection_uA=current,wire_pF=line,peak_us=tr,peak_V=vr,
              final_V=y,run_uA=raw,rail_uA=boost,slow_Mrad_s=slow,fast_Mrad_s=rapid,
              min_overdrive_spare_mV=worst,one_pole_us=ideal,two_pole_us=t,
              step_spare_us=1.75-t if t>=0. else '',input_only=qual,
              fall_budget_spare_us=20.-2.-4.1-t if not rise and t>=0. else '')


def exposure():
    # All voltages referenced at the comparator. Negative RUN includes
    # sign of gate and EN leakage estimated with no output drive.
    for tag,v,run in product(KINDS,(0.,.1,.8,1.45,1.6,1.7,1.8,2.376,3.,3.11605,3.46),
                       (-.0254018,0.,.30,3.001,3.34,5.10)):
        rows=[]
        for corner,drop,ground in product(corners(PARTS[tag]),(-.03,.03),(-.080,.080)):
            supply=max(0.,v+drop)
            x,y,raw,boost,down,eq=point(run+ground,supply,corner)
            # The IN rating is to GND, even above V+. There is no
            # specified clamp to V+. Show the *additional* supply
            # current if a hypothetical +200 mV body clamp exists.
            body=1000.*max(y-supply-.2,0.)/eq
            rows.append((y,x,raw,boost,max(0.,-boost),max(0.,-raw),body,
                         1000.*max(0.,1.5-supply)/corner[4],y-supply))
        z=list(zip(*rows,strict=True))
        yield dict(model=tag,VDD=v,RUN=run,corners=len(rows),
                input_min_V=min(z[0]),input_max_V=max(z[0]),input_rel_V=max(z[8]),
                sense_min_V=min(z[1]),sense_max_V=max(z[1]),
                run_min_uA=min(z[2]),run_max_uA=max(z[2]),
                R831_min_uA=min(z[3]),R831_max_uA=max(z[3]),
                reverse_to_3V3_uA=max(z[4]),reverse_to_RUN_uA=max(z[5]),
                extra_clamp_uA=max(z[6]),instant_reverse_to_3V3_uA=max(z[7]),
                normal_range=min(z[0])>=0. and max(z[0])<=5.5,
                spare_to_2uA=2.-max(z[5]),
                previous_RUN_uA=50.-max(z[2]),previous_R831_uA=5.-max(z[3]),
                absolute=min(z[0])>-.30 and max(z[0])<6.)


def check(hot,leak):
    require(len(hot)==800 and len(leak)==528,'U1404 trials')
    used=[r for r in hot if r['input_only']]
    old=[r for r in hot if r['model']=='control247' and 26.46<=r['Cin_pF']<=52.54
         and (not r['rise'] or r['VDD']>=3.)]
    require(len(used)==len(old)==48 and all(0.<r['two_pole_us']<1.75 and
               r['min_overdrive_spare_mV']>79.5 and r['misses_1p75']==0
               and (r['rise'] or r['fall_budget_spare_us']>12.)
               and r['corner_count']==64 for r in used),'input pole timing')
    require(max(r['two_pole_us'] for r in used if not r['rise'])<1.690 and
            max(r['two_pole_us'] for r in used if r['rise'])<1.724 and
            sum(r['misses_1p75'] for r in old)==1358 and
            max(r['two_pole_us']for r in old)>2.836,'signed direct edge')
    require(any(q['no_crossing'] for q in hot) and
            any(r['model']=='issued' and r['VDD']==1.8 and r['rise'] and
                r['Cin_pF']==52.54 and r['misses_1p75'] for r in hot),'input stress')
    for r in leak:
        require(r['absolute'] and r['corners']==128,'IN abs max')
        if r['model']=='issued':
            # Source 800 uA is checked at the guaranteed 3.001 V output.
            # Retain the hypothetical stiff-5 V and no-rail controls.
            require(max(abs(r['R831_min_uA']),abs(r['R831_max_uA']))<7.455
                    and r['reverse_to_3V3_uA']<2.497 and r['reverse_to_RUN_uA']<3.087
                    and r['instant_reverse_to_3V3_uA']<3.274
                    and r['run_max_uA']<59.887,'filter exposure')
            if r['RUN']<=3.001:require(r['run_max_uA']<35.707,'RUN high burden')
            if r['VDD']>=1.6:require(r['normal_range'] and r['input_min_V']>.0104,
                                     'negative powered input')
    require(all(min(r[k]for r in leak if r['model']=='issued')<0.
                    for k in ('spare_to_2uA','previous_RUN_uA','previous_R831_uA')) and
            any(not q['normal_range'] for q in leak if q['model']=='issued' and q['VDD']==0.)
            and any(not q['normal_range'] for q in leak if q['model']=='weak' and q['VDD']==3.),
            'missing orphan controls')
    return used


def spice_cases(rows):
    # One uncoupled circuit per installed worst trajectory, integrated
    # concurrently. Feed the physical resistor and capacitor values to
    # ngspice rather than supplying fitted time constants to the solver.
    from tempfile import TemporaryDirectory
    import os,subprocess
    exe=os.environ.get('NGSPICE','ngspice')
    require('ngspice-39 :' in subprocess.check_output([exe,'-v'],text=True),'ngspice version')
    lines=['* U1404 two-node step verification']
    nodes=[]
    for i,r in enumerate(rows):
        a,b,x,y=(k+str(i) for k in ('a','b','x','y'))
        x0,y0=(0.,0.) if r['rise'] else (5.18,1.50)
        lines.extend([
            f"Va{i} {a} 0 {r['source_V']}",
            f"Vb{i} {b} 0 {r['rail_V']}",
            f"Ra{i} {a} {x} {r['R827_k']}k",
            f"Rb{i} {x} {y} {r['R829_k']}k",
            f"Rc{i} {y} 0 {r['R830_k']}k",
            f"Rd{i} {y} {b} {r['R831_k']}k",
            f"I{i} 0 {y} {r['injection_uA']}u",
            f"Cx{i} {x} 0 {r['wire_pF']}p IC={x0}",
            f"Cy{i} {y} 0 {r['Cin_pF']}p IC={y0}"])
        nodes.append('v('+y+')')
    lines.extend(['.options reltol=1e-8 abstol=1p vntol=1n',
             '.control','set numdgt=13','set wr_singlescale',
             'tran 1n 6u 0 1n uic','wrdata steps.txt '+' '.join(nodes),
             'quit','.endc','.end',''])
    with TemporaryDirectory() as tmp:
        path=Path(tmp)
        (path/'model.cir').write_text('\n'.join(lines))
        app=subprocess.run([exe,'-n','-b','model.cir'],cwd=path,capture_output=True,
                            text=True,timeout=25)
        require(app.returncode==0 and 'aborted' not in app.stdout+app.stderr,'filter solver')
        previous=None
        times=[None]*len(rows)
        with (path/'steps.txt').open()as f:
            for line in f:
                values=list(map(float,line.split()))
                require(len(values)==len(rows)+1,'step columns')
                if previous is not None:
                    for i,r in enumerate(rows):
                        old,new=previous[i+1],values[i+1]
                        target=.610 if r['rise'] else .3704
                        crossed=old<=target<=new if r['rise']else old>=target>=new
                        if crossed:
                            require(times[i] is None,'repeated crossing')
                            times[i]=1.e6*(previous[0]+(values[0]-previous[0])*(target-old)/(new-old))
                previous=values
        for r,t in zip(rows,times,strict=True):
            require(t is not None and abs(t-r['two_pole_us'])<.0001,'solver disagreement')
            yield dict(VDD=r['VDD'],rise=r['rise'],Cin_pF=r['Cin_pF'],corner=r['corner'],
                       exact_us=r['two_pole_us'],spice_us=t,error_ns=(t-r['two_pole_us'])*1000.)


def consume(name,rows,update):
    from tempfile import TemporaryDirectory
    path=HERE/('sensor-'+name+'-HOLD.csv')
    with TemporaryDirectory() as tmp:
        p=Path(tmp)/path.name
        write(p,rows)
        if update:path.write_bytes(p.read_bytes())
        require(path.read_bytes()==p.read_bytes(),'sensor '+name+' stale')


def evaluate(update=False,deep=False):
    require(KINDS[0]=='issued' and set(KINDS)==set(PARTS) and
            PARTS['issued']==(68.1,19.6,470.),'R829/R830/R831')
    hot=list(history())
    leak=list(exposure())
    selected=check(hot,leak)
    for table,key,bad in ((selected,'corner_count',65),(selected,'two_pole_us',20.),
                        (selected,'min_overdrive_spare_mV',-.1),(leak,'absolute',False),
                        (leak,'reverse_to_3V3_uA',2.5),(leak,'run_max_uA',38.1)):
        row=table[0]
        val=row[key]
        try:
            row[key]=bad
            check(hot,leak)
        except ValueError:
            pass
        else:
            raise ValueError('unrejected '+key)
        finally:
            row[key]=val
    consume('filter',hot,update)
    consume('reverse',leak,update)
    if update or deep:
        consume('charge',list(spice_cases(selected)),update)
    with (HERE/'sensor-charge-HOLD.csv').open() as f:
        cap=list(csv.DictReader(f))
    require(len(cap)==len(selected),'capacitor step count')
    for q,r in zip(selected,cap,strict=True):
        z=lambda k:float(r[k])
        require(z('corner')==q['corner'] and z('Cin_pF')==q['Cin_pF'] and z('VDD')==q['VDD']
                and r['rise']==str(q['rise']) and abs(z('exact_us')-q['two_pole_us'])<1.e-7
                and abs(z('error_ns'))<.10 and
                abs(1.e3*(z('spice_us')-z('exact_us'))-z('error_ns'))<.00002,'cross-check')
    print('RUN filter',len(selected),'installed groups,',sum(r['misses_1p75']for r in selected),
          'beyond former ideal-step target. Check full shutdown before acceptance.')


if __name__=='__main__':
    require(sys.argv[1:]in ([],['--write'],['--deep']),'command')
    evaluate('--write' in sys.argv,'--deep' in sys.argv)

"""Generate reducers for the routed charge and shutoff comparisons."""
from contextlib import nullcontext
import csv, lzma, hashlib, math
from itertools import groupby, product
from operator import itemgetter
from pathlib import Path
from overlay import (HERE,PORTS,EXTRA,plan,sim,ranked,assess,read,write,require,choice,network,seed)
import starts

ARCHIVE='events-HOLD.csv.xz'
PRODUCTS=['cases','slices','paths','events-witness','radial','movement',
          'launch','launch-witness','release','timing','profiles','bridges','ac']
TABLES=[key+'-HOLD.csv' for key in PRODUCTS]

def sha(f):
    with f.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def extended(raw):
    return {k:max(float(r[k])for r in raw)for k in EXTRA}

def reduce(dest,root=None,workers=1):
    table=[]
    slices=[]
    seeds=[]
    ports=[]
    w=None
    with (lzma.open(dest/ARCHIVE,'wt',newline='',preset=1) if root else
          lzma.open(HERE/ARCHIVE,'rt')) as fio:
        if root is None:
            samples=((name,list(rows)) for name,rows in groupby(csv.DictReader(fio),itemgetter('name')))
        else:
            samples=((s.name,read(root/str(i%workers)/s.name/'out.csv'))for i,s in enumerate(plan()))
        for i,(s,(name,raw))in enumerate(zip(plan(),samples,strict=True)):
            require(s.name==name and len(raw)==464,'trajectory membership')
            if root:
                base=root/str(i%workers)
                prefix=base/f'{s.width}-{s.foil}-{s.timing}-{s.amplitude}-rms'
                d=base/s.name/'0'
                if w is None:
                    w=csv.DictWriter(fio,fieldnames=list(raw[0]),lineterminator='\n')
                    w.writeheader()
                w.writerows(raw)
            else:
                prefix,d,_=sim.build(s,dest/'readback',False)
            seeds.append(dict(name=name,**seed(prefix,d)))
            opt=choice(s)
            z,c,r,l,a=network(opt,sim.input_tps.ports(prefix,s.foil),s)
            arm,tag,n=name.split('_')
            ports.append(dict(name=name,**vars(opt),**a,
                    **{key+'_'+k:v for key,vs in [('uF',c),('ohm',r),('uH',l)]
                       for k,v in zip(PORTS[:8],vs,strict=True)}))
            summary,parts=ranked('precision',s,raw)
            for row in [summary,*parts]:
                row.update(panel=arm,tag=tag,mask=5 if opt.arm=='paired' else 0)
            for rawrow in raw:
                require(rawrow['peak162_A']==rawrow['peak_C162_A'] and
                    rawrow['peak175_A']==rawrow['peak_C175_A'],'peak bridge')
            summary.update(extended(raw))
            table.append(summary)
            for item in parts:
                records=[r for r in raw if r['path']==item['path'] and float(r['C409_uF'])==item['C409_uF']]
                require(len(records)==item['samples']==(112 if item['path']=='installed' else 4),'schedule')
                item.update(extended(records))
                slices.append(item)
    for k,r in [('cases',table),('slices',slices),('events-witness',seeds),('paths',ports),
                ('radial',radial(slices)),('movement',movement(slices))]:
        write(dest/(k+'-HOLD.csv'),r)
    return table,slices

def radial(slices):
    prior={}
    for label,filename in [('feed','borders'),('rearm','slices')]:
        for a in read(HERE.parent/label/(filename+'-HOLD.csv')):
            if a['panel']!='precision' or a['path']!='installed':continue
            key=(a['name'].split('_')[1],int(round(float(a['R415_ohm'])*100.)),float(a['C409_uF']))
            prior.setdefault(key,[]).append((a,label))
    rows=[]
    for a in slices:
        if a['panel']!='base' or a['path']!='installed':continue
        key=a['tag'],int(round(a['R415_ohm']*100.)),a['C409_uF']
        for other,source in prior.get(key,[]):
            dif={k:a[k]-float(other[k]) for k in ('margin_mA','X_V','Y_V','local_V','peak415_A','shunt_A','corrected_A','rms162_A')}
            rows.append(dict(name=a['name'],prior=source,prior_name=other['name'],C409_uF=a['C409_uF'],**dif))
    return rows

def movement(data):
    lookup={(r['name'],r['path'],r['C409_uF']):r for r in data}
    rows=[]
    for dst in data:
        arm,tag,n=dst['name'].split('_')
        baselines={'old':(),'base':('old',),'solo':('old',),'pair':('base','solo'),'film':('solo',)}
        for ref in baselines.get(arm,('pair',)):
            base=lookup.get((f'{ref}_{tag}_{n}',dst['path'],dst['C409_uF']))
            if not base:continue
            rows.append(dict(a=base['name'],b=dst['name'],tag=tag,arm=arm,reference=ref,
                     R415_ohm=dst['R415_ohm'],C409_uF=dst['C409_uF'],path=dst['path'],
                     prior_mA=base['margin_mA'],new_mA=dst['margin_mA'],shift_mA=dst['margin_mA']-base['margin_mA'],
                     **{k:dst[k]-base[k] for k in ['X_V','Y_V','local_V','peak415_A','peak151_A',
                        'peak175_A','peak162_A','rms162_A','raw_A','corrected_A','shunt_A','current_miss','rail_miss']}))
    return rows

def startup_timing():
    # The 930 ms preparation gate is independent of the 3 s oil result.
    wait=10.03426051+10+4.46642144*31.41125+1.+.006+560.+.5
    base=150.+wait+14.78+5.+28.010+.020+10.
    factor=1.10+.02*.811
    for n in [10.,10.33,10.47,11.,12.,10.2,10.1]:
        if n in [10.1,10.2]:
            nominal=10.
            lo,hi=20.-n,n
            kind='narrow hypothesis'
        else:
            nominal=n
            lo,hi=starts.timing(n,False),starts.timing(n,True)
            kind='installed' if n==10 else 'additional' if n<11 else 'replace'
        delta=(round(hi,7)-10.6)*factor
        yield dict(mode=kind,nominal_nF=nominal,lower_nF=lo,upper_nF=hi,inside_9p4_to_10p6=round(lo,7)>=9.4 and round(hi,7)<=10.6,
             linear_min_ms=lo*.790/3,press_scaled_ms=1.5*lo/9.4,cold_SS_ms=factor*hi,
             u151_14_78_remain_ms=14.78-factor*hi,extra_ms=delta,ready_ms=base+delta,spare_930_ms=930.-base-delta)

def cascade(index,d,r,a):
    sequence=read(d/'transitions-HOLD.csv')
    data=read(d/'runs-HOLD.csv')
    info,=data
    require(info['termination']=='completed','terminated early')
    timer=[]
    lag=[]
    sense=core=None
    runTimes=[]
    for event in sequence:
        t=float(event['us']); edge=event['event'];up=event['state']=='1'
        if edge=='RUN' and up:runTimes.append(t)
        if edge=='CORE':core=t if up else None
        if edge=='OIL_ARM':
            require(float(event['3V3_V'])>=3.19395124,'trigger duty')
            sense=t
        if edge=='OIL':
            require(core is not None and sense is not None and float(event['3V3_V'])>=3.11605,'timer eligibility')
            timer.append(t-sense)
            lag.append(t-core)
            sense=None
    require(timer and len(runTimes)==len(lag),'recovery count')
    expected=float((d/'charge').read_text().split()[-1])
    require(expected in (12000.,28000.) and min(timer)>=expected-1e-5 and max(timer)<=expected+1./a.fp+1.e-5,'timer error')
    tps=(d/'tps').read_text().split()
    rate=float(tps[2])*float(tps[0])/float(tps[1])
    return dict(index=index,style=a.style,cap3_uF=a.C,attempts=a.attempts,dip_V=a.dip,
           R415_ohm=a.r/100,source=a.arm,tag=a.loss,SS_nF=float(tps[0]),SS_uA=float(tps[1]),
           linear_ms=rate,fold1=float(tps[6]),fold2=float(tps[7]),nominal_rate_V_ms=3.46/rate,
           rises=len(timer),expected_us=expected,timer_min_us=min(timer),timer_max_us=max(timer),
           after_core_us=min(lag),latest_after_core_us=max(lag),CPU_rises=sum(x['event']=='CPU' and x['state']=='1' for x in sequence),
           **{k:info[k]for k in ('Three_at_RUN_return_V','max_shutdown3V3_V','return_valid_us','return_fault_us',
                               'disables','reset_count','pre_CORE_violations','reverse152_A','Y_peak_V',
                               'RUN_ms','traffic_after_return_ms')})

def collect_start(dest,startroot=None):
    path=dest/'launch-HOLD.csv'
    if startroot is None:
        launches=read(HERE/path.name)
        releases=read(HERE/'release-HOLD.csv')
    else:
        launches=[]
        releases=[]
    seeds=[]
    for i,a in enumerate(starts.jobs()):
        if startroot is None:
            prefix,d,q=starts.stage(dest/'start',i,a,False)
            row=launches[i]; release=releases[i]
        else:
            base=startroot(i) if callable(startroot) else startroot
            s,prefix,_=starts.setup(base,a,False)
            d=base/str(i)/'0'
            row,=read(d.parent/'launch.csv')
            release=cascade(i,d,row,a)
            releases.append(release)
            launches.append(row)
        require(i==int(row['index'])==int(release['index']),'launch identity')
        for k,v in vars(a).items():
            text=row['setup_'+k]
            require(text==str(v) if isinstance(v,(str,bool)) else math.isclose(float(text),float(v),rel_tol=1.e-8),
                   'setup field '+k)
        seeds.append(dict(index=i,**seed(prefix,d),after_sha256=sha(d/'after')))
    require(len(seeds)==len(launches)==len(releases),'launch count')
    write(path,launches)
    write(dest/'launch-witness-HOLD.csv',seeds)
    write(dest/'release-HOLD.csv',releases)
    write(dest/'timing-HOLD.csv',list(startup_timing()))
    profiles=[]
    for a,r in zip(launches,releases,strict=True):
        n=lambda k:float(a[k])
        margin=930.-1000.*max(n('inclusive128_A'),n('corrected_A'))
        peak=930.-1000.*max(n('beforeShunt'),n('startload_A'))
        require(abs(margin-n('loaded_spare_mA'))<7.e-6 and abs(peak-n('start_spare_mA'))<8.e-6,'launch ledger')
        returned=int(r['reset_count'])
        conditional=(a['conditional']=='True' and margin>=0 and peak>=0 and
             n('gps15_V')>=4.62 and n('GPS_fill_min')>=2.72 and n('startRail_V')>0.
             and n('Y_enable_floor')>=4.67 and n('Y_enable_ceiling')<=5.10 and
             n('startup_Y')>=4.58 and n('startCeiling')<=5.10 and n('serviceFloor')>=4.70 and
             (not returned or max(float(r['max_shutdown3V3_V']),float(r['Three_at_RUN_return_V']))<=.10))
        profiles.append(dict(index=a['index'],style=a['setup_style'],arm=a['setup_arm'],tag=a['setup_loss'],cap=a['setup_C'],
                     damped=a['setup_r'],source_V=a['setup_line'],secondary_kHz=a['setup_f'],primary_MHz=a['setup_fp'],
                     time_ms=r['linear_ms'],actual_ms=n('doneAge')*.001,
                     start_spare_mA=peak,all_spare_mA=margin,socket_spare_mA=930.-n('sd_peak_mA'),
                     startup_Y=n('startup_Y'),startBand_mV=n('startRail_V')*1e3,
                     active_Y=n('activeFloor'),service_Y=n('serviceFloor'),all_active=n('activeFloor')>=4.70,GPS_after=n('gps15_V'),GPS_min=n('GPS_fill_min'),
                     branch_A=n('peak_U1401_A'),residual=r['max_shutdown3V3_V'],firmware=a['setup_fw'],
                     original=a['conditional'],supplement=conditional))
    write(dest/'profiles-HOLD.csv',profiles)
    return profiles

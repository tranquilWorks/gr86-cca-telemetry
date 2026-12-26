#!/usr/bin/env python3
"""D-layout measurements and population sensitivities at the U801 feed."""
from __future__ import annotations

import argparse
import csv
import io
import math
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from importlib.util import module_from_spec,spec_from_file_location
from itertools import combinations_with_replacement,permutations,product
from pathlib import Path
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
D=HERE.parent/'d-mesh'
spec=spec_from_file_location('direct_D',D/'verify.py')
plate=module_from_spec(spec)
spec.loader.exec_module(plate)
v=plate.solver
CHECK=v.CHECK
near=v.near
N=18
SOCKET=(4,16)
LOCAL=(0,5,6,7,8,9,10,11,17)
HOST=(1,2,3,12,13,14,15)
Z=28+3*N+2*N*N+2+8*N+5
FLEX='C1210X106J3RACAUTO'
PREFIX=('plus244','plus50','minus244','minus50')
SUB=('episodes','first_us','last_us','occupied_us','longest_us')
FIELDS=('samples max_dt_us max_mV min_mV max_mA min_mA host_at_gap_V card_at_gap_V '
        'at_gap_mA at_peak_mV near10_us near10_uC final_uC integral_uC').split()+[
        k+'_'+q for k,q in product(PREFIX,SUB)]
SHUNT=183.67


def read(file):
    with Path(file).open()as f:return list(csv.DictReader(f))


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def encoded(rows):
    buf=io.StringIO()
    out=csv.writer(buf,lineterminator='\n')
    fields=tuple(rows[0])
    out.writerow((*fields,'status'))
    for r in rows:
        CHECK(tuple(r)==fields and 'status'not in fields,'columns')
        out.writerow([*(format(x,'.12g') if isinstance(x,float)else x for x in r.values()),'HOLD'])
    return buf.getvalue().encode()


def emit(name,rows):
    path=HERE/(name+'-HOLD.csv')
    content=encoded(list(rows))
    CHECK(path.read_bytes()==content,name+' replay')
    print(name,len(rows),digest(path)[:16],flush=True)


def instrument(c):
    src=c.connected_source()
    def insert(old,new):
        nonlocal src
        CHECK(src.count(old)==1,'feeder anchor '+old)
        src=src.replace(old,new)
    start='        array<Peak,4> stages{};'
    insert(start,start+'\n'+(HERE/'timing.inc').read_text())
    insert('                    if(rel1>=-edge && rel0<=50.)counts(stages[2]);',
           (HERE/'current.inc').read_text())
    end='            stages[i].emit(out);\n        }'
    insert(end,end+'\n        telemetry.emit(out);')
    return src


def inputs(data):
    import card_history as c
    CHECK(c.p.r.N==N and c.p.r.UP==LOCAL and c.p.r.DOWN==HOST and c.p.r.SW==SOCKET,
          'physical electrodes')
    f=c.opening_commands(data)
    physical=list(f(data,False))+list(f(data,True))
    original=physical+list(c.charge_variants(physical))
    names={s.split()[0]:s for s in original}
    records={r['id']:r for r in read(D/'feed-HOLD.csv')if r['phase']=='host-fall'}
    CHECK(len(names)==len(records)==60,'complete D set')
    for k,s in names.items():
        CHECK(sha256(s.encode()).hexdigest()==records[k]['stimulus'],'load history '+k)
    return names


def transfer(arg):
    import feed
    exe,cmd,meta=arg
    with TemporaryDirectory(dir=exe.parent)as tmp:
        wd=Path(tmp)
        (wd/'commands').write_text(cmd+'\n')
        subprocess.run([exe,'commands','result'],cwd=wd,check=True,timeout=180)
        traces=list(csv.reader((wd/'result').read_text().splitlines()))
    CHECK(len(traces)==5,'four intervals and signed crossings')
    row=dict(zip(feed.FIELDS,traces[2],strict=True))
    CHECK(row['band']=='2'and row['id']==cmd.split()[0],'host release')
    values=dict(zip(FIELDS,map(float,traces[4]),strict=True))
    t=cmd.split()
    cap=[float(z)for z in t[28:28+N]]
    total=lambda group:sum(cap[i]for i in group)
    rise=1000.*float(t[15])
    d=dict(id=t[0],input_sha=sha256(cmd.encode()).hexdigest(),
           local_uF=total(LOCAL),host_uF=total(HOST),card_uF=total(SOCKET),
           slew_ns=rise,step_ns=1000.*float(t[17]),phase=float(t[16]),
           peak_at_us=float(row['max_at_us']),gap_at_us=float(row['gap_at_us']),
           minimum_at_us=float(row['min_at_us']),
           limit_margin_mA=244.-max(float(row['max_feed_mA']),-float(row['min_feed_mA'])),
           drop_margin_mV=50.-float(row['gap_mV']),
           charge_rate_mV_us=(values['max_mA']-SHUNT)/total(SOCKET))
    return meta|d|values


def data_rows(cmds,jobs):
    import card_history as c
    with TemporaryDirectory() as tmp,ProcessPoolExecutor(jobs)as pool:
        exe=c.m.s.build(tmp,instrument(c))
        for i,row in enumerate(pool.map(transfer,((exe,x,m)for m,x in cmds))):
            if not i%40:
                print('D pulses',i,row['id'],row['max_mA'],flush=True)
            yield row


def witnesses(data):
    for name,cmd in inputs(data).items():
        yield dict(scene=name.split('_',1)[1]),cmd


# The small devices parallel to these locations stay in place.
CADD=(.03468,2.21952,0.,0.,.03468)+(0.,)*13
NAMES=('C155','C201','C204','C801','C803','C156','C157','C179','C180','C181',
       'C182','C183','C213','C214','C215','C216','C817','C185')


def start(data):
    import card_history as c
    CHECK(tuple(c.p.r.CAP)==NAMES,'terminal order')
    t=inputs(data)['V11960_loss'].split()
    CHECK(len(t)==1601 and t[15:18]==['0.09','0.05','0.01'],'D-initial pulse')
    for i in range(N):
        part=v.c.OUTER if i==15 else v.c.EXTRA if i in (3,17)else v.c.PART
        nominal={v.c.PART:v.cfg.RATED[0],v.c.EXTRA:v.cfg.RATED[1],v.c.OUTER:v.cfg.RATED[-1]}
        near(t[28+i],nominal[part]+CADD[i],1.e-8)
        near(t[Z+i],.0005*float(data[part,-40,3.5,560000]['ESR_mOhm']),1.e-10)
        near(t[Z+N+i],.001*(v.c.IND[part]+2.25),1.e-10)
    return t


def branch(data):
    t=start(data)
    chosen=inputs(data)
    fitted=sum(float(t[28+i])for i in SOCKET)
    c216min=38.-sum(float(t[28+i])for i in HOST if i!=15)
    names=('V11960_loss','V11960_minimum','V11965_rapid')
    for root in names:
        original=chosen[root].split()
        for goal in (8.,8.16,9.,9.25,9.5,9.75,10.,11.,12.,fitted,15.682523886,31.668,34.788,54.632):
            u=original.copy()
            if goal==fitted:
                u[32],u[44]=t[32],t[44]
            else:
                farm=goal/2. if goal<=12. else float(t[44])
                u[32]=str(goal-farm)
                u[44]=str(farm)
            yield dict(family='charge',ref=NAMES[4],C216_uF=float(t[43]),admissible=12.<=goal<=34.788),' '.join(u)
        for step in (.005,.0025):
            u=original.copy()
            u[17]=str(step)
            u[32],u[44]=t[32],t[44]
            yield dict(family='spacing',ref='all',C216_uF=float(t[43]),admissible=True),' '.join(u)
    for target in (.3,1.,c216min,1.35,float(t[43]),1.5,1.75,2.,2.2,2.5,3.,3.432,4.,5.,10.,20.,30.,50.,100.):
        # Only differential C216 changes. The series loss and lead remain fixed.
        u=t.copy()
        u[43]=str(target)
        if target<1.1: u[17]="0.0025"
        yield dict(family='C216',ref='C216',C216_uF=target,admissible=c216min<=target<=3.432),' '.join(u)


def seats(data):
    t=start(data)
    for bolt,(trim,small)in product(LOCAL,permutations(HOST,2)):
        u=t.copy()
        for i in (*LOCAL,*HOST):
            to=17 if i==bolt else 3 if i==trim else 15 if i==small else 2
            if t[Z+i]==t[Z+to]:
                continue
            u[28+i]=str(float(t[28+to])+CADD[i])
            u[Z+i]=t[Z+to]
            u[Z+N+i]=t[Z+N+to]
        yield dict(four_local=NAMES[bolt],four_remote=NAMES[trim],two_remote=NAMES[small],
                   same_lands=small==15),' '.join(u)



def values(data):
    import b_model
    combined=data|b_model.report()
    c=v.c
    items={'TEN':(c.PART,10.,.95,c.AGE),'FLEX':(FLEX,10.,.95,c.AGE),
           'D47':(c.EXTRA,4.7,.95,c.TRIM_AGE),'B33':(b_model.ALT,3.3,.90,c.TRIM_AGE),
           'D22':(c.OUTER,2.2,.90,c.TRIM_AGE)}
    output={'empty':(0.,0.)}
    for key,(part,nominal,tolerance,age)in items.items():
        value=c.prior.independent(combined,part,age,tolerance,True)
        output[key]=(nominal,value)
    return output


def bounds(data):
    # Evaluate every part-count vector once per bank. Spatial comparisons follow separately.
    parts=values(data)
    for tag,slots,minimum in (('local',LOCAL,53.),('remote',HOST,38.),('switched',SOCKET,12.)):
        for group in combinations_with_replacement(parts,len(slots)):
            nominal=sum(parts[p][0]for p in group)
            lower=sum(parts[p][1]for p in group)+sum(CADD[i]for i in slots)
            yield dict(group=tag,**{k:group.count(k)for k in parts},nominal_uF=nominal,
                       low_uF=lower,spare_uF=lower-minimum,passes_floor=lower>=minimum)


def size_groups(data):
    choices={k:[]for k in ('local','remote','switched')}
    for row in bounds(data):
        if row['passes_floor']:
            choices[row['group']].append(row)
    return choices


def roster(data):
    choices=size_groups(data)
    keys=values(data)
    def counts(row):
        return '+'.join(str(row[k])+'*'+k for k in keys if row[k])
    for a,b,d in product(*choices.values()):
        high=1.56*(a['nominal_uF']+b['nominal_uF'])+11.872+1.608
        sw=1.56*d['nominal_uF']+.468
        if high<=235. and sw<=34.788:
            yield dict(local=counts(a),remote=counts(b),socket=counts(d),
                       local_min_uF=a['low_uF'],remote_min_uF=b['low_uF'],socket_min_uF=d['low_uF'],
                       direct_max_uF=high,socket_max_uF=sw)


def flex(data):
    t=start(data)
    options=values(data)
    value=options['FLEX'][1]
    base=options['TEN'][1]
    resistance=float(data[FLEX,-40,3.5,560000]['ESR_mOhm'])*.0005
    inductance=(.70+2.25)*.001
    # Up to one compliant swap in the local bank, none in the remote bank.
    # Inspect a single remote substitution at each site even though it misses the floor.
    for here,on in product((None,*LOCAL[:-1],1,2,12,13,14),((),(4,),(16,),SOCKET)):
        if here in HOST and on:
            continue
        u=t.copy()
        for i in ((here,) if here is not None else ())+on:
            near(t[28+i],base+CADD[i],1.e-9)
            u[28+i]=str(value+CADD[i])
            u[Z+i]=str(resistance)
            u[Z+i+N]=str(inductance)
        yield dict(flex=NAMES[here]if here is not None else'none',flex_socket='+'.join(
            NAMES[i]for i in on)or'none',accepted_storage=here not in HOST),' '.join(u)



def fixture(data):
    # Cross edge duration independently of command amplitude and socket loading.
    # The original near and far files sampled two distinct paired corners.
    profiles=inputs(data)
    roots=sorted({name.split('_')[0]for name in profiles})
    CHECK(len(roots)==4,'host profiles')
    for src,grade,us,amp,target in product(roots,('near','loss'),(.09,.10,.11),(.99,1.01),(8.,8.16)):
        t=profiles[src+'_'+grade].split()
        t[15]=str(us)
        t[32]=t[44]=str(target/2.)
        for i,base in ((1,.23),(2,.22793)):
            near(t[28+2*N+i],base*1.01)
            t[28+2*N+i]=str(base*amp)
        yield dict(package='base'if grade=='near'else'cross',amplitude=amp),' '.join(t)
    for root in ('V11960','V11965'):
        for dt,target in product((.005,.0025),(8.,8.16)):
            t=profiles[root+'_loss'].split()
            t[17]=str(dt)
            t[32]=t[44]=str(target/2.)
            yield dict(package='cross',amplitude=1.01),' '.join(t)



def limits(data):
    # Threshold sampling only, never fit a part by the swept differential value.
    t=start(data)
    for value in (4.056,12.,14.,14.5,14.65,14.75,14.85,15.,15.1,16.,22.,23.,23.8,23.9,
                  24.,24.1,24.2,24.3,24.4,24.5,25.):
        u=t.copy()
        u[43]=str(value)
        yield dict(measure='C216',effective_uF=value),' '.join(u)
    for value in (8.01,8.02,8.03,8.04,8.05,9.40,9.41,9.42,9.43,9.44,9.45,9.46,9.47,9.48,9.49):
        u=t.copy()
        u[32]=u[44]=str(value/2.)
        yield dict(measure='socket',effective_uF=value),' '.join(u)



DECK={'witnesses':(witnesses,60),'branch':(branch,67),'seats':(seats,378),
      'fixture':(fixture,104),'flex':(flex,41),'limits':(limits,36)}


def compare(table):
    for label in ('b','c','d'):
        result=subprocess.run([os.environ.get('CAM')or sys.executable,'-B',str(HERE/'siblings.py'),label,
                                 '--table',str(table)],check=True,stdout=subprocess.PIPE,text=True)
        yield from csv.DictReader(result.stdout.splitlines())


def compare_audit():
    rows=read(HERE/'siblings-HOLD.csv')
    CHECK(len(rows)==48,'three linked geometries')
    for name in ('b','c','d'):
        root=HERE.parent/(name+'-mesh')
        marks=read(root/'record-HOLD.csv')
        board,=[x['sha256']for x in marks if x['role']=='geometry']
        # The D manifest already validates the common solver. Bind the
        # population, original feed and every sibling matrix to its record too.
        for mark in marks:
            if mark['role'] not in ('configuration','output'):
                continue
            key=Path(mark['file'])
            CHECK(key.parent==Path('experiments')/root.name and mark['status']=='HOLD'
                  and digest(root/key.name)==mark['sha256'],'sibling evidence '+str(key))
        reference={x['id']:x for x in read(root/'feed-HOLD.csv')if x['phase']=='host-fall'}
        group=[r for r in rows if r["family"]==name]
        CHECK(len(group)==len({(r['id'],r['uF'])for r in group})==16,'individual pairs')
        for t in group:
            CHECK(t['board']==board and t['status']=='HOLD','matched geometry')
            near(t['margin_mV'],50.-float(t['drop_mV']))
            near(t['margin_mA'],244.-float(t['peak_mA']))
            CHECK(float(t['margin_mA'])>0.,'fixture current')
            if t['id'].endswith('_near') and float(t['uF'])==8.:
                matched=reference[t['id'].split('_')[0]+'_rapid']
                CHECK(matched['stimulus']!=t['stimulus'],'distinct probe identifier')
                near(t['peak_mA'],float(matched['max_feed_mA']))
                near(t['drop_mV'],float(matched['gap_mV']))
        CHECK(max(float(t['drop_mV'])for t in group if float(t['uF'])==8.)<50.,
              '8 uF fixture')
        CHECK(max(float(t['drop_mV'])for t in group if float(t['uF'])==8.16)>50.,
              '8.16 uF pressured release')


def provenance(table):
    for source,root,entries in (
            ('instrument',HERE,('verify.py','timing.inc','current.inc','siblings.py')),
            ('authority',D,('record-HOLD.csv','feed-HOLD.csv')),
            ('alternatives',HERE.parent,('b-mesh/record-HOLD.csv','c-mesh/record-HOLD.csv')),
            ('models',table,('b_model.py','b-model-HOLD.csv','b-spice-HOLD.csv')),
            ('response',HERE,tuple(n+'-HOLD.csv'for n in ('bounds','roster','siblings',*DECK)))):
        for entry in entries:
            yield dict(role=source,name=entry,sha256=digest(root/entry))


def audit(item,rows):
    for r in rows:
        CHECK(r['status']=='HOLD','review requirement')
        number=lambda k:float(r[k])
        CHECK(all(math.isfinite(number(k))for k in FIELDS),'finite projections')
        CHECK(0.<number('min_mA')<=number('max_mA')<500. and
              0.<number('min_mV')<=number('max_mV')<100.,'signed endpoints')
        near(number('limit_margin_mA'),244.-number('max_mA'))
        near(number('drop_margin_mV'),50.-number('max_mV'))
        near(number('max_mV'),1000.*(number('host_at_gap_V')-number('card_at_gap_V')))
        near(number('charge_rate_mV_us')*number('card_uF'),number('max_mA')-SHUNT)
        near(number('final_uC'),number('integral_uC'),1.e-6)
        CHECK(number('step_ns')>=1000.*number('max_dt_us')-1.e-6 and
              number('samples')>=5000 and 9.98<number('near10_us')<=10.,'sampling interval')
        for label,excess in zip(PREFIX,(number('max_mA')-244.,number('max_mV')-50.,
                                      -number('min_mA')-244.,-number('min_mV')-50.),strict=True):
            n,start_t,end_t,width,longest=(number(label+'_'+s)for s in SUB)
            CHECK((n>0)==(excess>0.) and n.is_integer(),'crossing count')
            CHECK(0<=longest<=width+1.e-7 and width<=end_t-start_t+1.e-7,'interval length')
            if n==1:
                near(width,end_t-start_t)
                near(width,longest)
            if not n:
                CHECK(start_t==end_t==width==longest==0.,'absent interval')
    if item=='witnesses':
        raw=[r for r in read(D/'feed-HOLD.csv')if r['phase']=='host-fall']
        reference={r['id']:r for r in raw}
        CHECK(set(reference)=={r['id']for r in rows}and len(raw)==len(rows),'D identity')
        for r in rows:
            old=reference[r['id']]
            CHECK(old['stimulus']==r['input_sha'],'D forcing')
            for measured,saved in (('peak_at_us','max_at_us'),('gap_at_us','gap_at_us'),
                                   ('minimum_at_us','min_at_us'),('max_mA','max_feed_mA'),
                                   ('min_mA','min_feed_mA'),('max_mV','gap_mV'),('card_uF','socket_uF')):
                near(r[measured],float(old[saved]))
        take,=[r for r in rows if r['id']=='V11960_loss']
        for key,expected in zip(('max_mA','peak_at_us','max_mV','gap_at_us','plus244_occupied_us',
                      'plus50_occupied_us'),(255.436181,4.358246,53.654413,4.308246,6.516662,8.402981),strict=True):
            near(take[key],expected,2.e-6)
    elif item=='seats':
        assignments={(r['four_local'],r['four_remote'],r['two_remote']) for r in rows}
        CHECK(len(assignments)==378 and sum(r['same_lands']=='True'for r in rows)==54,'placement scan')
        CHECK(max(float(r['limit_margin_mA'])for r in rows)<0 and
              max(float(r['drop_margin_mV'])for r in rows)<0,'retain D placement misses')
        for r in rows:
            near(r['local_uF'],53.287713)
            near(r['host_uF'],38.069387)
            near(r['card_uF'],12.562524)
    elif item=='branch':
        target=[r for r in rows if r['family']=='C216' and r['admissible']=='True']
        CHECK(target and max(float(r['limit_margin_mA'])for r in target)<-9.,'C216 failures')
        matched=[r for r in rows if r['family']=='spacing' and r['id']=='V11960_loss']
        CHECK(len(matched)==2,'refinement')
        for r in matched:
            near(r['max_mA'],255.436181,.0001)
            near(r['max_mV'],53.654413,.0001)
    elif item=='fixture':
        fine=[r for r in rows if r['id']=='V11960_loss' and float(r['step_ns'])<10.]
        CHECK(len(fine)==4,'paired step trials')
        for r in fine:
            near(r['max_mV'],49.976178 if r['card_uF']=='8'else 50.129399,.0004)
    elif item=='flex':
        compliant=[r for r in rows if r['accepted_storage']=='True']
        CHECK(len(compliant)==36 and all(float(r['limit_margin_mA'])<0 and
              float(r['drop_margin_mV'])<0 for r in compliant),'flex pressure')
        CHECK(all((float(r['host_uF'])>=38.)==(r in compliant)for r in rows),'host budget')
    elif item=='limits':
        apparent,=[r for r in rows if r['measure']=='C216'and r['effective_uF']=='4.056']
        CHECK(float(apparent['limit_margin_mA'])<0. and float(apparent['drop_margin_mV'])<0.,
              'charge-limited pressure')


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--table',type=Path,default=HERE.parent)
    cli.add_argument('--full',action='store_true',help='recompute every signed host-fall trace')
    cli.add_argument('--jobs',type=int,choices=(1,2,3),default=1)
    args=cli.parse_args()
    if not __debug__:
        cli.error('enable assertions')
    if hasattr(os,'nice'):
        os.nice(max(0,5-os.nice(0)))
    table=args.table.resolve()
    v.receipt(table)
    emit('provenance',list(provenance(table)))
    data=v.c.load(table)
    plans=list(bounds(data))
    CHECK(len(plans)==2815,'candidate counts')
    emit('bounds',plans)
    allowed=list(roster(data))
    CHECK(len(allowed)==6 and all(t['remote']=='5*TEN+1*D47+1*D22'for t in allowed),
          'population allowance')
    emit('roster',allowed)
    for name,(logic,size)in DECK.items():
        rows=read(HERE/(name+'-HOLD.csv'))
        CHECK(len(rows)==size,'deck count '+name)
        audit(name,rows)
    compare_audit()
    if args.full:
        emit('siblings',list(compare(table)))
        for name,(logic,_)in DECK.items():
            emit(name,list(data_rows(logic(data),args.jobs)))
        emit('provenance',list(provenance(table)))
    print('Signed D host-fall and part-count pressure verified. HOLD')


if __name__=='__main__':
    main()


#!/usr/bin/env python3
"""Mixed bank discharge path replay. Commission only against real rail traces."""
import argparse
import ast
import csv
from hashlib import sha256
from itertools import product
from math import sqrt,exp,log
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import meshing as h

DESIGN=h.E/'design'
CONTROL=h.E/'checks/si/bleed-copper-HOLD.csv'
SOURCE='9eaf549f2c47e8a86fdb95fa7b46e78f0a53d96904828ddef5a651739b7aa64c'
PLATE=('bleed-matrix','bleed-paths','bleed-distributed')
ADDED=('C158','C180','C181','C182','C183')
SPLIT=('C812','C817')


def read(name):
    file=h.HERE/(name+'-HOLD.csv')
    with file.open() as f:
        rows=list(csv.DictReader(f))
    h.check(rows and all(a['status']=='HOLD' and None not in a for a in rows),name)
    return rows


def design_solver():
    # Use exactly the three numerical functions. Exclude the release-only
    # CAD authority and its output destinations from the disposable solve.
    import rail_mesh as rm
    import numpy as np
    import shapely as sh
    path=DESIGN/'discharge.py'
    src=path.read_bytes()
    h.check(__debug__ and sha256(src).hexdigest()==SOURCE,'discharge authority')
    funcs=('cases','matrix','bounds')
    tree=ast.parse(src,filename=str(path))
    tree.body=[f for f in tree.body if isinstance(f,ast.FunctionDef) and f.name in funcs]
    h.check(tuple(f.name for f in tree.body)==funcs,'issued numerical functions')
    ns=dict(mesh=rm.mesh,solve=rm.solve,np=np,sh=sh)
    exec(compile(tree,str(path),'exec'),ns)
    return tuple(ns[n] for n in funcs)


def cases():
    originals,_,_=design_solver()
    yield from originals()
    def contacts(ref,side):
        return ' '.join(f'{r}.{side}' for r in ref)
    for dx,off in ((.05,0.),(.04,.37)):
        yield 'added','3V3_SOURCE','R153.1','R165.1 R184.1 '+contacts(ADDED,1),dx,off,None
        yield 'out','SD_3V3','U801.6',contacts(SPLIT,1),dx,off,None
        yield 'earth','GND','U801.2',contacts(SPLIT,2),dx,off,(71,43,93,77)
    for dx,off in ((.115,0.),(.10,.37)):
        yield 'back','GND','Q152.2',contacts(ADDED,2),dx,off,(13,8,94,76)


def generate(job):
    board,work,item=job
    _,solve,_=design_solver()
    return solve(work,h.authority(board),item)


def matrix(board,jobs):
    from concurrent.futures import ProcessPoolExecutor
    with TemporaryDirectory() as folder,ProcessPoolExecutor(jobs) as pool:
        exe=Path(folder)/'foil'
        subprocess.run(['g++','-std=c++17','-O3','-ffp-contract=off','-Wall','-Wextra','-Werror',
                        DESIGN/'foil.cpp','-o',exe],check=True)
        args=[(board,exe,x) for x in cases()]
        for rows in pool.map(generate,args):
            yield from rows


def summarize(rows):
    # Include the larger of two results plus the whole mesh difference.
    def R(group,x,y):
        hits=[float(d['mOhm']) for d in rows if d['group']==group and {x,y}=={d['start'],d['end']}]
        h.check(len(hits)==2 and min(hits)>0.,(group,x,y,hits))
        return 2.*max(hits)-min(hits)
    with CONTROL.open() as f:
        fitted={(r['path'],r['via']):float(r['total_mOhm']) for r in csv.DictReader(f)}
    def add(path,via,plus,back,limit,style='two grids'):
        old=fitted.pop((path,via),'')
        total=plus+back
        return dict(path=path,via=via,scope=style,positive_mOhm=plus,return_mOhm=back,
                   total_mOhm=total,allocation_mOhm=limit,spare_mOhm=limit-total,
                   prior_256_mOhm=old,change_uOhm=(total-old)*1000 if old!='' else '',
                   plus10_spare_mOhm=limit-1.10*total)
    for r in ('R165','R184'):
        D=R('drain',r+'.2','Q152.3')
        for cap in ('C155','C156','C157','C179',*ADDED):
            src,ret=('added','back') if cap in ADDED else ('source','return')
            yield add('local '+cap,r,D+R(src,r+'.1',cap+'.1'),R(ret,'Q152.2',cap+'.2'),122.)
        yield add('up to R153',r,D+R('source',r+'.1','R153.1'),R('return','Q152.2','U801.2'),122.)
    yield add('logic','R177 to U801',R('logic','R177.2','U801.1'),0.,44.)
    yield add('link','R153 to R177',R('series','R153.2','R177.1'),0.,1.)
    for z in ('J801','C803','C804',*SPLIT):
        pair=('out','earth') if z in SPLIT else ('card','socket')
        p,q=('J801.4','J801.6') if z=='J801' else (z+'.1',z+'.2')
        yield add('socket' if z=='J801' else 'card bank',p,
                  R(pair[0],'U801.6',p),R(pair[1],'U801.2',q),20.)
    h.check(not fitted,'unmatched issued discharge control')
    # Remote feed paths use the matching hot mixed geometry matrices.
    # Split the return at U801.2, charging Q152 to U801.2 only once above.
    def table(label):
        return {(a['port1'],a['port2']):float(a['mOhm']) for a in read('matrix-'+label)}
    load,coarse,neg=map(table,('load','diag','ground'))
    for c in h.REMOTE:
        a,b=c+'.1',c+'.2'
        first=load[a,a]
        second=coarse.get((a,a),first)
        link=max(first,second)+abs(second-first)
        g=neg[b,b]+neg['U801.2','U801.2']-2.*neg[b,'U801.2']
        h.check(g>0.,'remote return')
        yield add('remote',c,link,g,44.,'.05/.08, .10 GND' if (a,a) in coarse else '.05, .10 GND')


def validate_original(raw):
    _,_,bounds=design_solver()
    pairs={(d['path'],d['via']):d for d in summarize(raw)}
    stock=bounds([d for d in raw if d['group'] in
                   {'source','series','drain','card','logic','return','socket'}])
    for q in stock:
        check=pairs[q['path'],q['via']]
        for k in ('positive_mOhm','return_mOhm','spare_mOhm'):
            h.check(abs(q[k]-check[k])<1.e-9,'path formula')
    h.check(len(stock)==15,'published subset')


def envelope(c0,c1,c2,limits,extra=0.,delay=295.,scale=1.,inject=1.4905,spur=0.):
    # Units Ω, µF, µs, V, mA. Each resistance is a diagonal upper
    # limit on a complete driving-point loop, including both foils.
    q,a,b=limits
    home=.5*4.7*1.08+.750+q*.001
    remote=home+.146+a*.001
    outlet=remote+.207+b*.001
    r0,r1,r2=home+.001*extra,remote+.001*extra,outlet+.001*extra
    # C812 bypasses U806 after a long branch. Keep that leg separate
    # from the main socket path for the charge-weighted sensitivity.
    h.check(0.<=spur<=c2,'switched bypass')
    hi=max(r2,r2+.001*(200.-b)) if spur>0. else r2
    tau=c0*r0+c1*r1+(c2-spur)*r2+spur*hi
    left=4200.-delay
    h.check(left>tau and r0<r1<r2,'time bound')
    # See BLEED.md for the projected energy and signed Green-function bounds.
    leakage=scale*inject*.001*sqrt(r1*hi)
    m=3.46*sqrt((c0+c1+c2)*r1/tau)
    initial=m*exp(-left/tau)
    def deadline(limit):
        return delay+max(tau,tau*log(m/(limit-leakage)))
    spare=(.100-leakage-initial)
    return dict(Rlocal_ohm=r0,Rremote_ohm=r1,Rcard_ohm=r2,tau_us=tau,
                initial_mV=1000.*initial,leakage_mV=1000.*leakage,
                long_leg_uF=spur,Rworst_ohm=hi,
                independent_mA=1000.*(.1-initial)/(scale*sqrt(r1*hi)),
                by300_us=deadline(.300),by100_us=deadline(.100),
                logic_at4200_mV=1000.*(leakage+initial),spare_at100_mV=spare*1e3)


def limits_from(routes):
    def kind(a):
        return float(a['allocation_mOhm'])
    paths=list(routes)
    return tuple(max(1.10*float(a['total_mOhm']) for a in paths if kind(a)==k)
                       for k in (122.,44.,20.))


def distributed(paths):
    from hold import shunt
    # Add a whole-path debit for unmodelled ESR or spreading separately.
    copper=limits_from(paths)
    for remote,card in product((120.916,122.524),(31.668,34.788,54.632)):
        c=(143.676,remote,card)
        prior=shunt(*c)
        for group,rho in (('allocation',(122.,44.,20.)),('extracted10',copper),
                          ('C812_only',(122.,44.,20.)),('all_at200',(122.,44.,200.))):
            for route,k in (('connected',1.),('opens',sqrt(2.))):
                def run(series):
                    return envelope(*c,rho,scale=k,extra=series,spur=.156 if group=='C812_only' else 0.)
                lower,upper=-250.,350.
                h.check(run(lower)['spare_at100_mV']>0 and run(upper)['spare_at100_mV']<0,
                        'series search bracket')
                for i in range(44):
                    mid=(lower+upper)/2.
                    if run(mid)['spare_at100_mV']>0.:lower=mid
                    else:upper=mid
                for s in (0.,20.,50.,100.,200.):
                    yield dict(base=group,socket=route,local_uF=c[0],remote_uF=remote,card_uF=card,
                               additional_mOhm=s,max_common_add_mOhm=lower,
                               prior_at4200_mV=prior['at4200_mV'])|run(s)


def receipt(write):
    entries=[('geometry','sorted.json',h.FINGER)]
    for file in (DESIGN/'discharge.py',DESIGN/'foil.py',DESIGN/'foil.cpp',CONTROL,
            h.BANK/'hold.py',h.HERE/'meshing.py',h.HERE/'bleed.py',h.HERE/'matrix-load-HOLD.csv',
            h.HERE/'matrix-diag-HOLD.csv',h.HERE/'matrix-ground-HOLD.csv',
            *(h.HERE/(n+'-HOLD.csv') for n in PLATE)):
        entries.append(('file',str(file.relative_to(h.E)),sha256(file.read_bytes()).hexdigest()))
    h.emit('bleed-record',(dict(role=k,file=f,sha256=sha) for k,f,sha in entries),write)


def evaluate(write):
    raw=read('bleed-matrix')
    paths=list(summarize(raw))
    h.emit('bleed-paths',paths,write)
    records=list(distributed(paths))
    h.emit('bleed-distributed',records,write)
    h.check(len(paths)==34 and len(records)==240,'discharge coverage')
    # Do not hide the failed comparison by changing the outlying path's
    # historic allowance. The high-resistance tests do not waive any limit.
    old=[r['via']for r in paths if r['plus10_spare_mOhm']<0.]
    h.check(old==['C812.1'] and limits_from(paths)[2]<200.,'high-resistance branch')
    h.check(all(abs(r["Rworst_ohm"]-r["Rcard_ohm"]-(.180 if r["base"]=="C812_only" else 0.))<1.e-9 for r in records),"spur debit")
    for r in records:
        if r['additional_mOhm']==0 and r['socket']=='opens':
            h.check((r['spare_at100_mV']>0)==(r['card_uF']<54.6),'distributed stress')
    for x in (1.,20.,44.,122.):
        subset=[r for r in paths if r['allocation_mOhm']==x]
        worst=max(subset,key=lambda r:r['total_mOhm'])
        print('Copper',x,worst['path'],worst['via'],worst['spare_mOhm'],worst['plus10_spare_mOhm'])
    for r in records:
        if r['additional_mOhm']==0 and r['remote_uF']==122.524 and r['socket']=='opens':
            print('Distributed',r['base'],r['card_uF'],round(r['logic_at4200_mV'],6),
                  'mV by 4.2 ms, additive mOhm to 100 mV',round(r['max_common_add_mOhm'],6))
    receipt(write)


def fresh(path,jobs,write=False,producer=matrix):
    h.authority(path)
    raw=list(producer(path,jobs))
    validate_original(raw)
    h.emit('bleed-matrix',raw,write)
    evaluate(write)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('board',type=Path,nargs='?')
    p.add_argument('--full',action='store_true')
    p.add_argument('--jobs',choices=(1,2),type=int,default=2)
    args=p.parse_args()
    if hasattr(os,'nice'):
        os.nice(max(0,6-os.nice(0)))
    if args.full:
        if not args.board:
            p.error('supply mixed/sorted.json with --full')
        fresh(args.board,args.jobs)
    else:
        evaluate(False)
    print('Independent discharge replay complete. Engineering HOLD.')


if __name__=='__main__':
    main()


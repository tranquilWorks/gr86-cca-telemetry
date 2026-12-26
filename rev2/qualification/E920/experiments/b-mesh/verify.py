#!/usr/bin/env python3
"""Recompute the 18-electrode alternative against the canonical balanced board."""
import argparse
from hashlib import sha256
from pathlib import Path
import os
import keeper
from keeper import CHECK,FINGER,HERE,EARLY,PROOF,h,SHARED,cfg
import catalog as c
import split_sites
import refinement
shared=keeper.reuse('verify')
read=shared.read
near=shared.near
low=shared.low
high=shared.high
prior=shared.prior
MATRIX=prior.MATRIX|dict(local=14,local40=14,localG=14,ground=45)
SOURCES=('verify.py','keeper.py','basis.py','catalog.py','plate.py','responses.py','split_sites.py','refinement.py')
AUXILIARY=() if cfg.DUAL else ('b_model.py','b-model-HOLD.csv','b-spice-HOLD.csv')
CHARTS=shared.CHARTS+AUXILIARY+('k-esl-HOLD.csv',)+cfg.MODELS
PANELS=shared.PANELS+('sites','numerics')
REPORTS=shared.REPORTS+('site-steps','site-feed','integration','halved')


def electrical(choice,table,board=None,jobs=1,write=False):
    if choice=='numerics':
        refinement.runs(c.load(table),jobs,write)
    elif choice=='sites':
        split_sites.generate(c.load(table),jobs,write)
    else:
        shared.electrical(choice,table,board,jobs,write)


def receipt(table,write=False):
    def entries():
        yield dict(role='geometry',file='sorted.json',sha256=FINGER)
        used=('catalog.py','plate.py','responses.py','card_history.py','verify.py','k_decay.py')
        prefix='experiments/'+cfg.BOARD+'/'
        local=('population.py','verify.py') if cfg.MODELS else ('population.py',)
        if cfg.DUAL:
            local+=('age.py',)
            yield dict(role='output',file=prefix+'age-HOLD.csv',
                       sha256=sha256((HERE/'age-HOLD.csv').read_bytes()).hexdigest())
        for label,root,keys,prefix in (
                ('source',SHARED,SOURCES,'experiments/b-mesh/'),
                ('configuration',HERE,local,prefix),
                ('common',EARLY,used,'experiments/k-mesh/'),
                ('base',PROOF,prior.SOURCES+('transfer.py','bleed.py'),'experiments/ten-mesh/'),
                ('banks',h.BANK,prior.BANK+('hold.py',),'experiments/banks/'),
                ('control',h.E,prior.INPUTS+shared.UPSTREAM,''),
                ('catalog',table,CHARTS,'experiments/'),
                ('output',HERE,tuple(k+'-HOLD.csv'for k in REPORTS),prefix)):
            for key in keys:
                yield dict(role=label,file=prefix+key,sha256=sha256((root/key).read_bytes()).hexdigest())
    h.emit('record',entries(),write)


def storage(table):
    data=c.load(table)
    h.emit('floors',c.floors(data),False)
    h.emit('charges',c.charges(data),False)
    rows=read('floors')
    CHECK(len(rows)==313+int(cfg.DUAL),'balanced scan')
    active=[x for x in rows if x['scenario'] in ('joint','independent') and float(x['retention'])>=.85]
    CHECK(len(active)==200 and all(x['all_minimum']=='True'for x in active),'measured capacitance needed')
    near(low(active,'unit_uF'),cfg.MINIMA[0])
    near(low(active,'C185_uF'),cfg.MINIMA[2])
    near(low(active,'C801_uF'),cfg.MINIMA[1])
    near(low(active,'C216_uF'),cfg.MINIMA[3])
    if cfg.DUAL:
        import age
        age.replay(data)
        years,=[x for x in rows if x['scenario']=='tenYears']
        for k,v in zip(('local_uF','remote_uF','socket_uF'),(53.287713,38.06939,12.562524)):
            near(years[k],v,1.e-4)
    for row in rows:
        a,b,d=(float(row[k])for k in ('local_uF','remote_uF','socket_uF'))
        near(row['direct_charge_uC'],3.46*(a+b))
        CHECK((row['all_minimum']=='True')==(a>=53. and b>=38. and d>=12.),'reserves')
        if row['scenario']=='maximum':
            near(a+b,cfg.DIRECT)
    adverse=[x for x in rows if x['scenario']=='test' or float(x['retention'])==.70]
    CHECK(low(adverse,'local_spare_uF')<0. and low(adverse,'remote_spare_uF')<0.,
          'temperature and aging controls')
    print('Minimum µF, local / remote / switched',
          *(low(active,k)for k in ('local_uF','remote_uF','socket_uF')))


    return data


def passive():
    shared.passive(MATRIX)
    for group,site in (('local','C185.1'),('load','C216.1'),('ground','C185.2'),('ground','C216.2')):
        CHECK(site in {v['port1']for v in read('matrix-'+group)},'missing balanced port')


def audit(table):
    receipt(table)
    data=storage(table)
    passive()
    shared.dynamic(18,cfg.DIRECT)
    shared.card()
    split_sites.review(data,read,near)
    refinement.review(read,near)
    import k_decay as d
    paths=list(d.bleed.summarize(read('bleed-matrix')))
    h.emit('bleed-paths',paths,False)
    model=list(d.distributed(paths))
    h.emit('bleed-logic',model,False)
    h.emit('bleed-support',d.retention(model),False)
    CHECK(len(paths)==36 and len(model)==300 and len(read('bleed-support'))==180,'D/C coverage')
    print('Worst retained 4.2 ms logic guard in mV',min(r['spare_at100_mV']for r in model))
    print('Balanced alternative requires physical qualification. HOLD')


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('board',nargs='?',type=Path)
    cli.add_argument('--table',type=Path,default=HERE.parent)
    choice=cli.add_mutually_exclusive_group()
    choice.add_argument('--full',action='store_true',help='all fresh copper and circuit studies')
    choice.add_argument('--electrical',action='store_true',help='electrical replay using retained copper')
    choice.add_argument('--panel',choices=PANELS,help='one electrical deck')
    cli.add_argument('--jobs',type=int,choices=(1,2,3),default=2)
    opt=cli.parse_args()
    if not __debug__:
        cli.error('assertions must be enabled')
    if (opt.full or opt.electrical or opt.panel=='dc') and opt.board is None:
        cli.error('supply the balanced sorted.json for this replay')
    if hasattr(os,'nice'):
        os.nice(max(0,5-os.nice(0)))
    board=keeper.authority(opt.board) if opt.board else None
    audit(opt.table)
    if opt.full:
        shared.copper(opt.board,opt.jobs)
    if opt.full or opt.electrical or opt.panel:
        for key in ([opt.panel]if opt.panel else PANELS):
            electrical(key,opt.table,board,opt.jobs)
        receipt(opt.table)
        print('Balanced electrical replay complete. HOLD')


if __name__=='__main__':
    main()


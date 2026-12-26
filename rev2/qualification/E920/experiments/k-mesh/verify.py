#!/usr/bin/env python3
"""Recheck the 16-port KEMET alternative using a disposable sorted board for --full."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
from hashlib import sha256
from importlib.util import module_from_spec,spec_from_file_location
from math import isfinite,isclose
import os
from pathlib import Path
import keeper
from keeper import CHECK,h,PROOF,HERE,FINGER
import catalog as cat

# Reuse the portable passive-matrix checks, and bind common dependencies
# to the same source set as the 17-port study, with no numerical substitutions.
spec=spec_from_file_location('mixed_reference',PROOF/'verify.py')
prior=module_from_spec(spec)
spec.loader.exec_module(prior)
read,low,high,total=prior.read,prior.low,prior.high,prior.total
MATRIX=prior.MATRIX|dict(load=23,ground=43,cpuG=7)
SOURCES=('verify.py','keeper.py','basis.py','catalog.py','responses.py','plate.py','card_history.py','k_decay.py')
CHARTS=('k_model.py','k-model-HOLD.csv','k-spice-HOLD.csv')
UPSTREAM=('design/discharge.py','auxiliary/split.py','checks/si/bleed-copper-HOLD.csv',
          'auxiliary/R415-split-HOLD.csv','auxiliary/RUN-second-HOLD.csv',
          'auxiliary/RUN-separate-HOLD.csv','auxiliary/residual-demand-HOLD.csv')
REPORTS=tuple('matrix-'+s for s in MATRIX)+(
    'floors','charges','points','compensation','perturbation','delivery','endpoints',
    'kelvin','processor-grounds','losses','spectral','steps','corners','loading',
    'starts','opening','feed','service','collapse','bleed-matrix','bleed-paths','bleed-logic','bleed-support')
PANELS=('dc','reduced','spectral','starts','steps','opening','feed','service','recovery')


# The 18-site solvers already use directly extracted inductances throughout.
# On this board replay a subset with those values in addition to the
# original reactance-matched single-pole approximation.
if HERE.name=='k-mesh':
    import inductance
    SOURCES+=('inductance.py',)
    PANELS+=('esl',)
    CHARTS+=('k-esl-HOLD.csv',)
    REPORTS+=('esl-steps','esl-feed')


def receipt(table,write=False):
    def entries():
        yield dict(role='geometry',file='sorted.json',sha256=FINGER)
        for label,root,keys,prefix in (
                ('source',HERE,SOURCES,'experiments/k-mesh/'),
                ('common',PROOF,prior.SOURCES+('transfer.py','bleed.py'),'experiments/ten-mesh/'),
                ('banks',h.BANK,prior.BANK+('hold.py',),'experiments/banks/'),
                ('control',h.E,prior.INPUTS+UPSTREAM,''),
                ('catalog',table,CHARTS,'experiments/'),
                ('output',HERE,tuple(k+'-HOLD.csv'for k in REPORTS),'experiments/k-mesh/')):
            for key in keys:
                yield dict(role=label,file=prefix+key,sha256=sha256((root/key).read_bytes()).hexdigest())
    h.emit('record',entries(),write)


def near(actual,expected,tol=1.e-6):
    CHECK(isclose(float(actual),expected,abs_tol=tol,rel_tol=3.e-10),(actual,expected))


def passive(sizes=MATRIX):
    for label,size in sizes.items():
        rows=read('matrix-'+label)
        pairs={(x['port1'],x['port2']):x for x in rows}
        ports={a for a,b in pairs}
        CHECK(len(pairs)==len(rows)==size**2 and len(ports)==size ,'electrodes '+label)
        for u in ports:
            for v in ports:
                a,b=pairs[u,v],pairs[v,u]
                CHECK(a['mOhm']==b['mOhm'] and a['sheet_nH']==b['sheet_nH'],'symmetry '+label)
        CHECK(high(rows,'reciprocal_uOhm')<.05,'resistive reciprocity')
        prior.passive(rows,'mOhm')
        if rows[0]['sheet_nH']:
            CHECK(high(rows,'reciprocal_pH')<.05,'inductive reciprocity')
            prior.passive(rows,'sheet_nH')
    if sizes['load']==23:
        CHECK(not any(x['port1'].startswith('C216.')for x in read('matrix-load')+read('matrix-ground')),'unfitted 0805')
    cells=read('points')
    CHECK(len(cells)==4*(sizes['ground']+4) and len({x['original_graph'] for x in cells})==1,'interior cell probes')
    prior.passive(read('matrix-ground')+cells,'mOhm')
    CHECK(len(read('perturbation'))==sum(sizes.values()) and len(read('compensation'))==3 and
          len(read('processor-grounds'))==6*sizes['cpuG'],'connectivity and probes')
    delivery=read('delivery')
    active=[x for x in delivery if x['overload']=='False']
    CHECK(total(delivery,'count')==3234 and low(delivery,'spare_mV')<0.,'DC coverage and overload')
    with (h.AUX/'terminals-HOLD.csv').open()as f:
        def match(x):
            return tuple(x[k]for k in ('phase','style','load','sink','return_to'))
        history={match(r):r for r in csv.DictReader(f)if r['load'] in ('R814.1','C801.1')
                 and float(r['hot_factor'])==1.1}
    targets=read('endpoints')
    for row in targets:
        old=history.pop(match(row))
        base=float(row['draw_mA'])*.001*(146.+float(row['source_mOhm']))
        drop=base+float(row['branch_mV'])+max(0.,float(row['return_mV']))
        held=float(row['guarded_output_V'])-drop*.001
        near(row['terminal_V'],held,1.e-9)
        near(row['spare_mV'],(held-3.11605)*1e3)
        near(row['prior_spare_mV'],float(old['spare_mV']))
        near(row['delta_uV'],(float(row['spare_mV'])-float(row['prior_spare_mV']))*1e3,1.e-5)
    tap=[x for x in targets if x['phase']=='mount-veto' and x['load']=='R814.1'
         and x['style']=='redistribute']
    CHECK(not history and len(tap)==3,'issued endpoint controls')
    print('R814.1 prior /', HERE.name, 'and minimum DC spare in mV',
          low(tap,'prior_spare_mV'),low(tap,'spare_mV'),low(active,'spare_mV'))


def storage(table):
    values=cat.load(table)
    h.emit('floors',cat.floors(values),False)
    h.emit('charges',cat.charges(values),False)
    floors=read('floors')
    current=[v for v in floors if v['scenario']=='joint' and v['partner']=='ysim' and
             float(v['retention'])>.9]
    CHECK(len(current)==98 and low(current,'unit_uF')>=6.86 and low(current,'C801_uF')>=3.22,
          'unrounded ten-year minimum')
    CHECK(all(v['all_minimum']=='True' for v in current),'10-year floors')
    for f in (.70,.85):
        test=[x for x in floors if float(x['retention'])==f and x['partner']=='ysim']
        CHECK(min(float(x['local_spare_uF']) for x in test)<0.,'retained aged floor sensitivity')
    upper=[x for x in floors if x['scenario']=='maximum']
    CHECK(len(upper)==3 and {float(x['socket_uF'])for x in upper}=={31.668,34.788,54.632},
          'switched storage')
    near(low(upper,'unconnected_uF'),231.88)
    print('10-year joint floors, µF',*(low(current,x)for x in ('local_uF','remote_uF','socket_uF')))
    return values


def launch_check(starts,upper):
    from itertools import product
    panels={'100mV','warm_now','warm_wait','cold','fine','heavy'}
    CHECK({r['panel'] for r in starts}==panels and len(starts)==116
          and len({x['id']for x in starts})==116,'startup coverage')
    near(high(starts,'total_uF'),upper)
    for x in starts:
        val=lambda k:float(x[k])
        near(x['total_uF'],val('local_uF')+val('remote_uF'))
        near(x['load_A'],.2543)
        # Budget retained for the same path to the sensor, in milliseconds.
        base=150.+10.03426051+10.+4.46642144*31.41125+1.006+560.+.500+5.+28.010+.020+10.
        near(x['from_F1_ms'],base+val('complete_us')*.001)
        near(x['spare_to_930_ms'],930.-val('from_F1_ms'))
        near(x['legacy_14ms78_spare_us'],14780.-val('complete_us'))
        guards={'upper_guard_mV':3455.-1.e3*val('max_all_V'),
                'lower_after_mV':1.e3*val('steady_min_V')-3255.,
                'reset_acquire_mV':1.e3*val('bus_min_V')-3198.95,
                'FB_max_spare_pct':107.-100.*val('FB_max_ratio'),
                'PG_hold_pct':100.*val('FB_min_after93')-91.,
                'peak_spare_A':2.9-val('peak_A'),'old_reverse_A':.75+val('valley_A'),
                'fixed_reverse_A':.75+val('steady_valley_A'),
                'negative_guard_mV':1.e3*val('min_all_V')+300.,
                'mean_floor_mV':1.e3*val('mean_V')-3280.}
        for k,v in guards.items():
            near(x[k],v)
        passes=min(guards.values())>0. and val('late_clamps')==val('limit_hits')==0.
        CHECK(str(passes)==x['screen'],'launch classification')
        CHECK((x['panel']=='warm_now')==(x['wait_prebias']=='False'),'prebias wait')
        near(x['prebias_V'],.30 if x['panel'].startswith('warm')else
             0. if x['panel']=='cold' else .10)
    grid={(r['bank'],float(r['dc_sign']),float(r['VIN_V']),float(r['f_kHz']),
           (float(r['C153_nF']),float(r['I_SS_uA'])))
          for r in starts if r['panel']=='100mV'}
    CHECK(grid==set(product(('rated','basic','upper','lowLoss','highLoss','floor'),
           (-1.,1.),(4.55,5.10),(570.,1090.),((9.4,3.),(10.6,1.)))),'96 startup corners')
    CHECK(all(sum(r['panel']==p for r in starts)==4 for p in panels-{'100mV'}),
          'startup pressure coverage')


def dynamic(terminals=16,upper=231.88):
    collapsed=read('collapse')
    CHECK(len(collapsed)==33 and high(collapsed,'error')<1e-6,'eight-state KVL')
    ac=read('spectral')
    steps=read('steps')
    ports=read('loading')
    starts=read('starts')
    CHECK(len(read('losses'))==560 and len(ac)==64 and total(ac,'cases')==5044 and
          high(ac,'max_residual')<1e-10,'loop KVL and coverage')
    CHECK(len(steps)==64 and total(steps,'steps')==3227 and
          all(int(x['steps'])==int(x['placed_ok'])+int(x['placed_misses']) for x in steps),
          'load steps')
    CHECK(sum(x['power_ok']=='False' for x in read('corners'))==total(steps,'placed_misses'),
          'all adverse voltage witnesses')
    CHECK(len(ports)==len(set((x['group'],x['port']) for x in ports))==terminals*len(steps)
          and {x['port']for x in ports}==set(h.LOCAL+h.REMOTE+h.SOCKET),'capacitor current')
    launch_check(starts,upper)
    print('Linear, switched and startup exceptions',total(ac,'misses'),total(steps,'placed_misses'),
          sum(r['screen']!='True'for r in starts))


def card():
    from collections import Counter
    feed,loss,samples=map(read,('feed','opening','service'))
    CHECK(len(feed)==240 and {x['stimulus']for x in loss}=={x['stimulus']for x in feed
          if x['matched']=='True'},'36 shared pre-cut histories')
    for row in feed:
        near(row['nominal_guard_mV'],50.-float(row['gap_mV']))
        near(row['paired1_guard_mV'],48.-float(row['gap_mV']))
        near(row['max_each_uV'],500.*float(row['nominal_guard_mV']))
        near(row['feed_guard_mA'],244.-max(float(row['max_feed_mA']),-float(row['min_feed_mA'])))
    CHECK(len(samples)==303 and low(samples,'samples')==high(samples,'samples')==27,
          'independent pre-cut histories')
    CHECK(Counter(x['panel'] for x in samples)==dict(joint=96,on=99,same=56,speed=28,static=24)
          and Counter(x['sequence'] for x in samples)=={'host only':271,'together':32}
          and Counter(float(x['setpoint_mA'])for x in samples)=={88.:8,183.67:287,244.:8}
          and Counter(float(x['slew_us'])for x in samples)==
              {.09:215,.1:64,.11:4,.25:4,.5:4,1.:4,5.:4,25.:4}
          and {float(x['U801_mOhm'])for x in samples}==
              {60.,90.,110.,125.,155.,160.,180.,190.,200.,206.5,210.,225.},
          'actual release and switch cases')
    for x in samples:
        f=lambda key:float(x[key])
        CHECK(int(x['branches'])==len(h.LOCAL+h.REMOTE+h.SOCKET) and
              f('peak_feed_mA')>=max(f('sampled_mA'),f('quiet_feed_mA')) and
              f('max_abs_mV')>=max(abs(f('peak_drop_mV')),abs(f('sampled_drop_mV'))) and
              (f('time_above244_us')==0. or f('margin244_mA')<=0.) and
              (f('time_above50_us')==0. or f('margin50_mV')<=0.),
              'raw and sampled pre-cut bounds')
        near(x['margin50_mV'],50.-float(x['max_abs_mV']))
        near(x['margin244_mA'],244.-max(float(x['peak_feed_mA']),-float(x['trough_mA'])))
    CHECK(len(loss)==1980 and total(loss,'cases')==344520 and high(loss,'max_split_error_A')<1e-7,
          'U801 cuts')
    CHECK(Counter(x['scene'] for x in loss)==dict(high=660,low=660,stepped=660)
          and Counter(x['family'] for x in loss)==dict(A05=1188,A10=792),
          'pre-cut histories and aging')
    for x in loss:
        CHECK(int(x['cases'])==(486 if x['scene']=='stepped' else 18)
              and float(x['earliest_298_ns'])<=float(x['earliest_300_ns']),
              'crossing order')
        near(float(x['slope_mV_us'])*float(x['cap_uF']),1000.*float(x['card_A']))
        valid=(int(float(x['max_markers']))==1 and float(x['od_min_mV'])>=5. and
               float(x['min_hold_V'])>=3.11605 and float(x['max_hold_V'])<=3.46 and
               float(x['max_pre_gap_mV'])<=50. and float(x['worst_2700_mV'])>0. and
               float(x['spare300_mV'])>2. and float(x['earliest_298_ns'])>800. and
               float(x['worst_R814_mV'])>0.)
        CHECK(str(valid)==x['dynamic'],'deadline or voltage classification')
    print('U801 worst pre-cut margins mA / mV, post-cut mV and ns to 298 mV',
          low(feed,'feed_guard_mA'),low(feed,'nominal_guard_mV'),
          low(loss,'spare300_mV'),low(loss,'earliest_298_ns'))


def discharge():
    import k_decay as d
    raw=read('bleed-matrix')
    paths=list(d.bleed.summarize(raw))
    h.emit('bleed-paths',paths,False)
    rows=list(d.distributed(paths))
    h.emit('bleed-logic',rows,False)
    h.emit('bleed-support',d.retention(rows),False)
    CHECK(len(paths)==33 and len(rows)==300 and len(read('bleed-support'))==180,'R/C/Y coverage')
    print('4.2 ms worst logic guard in mV and retained adverse paths',
          min(x['spare_at100_mV']for x in rows),[x['via']for x in paths if x['spare_mOhm']<0.])


def audit(table):
    receipt(table)
    data=storage(table)
    inductance.review(table,data,read,near)
    passive()
    dynamic()
    card()
    discharge()
    print('KEMET U151 alternative retained for engineering review. HOLD')


def electrical(choice,table,board=None,jobs=1,write=False):
    import responses,distribution
    if choice=='dc':
        distribution.execute(board,write)
    elif choice=='recovery':
        import k_decay as d
        d.compare(write)
    else:
        data=cat.load(table)
        if choice=='esl':
            inductance.generate(data,jobs,write)
        elif choice=='spectral':
            h.emit('losses',responses.resistors(data),write)
            h.emit('spectral',responses.spectrum(data),write)
        elif choice=='reduced':
            h.emit('collapse',responses.reduction(data,jobs),write)
        elif choice=='steps':
            responses.motion(data,jobs,write)
        elif choice=='starts':
            h.emit('starts',responses.exercise(data,jobs),write)
        else:
            import card_history as c
            generate={'opening':c.open_plate,'feed':c.connected,'service':lambda q,w:c.services(q)}
            h.emit(choice,generate[choice](data,jobs),write)



def foil_stage(path,labels,write=False):
    if labels==('probes',):
        import monitors
        h.emit('points',monitors.extra(keeper.authority(path)),write)
    elif labels==('discharge',):
        import bleed
        h.emit('bleed-matrix',bleed.matrix(path,1),write)
    else:
        h.lane(path,labels,write)


def copper(path,jobs):
    lanes=[('ground',),('load','diag'),('discharge',),('probes',),
           ('local','local40','bridge','card','card40','localG','cardG','cpuG')]
    CHECK({label for group in lanes for label in group}==set(MATRIX)|{'probes','discharge'},
          'mesh tasks')
    if jobs==1:
        for group in lanes:
            foil_stage(path,group)
    else:
        with ProcessPoolExecutor(jobs) as pool:
            active=[pool.submit(foil_stage,path,group)for group in lanes]
            for task in active:
                task.result()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('board',type=Path,nargs='?',help='KEMET sorted.json for full copper replay')
    parser.add_argument('--table',type=Path,default=HERE.parent,
                        help='directory containing k_model.py and its two public comparison files')
    g=parser.add_mutually_exclusive_group()
    g.add_argument('--full',action='store_true',help='solve all matrices and electrical decks')
    g.add_argument('--electrical',action='store_true',help='resolve electrical decks from signed matrices')
    g.add_argument('--panel',choices=PANELS,help='replay one electrical deck')
    parser.add_argument('--jobs',type=int,choices=(1,2,3),default=2)
    opts=parser.parse_args()
    if not __debug__:
        parser.error('assertions must remain enabled')
    if (opts.full or opts.electrical or opts.panel=='dc') and opts.board is None:
        parser.error('supply KEMET sorted.json for this replay')
    if hasattr(os,'nice'):
        os.nice(max(0,5-os.nice(0)))
    board=keeper.authority(opts.board) if opts.board else None
    audit(opts.table)
    if opts.full:
        copper(opts.board,opts.jobs)
    if opts.full or opts.electrical or opts.panel:
        for stage in ([opts.panel] if opts.panel else PANELS):
            electrical(stage,opts.table,board,opts.jobs)
        receipt(opts.table)
        print('Electrical replay complete. HOLD')


if __name__=='__main__':
    main()


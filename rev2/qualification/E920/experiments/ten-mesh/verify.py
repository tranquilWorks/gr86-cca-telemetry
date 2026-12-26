#!/usr/bin/env python3
"""Mixed-capacitor native replay. No regeneration of the board or released results."""
import argparse
import csv
import hashlib
import os
from pathlib import Path
import meshing as h

SOURCES=('meshing.py','monitors.py','routes.py','distribution.py','integrator.py','network.py',
         'observations.py','opening.py','trip.inc','feed.py','comparison.py','verify.py')
INPUTS=('auxiliary/consumer.py','auxiliary/rail_mesh.py','auxiliary/pcmc.cpp',
    'auxiliary/launch.cpp','auxiliary/starting.py','auxiliary/experiment.py',
    'auxiliary/witness.py','auxiliary/retune.py','auxiliary/limits.py','auxiliary/crossed.py',
    'auxiliary/switching.py','auxiliary/board_readback.py','auxiliary/parasitic.py',
    'auxiliary/b_sweep.py','auxiliary/report.py','auxiliary/balance.py','auxiliary/frequency.py',
    'auxiliary/pickup.py','auxiliary/remote.py','auxiliary/inrush.py','auxiliary/support.py',
    'auxiliary/source-mesh-HOLD.csv','auxiliary/return-mesh-HOLD.csv','auxiliary/terminals-HOLD.csv',
    'auxiliary/comp-wire-HOLD.csv','auxiliary/forced-step-extrema-HOLD.csv',
    'auxiliary/forced-ac-extrema-HOLD.csv','interlock/tracking.py','interlock/copper.py',
    'interlock/socket_boundary.py','interlock/socket_boundary.inc','interlock/native_tracking.py',
    'design/foil.py','design/foil.cpp','cad/GR86_Rev1.kicad_pcb')
BANK=('model.py','mixed.py','profiles.py','ac.py','tens.py','wave.py','ramp.py',
      'ten_start.py','mixed-start-HOLD.csv','mixed-steps-HOLD.csv','mixed-returns-HOLD.csv')
MATRIX=dict(bridge=1,local=13,local40=13,card=4,card40=4,diag=5,load=24,
            ground=44,localG=13,cardG=8,cpuG=8)
REPORTS=tuple('matrix-'+name for name in MATRIX)+(
    'points','compensation','perturbation','delivery','endpoints','kelvin','processor-grounds',
    'spectral','collapse','steps','corners','loading','starts','opening','feed','comparison')
PANELS=('dc','spectral','steps','starts','opening','feed')


def path(key):
    return h.HERE/(key+'-HOLD.csv')


def read(key):
    with path(key).open() as f:
        rows=list(csv.DictReader(f))
    h.check(rows and all(x['status']=='HOLD' and None not in x and all(
        item.lower() not in ('nan','+nan','-nan','inf','+inf','-inf') for item in x.values())
        for x in rows),key+' rows')
    return rows


def receipt(table,write):
    def entries():
        yield dict(role='geometry',file='sorted.json',sha256=h.FINGER)
        for label,values,folder,prefix in (
                ('source',SOURCES,h.HERE,'experiments/ten-mesh/'),
                ('reference',INPUTS,h.E,''),
                ('bank',BANK,h.BANK,'experiments/banks/'),
                ('impedance',('bias-HOLD.csv','ten-HOLD.csv'),table,'experiments/'),
                ('data',tuple(key+'-HOLD.csv' for key in REPORTS),h.HERE,'experiments/ten-mesh/')):
            for name in values:
                payload=(folder/name).read_bytes()
                yield dict(role=label,file=prefix+name,sha256=hashlib.sha256(payload).hexdigest())
    h.emit('record',entries(),write)


def low(rows,name):
    return min(float(x[name]) for x in rows)


def high(rows,name):
    return max(float(x[name]) for x in rows)


def total(rows,name):
    return sum(int(x[name]) for x in rows)


def passive(rows,field):
    # Pure Python short path. Check the merged reciprocity matrix,
    # its maximum principle and the sign of every Cholesky pivot.
    from math import sqrt
    matrix={}
    names=[]
    for row in rows:
        a,b=row['port1'],row['port2']
        if a not in names:names.append(a)
        z=float(row[field])
        h.check((b,a) not in matrix or matrix[b,a]==z,'reciprocal pair')
        matrix[a,b]=matrix[b,a]=z
    triangle=[]
    for i,a in enumerate(names):
        leg=[]
        for j,b in enumerate(names[:i+1]):
            v=matrix[a,b]
            h.check(-1.e-7<=v<=min(matrix[a,a],matrix[b,b])+1.e-7,'transfer maximum')
            if i==j:
                p=v-sum(x*x for x in leg)
                h.check(p>0.,'non-passive terminal network')
                leg.append(sqrt(p))
            else:
                leg.append((v-sum(x*y for x,y in zip(leg,triangle[j])))/triangle[j][-1])
        triangle.append(leg)


def audit():
    for label,size in MATRIX.items():
        rows=read('matrix-'+label)
        pairs={(a['port1'],a['port2']):a for a in rows}
        ports={x for x,y in pairs}
        h.check(len(pairs)==len(rows)==size*size and len(ports)==size,'ports '+label)
        for a in ports:
            for b in ports:
                f,g=pairs[a,b],pairs[b,a]
                h.check(f['mOhm']==g['mOhm'] and f['sheet_nH']==g['sheet_nH'],'symmetric '+label)
                if a==b:
                    h.check(float(f['mOhm'])>0. and int(f['nodes'])>0,'contact '+label)
        h.check(high(rows,'reciprocal_uOhm')<.05,'reciprocity '+label)
        passive(rows,'mOhm')
        if rows[0]['sheet_nH']:
            h.check(high(rows,'reciprocal_pH')<.05,'inductive reciprocity '+label)
            passive(rows,'sheet_nH')
    x=read('points')
    h.check(len(x)==192 and len(set(q['original_graph'] for q in x))==1,'passive cells')
    passive(read('matrix-ground')+x,'mOhm')
    h.check(len(read('compensation'))==3 and len(read('processor-grounds'))==48,'local groups')
    h.check(len(read('perturbation'))==sum(MATRIX.values()),'perturbation count')
    d=read('delivery')
    active=[x for x in d if x['overload']=='False']
    h.check(total(d,'count')==3234 and low(active,'spare_mV')>0>low(d,'spare_mV'),'DC assignment')
    endpoints=read('endpoints')
    original={}
    with (h.AUX/'terminals-HOLD.csv').open() as f:
        def signature(row):
            return tuple(row[k] for k in ('phase','style','load','sink','return_to'))
        for old in csv.DictReader(f):
            if old['load'] in ('R814.1','C801.1') and float(old['hot_factor'])==1.1:
                original[signature(old)]=old
    for row in endpoints:
        ctrl=original.pop(signature(row))
        fixed=float(row['draw_mA'])*.001*(146.+float(row['source_mOhm']))
        effective=fixed+float(row['branch_mV'])+max(0.,float(row['return_mV']))
        held=float(row['guarded_output_V'])-.001*effective
        h.check(abs(float(row['common_mV'])-fixed)<1.e-7 and
                abs(float(row['terminal_V'])-held)<1.e-9 and
                abs(float(row['spare_mV'])-1000.*(held-3.11605))<1.e-6 and
                abs(float(row['prior_spare_mV'])-float(ctrl['spare_mV']))<1.e-7 and
                abs(float(row['delta_uV'])-1000.*(float(row['spare_mV'])-float(ctrl['spare_mV'])))<1.e-5,
                'meter KVL or missing control')
    h.check(not original,'omitted endpoint controls')
    critical=[x for x in endpoints if x['phase']=='mount-veto' and x['load']=='R814.1' and
              x['style']=='redistribute']
    h.check(len(critical)==3 and low(critical,'spare_mV')>0. and
            low(endpoints,'spare_mV')<0.,'R814 controls')
    print('R814.1 prior and trial spare mV',low(critical,'prior_spare_mV'),low(critical,'spare_mV'))
    kelvin=read('kelvin')
    fb=[x for x in kelvin if x['FB_spare_mV'] and float(x['I_A'])<=.720]
    veto=[x for x in kelvin if x['common_spare_mV'] and float(x['I_A'])<=.720]
    h.check(fb and veto,'differential current sweep')
    print('DC delivery / FB ground / veto ground spare mV',
           low(active,'spare_mV'),low(fb,'FB_spare_mV'),low(veto,'common_spare_mV'))
    ac=read('spectral')
    h.check(total(ac,'cases')==1888 and all(x['KVL_error_below_100pV']=='True' for x in ac),'loop scope')
    collapsed=read('collapse')
    h.check(len(collapsed)==33 and high(collapsed,'absolute_difference')<1.e-6,'prior network reduction')
    step=read('steps')
    h.check(total(step,'steps')==1502 and all(int(x['steps'])==int(x['placed_ok'])+
          int(x['placed_misses']) for x in step),'motion scope')
    h.check(len(read('loading'))==17*len(step),'branch currents')
    corners=read('corners')
    h.check(sum(x['power_ok']=='False' for x in corners)==total(step,'placed_misses'),'retained exceptions')
    launches=read('starts')
    h.check(len(launches)==52 and abs(high(launches,'total_uF')-266.2)<1e-6,'startup panel')
    for a in launches:
        h.check(abs(float(a['from_F1_ms'])+float(a['spare_to_930_ms'])-930.)<1e-6,'startup timing')
    print('AC, steps, starts, misses',total(ac,'misses'),total(step,'placed_misses'),
          sum(x['screen']!='True' for x in launches))
    loss=read('opening')
    feeders=read('feed')
    h.check(len(feeders)==240 and {q['stimulus'] for q in feeders if q['matched']=='True'}=={q['stimulus'] for q in loss},
            'same pre-cut commands')
    h.check(len({(q['id'],q['phase']) for q in feeders})==240,'pre-cut coverage')
    for q in feeders:
        gap=50.-float(q['gap_mV'])
        peak=max(float(q['max_feed_mA']),-float(q['min_feed_mA']))
        h.check(abs(float(q['nominal_guard_mV'])-gap)<1e-6 and
                abs(float(q['paired1_guard_mV'])-gap+2.)<1e-6 and
                abs(float(q['max_each_uV'])-500.*gap)<1e-5 and
                abs(float(q['feed_guard_mA'])+peak-244.)<1e-6,'U801 peak and gap')
    print('Pre-cut current and gap margins mA and mV',
          low(feeders,'feed_guard_mA'),low(feeders,'nominal_guard_mV'))
    h.check(len(loss)==1980 and total(loss,'cases')==344520 and high(loss,'max_split_error_A')<1.e-7,
            'interruption scope')
    for row in loss:
        h.check(abs(float(row['slope_mV_us'])*float(row['cap_uF'])-
                     1000*float(row['card_A']))<1.e-6,'post-open sink')
        h.check(float(row['earliest_298_ns'])<=float(row['earliest_300_ns'])+1.e-6
                and float(row['min_error800_uV'])>=float(row['min_error820_uV'])-1.e-6
                and float(row['actual_810_mV'])>=float(row['spare300_mV'])-1.e-6
                and float(row['actual_810_uV'])>=float(row['min_error820_uV'])-1.e-6,
                'pre-deadline comparison')
        valid=(int(float(row['max_markers']))==1 and float(row['od_min_mV'])>=5.
               and float(row['min_hold_V'])>=3.11605 and float(row['max_hold_V'])<=3.46
               and float(row['max_pre_gap_mV'])<=50. and float(row['worst_2700_mV'])>0.
               and float(row['spare300_mV'])>2. and float(row['earliest_298_ns'])>800.
               and float(row['worst_R814_mV'])>0.)
        h.check(str(valid)==row['dynamic'],'card screen')
    print('Interruption, cases, groups flagged, min mV, earliest 298ns',
          total(loss,'cases'),sum(x['dynamic']!='True' for x in loss),
          low(loss,'spare300_mV'),low(loss,'earliest_298_ns'))


def mesh(path,workers,write):
    split=[('diag','load','local','local40','card','card40','bridge'),
           ('ground','cardG','localG','cpuG')]
    h.check(sorted(x for group in split for x in group)==sorted(MATRIX),'mesh selection')
    if workers==1:
        for group in split:
            h.lane(path,group,write)
    else:
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(2) as pool:
            jobs=[pool.submit(h.lane,path,group,write) for group in split]
            for job in jobs:
                job.result()


def run(choice,table,board,jobs,write=False):
    if choice=='dc':
        import distribution
        distribution.execute(board,write)
        return
    import routes as r
    import tens as t
    data=r.m.load_bias(table/'bias-HOLD.csv')|t.read_ten(table)
    if choice=='spectral':
        import network
        h.emit('spectral',network.panel(data),write)
    elif choice=='feed':
        import feed
        h.emit('feed',feed.records(data,jobs),write)
    elif choice=='opening':
        import opening
        h.emit('opening',opening.corners(data,jobs),write)
    elif choice in ('steps','starts'):
        import observations
        (observations.motion if choice=='steps' else observations.launch)(data,jobs,write)
    else:
        raise ValueError(choice)


def main():
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('board',type=Path,nargs='?',help='mixed trial sorted.json for the full replay')
    args.add_argument('--table',type=Path,default=h.HERE.parent,help='folder with bias-HOLD.csv and ten-HOLD.csv')
    args.add_argument('--jobs',type=int,choices=(1,2),default=2)
    detail=args.add_mutually_exclusive_group()
    detail.add_argument('--full',action='store_true',help='fresh copper and all controller runs')
    detail.add_argument('--electrical',action='store_true',help='rebuild circuits from checked copper')
    detail.add_argument('--panel',choices=PANELS,help='rebuild one electrical panel')
    p=args.parse_args()
    if hasattr(os,'nice'):
        os.nice(max(0,6-os.nice(0)))
    if p.board is None and (p.full or p.electrical or p.panel=='dc'):
        args.error('supply the new mixed trial sorted.json for this replay')
    b=h.authority(p.board) if p.board is not None else None
    receipt(p.table,False)
    audit()
    import comparison
    h.emit('comparison',comparison.emit(),False)
    if p.full:
        mesh(p.board,p.jobs,False)
        import monitors
        h.emit('points',monitors.extra(b),False)
    for name in PANELS:
        if p.electrical or p.full or name==p.panel:
            run(name,p.table,b,p.jobs)
    print('Mixed-bank supplemental replay OK, engineering HOLD.')


if __name__=='__main__':
    main()


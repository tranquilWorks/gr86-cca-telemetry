#!/usr/bin/env python3
"""Default verifies signed records and their inputs. --full recomputes the models."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import csv
import io
import os

P=Path(__file__).resolve().parent
E=P.parents[1]
PCB='6336da91507fb06dad61b83387dd0f436b414441b2adaa2e6e4bb6bb765d7328'
INPUTS=['auxiliary/'+n for n in ('forced-ac-extrema-HOLD.csv','forced-step-extrema-HOLD.csv',
        'comp-wire-HOLD.csv','source-mesh-HOLD.csv','paired-HOLD.csv','driver-cap-HOLD.csv',
        'starting.py','inrush.py','launch.cpp','pcmc.cpp','frequency.py','pickup.py','witness.py',
        'switching.py','parasitic.py','remote.py','b_sweep.py','experiment.py','retune.py','limits.py')]
INPUTS+=['auxiliary/'+n+'.py' for n in ('report','crossed','board_readback','balance','support')]
INPUTS+=['auxiliary/bank-life-HOLD.csv','interlock/check.py','interlock/tracking.py','cad/GR86_Rev1.kicad_pcb','auxiliary/split.py','auxiliary/R415-split-HOLD.csv','auxiliary/RUN-second-HOLD.csv','auxiliary/RUN-separate-HOLD.csv','auxiliary/residual-demand-HOLD.csv']
SOURCE=['ac.py','model.py','ramp.py','profiles.py','wave.py','burden.py','verify.py','hold.py','window.py','tens.py','ten_start.py','checks.py','sockets.py','mixed.py','bank_heat.py']
RESULTS=('step','returns','starts','draw','dump','lower','TV','window','late','reverse','ten-floors','ten-returns','ten-steps','ten-start','ten-sockets','mixed-floors','mixed-returns','mixed-steps','mixed-start','bank-heat')


def need(test,msg):
    if not test:
        raise ValueError(msg)


def read(name):
    with (P/(name+'-HOLD.csv')).open() as f:
        records=list(csv.DictReader(f))
    need(records and all(r['status']=='HOLD' and None not in r for r in records),name)
    return records


def equal(a,b,e=1e-6):
    need(abs(a-b)<=e,(a,b))


def receipt(path,write):
    files=[(n,E/n) for n in INPUTS]+[(x,P/x) for x in SOURCE]
    files+=[('experiments/bias'+k+'-HOLD.csv',path/('bias'+k+'-HOLD.csv'))for k in ('','-floor','-ramp')]
    files+=[('experiments/ten-HOLD.csv',path/'ten-HOLD.csv')]
    files+=[('thermal/banked-HOLD.csv',path.parent/'thermal/banked-HOLD.csv')]
    files+=[(n+'-HOLD.csv',P/(n+'-HOLD.csv'))for n in RESULTS]
    f=io.StringIO()
    text=csv.writer(f,lineterminator='\n')
    text.writerow(('relative','length','sha256','status'))
    for name,p in files:
        value=p.read_bytes()
        text.writerow((name,len(value),sha256(value).hexdigest(),'HOLD'))
    data=f.getvalue().encode()
    dest=P/'banks-HOLD.csv'
    if write:
        dest.write_bytes(data)
    need(data==dest.read_bytes(),'bank input, script or retained record changed')
    need(sha256((E/'cad/GR86_Rev1.kicad_pcb').read_bytes()).hexdigest()==PCB,'board')


def starts():
    rows=read('starts')
    need(len(rows)==776 and all(r['id']=='B'+str(n) for n,r in enumerate(rows,1)),'launch sequence')
    for r in rows:
        need(len(r['input_sha256'])==64 and r['panel'] in
            ('corners','remote-extra','single','gain','no-wait'),'input digest')
        n=int(r['local47']!='-')+int(r['remote47']!='-')
        cap=233.392+n*39+float(r['charge_add_uF'])
        equal(cap,float(r['total_uF']))
        equal(cap,float(r['local_uF'])+float(r['remote_uF']))
        voltage=.790 if int(r['dc_sign'])<0 else .811
        ss=float(r['C153_nF'])*1000./float(r['I_SS_uA'])
        edge=ss*(1.1+.02*voltage)
        equal(edge,float(r['complete_us']),.00002)
        equal(14.78-edge*.001,float(r['full_delay_reserve_ms']))
        need(float(r['hs_pos_A'])>=float(r['hs_A'])>0 and
            float(r['peak_A'])>=float(r['hs_pos_A']),'input current bounds')
        equal(829.5-1000*float(r['hs_pos_A']),float(r['hs_only_mA']))
        need(0<float(r['hs_duty'])<=1. and float(r['PG93_us'])>0,'cycles')
        metrics=('upper_guard_mV','lower_after_mV','reset_acquire_mV','FB_max_spare_pct',
                 'PG_hold_pct','peak_spare_A','old_reverse_A','fixed_reverse_A',
                 'negative_guard_mV','mean_floor_mV')
        good=min(float(r[k]) for k in metrics)>0 and not (float(r['late_clamps'])+float(r['limit_hits']))
        need(str(good)==r['screen'],'launch gates')
    for n in (10,12,15):
        select=[r for r in rows if int(r['nominal_nF'])==n and r['local47']=='C155' and r['panel']=='corners']
        need(len(select)==128,'primary count')
        print('311.392 uF',n,'nF, startup',sum(r['screen']=='True' for r in select),'/128, slow command spare',
              round(min(float(r['full_delay_reserve_ms'])for r in select),5),'ms')


def charge():
    rows=read('draw')
    need(len(rows)==216,'draw list')
    for r in rows:
        cap,load,vin,nf=[float(r[k]) for k in ('peak_uF','load_A','Vin_V','C153_nF')]
        t=1.5*nf/10.
        head=1000*(.930-.1005-(load+cap*.00346/t)*3.46/(.80*vin))
        equal(head,float(r['scaled_spare_mA']),2e-6)
        equal(cap*.00346/((.930-.1005)*.8*vin/3.46-load),float(r['required_rise_ms']))
    need(any(float(r['fixed_spare_mA'])<0<float(r['scaled_spare_mA']) for r in rows),'failed charge control')
    rows=read('dump')
    need(len(rows)==32 and min(float(r['energy_only_spare_us'])for r in rows)<0,'late energy control')
    for r in rows:
        equal(4200.-1000.*float(r['freewheel_ms']),float(r['freewheel_spare_us']),1.e-5)
        need(float(r['branch_mJ'])>0 and float(r['Q152_mJ'])>0,'dissipation')


def signals():
    w=read('step')
    a=read('returns')
    need(len(w)==73 and sum(int(r['steps'])for r in w)==69*33+4*256,'step count')
    need(len(a)==209,'AC coverage')
    for dataset,total,hashed in ((w,'steps','steps_sha256'),(a,'cases','records_sha256')):
        for r in dataset:
            need(len(r[hashed])==64,'solver result digest')
            need(int(r['hot_count'])+int(r['cold_count'])==int(r[total]),'thermal split')
            need(int(r['hot_misses'])+int(r['cold_misses'])==int(r['misses']),'thermal misses')
            for field,level in (('local',53.),('remote',38.),('socket',12.)):
                col='C803_bank_uF' if field=='socket' else field+'_uF'
                equal(float(r[col])-level,float(r[field+'_spare_uF']),1.e-6)
            need(str(min(float(r[x+'_spare_uF']) for x in ('local','remote','socket'))>=0)==r['all_floors'],'independent cap limits')
    p={(r['test'],r['kind']):r for r in w}
    q={(r['test'],r['Z'],r['sweep']):r for r in a}
    need(len(p)==len(w) and len(q)==len(a),'unique tests')
    need(float(p['aged-issued','screen']['low_mV'])<0 and
         float(q['mid-issued','equiv','primary']['phase_reserve_deg'])<0,'signed controls')
    for label in ('mid-issued','mid-155-201','aged-issued','aged-155-201'):
        v=p[label,'screen']
        u=q[label,'terminal','primary']
        print(label,'step min',round(min(float(v[k])for k in ('low_mV','high_mV')),4),
              'mV, terminal AC',round(float(u['phase_reserve_deg']),4),'deg spare, floors',v['all_floors'])


def main():
    ap=ArgumentParser(description=__doc__)
    mode=ap.add_mutually_exclusive_group()
    mode.add_argument('--full',action='store_true')
    mode.add_argument('--quick',action='store_true',help='integrity and independent bounds only, the default')
    ap.add_argument('--jobs',default=2,type=int,choices=(1,2))
    ap.add_argument('--write',action='store_true',help='regenerate after full computation only')
    ap.add_argument('--table',type=Path,default=P.parent/'bias-HOLD.csv')
    a=ap.parse_args()
    need(a.full or not a.write,'use --full for writes')
    path=a.table.resolve()
    need(path.name=='bias-HOLD.csv','joint table path')
    if not a.write:
        receipt(path.parent,False)
    import bank_heat
    if a.full:
        if hasattr(os,'nice') and os.nice(0)<7:
            os.nice(7-os.nice(0))
        import model as m
        import ac,ramp,wave,burden,window,hold,tens,ten_start,sockets,mixed
        data=m.load_bias(path)
        m.dump('bank-heat',bank_heat.records(path.parent),a.write)
        m.dump('draw',burden.source(data,path.parent),a.write)
        m.dump('dump',burden.residual(),a.write)
        m.dump('TV',window.demand(data),a.write)
        m.dump('window',window.ceiling(),a.write)
        m.dump('lower',window.k10_floor(),a.write)
        m.dump('late',hold.audit(),a.write)
        m.dump('reverse',hold.reverse(),a.write)
        m.dump('returns',ac.solve(data),a.write)
        ten=tens.read_ten(path.parent)
        m.dump('ten-floors',tens.sweep_floor(ten),a.write)
        m.dump('ten-returns',tens.ac_panel(ten),a.write)
        m.dump('ten-start',ten_start.simulate(ten,a.jobs),a.write)
        m.dump('ten-steps',tens.step_panel(ten,a.jobs),a.write)
        m.dump('ten-sockets',sockets.solve(ten,a.jobs),a.write)
        both=data|ten
        m.dump('mixed-floors',mixed.floors(both),a.write)
        m.dump('mixed-returns',mixed.frequency(both),a.write)
        m.dump('mixed-steps',mixed.dynamics(both,a.jobs),a.write)
        m.dump('mixed-start',mixed.starts(both,a.jobs),a.write)
        m.dump('starts',ramp.simulate(a.jobs),a.write)
        m.dump('step',wave.solve(data,a.jobs),a.write)
        wave.check(read('step'))
    starts()
    charge()
    signals()
    import checks
    checks.check()
    checks.joint(path.parent)
    checks.thermal(path.parent)
    if a.write:
        receipt(path.parent,True)
    print("HOLD. Issued board and unfitted capacitance study.")


if __name__=='__main__':
    main()

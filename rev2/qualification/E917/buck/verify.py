"""E917 buck evidence replay. A successful check expressly preserves HOLD."""
import argparse
import concurrent.futures
import csv
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

sys.dont_write_bytecode=True
import design
import inlet
import loop
import protection
from inlet import HERE,require

GENERATED='divider thermal logic timing startup thresholds slew loop loop-extrema phases runs edges transitions inlet'.split()


def read(name,folder=HERE):
    with (folder/name).open() as f:
        rows=list(csv.DictReader(f))
    require(rows and all(None not in row and None not in row.values() for row in rows),name)
    return rows


def components(xml):
    parts={}
    for comp in xml.findall('components/comp'):
        ref=comp.get('ref')
        require(ref not in parts,'duplicate designator')
        parts[ref]=(comp.findtext('value'),comp.findtext('fields/field[@name="MPN"]'),comp.findtext('footprint'))
    pins={}
    for net in xml.findall('nets/net'):
        name=net.get('name')
        require(name not in ('5V_SHUNT_ANODE','5V_RIPPLE'),'stale COT net')
        for node in net.findall('node'):
            r,p=node.get('ref'),node.get('pin')
            if not p.isdigit():
                continue
            key=(r,int(p))
            require(key not in pins or pins[key]==name,'conflicting pin')
            pins[key]=name
    return parts,pins


def validate_net(xml):
    parts,pins=components(xml)
    expected=read('bindings-HOLD.csv')
    require(len(expected)==100,'binding inventory')
    require(not parts.keys()&set('U122 R121 R124 C125 C126 R129 R137 C130'.split()),'stale COT parts')
    require(parts['U121'][1]=='LM76002QRNPRQ1' and parts['L121'][1]=='7443551181','converter')
    require(parts['R138'][1]=='RNCF0603BKE15R0','trim')
    require(parts['C135'][1]==parts['C139'][1]=='GRM1885C1H220JA01D','CFF')
    require(pins['U121',8]==pins['U121',17]=='5V_VCC','mode')
    require(pins['U121',9]=='GND' and pins['U121',10].startswith('unconnected-'),'BIAS / RT')
    require(pins['U123',5]==pins['D122',1]==pins['R132',1]=='5V_SUP_BIAS','clamp')
    require(pins['U405',1]==pins['C408',1]=='3V3_VIN' and pins['U405',3]==pins['U151',11],'backup feed')
    for row in expected:
        r=row['ref']
        require(parts[r]==(row['value'],row['MPN'],row['footprint']),r+' part')
        known={int(x.split('=')[0]):x.split('=',1)[1] for x in row['connections'].split()}
        observed={p:v for (ref,p),v in pins.items() if ref==r}
        require(known==observed,r+' connectivity')
    return len(expected)


def check(path):
    xml=ET.parse(path)
    count=validate_net(xml)
    for q,field,value,why in [
        ('nets/net/node[@ref="U121"][@pin="17"]','pin','999','mode'),
        ('components/comp[@ref="C139"]/fields/field[@name="MPN"]',None,'100p trial','CFF')]:
        element=xml.find(q)
        previous=element.get(field) if field else element.text
        if field:
            # Move SYNC to GND without changing the rest of the circuit.
            old_net=next(n for n in xml.findall('nets/net') if element in list(n))
            gnd=xml.find('nets/net[@name="GND"]')
            old_net.remove(element)
            gnd.append(element)
        else:
            element.text=value
        try:
            validate_net(xml)
        except ValueError as exc:
            require(str(exc)==why,('mutation diagnostic',str(exc)))
        else:
            raise ValueError('accepted '+why)
        if field:
            gnd.remove(element)
            old_net.append(element)
        else:
            element.text=previous
    validate_net(xml)
    print(count,'native component bindings and two refusal controls checked')


def audit(folder):
    get=lambda n:read(n+'-HOLD.csv',folder)
    stim=read('stimuli.csv')
    r={q['case']:q for q in get('runs')}
    require(len(r)==len(stim)==62 and set(r)=={q['case'] for q in stim},'stimuli coverage')
    p=get('phases')
    index={(a['case'],a['phase']):a for a in p}
    require(len(index)==len(p),'phase identity')
    for a in p:
        low=min(float(a[x+'_min']) for x in 'PAST')
        high=max(float(a[x+'_max']) for x in 'PAST')
        require(abs(min(low-4.9005,5.0995-high)*1000-float(a['rail_spare_mV']))<.00002,'voltage margins')
        require(abs(930-float(a['load_peak_mA'])-float(a['load_spare_mA']))<1e-6,'load margins')
        require(abs(930-float(a['IL_mean_plus_error_mA'])-float(a['IL_spare_mA']))<1e-6,'mean margins')
    for case,a in r.items():
        phases=[q for q in p if q['case']==case]
        require(sum(int(q['HS']) for q in phases)==int(a['pulses']),'pulse accounting')
        require(a['termination']=='completed' and float(a['stress_ms'])>0,'simulation progress')
        require(int(a['limit_hits'])==int(a['blocked'])==int(a['short_pairs'])==0,'unexpected interruption')
        require(float(a['min_pair_ns'])>=1001+2*float(a['dt_max_ns']),'recurrence')
        require(float(a['max_resid_nA'])<10,'integrated KCL')
        require(float(a['write_lead_ms'])>=20,'stress dwell')
        require(a['pre_CORE_violations']=='0','CORE rise')
        require(float(a['write_charge_peak_mA'])<=.5 and float(a['write_bulk_peak_mA'])<=5,'bulk gate proxy')
    service=index['service14','write']
    require(service['HS']=='500' and 1<float(service['iL_max_A'])<1.1,'14V witness')
    require(float(service['load_peak_mA'])<930 and float(service['FBpp_mV'])<13,'preserve FB finding')
    require(float(index['combined912','write']['load_peak_mA'])>930,'lost current excursion')
    require(float(index['extraLocal912','write']['IL_spare_mA'])<0,'lost overhead control')
    require(float(index['hotFine16','charge']['rail_spare_mV'])>0 and
            float(index['directBackup','charge']['rail_spare_mV'])<0,'feed distinction')
    require(float(r['partialSS']['avg25_fall_mV'])>20,'partial ramp control')
    require(float(r['service14']['PG5_ms'])<float(r['service14']['first_guard_ms'])<float(r['service14']['CORE_ms']),'PG sequencing')
    require(r['control8']['disables']=='0' and r['chatter5']['disables']=='2','dip controls')
    require(r['crank5']['reset_count']=='1' and float(r['crankLate']['stress_after_return_ms'])>900,'recovery scaffolding')
    require(float(r['crank5']['store_at_restart_V'])<float(r['retained_crank5']['store_at_restart_V']),'discharge')
    require(float(index['maxLDO','charge']['rail_spare_mV'])>float(index['oldTrim_maxLDO','charge']['rail_spare_mV']),'trim benefit')
    require(int(r['service14']['strict_misses'])>0 and float(r['service14']['min_mismatch_mV'])>2,'mismatch control')
    require(r['guideFF']['HS_off_floor']!='0','CFF rejection')
    for q in get('edges'):
        if float(q['elapsed_from_previous_start_ns']):
            require(float(q['elapsed_from_previous_start_ns'])>=1001,'edge record')
        require(float(q['on_ns'])>=95 and float(q['off_ns'])>=130-1e-5,'pulse identity')
    require(set(q['case'] for q in get('transitions') if q['event']=='LOAD_STRESS' and q['state']=='1')==set(r),'transition accounting')
    front=get('inlet')
    require(len(front)==24 and any(float(a['D101_spare_mV'])<0 for a in front),'D101 rejection')
    require(min(float(a['F1_spare_V']) for a in front if a['source_V']=='12.6')>0,'12.6 V installation')
    require(min(float(a['F1_spare_V']) for a in front if a['source_V']=='12.2')<0,'12.2 V rejection')
    require(max(float(a['all_peak_A']) for a in front)>40,'keep pulse hazards')
    th={a['case']:a for a in get('thresholds')}
    require(float(th['pickup']['VIN_V_max'])<8 and float(th['drop']['VIN_V_min'])>5,'UV bracket')
    require(min(float(a['absolute_spare_V']) for a in get('slew'))<0,'slew stress')
    m={(a['bank'],a['Cff_pF']):a for a in get('loop')}
    require(float(m['base','22']['min_clockwise_dB'])>6>float(m['base','100']['min_clockwise_dB']),'lead selection')
    require(float(m['stress','22']['min_clockwise_dB'])<6,'leg stress')
    heat=[a for a in get('thermal') if a['VIN']=='10' and a['load_A']=='0.93']
    require(min(float(a['F101_RMS_spare_A']) for a in heat)<0<max(float(a['F101_RMS_spare_A']) for a in heat),'hot RMS controls')
    print(len(r),'switched cases,',len(p),'phases,',len(front),'inlet cases. Controls and open findings retained.')


def switched(dest):
    exe=dest/'switched'
    subprocess.run([os.environ.get('CXX','g++'),'-std=c++17','-O3','-ffp-contract=off','-Wall','-Wextra','-Werror',
                    str(HERE/'switched.cpp'),'-o',str(exe)],check=True)
    subprocess.run([exe,HERE/'stimuli.csv',dest],check=True,timeout=300)


def compare(name,dest):
    f=name+'-HOLD.csv'
    refs=read(f)
    current=read(f,dest)
    require(len(refs)==len(current),name+' row count')
    for i,(before,after) in enumerate(zip(refs,current)):
        require(list(before)==list(after),name+' columns')
        for k,v in before.items():
            if after[k]!=v:
                require(math.isclose(float(v),float(after[k]),abs_tol=1e-7,rel_tol=1e-7),(name,i,k,v,after[k]))


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--netlist',type=Path,default=HERE.parent/'checks/native.xml')
    p.add_argument('--replay',action='store_true',help='rebuild all tables in a temporary directory')
    a=p.parse_args()
    check(a.netlist)
    audit(HERE)
    if a.replay:
        with tempfile.TemporaryDirectory(prefix='e917-buck-') as tmp:
            dest=Path(tmp)
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                sp=pool.submit(inlet.spice,dest)
                sw=pool.submit(switched,dest)
                for module in (design,loop,protection):
                    module.run(dest)
                sw.result()
                inlet.write(dest/'inlet-HOLD.csv',sp.result())
            audit(dest)
            for n in GENERATED:
                compare(n,dest)
        print('Fresh numerical replay matched',len(GENERATED),'tables')
    print('Evidence integrity only. HOLD.')


if __name__=='__main__':
    main()

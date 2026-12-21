"""E918 buck evidence replay. A successful check expressly preserves HOLD."""
import argparse
import copy
import csv
from pathlib import Path
import sys
import tempfile
import xml.etree.ElementTree as ET

sys.dont_write_bytecode=True
import rebuild
from comparison import calculate, cross_solver, table, POSITIVE
from inlet import HERE,require,write

GENERATED='divider thermal logic timing startup SW load thresholds slew slew-trace loop loop-extrema loop-selected phases runs edges transitions inlet inlet-edges inlet-trace replay39 replay39-edges replay39-trace ceiling recorder'.split()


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
    require(len(expected)==len(set(r['ref'] for r in expected))==114,'binding inventory')
    gone='U122 R121 R124 C125 C126 R129 R137 C130 C166 C167 C169 C206 Q154 Q155 Q156 R158 R168 R169 R170 R171 R172 R173 U153 U155'
    require(not parts.keys()&set(gone.split()),'removed parts')
    for r,part in dict(U121='LM76002QRNPRQ1',L121='7443551181',
            R138='RNCF0603BTE15R8',R122='RNCF0805TKW2K49',R123='RNCF0603TKW10K0',
            C135='GRM1885C1H220JA01D',C139='GRM1885C1H680JA01D',R125='RT1206BRD0718KL',
            R126='CRCW06032K20FKEA',Q121='BSS123Q-7',C132='GRM1885C1H102JA01D',
            C802='C0603C102F5GACAUTO',C805='C0603C152F5GACAUTO',
            C134='GRM1885C1H102JA01D',C140='CL32B226KAJNNNE',U801='TPS22917DBVR').items():
        require(parts[r][1]==part,r+' MPN')
    require(pins['C802',1]==pins['C805',1]==pins['U801',4]=='SD_SLEW' and
            pins['C802',2]==pins['C805',2]=='+3V3','card CT')
    require(pins['U121',8]==pins['U121',17]=='5V_VCC','mode')
    require(pins['U121',9]=='GND' and pins['U121',10].startswith('unconnected-'),'BIAS / RT')
    require(pins['U123',5]==pins['D122',1]==pins['R132',1]=='5V_SUP_BIAS','clamp')
    require(pins['U405',1]==pins['C408',1]=='3V3_VIN' and
            pins['U405',3]==pins['U121',16]==pins['U151',8]=='CORE_RAILS_GOOD','backup sequencing')
    require([pins['Q121',n] for n in (1,2,3)]==['5V_UV_RELEASE','5V_EN','5V_VIN'],'follower')
    require(pins['R125',2]==pins['R126',2]=='GND','pulldowns')
    require(pins['C140',1]==pins['C1401',1]==pins['L121',2]=='5V_SOURCE','local HF')
    for row in expected:
        r=row['ref']
        require(parts[r]==(row['value'],row['MPN'],row['footprint']),r+' part')
        known={int(x.split('=')[0]):x.split('=',1)[1] for x in row['connections'].split()}
        observed={p:v for (ref,p),v in pins.items() if ref==r}
        require(known==observed,r+' connectivity')


def refuses(fn,reason):
    try:
        fn()
    except ValueError as exc:
        require(reason in str(exc),('mutation diagnosis',str(exc),reason))
        return
    raise ValueError('accepted '+reason)


def check(path):
    source=ET.parse(path)
    validate_net(source)
    for ref,pin,net,why in [('U121',17,'GND','mode'),('U405',3,'3V3_BUCK_ENABLE','backup sequencing'),
                            ('Q121',2,'5V_VIN','follower'),('R125',2,'5V_EN','pulldowns'),
                            ('C140',1,'+5V','local HF')]:
        xml=copy.deepcopy(source)
        node=xml.find(f'nets/net/node[@ref="{ref}"][@pin="{pin}"]')
        original=next(n for n in xml.findall('nets/net') if node in list(n))
        original.remove(node)
        xml.find(f'nets/net[@name="{net}"]').append(node)
        refuses(lambda:validate_net(xml),why)
    for ref in ('C139','R138','R122','R123'):
        xml=copy.deepcopy(source)
        xml.find(f'components/comp[@ref="{ref}"]/fields/field[@name="MPN"]').text='retired'
        refuses(lambda:validate_net(xml),ref+' MPN')
    print('114 native bindings, nine mutation refusals')


def positive(r,stages):
    require(r['termination']=='completed','simulation')
    require(float(r['traffic_ms'])>0 and float(r['write_lead_ms'])>=20,'dwell')
    require(r['recording']=='eligible' and int(r['strict_misses'])==0 and
            int(r['strict_eligible_samples'])>0 and float(r['write_valid_us'])>=999.999
            and float(r['write_fault_us'])==0 and float(r['write3charge_mA'])<=.5,'eligibility')
    require(float(r['peak_A'])<=1.25 and float(r['negative_A'])> -2.5,'peak')
    require(float(r['U405_line_floor_V'])>=4.60 and float(r['core_spare_mV'])>=0,'rails')
    require(float(r['minimum_effective_off_spare_ns'])>=0 and int(r['HS_off_floor'])==0,'off time')
    require(float(r['max_shutdown3V3_V'])<=.3,'discharge')
    require(float(r['avg25_fall_mV'])==0 and int(r['pre_CORE_violations'])==0,'start')
    require(float(r['traffic_ms'])+8<5000,'start budget')
    if float(r['dip_V'])>0:
        require(float(r['return_valid_us'])>=999.999 and float(r['return_fault_us'])==0
            and 0<=float(r['traffic_after_return_ms'])<4997,'recovery')
    for stage in ['charge','idle','step','write','release','reload']:
        q=stages[stage]
        for n in 'PAST':
            require(4.9005<=float(q[n+'_min'])<=float(q[n+'_max'])<=5.0995,'regulation')
        require(float(q['X_min'])>=4.65,'X')
        require(all(float(q[k])<=930 for k in ('load_peak_mA','IL_mean_plus_error_mA','avg25_load_peak_mA')),
                '930 mA')


def slew_limits(q):
    require(float(q['above_VIN_V'])<=.3 and float(q['EN_low'])>=-.3,'EN')
    require(float(q['VDD_high'])<=36 and float(q['VDD_low'])>=-.3,'bias')
    require(float(q['OUTA_high'])<=25 and -.3<=float(q['INA_min'])<=float(q['INA_max'])<=6.5,'supervisor')
    require(-20<=float(q['VGS_low'])<=float(q['VGS_high'])<=20,'Vgs')
    require(q['sequence']==('rise fall rise' if float(q['retry_us']) else 'rise fall'),'switches')
    require(float(q['EN_before_release'])<=.3,'startup')


def curves(folder):
    r={q['case']:q for q in table('runs',folder)}
    phases=table('phases',folder)
    p={n:{} for n in r}
    for q in phases:
        p[q['case']][q['phase']]=q
        lo=min(float(q[x+'_min']) for x in 'PAST')
        hi=max(float(q[x+'_max']) for x in 'PAST')
        require(abs(min(lo-4.9005,5.0995-hi)*1000-float(q['rail_spare_mV']))<.00002,'voltage margins')
        require(abs(930-float(q['load_peak_mA'])-float(q['load_spare_mA']))<1e-6,'load margins')
        require(abs(930-float(q['IL_mean_plus_error_mA'])-float(q['IL_spare_mA']))<1e-6,'mean margins')
    inputs=read('stimuli.csv')
    require(len(inputs)==len(r)==398 and len(phases)==2946,'inventory')
    old=read('../../E917/buck/comparison-HOLD.csv')
    base={q['case'] for q in old if q['study']=='service study'}
    require(base=={k for k,x in r.items() if x['study']=='service_study'} and len(base)==32,'service coverage')
    for group in ('submitted','K100ppm500','K100ppm500_solder','priorK100ppm500','priorK125ppm1000'):
        require(all(group+'_'+k in r for k in base),'drift coverage')
    for c in inputs:
        name=c['case']
        q=r[name]
        require(c['study']==q['study'] and float(c['Cff_pF'])==float(q['Cff_pF']),'stimulus')
        require(sum(int(s['HS']) for s in p[name].values())==int(q['pulses']),'pulse accounting')
        require(int(q['limit_hits'])==int(q['blocked'])==int(q['short_pairs'])==0,'pulse rejection')
        require(float(q['min_pair_ns'])>=1001+2*float(q['dt_max_ns']),'recurrence')
        require(float(q['max_resid_nA'])<10 and q['termination']=='completed','state')
        if q['study'] in POSITIVE:
            require(c['U405_route']=='3' and float(c['trim_ohm'])==15.8 and 63.92<=float(c['Cff_pF'])<=72.08,'candidate')
            require(float(c['SD_A'])>=.0036 and float(c['cap3_uF'])>=161.945,'charge budget')
            positive(q,p[name])
        if name in base:
            require(float(c['leg_error'])>=.00135 and float(c['trim_error'])>=.007125,'life budget')
    a=r['service14']
    require(p['service14']['write']['HS']=='500' and a['strict_eligible_samples']=='500','14 V service')
    require(float(a['PG5_ms'])<float(a['first_guard_ms'])<float(a['RUN_ms'])<float(a['CORE_ms'])<float(a['traffic_ms']),'PG order')
    require(r['control8']['disables']=='0' and r['chatter5']['disables']=='2' and r['crank5']['reset_count']=='1','dip controls')
    require(float(p['overlap_nomLDO']['charge']['load_peak_mA'])>930 and
            float(p['overlap_maxLDO']['charge']['rail_spare_mV'])<0,'concurrent-start control')
    require(r['inclusive912_service14']['recording']=='refused' and
            float(p['inclusive912_service14']['write']['load_peak_mA'])>930,'ceiling control')
    require(float(r['partialSS']['avg25_fall_mV'])>20 and
            float(r['retained_crank5']['max_shutdown3V3_V'])>.3,'fault controls')
    require(float(p['service14']['write']['FBpp_mV'])<13,'legacy diagnostic')
    for x in table('edges',folder):
        if float(x['elapsed_from_previous_start_ns']):
            require(float(x['elapsed_from_previous_start_ns'])>=1001,'edge witness')
        require(float(x['on_ns'])>=95 and float(x['off_ns'])>=130-1e-5,'pulse identity')
    rises=[e for e in table('transitions',folder) if e['event']=='TRAFFIC' and e['state']=='1']
    require(set(e['case'] for e in rises)==set(r),'traffic events')
    require(all(e['RUN']==e['CORE']==e['CPU']=='1' and float(e['valid_dwell_us'])>=20000 for e in rises),'traffic interlock')
    for key,v,why in [('recording','refused','eligibility'),('write_lead_ms','19.99','dwell'),
                       ('peak_A','1.251','peak'),('max_shutdown3V3_V','.301','discharge')]:
        refuses(lambda:positive(dict(a,**{key:v}),p['service14']),why)
    for key,v,why in [('A_min','4.90049','regulation'),('T_max','5.09951','regulation'),('load_peak_mA','930.01','930 mA')]:
        altered=copy.deepcopy(p['service14']);altered['write'][key]=v
        refuses(lambda:positive(a,altered),why)
    media=table('recorder',folder)
    fitted=[x for x in media if x['CT_pF']=='2500' and x['tol_pct']=='2']
    require(len(media)==92 and len(fitted)==24,'card scenarios')
    for x in fitted:
        require(x['electrical_screen']=='True' and x['no_cuts']=='True' and float(x['t90_spare_ms'])>0 and
                float(x['minimum_socket_wait_ms'])>=19.999999 and float(x['qualified_us'])>=999.999
                and float(x['IL_high_A'])<=1.25 and float(x['prewrite_peak_mA'])<=930,'card sequence')
    for ct in ('1000','2200','2400','2700'):
        require(any(x['CT_pF']==ct and x['electrical_screen']=='False' for x in media),'card refusal '+ct)
    print('398 runs, 2946 phases, 32 original service cases, seven refusal checks')


def analog(folder):
    slews=table('slew',folder)
    require(len(slews)==100,'slew set')
    for q in slews:
        if float(q['VIN'])<=16:
            slew_limits(q)
    refuses(lambda:slew_limits(dict(slews[0],above_VIN_V='.301')),'EN')
    refuses(lambda:slew_limits(dict(slews[0],EN_low='-.301')),'EN')
    th={a['case']:a for a in table('thresholds',folder)}
    require(float(th['pickup']['VIN_V_max'])<8 and float(th['drop']['VIN_V_min'])>5,'UV bracket')
    require(float(th['release']['EN_plus400mV_V_min'])>1.25 and
            min(float(x['EN_off_spare']) for x in th.values())>0,'gate threshold')
    for name in ('inlet','ceiling'):
        front=table(name,folder)
        require(any(float(a['D101_spare_mV'])<0 for a in front),'D101 rejection')
        install=[a for a in front if a['condition'] in ('installation screen','key cycle')]
        require(min(float(a['F1_spare_V']) for a in install if a['source_V']=='12.6')>0,'12.6 V installation')
        require(min(float(a['F1_spare_V']) for a in install if a['source_V']=='12.2')<0,'12.2 V rejection')
        require(max(float(a['loaded_A']) for a in install)<.8 and max(float(a['fuse_RMS_55_64']) for a in install)<.6,'inlet loaded')
        require(min(float(a['EN_abs_spare']) for a in install)>0,'inlet EN')
    require(max(float(a['all_peak_A']) for a in table('inlet',folder))>40,'pulse control')
    old=read('../../E917/buck/inlet-HOLD.csv')
    require(old==table('replay39',folder)[:24],'pinned solver mismatch')
    m={(a['bank'],a['Cff_pF']):a for a in table('loop',folder)}
    for ff in ('63.92','64.6','68','71.4','72.08'):
        z=m['base',ff]
        require(all(int(z[k])==0 for k in ('PM_misses','clockwise_misses','fc_misses','positive_closed_RHP','crossing_count_misses')),'loop limits')
    require(float(m['base','22']['min_PM_deg'])<45 and float(m['stress','68']['min_clockwise_dB'])<6,'AC controls')
    require(int(m['base','3300']['positive_closed_RHP'])>0,'Nyquist control')
    print('Local slew, input, loop and pinned solver checks passed. Fault and ESR exceptions apply.')


def compare_file(folder,name):
    path=name+'-HOLD.csv'
    require((HERE/path).read_bytes()==(folder/path).read_bytes(),path+' differs')


def derived():
    with tempfile.TemporaryDirectory(prefix='buck-compare-') as tmp:
        folder=Path(tmp)
        cases=calculate()
        require(sum(x['study'] in POSITIVE for x in cases)==209,'positive set')
        require(all(x['switched_screen']=='within modeled limits' for x in cases if x['study'] in POSITIVE),'service screen')
        differences,events=cross_solver(HERE)
        require(sum(x['solver']=='44.2' and x['revision']=='E917' and x['row']<24 for x in differences)==25,'historical discrepancy')
        require(all(not x['changed_margin_sign'] for x in differences),'solver margin reversal')
        for name,rows in [('comparison',cases),('solver-deltas',differences),('key16',events)]:
            write(folder/(name+'-HOLD.csv'),rows)
            compare_file(folder,name)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--netlist',type=Path,default=HERE.parent/'checks/native.xml')
    p.add_argument('--replay',action='store_true',help='rebuild the 25 core tables with ngspice 39')
    p.add_argument('--compare',type=Path,help='check a scratch rebuild from rebuild.py')
    a=p.parse_args()
    check(a.netlist)
    curves(HERE);analog(HERE);derived()
    def replay(folder):
        curves(folder);analog(folder)
        for name in GENERATED:
            compare_file(folder,name)
        print(len(GENERATED),'fresh core tables match byte for byte')
    if a.compare:
        replay(a.compare)
    if a.replay:
        with tempfile.TemporaryDirectory(prefix='e918-buck-') as tmp:
            dest=Path(tmp);rebuild.run(dest);replay(dest)
    print('Engineering witness only. Ordering and manufacturing HOLD.')


if __name__=='__main__':
    main()

"""E920 buck evidence replay. A successful check expressly preserves HOLD."""
import argparse
import math
import copy
import csv
from pathlib import Path
import sys
import tempfile
import xml.etree.ElementTree as ET

sys.dont_write_bytecode=True
import rebuild
import sensor_map
import recorder
import physical
import sd_ramp
import branches
import extracted
import vin_route
from installed import passes as ac_acceptance
import y_route
import slew_solver
from comparison import calculate, cross_solver, table, POSITIVE
from inlet import HERE,require,write

GENERATED='divider thermal logic timing startup SW load thresholds slew slew-trace loop loop-extrema loop-selected phases runs edges transitions inlet inlet-edges inlet-trace ceiling recorder coupled history bias envelope ESR alternatives alternative-switched crossed intermediate shunt physical tolerance dense pull independent-EN thresholds4 r126-only installed branch-ac energy gps-path lifecycle prebias independent-R128 sd-ramp branches extracted forced damping vin-route vin-transition vin-resolution y-route terminal-ac overlap display ingress ingress-edges collapse'.split()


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
    require(len(expected)==len(set(r['ref'] for r in expected))==215,'binding inventory')
    gone='U122 R121 R124 C125 C126 R129 R137 C130 C166 C167 C169 C206 Q154 Q155 Q156 R158 R168 R169 R170 R171 R172 R173 U153 U155 C176 R178 R179 R180 R181 R182 U156'
    require(not parts.keys()&set(gone.split()),'removed parts')
    for r,part in dict(U121='LM76002QRNPRQ1',L121='7443551221',
            R138='RNCF0603BTE15R8',R122='RNCF0805TKW2K49',R123='RNCF0603TKW10K0',
            C135='GCM1885C2A151FA16D',C139='CGA3E2C0G1H390JT0Y0N',R125='TNPU120619K1BZEN00',
            R128='WSL1206R0390FEA',R131='WSLP0603R0470FEA',R136='WSLP0603R0470FEA',
            U151='TPS57112CQRTERQ1',R184='CRM2512-FX-4R70ELF',R165='CRM2512-FX-4R70ELF',
            R132='RNCF0603TKW10K0',R133='RN73H1JTTD3322A05',R185='RNCF0603TKW10K0',R134='TNPU06032K87AZEN00',R135='RTT032005FTP',
            R807='CRCW060347R0FKEA',R809='TNPW06031K05BEEA',R822='CRCW0603150RFKEAHP',
            C812='GCM188R71H104KA57D',U806='TS3USB221AQRSERQ1',
            R810='TNPW06037K68BEEA',R811='TNPW06034K53BEEA',R812='PLTU0805U1003LST5',R813='RNCF0603TKW10K0',
            R814='RN73H1JTTD3322A05',R815='RNCF0603TKW10K0',R816='RN73H1JTTD4072A05',
            R819='RNCF0603TKW10K0',R820='RNCF0603TKW10K0',R821='CPF0603B14R3E1',
            R817='RNCF0603TKW10K0',R159='TNPW06031K13BEEA',R166='TNPW0603619RBEEA',
            R164='TNPW06034K42BEEA',R167='TNPW06032K32BEEA',R183='RT0603BRD0719K1L',
            C153='GRM1885C1H103JA01D',C177='GCM1885C1H182FA16J',C178='C0603C750F1GACTU',
            C179='MCAST32MSB7226KPNA01',U1402='TPS3808EG33DBVRQ1',R1405='TNPW0603180KBEEA',
            R1406='TNPW060390K9BEEA',C1410='GCM188R71H104KA57D',R808='TNPW060353K6BEEA',
            R175='RT0805BRD07232KL',R177='WSLP0603R0330FEA',R176='WSLP0603R0330FEA',C175='MCAST32MSB7226KPNA01',
            R401='CRCW06030000Z0EA',R151='WSL1206R1500FEA',R906='CRCW06031R00FKEA',
            C138='C0805X223J5GECAUTO',R126='CRCW06032K00FKEA',Q121='BSS123Q-7',C132='C0603C152F5GACAUTO',
            C141='GRM1885C1H222JA01D',R140='RC0603FR-07680KL',
            C802='C0603X472F5GACAUTO',C805='C0603X472F5GACAUTO',C811='GCM1885C2A160FA16D',
            D122='BZT52H-A24-QX',C810='GCM1885C2A471FA16D',
            C134='GCM2195C1K512FA16J',C140='CL32B226KAJNNNE',U801='TPS22917DBVR').items():
        require(parts[r][1]==part,r+' MPN')
    require(pins['C802',1]==pins['C805',1]==pins['U801',4]=='SD_SLEW' and
            pins['C802',2]==pins['C805',2]=='+3V3','card CT')
    require(pins['C812',1]==pins['C804',1]==pins['C803',1]==pins['U806',10]==
            pins['J801',4]==pins['R809',2]==pins['U801',6]=='SD_3V3' and
            pins['C812',2]==pins['C804',2]==pins['C803',2]==pins['U806',5]==
            pins['U806',6]==pins['R822',2]==pins['R809',1]=='GND'and
            pins['U806',8]==pins['J801',5]=='SD_CLK'and pins['R807',1]=='SD_CLK_MCU'and
            pins['R807',2]==pins['U806',3]=='SD_CLK_LINK'and pins['U806',9]=='SD_BUS_ON'and
            pins['U806',1]==pins['R822',1]=='SD_CLK_SINK','socket clock')
    require(pins['U121',8]==pins['U121',17]=='5V_VCC','mode')
    require(pins['U121',9]=='GND' and pins['U121',10].startswith('unconnected-'),'BIAS / RT')
    require(pins['U123',5]==pins['D122',1]==pins['R132',1]=='5V_SUP_BIAS'and pins['D122',2]=='GND','clamp')
    require(pins['U405',1]==pins['C408',1]==pins['R415',2]=='GPS_VIN' and pins['R415',1]=='3V3_VIN' and
            pins['U405',3]==pins['U406',4]=='GPS_EN' and pins['U406',6]==pins['U121',16]==pins['U151',14]=='CORE_RAILS_GOOD','backup sequencing')
    require([pins['Q121',n] for n in (1,2,3)]==['5V_UV_RELEASE','5V_EN','5V_VIN'],'follower')
    require(pins['R140',1]=='5V_VIN' and pins['R140',2]==pins['C132',1]==pins['U121',18]=='5V_EN'
            and pins['C141',1]=='5V_UV_RELEASE' and pins['C132',2]==pins['C141',2]=='GND','enable filter')
    require(pins['R125',2]==pins['R126',2]=='GND','pulldowns')
    require(pins['C140',1]==pins['C1401',1]==pins['L121',2]=='5V_SOURCE','local HF')
    require(pins['C175',1]==pins['U151',1]==pins['U151',2]==pins['U151',16]=='3V3_VIN' and
            pins['C175',2]==pins['R176',1]=='C175_RETURN' and pins['R176',2]=='GND','Y damping')
    require(pins['R153',2]==pins['R177',1]=='3V3_SERIES' and pins['R177',2]=='+3V3','logic damping')
    require(pins['R175',1]==pins['U151',8]=='3V3_RT' and pins['R175',2]=='GND','U151 clock')
    require(pins['U151',7]==pins['R183',1]==pins['C178',1]=='3V3_COMP'and
            pins['U151',9]==pins['C153',1]=='3V3_SS'and
            pins['U151',15]==pins['R166',2]==pins['R167',1]=='3V3_BUCK_ENABLE'and
            all(pins['U151',k]=='GND'for k in (3,4,5,17)),'secondary control')
    require(pins['R165',1]==pins['R184',1]==pins['C179',1]=='3V3_SOURCE'and
            pins['R165',2]==pins['R184',2]==pins['Q152',3]=='3V3_DISCHARGE_DRAIN','secondary dump')
    require(pins['R812',1]=='5V_VIN'and pins['R812',2]==pins['R819',1]=='/Storage/SD_Interlock/INPUT_MON_MID'
            and pins['R813',2]==pins['R821',1]=='/Storage/SD_Interlock/MON_RETURN'
            and pins['R821',2]==pins['C811',2]=='GND'
            and pins['R819',2]==pins['C811',1]==pins['R813',1]==pins['U804',3]=='INPUT_MON'
            and pins['R814',2]==pins['R820',1]=='/Storage/SD_Interlock/SD_REF_MID'
            and pins['R820',2]==pins['R815',1]==pins['U804',2]==pins['U804',6]==pins['C810',1]=='SD_REF'and
            pins['C810',2]=='GND','inlet monitor')
    require(pins['R133',1]=='5V_VIN'and pins['C134',1]==pins['C135',2]==pins['R135',2]==
            pins['R134',1]==pins['R185',2]=='5V_UV_SENSE'and
            pins['R133',2]==pins['R185',1]=='/Power_5V/5V_UV_MID' and
            pins['R135',1]==pins['C135',1]==pins['R125',1]==pins['R132',2]=='5V_UV_RELEASE','trip network')
    require(not {'C505','C506'}.intersection(parts),'retired port capacitors')
    sensor_map.nets(lambda ref,pin:pins[ref,int(pin)])
    for r,mpn in sensor_map.TYPES.items():
        require(parts[r][1]==mpn,r+' MPN')
    require(pins['R128',1]=='5V_SOURCE' and
            pins['R128',2]==pins['R151',1]==pins['R401',1]==pins['R906',1]==
            pins['U1401',12]==pins['U1401',13]==pins['C1402',1]==pins['C1408',1]=='+5V' and
            pins['R401',2]==pins['U403',1]==pins['C401',1]=='GPS_5V_IN','X split')
    require(pins['U801',3]==pins['U802',11]=='SD_SWITCH_ON' and
            pins['D802',3]==pins['C806',1]==pins['U802',14]=='SD_MUX_VDD','bus feed')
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
    for ref,pin,net,why in [('C501',2,'GND','sensor delay'),('U501',7,'CORE_RAILS_GOOD','sensor delay'),
                            ('C533',1,'OIL_5V','sensor delay'),('R531',1,'OIL_5V','sensor delay'),
                            ('R532',2,'GND','sensor delay'),('U121',17,'GND','mode'),('U405',3,'3V3_BUCK_ENABLE','backup sequencing'),
                            ('Q121',2,'5V_VIN','follower'),('R125',2,'5V_EN','pulldowns'),
                            ('C140',1,'+5V','local HF'),('R140',1,'GND','enable filter'),
                            ('C812',1,'+3V3','socket clock'),('R809',1,'SD_3V3','socket clock'),
                            ('U806',9,'GND','socket clock'),('R807',2,'SD_CLK','socket clock'),
                            ('R822',1,'SD_CLK','socket clock'),
                            ('C141',1,'5V_EN','enable filter'),('C802',2,'GND','card CT'),
                            ('R185',2,'GND','trip network'),('R821',1,'GND','inlet monitor'),
                            ('C811',1,'GND','inlet monitor'),('R819',2,'GND','inlet monitor'),
                            ('R820',1,'GND','inlet monitor'),
                            ('R176',1,'GND','Y damping'),('R177',1,'+3V3','logic damping'),('R175',1,'GND','U151 clock'),
                            ('R184',1,'GND','secondary dump'),('U151',7,'GND','secondary control'),
                            ('R815',1,'GND','inlet monitor'),('C810',1,'GND','inlet monitor'),
                            ('D122',2,'SD_REF','clamp'),('R134',1,'GND','trip network'),
                            ('U1401',14,'CORE_RAILS_GOOD','sensor delay'),
                            ('U1402',3,'CORE_RAILS_GOOD','sensor delay'),('U202',3,'+3V3','sensor delay'),
                            ('R1407',1,'SENSOR_GOOD','sensor delay'),('U1403',4,'SENSOR_ENABLE','sensor delay'),
                            ('R1408',1,'+3V3','sensor delay'),('Q1401',3,'SENSOR_REG','sensor delay'),
                            ('Q1402',1,'SENSOR_GOOD','sensor delay'),('R1409',1,'+5V','sensor delay'),
                            ('U802',1,'GND','sensor delay'),('C210',1,'GND','sensor delay'),
                            ('C211',2,'+3V3','sensor delay'),('C212',1,'SENSOR_GOOD','sensor delay'),
                            ('C1413',1,'+5V','sensor delay'),('C1411',2,'+3V3','sensor delay'),
                            ('C1412',1,'SENSOR_GOOD','sensor delay'),('C1409',2,'GND','sensor delay'),('U1402',4,'GND','sensor delay'),
                            ('R1406',2,'+3V3','sensor delay'),('C1410',1,'GND','sensor delay'),
                            ('R128',2,'GND','X split'),('C806',1,'+3V3','bus feed')]:
        xml=copy.deepcopy(source)
        node=xml.find(f'nets/net/node[@ref="{ref}"][@pin="{pin}"]')
        original=next(n for n in xml.findall('nets/net') if node in list(n))
        original.remove(node)
        xml.find(f'nets/net[@name="{net}"]').append(node)
        refuses(lambda:validate_net(xml),why)
    for ref in ('R807','R809','R822','U806','C812','R810','R811','R816','R185','R819','R820','R821','C811','C810','D122','C139','R138','R122','R123','C132','C802','C805','C141','R140','R126','R128',
                'U151','R165','R184','R125','R132','R133','R134','R135','C134','C135',
                'R812','R813','R814','R815','R817','R159','R164','R166','R167','R183',
                'C153','C177','C178','C179','U1402','R1405','R1406','C1410','R808',
                'R131','R136','C175','R175','R176','R177','L121','R401','R906','C138'):
        xml=copy.deepcopy(source)
        xml.find(f'components/comp[@ref="{ref}"]/fields/field[@name="MPN"]').text='retired'
        refuses(lambda:validate_net(xml),ref+' MPN')
    for ref in sorted(sensor_map.TYPES):
        xml=copy.deepcopy(source)
        xml.find(f'components/comp[@ref="{ref}"]/fields/field[@name="MPN"]').text='invalid'
        refuses(lambda:validate_net(xml),ref+' MPN')
    print('215 native bindings,',119+len(sensor_map.TYPES),'mutation refusals')


def positive(r,stages):
    require(r['termination']=='completed','simulation')
    require(float(r['traffic_ms'])>0 and float(r['write_lead_ms'])>=20,'dwell')
    require(r['recording']=='eligible' and int(r['strict_misses'])==0 and
            int(r['strict_eligible_samples'])>0 and float(r['write_valid_us'])>=999.999
            and float(r['write_fault_us'])==0 and float(r['write3charge_mA'])<=.5,'eligibility')
    require(all(0<=float(r[k])<=.930 for k in ('peak128_A','all128_A','cycle_probe_A',
            'write_probe_A','core_probe_A','first128_A')),'physical shunt')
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
            require(c['U405_route']=='3' and float(c['trim_ohm'])==15.8 and 36.66<=float(c['Cff_pF'])<=41.34,'candidate')
            require(float(c['SD_A'])>=.0036 and float(c['cap3_uF'])>=162.580,'charge budget')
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
    for k in ('peak128_A','all128_A','cycle_probe_A','write_probe_A','core_probe_A','first128_A'):
        refuses(lambda:positive(dict(a,**{k:'.9300001'}),p['service14']),'physical shunt')
    print('398 runs, 2946 phases, 32 original service cases, 13 refusal checks')


def media(folder):
    recorder.timing()
    rows=table('recorder',folder)
    archive=table('history',folder)
    old={r['case'] for r in read('../../E918/buck/stimuli.csv') if r['study']=='service_study'}
    initial=[r for r in archive if r['case'] in old]
    require(len(archive)==38 and len(initial)==len(old)==32 and {q['case'] for q in initial}==old,
            '32 service baselines')
    require([x['case'] for x in initial if x['winding_ok']=='False']==['upperLowC16'] and
            all(x['recording']=='eligible' for x in initial),'historical blind spot')
    q,z=[x for x in archive if x['case']=='upperLowC16_10_0.098']
    require(abs(float(q['IL_A'])-1.25432410)<1e-7 and abs(float(z['IL_A'])-1.22570719)<1e-7
            and abs(float(q['input_mA'])-920.701726)<1e-5,'original repair comparison')
    require(len(rows)==510,'card count')
    scenarios=recorder.scenarios()
    for row,(group,j) in zip(rows,scenarios,strict=True):
        require(row['group']==group and row['case']==j['source'] and int(row['attempts'])==j['attempts']
                and row['card']==j['mode'] and int(row['CT_pF'])==j['ct'] and float(row['wait_ms'])==j['wait']
                and int(row['tol_pct'])==j['tol'],'stimulus identity')
        require(abs(float(row['rise_us'])-j['edge']*j['ct']*(1-j['tol']*.01))<1e-4,'fast edge')
        require(abs(float(row['slow_t90_ms'])-j['ct']*.0076*(1+abs(j['tol'])*.01))<1e-6,'slow edge')
        require(abs(float(row['t90_spare_ms'])-j['wait']+float(row['slow_t90_ms']))<1e-6,'settle margin')
        require(str(recorder.good(row))==row['electrical_screen'],'card recomputation')
    forced=[x for x in rows if x['group'] not in ('control','sensitivity')]
    require(len(forced)==488 and all(x['CT_pF']=='9400' and x['defer_mA']=='0' and
            int(x['wait_ms'])==110 and float(x['minimum_socket_wait_ms'])>=110 and
            float(x['t90_spare_ms'])>34 for x in forced),'card sequence')
    require(sum(not recorder.good(q) for q in forced)==20 and
            max(float(q['inclusive128_A'])for q in forced)>.935,'forced-current controls')
    fitted=table('lifecycle',folder)
    require(len(fitted)==488 and all(q['powerModel']=='6' and float(q['card_uF'])==34.632 and
            q['conditional_screen']=='True' and physical.decision(q) and
            float(q['minimum_socket_wait_ms'])>=110 for q in fitted),'physical load sequence')
    keys='group case attempts card CT_pF tol_pct wait_ms rise_us pwm duty phase ns'.split()
    for old_case,new_case in zip(forced,fitted,strict=True):
        require(all(float(old_case[k])==float(new_case[k]) if k in ('pwm','duty','phase','ns')
                    else old_case[k]==new_case[k] for k in keys),'same card challenge')
    required={(x,str(n),m)for x in old for n in range(1,4) for m in 'XDNH'}
    require({(x['case'],x['attempts'],x['card']) for x in fitted if x['group']=='population'}==required,
            'full crossing')
    for c in fitted:
        if c['case']=='service14':
            require(int(c['HS'])==500 and float(c['qualified_us'])>=999.999,'14V traffic clock')
        if c['group']=='full':
            unskipped=next(x for x in fitted if x['case']==c['case'] and x['card']==c['card'] and
                           x['attempts']==c['attempts'] and x['group']=='population')
            require(c['skipped']=='0' and int(unskipped['skipped'])>0,'unskipped comparison')
            for key in ('IL_high_A','reg_peak_mA','sd_peak_mA','traffic_ms','minimum_guard_mV',
                        'inclusive128_A','cycle128_A','write128_A'):
                require(abs(float(c[key])-float(unskipped[key]))<=1e-6,'cycle skip '+key)
    require(any(x['group']=='control' and x['defer_mA']=='30' and float(x['inclusive128_A'])>.930
                and not recorder.good(x) for x in rows),'unproven quiet control')
    for ct in ('1000','2200','2500','4400','9400'):
        require(any(x['CT_pF']==ct and x['group']=='control' and not recorder.good(x) for x in rows),
                'card refusal '+ct)
    for k,v in [('minimum_socket_wait_ms','109.999'),('sd_IL_A','1.250001'),('sd_peak_mA','930.001'),
                ('min_off_spare_ms','-0.01'),('t90_spare_ms','-1'),('sd_Y','4.599'),('HS_off_floor','1'),
                ('core_mV','-.1'),('qualified_us','999.9'),('blocked','1'),('cuts','1'),
                ('raw128_A','.930001'),('cycle128_A','.930001'),('inclusive128_A','.930001'),
                ('sd128_A','.930001'),('write128_A','.930001'),('core128_A','.930001')]:
        require(not recorder.good(dict(fitted[0],**{k:v})),'false acceptance '+k)
    for key,value in [('regulated_X',4.8699),('GPS_min',4.8299),('U1401_min',4.6799),
                      ('analog_min',4.6499),('startup_Y',4.57999),('KCL_nA',10.1),
                      ('demand_minY',4.69999),('demand_minX',4.8699)]:
        require(not physical.decision(dict(fitted[0],**{key:value})),'branch acceptance '+key)
    print('488 physical sequences, original current misses, shunt and branch refusal controls checked.')


def system(folder):
    exact=table('independent-R128',folder)
    require(len(exact)==6 and exact[3]['core_incl']=='932.815' and
            exact[3]['T-X_mOhm']=='22' and exact[3]['X_uF']=='16.44' and exact[3]['P_uF']=='28'
            and all(float(q['core_incl'])>930>float(q['write_incl']) for q in exact[2:5]),
            'exact baseline failure')
    # Include the clock and preamble source contract in a quick replay.
    with tempfile.TemporaryDirectory() as scratch:
        sd_ramp.run(Path(scratch))
        compare_file(Path(scratch),'sd-ramp')
    ramp=table('sd-ramp',folder)
    require(len(ramp)==60 and sum(q['within']=='True' for q in ramp)==54,'ramp inventory')
    for q in ramp:
        require(str(sd_ramp.passes(q))==q['within'] and sd_ramp.passes(q)==(q['case']=='fitted sensitivity'),
                'SD host endpoints')
    for key,val in [('host_ramp_ms',34.0964624),('on90_ms',75.7264),('ten_to_ninety_ms',31.8848)]:
        require(abs(max(float(q[key])for q in ramp if q['within']=='True')-val)<1e-6,'timing '+key)
    t=table('branches',folder)
    require(len(t)==360 and all(q['within']=='True' and float(q['load_test_mV'])>=0
            for q in t if q['accepted']=='True'),'U403 headroom')
    require(any(q['case']=='shared trunk' and q['within']=='False'for q in t),'shared load')
    require(len(extracted.resistance())==80,'mesh size')
    for tab,n in [('physical',152),('lifecycle',488),('shunt',862),('crossed',720),('bias',110),
                  ('energy',144),('gps-path',576),('extracted',216),('forced',144),('damping',288),('y-route',96),('overlap',44)]:
        values=table(tab,folder)
        require(len(values)==n,'count '+tab)
        for r in values:
            require(str(physical.decision(r))==r['conditional_screen'] and
                    str(recorder.good(r))==r['electrical_screen'],'independent decision '+tab)
            require(abs(float(r['shunt_spare_mA'])+1000*float(r['inclusive128_A'])-930)<1e-5
                    and abs(float(r['winding_spare_mA'])+1000*float(r['IL_high_A'])-1250)<1e-5,
                    'shunt arithmetic '+tab)
            require(float(r['inclusive128_A'])>=float(r['raw128_A']) and
                    float(r['cycle128_A'])<=float(r['inclusive128_A'])+.000001,
                    'physical peaks '+tab)
        if tab=='physical':
            for group in ('independent','seated','damping','integrated'):
                require(all(physical.decision(r) for r in values if r['group']==group),'probe '+group)
            require(sum(not physical.decision(q) for q in values if q['group']=='historical')==2
                    and any(not physical.decision(q)for q in values if q['group']=='undamped'),
                    'historical/remote controls')
        if tab=='shunt':
            service=[q for q in values if q['group']!='efficiency']
            require(len(service)==832 and all(physical.decision(r) for r in service),'independent probe')
            require(any(q['group']=='efficiency'and float(q['eff'])<.8 and not physical.decision(q)
                    for q in values),'efficiency challenge')
            require({float(q['pwm'])for q in values if q['group']=='clocks'}=={450,575.55,700},'paired clocks')
            for field in ('xu','yu','yy','rtx','rxy','currentError','sensorFactor','duty','phase','pe',
                    'ohm175','nH175','cap175','eff','P_uF','gpsR','anaR','attempts','card','ESR'):
                require(len({q[field]for q in service if q['group']=='independent'})>=2,'coverage '+field)
        if tab=='crossed':
            require({x['X_error_mA']for x in values}=={'10','-10'} and
                    {x['card_prebias_V']for x in values}=={'0','0.3'} and
                    all(physical.decision(x) for x in values if x['group']=='matched'),'current and storage')
        if tab=='bias':
            require(all(physical.decision(x) for x in values if float(x['uF'])<=174 and x['group']=='integrated')
                    and any(not physical.decision(x) for x in values if x['group']=='integrated' and float(x['uF'])==185)
                    and any(not physical.decision(x)for x in values if x['group']=='full allocation' and
                            float(x['uF'])==173.206),'charge controls')
        if tab=='energy':
            require({q['powerModel'] for q in values}=={'1','3','4','5'} and
                    any(not physical.decision(q)for q in values),'energy controls')
        if tab=='gps-path':
            require({float(r['gpsR'])for r in values}=={.001,.010,.1055,.4418,.570,1.10}
                    and all(physical.decision(q)for q in values if float(q['gpsR'])<1.1)
                    and sum(not physical.decision(q)for q in values)==64,'GPS stress')
        if tab=='forced':
            for group,misses in [('fixed 4.55 V',3),('low Z fixed',0),('low Z guarded',0),('without C175',0)]:
                subset=[q for q in values if q['group']==group]
                require(len(subset)==36 and sum(not physical.decision(q)for q in subset)==misses,
                        'forced load '+group)
        if tab=='damping':
            for group,n,misses in [('guarded',120,0),('fixed',120,24),('fast socket',48,0)]:
                subset=[q for q in values if q['group']==group]
                require(len(subset)==n and sum(not physical.decision(q)for q in subset)==misses,
                        'damping '+group)
                if group=='fast socket':
                    require(all(float(r['rise_us'])==6627 and float(r['card_uF'])==34.632
                                for r in subset),'accelerated socket')
                if group=='fixed':
                    require({float(r['ohm175']) for r in subset if not physical.decision(r)}
                            =={.016,.024,.035,.050,.065},'damping control')
        if tab=='y-route':
            y_route.resistances()
            for group in ('guarded','fixed','loss'):
                subset=[q for q in values if q['group']==group]
                require(len(subset)==32 and {float(q['pwm'])for q in subset}=={450.,460.,575.55,700.}
                        and all(float(q['KCL_nA'])<10 and float(q['rise_us'])==6627 for q in subset)
                        and sum(not physical.decision(q)for q in subset)==dict(guarded=0,fixed=4,loss=12)[group],
                        'Y transfer '+group)
        if tab=='overlap':
            for add in (.003,.004,.006,.013):
                subset=[q for q in values if float(q['logicExtra'])==add]
                require(len(subset)==11,'overlap cases')
                if add<=.004:
                    require(all(physical.decision(q)for q in subset),'overlap current')
                if add==.013:
                    require(any(not physical.decision(q)for q in subset),'overlap stress')
        if tab=='extracted':
            require(all(physical.decision(q) for q in values),'mesh electrical limits')
    q=table('prebias',folder)
    require(len(q)==720,'prebias size')
    for tag in ('fitted','control','alternate'):
        subset=[r for r in q if r['study']==tag]
        require(len(subset)==240,'prebias '+tag)
        if tag=='fitted':
            require(all(r['within']=='True' and r['HS_off_floor']=='0' and float(r['off_spare_ns'])>0
                    and float(r['return_valid_us'])>=999.999 for r in subset),'prebias timing')
        else:
            require(any(int(r['HS_off_floor'])>0 and r['within']=='False'for r in subset),'legacy skip '+tag)
    print('R128, signed storage, SD ramp, split feeds, energy, prebias and efficiency controls checked.')


def power(folder):
    load=table('load',folder)
    service=next(r for r in load if r['population']=='RT only'and r['bound']=='simultaneous load')
    expected=.027+.055+.658*3.46/(.80*4.55)+.085*5.1/(.80*4.65)+.0036*3.46/(.80*4.55)+.022610+.008+.010
    require(abs(float(service['total_A'])-expected)<1e-8 and float(service['min_spare_mA'])>61,
            'active demand before Y enable increment')
    require(len(load)==18,'static service coverage')
    for name,extra in [('before R164 and R1408',.001),('before R164 and R1408 with leakage',.00267),
                       ('fitted',.001485),('leakage + R413 stress',.003155)]:
        q,=[r for r in load if r['population']==name and r['bound']=='simultaneous load']
        total=expected+extra
        require(abs(float(q['total_A'])-total)<1.e-8 and float(q['Y_enable_increment_A'])==(.001 if name.startswith('before')else .0011)and
                float(q['X_gate_A'])==(0. if name.startswith('before')else .000385)and
                abs(float(q['min_spare_mA'])-1e3*(.930-total))<1.e-6 and
                float(q['min_spare_mA'])>=0 and float(q['error_A'])==.010,
                'enable load demand')
        require(any(r['population']==name and r['bound']=='912 external' and
                    float(r['min_spare_mA'])<0 for r in load),'overload witness')
    timing=table('timing',folder)
    require(len(timing)==96 and all(float(r[k])>0 for r in timing if float(r['VIN'])<=16
            for k in ('legacy_1p25_spare_A','on_spare_ns','off_spare_ns','period_spare_ns')),
            'static winding and period')
    heat=table('thermal',folder)
    require(all(float(r['F101_RMS_spare_A'])>0 and float(r['thermal_spare_43p4_K'])>0 for r in heat
                if float(r['VIN'])>=11) and any(float(r['F101_RMS_spare_A'])<0 for r in heat
                if float(r['VIN'])==10.25) and any(float(r['thermal_spare_70_K'])<0 for r in heat),
            'fuse and heat controls')
    q=table('display',folder)
    require(len(q)==120 and {r['display_A']for r in q}=={'0','0.7','0.9'} and
            {r['monitor_mA']for r in q}=={'0','1'} and {r['demand_A']for r in q}=={'0.38','0.93'},
            'monitor/display crossing')
    require(all(float(r['active_fall_V_us'])<=.25 and float(r['active_rise_V_us'])<=.020 and
            float(r['EN_low_VIN_ge3V5'])>0 and float(r['EN_minus_VIN_ge3V5'])<0 and
            float(r['EN_abs_spare'])>0 and float(r['D101_spare_mV'])>20 and float(r['loaded_A'])<.8
            and float(r['fuse_RMS_55_64'])<.6 for r in q),'display overlay')
    require(any(float(r['F1_spare_V'])<0 for r in q),'F1 sensitivity retained')
    edges=table('ingress-edges',folder)
    samples=table('ingress',folder)
    require(len(edges)==12 and len(samples)==sum(int(r['samples_saved']) for r in edges),'wave inventory')
    for r in edges:
        run=[s for s in samples if s['group']==r['group']and s['row']==r['row']]
        require(len(run)==int(r['samples_saved'])<int(r['samples_solved']),'retained edge samples')
        require(float(r['active_fall_V_us'])<=.25 and float(r['to_6V_from_R812_OD_us'])>=3,
                'warning interval')
        for marker in (6.389511,6.381511,6.373511,6.140946,6.):
            dt=float(r[f'VIN5_{marker}_us'])
            start=float(r['event_us'])
            crossing=next((a,b) for a,b in zip(run,run[1:]) if float(a['VIN5_V'])>=marker>float(b['VIN5_V']))
            lo,hi=[float(t['time_after_source_edge_us']) for t in crossing]
            require(lo-.00001<=start+dt<=hi+.00001 and
                abs(hi-lo-float(r[f'bracket_{marker}_us']))<.00001,'F1 reference '+str(marker))
    vin_route.deviation()
    for name,n in [('vin-route',48),('vin-transition',48),('vin-resolution',8)]:
        data=table(name,folder)
        require(len(data)==n and len({tuple(q[k]for k in list(q)[:7])for q in data})==n,
                'routed case inventory '+name)
        for q in data:
            require(float(q['powered_mV'])>0 and float(q['absolute_mV'])>0
                    and float(q['R812_lag_mV'])<8 and float(q['warning_spare_us'])>0
                    and abs(float(q['first_6V_us'])-float(q['R812_latest_us'])-3
                            -float(q['warning_spare_us']))<.000002,'distributed monitor '+name)
        require(any(float(q['low_logic_spare_us'])<0 for q in data),'adverse input '+name)
        if name=='vin-route':
            for tau,a,b in [(0,23,15),(95,6,0)]:
                group=[q for q in data if float(q['load_tau_ns'])==tau]
                require(len(group)==24 and sum(float(q['max_rise_V_us'])>.020 for q in group)==a and
                        sum(float(q['max_fall_V_us'])>.25 for q in group)==b,'discontinuous control')
        else:
            require({float(q['load_tau_ns'])for q in data}=={95,500} and
                    all(float(q['max_rise_V_us'])<=.020 and float(q['max_fall_V_us'])<=.25
                        for q in data),'bounded load slew '+name)
    collapse=table('collapse',folder)
    require(len(collapse)==128 and {q['fall_V_us']for q in collapse}=={'0.02','0.1','0.20225','0.25'},
            'input falls')
    require(all(float(q['guarded_first_6.389511_3_us'])>0 for q in collapse) and
            any(float(q['guarded_first_6.389511_10_us'])<0 for q in collapse),
            'warning threshold and adverse propagation')
    print('Demand, heat, inlet timing, retained source brackets and power-loss controls checked.')


def recommended(q):
    require(float(q['above_VIN_active'])<=0 and float(q['EN_min_active'])>=0,'active EN')


def analog(folder):
    slews=table('slew',folder)
    require(len(slews)==203,'slew set')
    for q in slews:
        if float(q['VIN'])<=16:
            slew_limits(q)
            if float(q['fall_rate'])<=.25:
                recommended(q)
    refuses(lambda:slew_limits(dict(slews[0],above_VIN_V='.301')),'EN')
    refuses(lambda:slew_limits(dict(slews[0],EN_low='-.301')),'EN')
    require(len([x for x in slews if x['case']=='junction'])==90,'junction sweep')
    require(all(float(x['absolute_spare_V'])>0 for x in slews if x['case']=='independent'),'EN regression')
    require(any(float(x['active_margin_V'])<0 for x in slews if x['case']=='stress'),'fast collapse control')
    for k,v in [('above_VIN_active','.0001'),('EN_min_active','-.0001')]:
        refuses(lambda:recommended(dict(slews[0],**{k:v})),'active EN')
    joined=table('coupled',folder)
    require(len(joined)==18 and all(float(x['EN_low_VIN_ge3V5'])>0 and
            float(x['EN_minus_VIN_ge3V5'])<0 and float(x['active_fall_V_us'])<=.25 and
            float(x['active_rise_V_us'])<=.020 and float(x['EN_abs_spare'])>0 and
            float(x['D101_spare_mV'])>20 and float(x['loaded_max_V'])<=16
            and float(x['fuse_RMS_55_64'])<.6 for x in joined),'coupled EN')
    rates=table('intermediate',folder)
    require(len(rates)==96,'intermediate slew count')
    for x in rates:
        slew_limits(x)
        recommended(x)
    separate=table('tolerance',folder)
    require(len(separate)==64 and len({tuple(r[z]for z in ('parent','C132_pF','C134_pF','C135_pF','C141_pF'))
            for r in separate})==64,'independent EN corners')
    for x in separate:
        slew_limits(x)
        recommended(x)
    dense=table('dense',folder)
    require(len(dense)==105,'dense fall cases')
    for x in dense:
        recommended(x)
        slew_limits(x)
    adverse=table('independent-EN',folder)
    require(len(adverse)==540,'independent EN count')
    control=[q for q in adverse if float(q['R126_ohm'])==2255]
    require(len(control)==2 and all(float(q['above_VIN_V'])>.3 for q in control),'EN positive control')
    require(abs(float(control[0]['above_VIN_V'])-.305140)<1e-6 and
            abs(float(adverse[2]['above_VIN_V'])-.280496)<1e-6,'exact replay')
    current=[q for q in adverse if q not in control]
    for q in current:
        slew_limits(q)
        recommended(q)
    vector=('C132_pF','C134_pF','C135_pF','C141_pF','R126_ohm','R140_ohm')
    require(len({tuple(q[k] for k in vector) for q in current if q['group']=='factorial'})==64,
            'six independent signs')
    for th in ('thresholds','thresholds4'):
        points={r['case']:r for r in table(th,folder)}
        require(float(points['release']['EN_plus400mV_V_min'])>1.25 and
                min(float(r['EN_off_spare']) for r in points.values())>0,'DC uncertainty')
        require(float(points['run16']['R126_upper_W_max'])<.125*(155-125)/(155-70) and
                125+float(points['run16']['Q121_screen_W_max'])*417<150,'16 V dissipation')
        require(float(points['40hot']['R126_upper_W_max'])>.1,'overstress control')
    original=table('r126-only',folder)
    require(len(original)==18 and all(float(q['EN_low_VIN_ge3V5'])>0 and
            float(q['EN_minus_VIN_ge3V5'])<0 and float(q['EN_abs_spare'])>0 and
            float(q['active_fall_V_us'])<=.25 and float(q['active_rise_V_us'])<=.020
            and float(q['D101_spare_mV'])>20 for q in original),'R126 only')
    for k,v in [('above_VIN_V','.301'),('EN_low','-.301')]:
        refuses(lambda:slew_limits(dict(current[0],**{k:v})),'EN')
    print('EN independent candidate/control 538/2, all 105 dense falls within absolute limits.')
    pull=table('pull',folder)
    require(len(pull)==58 and {int(x['R126_ohm'])for x in pull}=={1950,2050},'pull study')
    for x in pull:
        recommended(x)
        slew_limits(x)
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
        require(all(float(x['EN_low_VIN_ge3V5'])>=0 and float(x['EN_minus_VIN_ge3V5'])<=0
                    and float(x['active_fall_V_us'])<=.25 and float(x['active_rise_V_us'])<=.020
                    for x in install),'active inlet range')
    require(max(float(a['all_peak_A']) for a in table('inlet',folder))>40,'pulse control')
    old=read('../../E917/buck/inlet-HOLD.csv')
    require(old==read('../../E918/buck/replay39-HOLD.csv')[:24],'pinned solver mismatch')
    enabled_derived(folder)


def loops(folder):
    for key in ('envelope','alternatives'):
        rows=table(key,folder)
        for x in rows:
            if x['study'] in ('initial','aging','65mOhm upper','qualified 28uF floor'):
                require(int(x['misses'])==0 and int(x['unstable_at_plus6dB'])==0 and
                        int(x['count'])==3072,'installed loop envelope')
            else:
                require(int(x['misses'])>0,'high ESR or alternative control')
    require(len(table('alternative-switched',folder))==35,'alternative cases')
    m={(a['bank'],a['Cff_pF']):a for a in table('loop',folder)}
    for ff in ('36.66','37.05','39','40.95','41.34'):
        z=m['base',ff]
        require(all(int(z[k])==0 for k in ('PM_misses','clockwise_misses','fc_misses','positive_closed_RHP','crossing_count_misses')),'loop limits')
    require(float(m['legacy','22']['min_PM_deg'])<45 and float(m['stress','68']['min_clockwise_dB'])<6,'AC controls')
    require(int(m['base','3300']['positive_closed_RHP'])>0,'Nyquist control')
    installed=table('installed',folder)
    for group,n in [('low C',6144),('high C',6144),('interior',4096)]:
        a=[r for r in installed if r['study']==group]
        require(len(a)==4 and all(int(q['count'])==n and q['misses']==q['unstable_at_plus6dB']=='0'
                and q['within']=='True' and float(q['PM_deg'])>=45 and
                (not q['clockwise_dB']or float(q['clockwise_dB'])>=6)
                and float(q['fc_over_fsw'])<=.1 for q in a),'installed AC '+group)
    for tag in ('former links','39m link stress','aged ESR stress','small P stress'):
        require(any(q['study']==tag and q['within']=='False'for q in installed),'AC control '+tag)
    branch=table('branch-ac',folder)
    for tag,n in [('service',2592),('high C',96)]:
        a=[q for q in branch if q['case']==tag and q['nominal_pF']=='39']
        require(len(a)==3 and all(int(q['count'])==n and q['misses']=='0' and q['within']=='True'
            and float(q['PM_deg'])>=45 and float(q['clockwise_dB'])>=6
            and float(q['fc_over_fsw'])<=.1 and q['closed_RHP']==q['RHP_at_plus6dB']=='0'
            for q in a),'terminal control '+tag)
    for tag,pf in [('short R','39'),('service','68')]:
        require(any(q['case']==tag and q['nominal_pF']==pf and q['within']=='False'
                    for q in branch),'adverse RLC '+pf)
    terminal=table('terminal-ac',folder)
    for tag,n in [('high',864),('low',864),('connected',1024)]:
        section=[q for q in terminal if q['case']==tag]
        require(len(section)==n and all(ac_acceptance(q) and q['within']=='True'
                    for q in section),'routed transfer '+tag)
    print('Installed AC, separate LC branches, adverse controls and loop crossover checked.')


def compare_file(folder,name):
    path=name+'-HOLD.csv'
    require((HERE/path).read_bytes()==(folder/path).read_bytes(),path+' differs')


def enabled_derived(folder):
    slew_solver.compare(table('slew44',HERE))
    old={q['row'] for q in table('dense',HERE.parents[1]/'E919/buck') if float(q['absolute_spare_V'])<0}
    dense=[q for q in table('dense',folder) if q['row'] in old]
    tail=table('tail44')
    require(len(dense)==len(tail)==4,'tail comparison')
    for a,b in zip(dense,tail,strict=True):
        for k in a:
            require(a[k]==b[k] or math.isclose(float(a[k]),float(b[k]),
                    abs_tol=1e-7,rel_tol=1e-7),('tail disagreement',k))
    differences,events=cross_solver(HERE)
    require(sum(x['solver']=='44.2' and x['revision']=='E917' and int(x['row'])<24 for x in table('solver-deltas',HERE.parents[1]/'E918/buck'))==25,'historical discrepancy')
    require(sum(x['solver']=='44.2' and x['revision']=='E920' for x in differences)==77,'current solver audit')
    require(all(not x['changed_margin_sign'] for x in differences),'solver margin reversal')


def derived():
    with tempfile.TemporaryDirectory(prefix='buck-compare-') as tmp:
        folder=Path(tmp)
        # Always regenerate the seven fast static tables. The U156
        # current allowance is now the installed enable-network burden.
        import importlib.util
        source=importlib.util.spec_from_file_location('static_checks',HERE/'design.py')
        identities=importlib.util.module_from_spec(source)
        source.loader.exec_module(identities)
        identities.run(folder)
        for tag in ('divider','thermal','logic','timing','startup','SW','load'):
            compare_file(folder,tag)
        cases=calculate()
        require(sum(x['study'] in POSITIVE for x in cases)==209,'positive set')
        require(all(x['switched_screen']=='within modeled limits' for x in cases if x['study'] in POSITIVE),'service screen')
        differences,events=cross_solver(HERE)
        for name,rows in [('comparison',cases),('solver-deltas',differences),('key16',events)]:
            write(folder/(name+'-HOLD.csv'),rows)
            compare_file(folder,name)



def pickup_matrix(tag,rows):
    """The upper FB pickup must be a solved electrode on every film."""
    cases={'wide':(1.20,-40.),'grid':(1.20,-40.)} if tag=='cold' else {
       'nominal':(.90,100.),'thin':(.80,125.),'fine':(.80,125.)}
    pins={'U501.1','C1404.1','C1405.1','C1406.1','C1407.1',
          'R1409.1','C502.1','R531.1','R1401.1'}
    require(len(rows)==480*len(cases),'feedback matrix size')
    for mode,(w,t)in cases.items():
        net=[r for r in rows if r['case']==mode and r['net']=='SENSOR_REG']
        m={(r['pin'],r['other']):float(r['transfer_mOhm']) for r in net}
        require(len(net)==81 and set(m)=={(a,b)for a in pins for b in pins},
                'sense coverage '+mode)
        for r in net:
            require(r['source']=='U1401.8' and float(r.get('width',r.get('edge')))==w and
                    float(r['T_C'])==t and int(r['iterations'])>0 and
                    abs(float(r['err_A']))<1.e-6,'mesh condition '+mode)
        for (a,b),r in m.items():
            require(math.isfinite(r) and r>-.005 and min(m[a,a],m[b,b])+.005>r
                and abs(r-m[b,a])<.005,'passive matrix '+mode)
        rp=m['R1401.1','R1401.1']
        # Even 1 mA into the divider must fit a 50 uV private path budget.
        require(0.<rp<50.,'upper pickup lost '+mode)


def pickup():
    for tag,path in (('hot','watch-oil-foil-HOLD.csv'),('cold','sensor-cold-matrix-HOLD.csv')):
        records=read(path)
        pickup_matrix(tag,records)
        pin=next(r for r in records if r['pin']==r['other']=='R1401.1')
        for col,bad in (('pin','R1402.1'),('source','U1401.1'),
                        ('transfer_mOhm','0'),('transfer_mOhm','50000'),('err_A','nan')):
            value=pin[col]
            pin[col]=bad
            try:pickup_matrix(tag,records)
            except ValueError:pass
            else:raise ValueError('missed feedback fault '+col)
            finally:pin[col]=value
    print('R1401.1 pickup solved in all five films. Ten corruptions rejected.')


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--netlist',type=Path,default=HERE.parent/'checks/native.xml')
    p.add_argument('--replay',action='store_true',help='rebuild the current core tables with ngspice 39')
    p.add_argument('--compare',type=Path,help='check a scratch rebuild from rebuild.py')
    a=p.parse_args()
    check(a.netlist)
    pickup()
    curves(HERE);media(HERE);system(HERE);power(HERE);analog(HERE);loops(HERE);derived()
    def replay(folder):
        curves(folder);media(folder);system(folder);power(folder);analog(folder);loops(folder)
        for name in GENERATED:
            compare_file(folder,name)
        print(len(GENERATED),'fresh core tables match byte for byte')
    if a.compare:
        replay(a.compare)
    if a.replay:
        with tempfile.TemporaryDirectory(prefix='e920-buck-') as tmp:
            dest=Path(tmp);rebuild.run(dest);replay(dest)
    print('Engineering witness only. Ordering and manufacturing HOLD.')


if __name__=='__main__':
    main()

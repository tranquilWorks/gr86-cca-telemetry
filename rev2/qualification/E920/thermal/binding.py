"""Native parts and independent protected-inlet identity checks."""
from xml.etree import ElementTree as ET
from common import E,HERE,sha,inputs,require,read
from envelope import PROTECTED
from loads import profiles

HIST=set(PROTECTED)|set(('D103 D105 D1101 D1115 D102 D1112 C1102 C1103 C1104 '
                          'C103 R109 R110 C121 C122 C123 C129').split())
EXPECTED={
 'D122':'BZT52H-A24-QX','U201':'ESP32-S3-WROOM-1-N8R2',
 'F1':'0430451202','D101':'SDT15150VP5-13D','D1111':'S5JHE3_A/H',
 'F101':'0885001.DR','F1101':'08851.25DR','U1101':'TPS26600PWPR',
 'C162':'PXTE010M477E040STU','C407':'PHV-5R4V474-R','U152':'TPS22953DQCR',
 'U121':'LM76002QRNPRQ1','U151':'TPS57112CQRTERQ1','L121':'7443551221','L151':'XGL6030-682MEC',
 'R184':'CRM2512-FX-4R70ELF','C179':'MCAST32MSB7226KPNA01',
 'R159':'CRCW06031K30FKEA','R164':'CRCW06034K70FKEA','R166':'CRCW0603680RFKEA',
 'R167':'CRCW06032K70FKEA','R125':'TNPU120619K1BZEN00','R132':'RNCF0603TKW10K0',
 'R133':'RN73H1JTTD3322A05','R185':'RNCF0603TKW10K0',
 'R807':'CRCW060347R0FKEA','R809':'TNPW06031K05BEEA','R822':'CRCW0603150RFKEAHP',
 'U806':'TS3USB221AQRSERQ1','C812':'GCM188R71H104KA57D',
 'R810':'TNPW06037K68BEEA','R811':'TNPW06034K53BEEA','R812':'PLTU0805U1003LST5','R819':'RNCF0603TKW10K0','R813':'RNCF0603TKW10K0',
 'R821':'CPF0603B14R3E1','R814':'RN73H1JTTD3322A05','R820':'RNCF0603TKW10K0',
 'R815':'RNCF0603TKW10K0','C811':'GCM1885C2A160FA16D',
 'C802':'C0603X472F5GACAUTO','C805':'C0603X472F5GACAUTO','R134':'TNPU06032K87AZEN00','R135':'RTT032005FTP',
 'R139':'ESR18EZPF4701','C134':'GCM2195C1K512FA16J','C135':'GCM1885C2A151FA16D',
 'U1402':'TPS3808EG33DBVRQ1','R1405':'RT0603BRB07180KL',
 'R1406':'RT0603BRB07180KL','C1410':'GCM188R71H104KA57D',
 'R175':'RT0805BRD07232KL','R165':'CRM2512-FX-4R70ELF','R413':'RC1206FR-07180RL',
 'R414':'TNPW08051M00BEEA','R177':'WSLP0603R0330FEA','R176':'WSLP0603R0330FEA',
 'R153':'WSLP0603R1000FEA','R128':'WSL1206R0390FEA','R151':'WSL1206R1500FEA',
 'R131':'WSLP0603R0470FEA','R136':'WSLP0603R0470FEA','R126':'CRCW06032K00FKEA',
 'Q152':'DMG2302UKQ-7','C131':'16SVT100M','C136':'16SVT100M',
 'C140':'CL32B226KAJNNNE','C1401':'CL32B226KAJNNNE','C175':'MCAST32MSB7226KPNA01',
 'C127':'CGA6M1X7S1A336M200AC','C128':'CGA6M1X7S1A336M200AC'}
ISSUED=E/'checks/native.xml'
import sys
sys.path.insert(0,str(E/'buck'))
import sensor_map
EXPECTED.update(sensor_map.TYPES)


def native(root):
    parts={}
    for p in root.findall('components/comp'):
        ref=p.get('ref')
        require(ref not in parts,'duplicate component')
        parts[ref]=(p.findtext('value'),p.findtext('fields/field[@name="MPN"]'),p.findtext('footprint'))
    pins={}
    for net in root.findall('nets/net'):
        name=net.get('name')
        for n in net.findall('node'):
            r=n.get('ref');k=n.get('pin')
            if not k:continue
            match=pins.setdefault(r,{})
            require(k not in match or match[k]==name,'shorted pin')
            match[k]=name
    return parts,pins


def validate(root,parts):
    current,pins=native(root)
    base=E.with_name('E912')/'checks/native.xml'
    require(sha(base)=='c452f8fb90da12b1bdabc0df43e13211dc710d0dc37450383896026907a8eebc',
            'protected inlet control')
    previous,controls=native(ET.parse(base))
    for r in HIST:
        require(current[r][1]==previous[r][1]and pins[r]==controls[r],'inlet population or net '+r)
    for r,v in EXPECTED.items():require(current[r][1]==v,'MPN '+r)
    require(pins['D122']=={'1':'5V_SUP_BIAS','2':'GND'}and parts['D122']['LCSC']=='C7507867','Zener')
    require(pins['D103']==dict({'1':'PROTECTED_12V','2':'GND'})and
            pins['D1101']=={'1':'DISPLAY_LIMITED','2':'GND'},'protection polarity')
    require(pins['R165']=={'1':'3V3_SOURCE','2':'3V3_DISCHARGE_DRAIN'}and
            pins['R175']=={'1':'3V3_RT','2':'GND'}and pins['U151']['8']=='3V3_RT'and pins['R184']==pins['R165'],'output timing')
    require(pins['C162']=={'1':'3V3_VIN','2':'GND'} and
            pins['C175']=={'1':'3V3_VIN','2':'C175_RETURN'},'input ripple bank')
    require(not set('U156 R178 R179 R180 R181 R182 C176'.split())&set(current),'clock retired')
    require(all(pins['U151'][k]=='3V3_VIN'for k in ('1','2','16')) and
            pins['U151']['17']=='GND'and pins['U151']['15']=='3V3_BUCK_ENABLE'and
            parts['U151']['LCSC']=='C1855839','U151 exposed pad, supply and enable')
    uv='/Power_5V/5V_UV_MID'
    interlock='/Storage/SD_Interlock/'
    mid=interlock+'INPUT_MON_MID'
    tail=interlock+'MON_RETURN'
    refmid=interlock+'SD_REF_MID'
    for ref,top,bottom in (('R133','5V_VIN',uv),('R185',uv,'5V_UV_SENSE'),
            ('R807','SD_CLK_MCU','SD_CLK_LINK'),('R809','GND','SD_3V3'),
            ('R822','SD_CLK_SINK','GND'),('C812','SD_3V3','GND'),
            ('R810','SD_SWITCH_ON','GND'),('R811','SD_SWITCH_ON','SD_BUS_ON'),('R812','5V_VIN',mid),('R819',mid,'INPUT_MON'),('C811','INPUT_MON','GND'),
            ('R813','INPUT_MON',tail),('R821',tail,'GND'),
            ('R814','+3V3',refmid),('R820',refmid,'SD_REF'),('R815','SD_REF','GND'),
            ('R159','RUN','3V3_ENABLE'),('R827','RUN','RUN_SENSE'),
            ('R166','3V3_ENABLE','3V3_BUCK_ENABLE'),('R167','3V3_BUCK_ENABLE','GND'),
            ('R164','3V3_VIN','3V3_DISCHARGE_GATE'),('R1405','SENSOR_GOOD','SENSOR_ENABLE'),
            ('R1406','SENSOR_ENABLE','GND'),('C1410','+3V3','GND')):
        require(pins[ref]=={'1':top,'2':bottom},ref+' power gating')
    require(all(pins['U806'][pin]==net for pin,net in {
            '10':'SD_3V3','9':'SD_BUS_ON','8':'SD_CLK','5':'GND','6':'GND',
            '3':'SD_CLK_LINK','1':'SD_CLK_SINK'}.items()),'socket clock')
    sensor_map.nets(lambda ref,pin:pins[ref][pin])
    require(parts['R175']['LCSC']=='C865315'and parts['C162']['LCSC']=='C2690546','ordering identity')
    data=[]
    refs=HIST|set(EXPECTED)|(set(dict(profiles())['fitted'])-{'distributed'})
    for r in sorted(refs):
        require(not parts[r]['dnp']and
                tuple(parts[r][k]for k in ('Value','MPN','Footprint'))==current[r],r+' native')
        data.append(dict(ref=r,mpn=current[r][1],value=current[r][0],footprint=current[r][2],
               pins=' '.join(i+'='+name for i,name in sorted(pins[r].items())),E912_inlet=r in HIST))
    return data


def check(path):
    data=validate(ET.parse(ISSUED),inputs())
    if path is not None:
        require(validate(ET.parse(path),inputs())==data,'fresh schematic comparison')
    return data

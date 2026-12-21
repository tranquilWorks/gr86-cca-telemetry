"""Native parts and independent protected-inlet identity checks."""
from xml.etree import ElementTree as ET
from common import E,HERE,sha,inputs,require,read
from envelope import PROTECTED
from loads import profiles

HIST=set(PROTECTED)|set(('D103 D105 D1101 D1115 D102 D1112 C1102 C1103 C1104 '
                          'C103 R109 R110 C121 C122 C123 C129').split())
EXPECTED={
 'F1':'0430451202','D101':'SDT15150VP5-13D','D1111':'S5JHE3_A/H',
 'F101':'0885001.DR','F1101':'08851.25DR','U1101':'TPS26600PWPR',
 'C162':'PXTE010M477E040STU','C407':'PHV-5R4V474-R','U152':'TPS22953DQCR',
 'U121':'LM76002QRNPRQ1','U151':'LM63625DQPWPRQ1','L121':'7443551221','L151':'XGL6030-682MEC',
 'U156':'LTC6990HS6#TRMPBF','R178':'AT0603BRD0780K6L','R179':'CRCW06032K20FKEA',
 'R180':'CRCW060310K0FKEA','R181':'CRCW0603330RFKEA','R182':'TNPW0603100KBEEA',
 'C176':'GCM188R71H104KA57D','U1402':'TPS3808EG33DBVRQ1','R1405':'RT0603BRB07180KL',
 'R1406':'RT0603BRB07180KL','C1410':'GCM188R71H104KA57D',
 'R175':'RT0603BRD0725K5L','R165':'CRM2512-FX-4R70ELF','R413':'RC1206FR-07180RL',
 'R414':'TNPW08051M00BEEA','R177':'WSLP0603R0330FEA','R176':'WSLP0603R0330FEA',
 'R153':'WSLP0603R1000FEA','R128':'WSL1206R0390FEA','R151':'WSL1206R1500FEA',
 'R131':'WSLP0603R0470FEA','R136':'WSLP0603R0470FEA','R126':'CRCW06032K00FKEA',
 'Q152':'DMG2302UKQ-7','C131':'16SVT100M','C136':'16SVT100M',
 'C140':'CL32B226KAJNNNE','C1401':'CL32B226KAJNNNE','C175':'MCAST32MSB7226KPNA01',
 'C127':'CGA6M1X7S1A336M200AC','C128':'CGA6M1X7S1A336M200AC'}
ISSUED=E/'checks/native.xml'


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
    base=E.parents[1].with_name('E912')/'checks/native.xml'
    require(sha(base)=='c452f8fb90da12b1bdabc0df43e13211dc710d0dc37450383896026907a8eebc',
            'protected inlet control')
    previous,controls=native(ET.parse(base))
    for r in HIST:
        require(current[r][1]==previous[r][1]and pins[r]==controls[r],'inlet population or net '+r)
    for r,v in EXPECTED.items():require(current[r][1]==v,'MPN '+r)
    require(pins['D103']==dict({'1':'PROTECTED_12V','2':'GND'})and
            pins['D1101']=={'1':'DISPLAY_LIMITED','2':'GND'},'protection polarity')
    require(pins['R165']=={'1':'3V3_SOURCE','2':'3V3_DISCHARGE_DRAIN'}and
            pins['R175']=={'1':'3V3_RT','2':'GND'}and pins['U151']['5']=='3V3_RT','output timing')
    require(pins['C162']=={'1':'3V3_VIN','2':'GND'} and
            pins['C175']=={'1':'3V3_VIN','2':'C175_RETURN'},'input ripple bank')
    require(pins['U156']=={'1':'CLOCK_VIN','2':'GND','3':'CLOCK_SET','4':'GND',
                            '5':'CLOCK_VIN','6':'CLOCK_OUT'}and pins['U151']['7']=='3V3_SYNC'and
            parts['U156']['LCSC']=='C689907','oscillator and lock')
    for ref,top,bottom in (('R178','CLOCK_SET','GND'),('R179','CLOCK_OUT','3V3_SYNC'),
            ('R180','3V3_SYNC','GND'),('R181','3V3_VIN','CLOCK_VIN'),('R182','CLOCK_VIN','3V3_SYNC'),
            ('C176','CLOCK_VIN','GND'),('R1405','CORE_RAILS_GOOD','SENSOR_ENABLE'),
            ('R1406','SENSOR_ENABLE','GND'),('C1410','+3V3','GND')):
        require(pins[ref]=={'1':top,'2':bottom},ref+' gate and clock')
    require(pins['U1402']=={'1':'SENSOR_ENABLE','2':'GND','3':'CORE_RAILS_GOOD',
            '4':'unconnected-(U1402-CT-Pad4)','5':'+3V3','6':'+3V3'}and
            pins['U1401']['14']=='SENSOR_ENABLE','sensor delay')
    require(parts['R175']['LCSC']=='C861257'and parts['C162']['LCSC']=='C2690546','ordering identity')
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

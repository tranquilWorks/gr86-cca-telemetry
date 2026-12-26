"""Native pin, procurement, placed component and routing delta with regression controls."""
import json,csv,io,re,sys,math
from collections import Counter
from pathlib import Path
import xml.etree.ElementTree as ET

E=Path(__file__).resolve().parents[1]
B=E.with_name('E919')
C=E/'checks'
if not __debug__:raise SystemExit('Run with assertions')
def table(name,rows,columns=None):
    s=io.StringIO()
    w=csv.DictWriter(s,fieldnames=columns if columns is not None else list(rows[0]),lineterminator='\n')
    w.writeheader();w.writerows(rows)
    if sys.argv[1:]==['--write']:(C/name).write_text(s.getvalue())
    else:assert (C/name).read_text()==s.getvalue(),name
def load(p):return json.loads(p.read_bytes())
def read(root):
    xml=ET.parse(root/'checks/native.xml')
    parts=load(root/'parts.json')
    comps={f.get('ref'):f for f in xml.findall('components/comp')}
    assert set(comps)==set(parts)
    for r,c in comps.items():
        x=parts[r];a={f.get('name'):f.text or ''for f in c.findall('fields/field')}
        assert x['Footprint']==c.findtext('footprint') and x['Value']==c.findtext('value'),r
        assert all(a.get(k,'')==x.get(k,'')for k in ('Assembly','MPN','LCSC','SupplierMPN','Manufacturer')),r
    nets={(n.get('ref'),n.get('pin')):net.get('name') for net in xml.findall('nets/net')for n in net}
    assert len(nets)==len(xml.findall('nets/net/node'))
    return parts,nets
def opens(d):
    assert d['schematic_parity']==[]and d['violations']==[],d['violations'][:2]
    result=Counter()
    for r in d['unconnected_items']:
        assert r['severity']=='error'and r['type']=='unconnected_items'
        names={re.search(r'\[([^\]]+)\]',i['description'])[1]for i in r['items']}
        assert len(names)==1
        result[names.pop()]+=1
    return result
a,x=read(B);b,y=read(E)
assert len(b)==498 and len(y)==1390 and len(set(y.values()))==324
assert len(x)==1163 and len(a)==415
assert not set(y.values())&{'3V3_VSEL_ADJ','3V3_VCC_INTERNAL','3V3_SYNC','CLOCK_SET','CLOCK_OUT','CLOCK_VIN','5V_RON','5V_RIPPLE','5V_SHUNT_ANODE','SD_QOD'}
assert not any(n.startswith('3V3_BULK_')for n in y.values())
assert set(a)-set(b)=={'C505','C506'}
assert set(b)-set(a)==set('C534 C535 C536 C537 R531 R532 C533 R829 R830 R831 C1414 C1415 U1404 R1007 R1008 R1009 R1010 C811 R185 R819 R820 R821 R184 C1410 R1405 R1406 U1402 C177 C178 C179 R183 C175 C806 C807 C808 C809 C810 D802 R175 R176 R177 R414 R810 R811 R812 R813 R814 R815 R816 R817 R818 U802 U803 U804 U805 U806 R822 C812 U807 U808 C813 C814 C815 C816 U809 R828 R826 R827 C210 C211 C212 C1411 C1412 C1413 Q1401 Q1402 R1407 R1408 R1409 U1403 C410 C411 R415 R416 U406'.split())
assert {r for r in a.keys()&b.keys() if a[r].get('MPN')!=b[r].get('MPN')}==set(
    'D101 C502 C501 D122 C802 C805 C134 C135 C139 C141 C153 C154 C170 L121 R125 R126 R128 R131 R132 R133 R134 R135 R136 R155 R157 R159 R164 R166 R167 R174 R509 R807 R808 R809 U151 R201 R203 R204 C1409 U202 C408 R1401 R1404 R511 R512 R513 R514 R521 R522 R523 R524'.split())
assert {r for r in a.keys()&b.keys() if a[r]['Footprint']!=b[r]['Footprint']}==set('C501 C1003 C1005 C1006 C101 C1101 C1102 C1103 C1104 C1105 C1111 C1201 C1202 C1203 C121 C1211 C1212 C122 C123 C124 C1301 C1302 C132 C133 C134 C135 C138 C139 C1403 C1408 C141 C152 C153 C154 C158 C161 C170 C202 C205 C301 C403 C404 C405 C406 C502 C513 C523 C531 C532 C601 C801 C802 C804 C805 C901 C903 C905 C906 C911 C913 C921 C923 C931 C933 R133 R155 R157 U151 R509 R807 R808 R809 U202 R159 C1409 R164 R166 R167 R1104 R204 R203 R201 C408 R1404 R511 R521'.split())
for ref,mpn in {
    **dict.fromkeys(('C534','C535','C536','C537'),'GCM188R71C105KA64D'),
    'R531':'RT0603BRD0727K4L','R532':'TNPW060322K6BEEA',
    'C502':'GCM188R71E474KA64D','C501':'C0805C106J8RACAUTO','C533':'CS2012X7R475K250NRE',
    'R415':'CRCW08053R30FKEAHP','U406':'74AUP1G97GW,125','R416':'TNPW0603110KBEEA',
    'R829':'TNPW060368K1BEEA','R830':'TNPW060319K6BEEA','R831':'RT0603BRD07470KL',
    'U1404':'TLV4041R5DBVR','C1414':'GCM188R71H104KA57D',
    'C408':'MCAST32MSB7226KPNA01','C411':'MCAST32MSB7226KPNA01','C410':'GCM188R71H104KA57D',
    'U807':'74AUP1G175GW,125','U808':'74AUP1G14GW,125','R828':'CRCW0603220RFKEAHP',
    'U809':'74AUP1G06GW,125','R827':'TNPW06031K00BEEA','R826':'TNPW060333K2BEEA',
    'U1402':'TPS3808EG33DBVRQ1','U1403':'74AUP1G17GW,125','U805':'74AUP2G17GW,125',
    'U202':'TPS389025QDSERQ1','R201':'TNPW060312K0BEEA','R203':'PTFR0603Q1K00N9',
    'R204':'TNPW060312K0BEEA','R1104':'TNPW060312K0BEEA',**dict.fromkeys(('C816','C1415'),'GCM1885C2A270FA16D'),
    'R1405':'TNPW0603180KBEEA','R1406':'TNPW060390K9BEEA','R1407':'CRCW06031K00FKEA',
    'R1408':'RT0603BRD0747KL','R1409':'CRCW120620R0FKEAHP','C1409':'C1210C224J3GACAUTO',
    'Q1401':'BSS123Q-7','Q1402':'DMG2302UKQ-7','R808':'TNPW060353K6BEEA',
    'C1411':'C0603C152F5GACAUTO','C1412':'GCM1885C2A330FA16J',
    **dict.fromkeys(('C1413','C815'),'GCM188R71H104KA57D'),
    **dict.fromkeys(('C210','C211','C212'),'GCM31C5C1H823FA16L'),
    'C813':'GCM188R71H104KA57D','C814':'GCM188R71H104KA57D',
    **dict.fromkeys(('R509','R818'),'TNPW060322K6BEEA'),
    'R809':'TNPW06031K05BEEA','C812':'GCM188R71H104KA57D','R822':'CRCW0603150RFKEAHP',
    'R807':'CRCW060347R0FKEA','U806':'TS3USB221AQRSERQ1','U802':'TMUX1511PWR',
    "R810":"TNPW06037K68BEEA","R811":"TNPW06034K53BEEA",
    **dict.fromkeys(('R1007','R1008','R1009','R1010'),'CRCW040256R0FKED'),
    **dict.fromkeys(('R813','R815','R817','R819','R820','R185'),'RNCF0603TKW10K0'),
    'C811':'GCM1885C2A160FA16D','R812':'PLTU0805U1003LST5','R814':'RN73H1JTTD3322A05','R1401':'RNCF0603TKW4K99','R1404':'RT0603WRB0714R3L','R821':'CPF0603B14R3E1',
    'R511':'RU73X2A20KLTDF','R521':'RU73X2A20KLTDF','R513':'RNCF0805TKW16K0','R523':'RNCF0805TKW16K0',
    'R512':'RNCF0603TKW499R','R522':'RNCF0603TKW499R','R514':'RNCF0603TKW499R','R524':'RNCF0603TKW499R',
    'R816':'RN73H1JTTD4072A05','C802':'C0603X472F5GACAUTO','C805':'C0603X472F5GACAUTO',
    'U151':'TPS57112CQRTERQ1', 'R159':'TNPW06031K13BEEA','R164':'TNPW06034K42BEEA',
    'R166':'TNPW0603619RBEEA','R167':'TNPW06032K32BEEA','R133':'RN73H1JTTD3322A05',
    'R134':'TNPU06032K87AZEN00','R135':'RTT032005FTP','C132':'C0603C152F5GACAUTO',
    'C135':'GCM1885C2A151FA16D','C810':'GCM1885C2A471FA16D',
    'L121':'7443551221','D122':'BZT52H-A24-QX',
    'R125':'TNPU120619K1BZEN00', 'C134':'GCM2195C1K512FA16J','C141':'GRM1885C1H222JA01D',
    'C177':'GCM1885C1H182FA16D','C178':'C0603C750F1GACTU','C170':'C0603C221F5GACAUTO',
    'R183':'RT0603BRD0719K1L','R155':'RNCF0805TKY12K7','R157':'RNCF0805TKY12K7',
    'R184':'CRM2512-FX-4R70ELF','R165':'CRM2512-FX-4R70ELF',
    'R174':'AR05BTCW4003','R175':'RT0805BRD07232KL','L151':'XGL6030-682MEC',
    'C153':'GRM1885C1H103JA01D','C154':'GCM188R71H104KA57D',
    **dict.fromkeys(('C155','C156','C157','C179'),'MCAST32MSB7226KPNA01')}.items():
    assert b[ref]['MPN']==b[ref]['SupplierMPN']==mpn and not b[ref]['dnp'],ref
assert x.keys()-y.keys()=={(r,n)for r in ('C505','C506')for n in '12'} and len(y.keys()-x.keys())==231
# Truth table from TI SLVSDU5A. A reuse of the old pad map is dangerous.
logic='3V3_VIN 3V3_VIN GND GND GND 3V3_FB_ADJ 3V3_COMP 3V3_RT 3V3_SS 3V3_SW 3V3_SW 3V3_SW 3V3_BOOT CORE_RAILS_GOOD 3V3_BUCK_ENABLE 3V3_VIN GND'.split()
assert {'.'.join(k):y[k] for k in x.keys()&y.keys() if x[k]!=y[k]}=={
    'U501.7':'OIL_ON','U405.1':'GPS_VIN','U405.3':'GPS_EN','C408.1':'GPS_VIN','R159.1':'RUN','U154.2':'RUN','R204.2':'SENSOR_GOOD',
    'U202.1':'+3V3','U202.3':'SENSOR_GOOD','U202.4':'+3V3',
    'U202.5':'SUP_RESET_DELAY','U202.6':'SUP_RESET_RAW',
    'U201.19':'/ESP32/MOSI_OUT','U201.20':'/ESP32/SCK_OUT','U201.33':'/ESP32/CS_OUT_N',
    'U1001.12':'/Expansion_CAN/SDO_OUT',
    'R133.2':'/Power_5V/5V_UV_MID',
    'U1401.14':'SENSOR_ENABLE','C153.1':'3V3_SS',
    'R157.1':'3V3_SOURCE','R157.2':'3V3_FB_ADJ',
    **{f'U151.{n}':logic[n-1]for n in range(1,17)},
    'R153.2':'3V3_SERIES','R807.2':'SD_CLK_LINK','U801.3':'SD_SWITCH_ON',
    **dict.fromkeys(('D801.2','J801.3','R801.2'),'SD_CMD_CARD'),
    **dict.fromkeys(('D801.5','J801.7','R802.2'),'SD_DAT0_CARD')}
inv,dump,bleed=('/Sensor_Supply/Sensor_Recovery/SENSOR_'+s for s in ('INVERT','DUMP','BLEED'))
for r,nets in {
    'U202':'+3V3 GND SENSOR_GOOD +3V3 SUP_RESET_DELAY SUP_RESET_RAW'.split(),
    'R201':['+3V3','ESP_EN'],'R203':['SUP_RESET_RAW','ESP_EN'],
    'R204':['+3V3','SENSOR_GOOD'],'R827':['RUN','RUN_SENSE'],
    **dict.fromkeys(('C534','C535','C536','C537'),['OIL_5V','GND']),
    'R531':['SENSOR_REG','OIL_ON'],'R532':['OIL_ON','OIL_EFUSE_RTN'],
    'C501':['OIL_DVDT','OIL_EFUSE_RTN'],'C533':['OIL_DVDT','OIL_EFUSE_RTN'],
    'R829':['RUN_SENSE','RUN_DIV'],'R830':['RUN_DIV','GND'],'C1415':['RUN_DIV','GND'],'R831':['+3V3','RUN_DIV'],
    'U1404':['+3V3','GND','unconnected-(U1404-NC-Pad3)','RUN_DIV','RUN_OK'],'C1414':['+3V3','GND'],
    **dict.fromkeys(('C210','C211','C212'),['SUP_RESET_DELAY','GND']),
    'U1403':'unconnected-(U1403-NC-Pad1) SENSOR_GOOD GND DUMP_RELEASE +3V3'.split(),
    'Q1401':[inv,'GND',dump],'Q1402':[dump,'GND',bleed],'R1407':['DUMP_RELEASE',inv],
    'R1408':['+5V',dump],'R1409':['SENSOR_REG',bleed],'C1411':[dump,'GND'],
    'C1412':['SENSOR_ENABLE','GND'],'C1413':['+3V3','GND'],'C1409':['SENSOR_REG','EXC_FB'],
    'R1007':['/ESP32/MOSI_OUT','CAN2_MOSI'],'R1008':['/ESP32/SCK_OUT','CAN2_SCK'],
    'R1009':['CAN2_MISO','/Expansion_CAN/SDO_OUT'],'R1010':['/ESP32/CS_OUT_N','CAN2_CS_N'],
    'U1402':['SENSOR_GOOD','GND','RUN_OK','unconnected-(U1402-CT-Pad4)','+3V3','+3V3'],
    'C1410':['+3V3','GND'],'R1405':['SENSOR_GOOD','SENSOR_ENABLE'],'R1406':['SENSOR_ENABLE','GND'],
    'U151':logic,'C153':['3V3_SS','GND'],'C154':['3V3_BOOT','3V3_SW'],
    'C178':['3V3_COMP','GND'],'C177':['/Power_3V3/3V3_COMP_ZERO','GND'],
    'R183':['3V3_COMP','/Power_3V3/3V3_COMP_ZERO'],'C179':['3V3_SOURCE','GND'],
    'R157':['3V3_SOURCE','3V3_FB_ADJ'],'R156':['3V3_FB_ADJ','GND'],
    'C132':['5V_EN','GND'],'R134':['5V_UV_SENSE','GND'],
    **dict.fromkeys(('C135','R135'),['5V_UV_RELEASE','5V_UV_SENSE']),
    'C134':['5V_UV_SENSE','GND'],'R133':['5V_VIN','/Power_5V/5V_UV_MID'],
    'R185':['/Power_5V/5V_UV_MID','5V_UV_SENSE'],
    'R159':['RUN','3V3_ENABLE'],'R166':['3V3_ENABLE','3V3_BUCK_ENABLE'],
    'R167':['3V3_BUCK_ENABLE','GND'],'R164':['3V3_VIN','3V3_DISCHARGE_GATE'],
    'U806':'SD_CLK_SINK unconnected-(U806-1D--Pad2) SD_CLK_LINK unconnected-(U806-2D--Pad4) GND GND unconnected-(U806-D--Pad7) SD_CLK SD_BUS_ON SD_3V3'.split(),
    'R822':['SD_CLK_SINK','GND'],'C812':['SD_3V3','GND'],
    'U807':'SD_GATE_DROP GND +3V3 SD_CARD_TRIP +3V3 SD_CLOCK_REQ'.split(),
    'U808':'unconnected-(U808-NC-Pad1) SD_BUS_ON GND SD_GATE_DROP +3V3'.split(),
    'C813':['+3V3','GND'],'C814':['+3V3','GND'],'C815':['+3V3','GND'],
    'U809':'unconnected-(U809-NC-Pad1) SD_CARD_TRIP GND CORE_RAILS_GOOD +3V3'.split(),
    'R828':['SD_POWER_EN','SD_PERMIT_SRC'],'R826':['SD_PERMISSION','GND'],'C816':['SD_PERMISSION','GND'],
    'R509':['CORE_RAILS_GOOD','GND'],
    'U802':'SUP_RESET_RAW SD_PERMIT_SRC SD_PERMISSION SD_BUS_ON SD_CMD SD_CMD_CARD GND SD_DAT0_CARD SD_DAT0 SD_BUS_ON SD_SWITCH_ON SD_ARM SD_PERMISSION SD_MUX_VDD'.split(),
    'U803':'SD_CLOCK_REQ GND +3V3 SD_ARM +3V3 SD_CLEAR_N'.split(),
    'U804':'CORE_RAILS_GOOD SD_REF INPUT_MON GND CARD_MON SD_REF SD_BUS_ON +3V3'.split(),
    'U805':'CORE_RAILS_GOOD GND SD_POWER_EN SD_CLOCK_REQ +3V3 SD_CLEAR_N'.split(),
    'D802':['+3V3','SD_3V3','SD_MUX_VDD'],'C806':['SD_MUX_VDD','GND'],
    **dict.fromkeys(('C807','C808','C809'),['+3V3','GND']),
    'R808':['SD_POWER_EN','GND'],'R810':['SD_SWITCH_ON','GND'],'R811':['SD_SWITCH_ON','SD_BUS_ON'],
    'C811':['INPUT_MON','GND'],'R812':['5V_VIN','/Storage/SD_Interlock/INPUT_MON_MID'],'R819':['/Storage/SD_Interlock/INPUT_MON_MID','INPUT_MON'],
    'R813':['INPUT_MON','/Storage/SD_Interlock/MON_RETURN'],'R821':['/Storage/SD_Interlock/MON_RETURN','GND'],
    'R814':['+3V3','/Storage/SD_Interlock/SD_REF_MID'],'R820':['/Storage/SD_Interlock/SD_REF_MID','SD_REF'],
    'R815':['SD_REF','GND'],'C810':['SD_REF','GND'],'R816':['SD_3V3','CARD_MON'],'R817':['CARD_MON','GND'],
    'C175':['3V3_VIN','C175_RETURN'],'R176':['C175_RETURN','GND'],
    'R153':['3V3_SOURCE','3V3_SERIES'],'R177':['3V3_SERIES','+3V3'],'R818':['SD_CLK','GND'],
    **dict.fromkeys(('R165','R184'),['3V3_SOURCE','3V3_DISCHARGE_DRAIN']),
    'R175':['3V3_RT','GND'],'R414':['GPS_CHARGE_3V6','GND'],
    'C141':['5V_UV_RELEASE','GND'],'R140':['5V_VIN','5V_EN'],
    'Q121':['5V_UV_RELEASE','5V_EN','5V_VIN'],'C140':['5V_SOURCE','GND'],
    'R174':['GND','3V3_FB_ADJ'],'C170':['3V3_SOURCE','3V3_FB_ADJ'] ,'R155':['3V3_SOURCE','3V3_FB_ADJ'],
    'C407':['/GPS/GPS_STORE','GND'],'C805':['SD_SLEW','+3V3'],'C802':['SD_SLEW','+3V3'],'R809':['GND','SD_3V3'],
    'R415':['3V3_VIN','GPS_VIN'],'C408':['GPS_VIN','GND'],'C411':['GPS_VIN','GND'],
    'U406':'GND GND SUP_RESET_RAW GPS_EN +3V3 CORE_RAILS_GOOD'.split(),
    'C410':['+3V3','GND'],'R416':['GPS_EN','GND'],
    'U405':['GPS_VIN','GND','GPS_EN','unconnected-(U405-NC-Pad4)','GPS_CHARGE_3V6']
}.items():
    assert [y[r,str(pin+1)]for pin in range(len(nets))]==nets,(r,nets,[y[r,str(pin+1)]for pin in range(len(nets))])
for r in a.keys() & b.keys():assert a[r]['id']==b[r]['id'],r
moved=load(E/'placement.json')['positions_mm_deg_side']
delta=[]
for r in sorted(a.keys()|b.keys()):
    p=a.get(r,{});q=b.get(r,{})
    changes=[k for k in ['MPN','Footprint','Value','Assembly','Description']if p.get(k)!=q.get(k)]
    if r in set('F1 J701 J702 J703 J704 J705 J706 J202 J203 J1201 U1301 U1401'.split()):changes.append('land geometry')
    if r in moved:changes.append('placement')
    if r in a and r in b and any(x.get(k)!=y.get(k) for k in x if k[0]==r):changes.append('connection')
    if not changes:continue
    delta.append(dict(ref=r,change='added' if r not in a else 'deleted' if r not in b else ' '.join(changes),
        prior=p.get('MPN',''),candidate=q.get('MPN',''),old_land=p.get('Footprint',''),candidate_land=q.get('Footprint',''),
        x_y_angle_side=' '.join(map(str,moved.get(r,()))),function=q.get('Description',''),source=q.get('Datasheet',''),status='HOLD'))
table('component-delta.csv',delta)
table('pin-delta.csv',[dict(ref=r,pin=n,before=x.get((r,n),''),candidate=y.get((r,n),''))for r,n in sorted(x.keys()|y.keys()) if x.get((r,n))!=y.get((r,n))])
erc=load(C/'erc.json')
assert len(erc['sheets'])==23 and not any(page['violations'] for page in erc['sheets'])
assert load(E/'cad/GR86_Rev1.kicad_pro')['erc']['erc_exclusions']==[]
d9=load(C/'drc9.json');d10=load(C/'drc10.json')
pending=opens(d10)
assert opens(d9)==pending and not pending, pending
assert all(n in y.values() for n in pending)
table('unrouted-HOLD.csv',[dict(net=n,open_connections=v,status='HOLD')for n,v in sorted(pending.items())],['net','open_connections','status'])
baseline=opens(load(B/'checks/drc10.json'))
assert sum(baseline.values())==87 and len(baseline)==34
assert all(n in x.values() for n in baseline)
table('open-delta-HOLD.csv',[dict(net=n,E919=baseline[n],E921=pending[n],delta=pending[n]-baseline[n],
    status='net retired' if n not in y.values() else 'HOLD' if pending[n] else 'no open reported')for n in sorted(baseline.keys()|pending.keys())])
pdf=(C/'E921-HOLD.pdf').read_bytes()
assert pdf.startswith(b'%PDF-') and pdf.rstrip().endswith(b'%%EOF') and len(re.findall(rb'/Type\s*/Page\b',pdf))==23
assert len(list((E/'cad').glob('*.kicad_sch')))==23
if len(sys.argv)>1 and sys.argv[1]!='--write':
    work=Path(sys.argv[1])
    # Compare every visible object and hierarchy link, not just the page
    # count. KiCad writes a creation time even for a read-only export.
    def drawing(data):
        body, stamps = re.subn(rb'(?m)^/CreationDate \(D:[0-9]{14}\)$',
                               b'/CreationDate (D:20000101000000)', data)
        assert stamps == 1, 'ambiguous PDF timestamp'
        return body
    assert drawing((work/'review.pdf').read_bytes()) == drawing(pdf), 'stale schematic PDF'
    assert opens(load(work/'drc10.json'))==opens(load(work/'drc9.json'))==pending
    new=load(work/'erc.json')
    for k in (new,erc):k.pop('date')
    assert new==erc
    def normalized(path):
        xml=ET.parse(path)
        for key in ['source','date']:xml.find('design/'+key).text=''
        for t in xml.findall('libraries/library/uri'):t.text=Path(t.text).name
        return ET.tostring(xml.getroot())
    assert normalized(work/'native.xml')==normalized(C/'native.xml')
print(len(b),'parts and bare sites,',len(y),'pins,',len(delta),'delta rows, 23 sheets, no ERC exclusions')
print('Dual PCB report agreement.',sum(pending.values()),'open connections on',len(pending),'nets. Manufacturing HOLD.')

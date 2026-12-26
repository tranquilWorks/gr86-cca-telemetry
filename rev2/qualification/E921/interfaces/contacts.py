"""Read the installed connector and I/O contract from native XML, filled pads and electrical test file."""
from pathlib import Path
import csv,io,json,sys,hashlib,re
from collections import Counter
from xml.etree import ElementTree
P=Path(__file__).resolve().parent
E=P.parent
F=E/'firmware-source/firmware/rev1/cca_telemetry'
PLUG={'F1':'43025-1200','J705':'43025-0600','J706':'43025-0800',
      **{f'J70{n}':'43025-0400' for n in range(1,5)}}
PINS={'F1':'GND GND RAW_12V VEH_IGN_SENSE CANL CANH NC NC NC NC NC NC',
      'J705':'DISPLAY_VIN_PROTECTED GND RS485_A RS485_B NC NC',
      'J706':'NC GND RAW_ETHANOL_FREQUENCY_INPUT NC CAN2_H CAN2_L NC NC',
      'J201':'+3V3 ESP_EN GND UART0_RX UART0_TX ESP_GPIO0',
      'J202':'ESP_EN GND','J203':'ESP_GPIO0 GND',
      'J401':'GPS_EXT_ANT GND',
      'J801':'SD_DAT2 SD_DAT3 SD_CMD_CARD SD_3V3 SD_CLK GND SD_DAT0_CARD SD_DAT1 SD_CD_N GND GND'}
for n,sig in enumerate(('OIL_SIG','AUX1_SIGNAL_RAW','AUX2_SIGNAL_RAW','AUX3_SIGNAL_RAW'),1):
    PINS[f'J70{n}']=f'OIL_5V GND {sig} NC'
EXPECT={(r,str(i)):net for r,names in PINS.items() for i,net in enumerate(names.split(),1)}
for side,cc in [('A','USB_CC1'),('B','USB_CC2')]:
    for n,net in zip((1,4,5,6,7,8,9,12),('GND','USB_HOST_VBUS',cc,'USB_DP','USB_DM','NC','USB_HOST_VBUS','GND')):
        EXPECT['J1201',f'{side}{n}']=net
EXPECT['J1201','S1']='GND'
ALL={r for r,n in EXPECT}
SIDE=lambda r:'B' if r in ('J1201','J401') else 'F'
decode=lambda v:'NC' if v.startswith('unconnected-') else v


def connections():
    nets=ElementTree.parse(E/'checks/native.xml').findall('nets/net')
    pairs={(x.get('ref'),x.get('pin')):n.get('name') for n in nets for x in n}
    assert len(pairs)==1390==sum(len(n) for n in nets)
    return pairs


def check(p,nets):
    expected={(r,i):decode(n) for (r,i),n in nets.items() if r in ALL}
    if expected!=EXPECT:raise ValueError('wrong harness assignment')
    for r,plug in PLUG.items():
        if (p[r]['MPN']!='043045'+plug[-4:-2]+'02' or p[r]['dnp']
               or p[r]['Assembly']!='FACTORY_THT'):raise ValueError('header population '+r)
    for r in ('R306','R1006','R1217'):
        if not p[r]['dnp']: raise ValueError('unapproved link or termination')
    for r in ('R301','R303','R307','R1004','R1005','R1111','U301','U1001','U1002','U1102','U1201','R1205'):
        if p[r]['dnp'] or p[r]['Assembly']!='FACTORY_SMT':raise ValueError('missing '+r)
    if p['SJ301']['Assembly']!='BARE_PCB' or 'OPEN' not in p['SJ301']['Value']:raise ValueError('SJ301')
    for key,group in {
        'CANH':'F1.6 U301.7 D301.1 R306.1','CANL':'F1.5 U301.6 D301.2 SJ301.2',
        'CAN_TERM_LINK':'R306.2 SJ301.1','CAN_TXD':'R301.2 U301.1 R303.2',
        'CAN_TX_MCU':'R301.1 U201.5','CAN1_STB':'R307.2 U301.8 U201.8',
        'CAN2_H':'J706.5 U1002.7 D1001.1 R1006.1','CAN2_L':'J706.6 U1002.6 D1001.2 R1006.2',
        'CAN2_TXD':'R1005.2 U1001.1 U1002.1','CAN2_STB':'R1004.2 U1001.9 U1002.8',
        'USB_HOST_VBUS':'J1201.A4 J1201.B4 J1201.A9 J1201.B9 R1205.1',
        'USB_DP':'J1201.A6 J1201.B6 R1204.2 D1201.1','USB_DM':'J1201.A7 J1201.B7 R1203.2 D1201.2',
        'USB_CC1':'J1201.A5 R1201.1','USB_CC2':'J1201.B5 R1202.1',
        'DISPLAY_DE':'U201.23 U1102.2 U1102.3 R1109.1','DISPLAY_EN':'U1001.8 R1106.1 R1108.1 Q1101.1',
        'RS485_A':'J705.3 U1102.6 R1111.1','RS485_B':'J705.4 U1102.7 R1111.2',
        'VEH_IGN_SENSE':'F1.4 R112.1 R1128.1','RAW_ETHANOL_FREQUENCY_INPUT':'R1211.1 R1217.2 J706.3',
        'LED_PWR_A':'D601.2 R601.2','LED_SYS_A':'D605.2 R605.2','STATUS_LED':'U201.24 R605.1',
    }.items():
        actual={r+'.'+i for (r,i),v in nets.items() if v==key and not r.startswith('TP')}
        if actual!=set(group.split()):raise ValueError((key,actual))
    for r in ('R303','R307','R1004','R1005','R601'):
        assert nets[r,'1']=='+3V3'
    for r in ('R1201','R1202','R1108','R1109'):assert nets[r,'2']=='GND'
    for r,parts in [('U601','LED_GPS_K LED_FIX_K LED_CAN_K LED_BLE_K'),
                    ('U1102','DISPLAY_TX GND RS485_A RS485_B +3V3')]:
        assert [nets[r,str(i)] for i in range(4,4+len(parts.split()))]==parts.split()
    assert [nets['U601',str(i)] for i in (9,10,11)]==['LED_OIL_K','DISPLAY_LINE_GOOD','DISPLAY_FAULT_MCU_N']


def join(data,ipc,p,nets):
    check(p,nets)
    guide=list(csv.DictReader((E.with_name('E912')/'checks/interfaces-HOLD.csv').open()))
    baseline={(a['reference'],a['contact']):a for a in guide}
    assert baseline.keys()==EXPECT.keys()
    padset=[t for t in data['p'] if t['num'] and t['ref'] in ALL]
    assert len(padset)==89 and len(EXPECT)==82
    test=[]
    for ln in ipc:
        if ln[:3] not in ('317','327') or ln[20:26].strip() not in ALL:continue
        assert ln[26]=='-' and ln[41]=='X' and ln[49]=='Y'
        test.append((ln[20:26].strip(),ln[27:31].strip(),ln[3:17].strip(),ln[38:41],
                     int(ln[42:49])*.00254,-int(ln[50:57])*.00254))
    assert len(test)==len(padset)
    used=Counter()
    for r,n in EXPECT:
        assert SIDE(r)==('B' if data['fp'][r]['l']==5 else 'F')
    for pad in sorted(padset,key=lambda x:(x['ref'],int(x['num']) if x['num'].isdigit() else x['num'].ljust(2),x['xy'])):
        r,n=pad['ref'],pad['num']
        x,y=pad['xy']
        use=baseline[r,n]
        net=nets[r,n]
        assert net==pad['n'] and decode(net)==EXPECT[r,n]
        if r in PLUG:
            assert pad['drill']==[1.02,1.02] and pad['size']==[1.85,1.85]
        hits=[s for s in test if s[:2]==(r,n) and max(abs(s[4]-x),abs(s[5]-y))<=.001271]
        if len(hits)!=1:raise ValueError(('IPC XY',r,n))
        hit=hits[0]
        if hit[2]!=net[-14:].upper() or hit[3]!=('A00' if any(pad['drill']) else
                 'A06' if SIDE(r)=='B' else 'A01'):raise ValueError(('test net or face',hit,net))
        test.remove(hit)
        if use['net']!=decode(net):
            assert r=='J801' and n in ('3','7') and net==use['net']+'_CARD'
        used[r,n]+=1
        yield dict(header=r,contact=n,occurrence=used[r,n],net=decode(net),face=SIDE(r),
                   x_mm=x,y_down_mm=y,test_x_mm=f'{hit[4]:.5f}',test_y_mm=f'{hit[5]:.5f}',
                   mate=PLUG.get(r,''),check=use['check'],result="BLOCKED")
    assert not test and len(used)==82

def main(geometry,write):
    lock=json.loads((E/'checks/plated-HOLD.json').read_bytes())
    assert hashlib.sha256(geometry.read_bytes()).hexdigest()==lock['native_extract_sha256']
    p=json.loads((E/'parts.json').read_bytes())
    data=json.loads(geometry.read_bytes())
    nets=connections()
    ipc=(E/'quote/electrical-HOLD.d356').read_text().splitlines()
    rows=list(join(data,ipc,p,nets))
    assert sum(r['header'] in PLUG for r in rows)==42
    bad=0
    for key in EXPECT:
        try:check(p,{**nets,key:'wrong'})
        except ValueError as err:assert str(err)=='wrong harness assignment'
        else:raise AssertionError(key)
        bad+=1
    for r in ('R306','R1006','R1217','R301','R1111','F1','J706'):
        try:check({**p,r:dict(p[r],dnp=not p[r]['dnp'])},nets)
        except ValueError:pass
        else:raise AssertionError(r)
        bad+=1
    for i in [i for i,s in enumerate(ipc) if s[20:26].strip() in ALL and s[:3] in ('317','327')]:
        m=ipc[:]
        m[i]=m[i][:42]+'+999999'+m[i][49:]
        try:list(join(data,m,p,nets))
        except ValueError as err:assert 'IPC XY' in str(err)
        else:raise AssertionError(i)
        bad+=1
    out=io.StringIO()
    w=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader();w.writerows(rows)
    fn=P/'contacts-HOLD.csv'
    if write:fn.write_text(out.getvalue())
    assert out.getvalue()==fn.read_text() and bad==178
    print('PASS 82 contacts on 89 lands incl 42 Micro-Fit. Refused',bad,'mutations.')

if __name__=='__main__':
    assert __debug__
    main(Path(sys.argv[1]),'--write' in sys.argv)

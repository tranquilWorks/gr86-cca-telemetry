"""Read the GR86RX10 observer export. The wire alone has no receiver clock."""
import hashlib
import json
import re
import struct
import zlib
from decimal import ROUND_HALF_EVEN
from pathlib import Path

from inspect_run import D, check, digest, loads
from rs485 import HEADER as WIRE_HEADER, decode, pressure, uint

BENCH=Path(__file__).parent/'trace'
PROFILE=loads((BENCH/'profile.json').read_bytes())
check(digest(BENCH/'GR86RX10-bench-only.bin')==PROFILE['application_sha256'] and
      PROFILE['role']=='characterization only','bench application identity')
HEAD=struct.Struct('<8s32s32sQ8I')
ROW=struct.Struct('<QQ9Ii6I')
MASK=2**32-1
CHAR_FILES='trace_binary trace_wire trace_oil analyzer receiver bus_turns display_wire presentation camera'.split()
PUBLIC_FILES='issued_analyzer issued_bus_turns issued_display_wire issued_presentation issued_camera issued_recovery issued_outages'.split()
PUBLIC_KEYS=('t_us','start_us','direction','byte_count','frame_hex')


def identity(meta,configuration,box):
    fields='serial unit lot run_id utc_date board_sha logger_sha display_sku harness media'.split()
    check(all(isinstance(meta[k],str) and meta[k].strip() for k in fields) and
          re.fullmatch('[0-9A-F]{16}',box) and int(box,16), 'display setup identity')
    return dict(box=box,configuration_sha256=digest(configuration),**{k:meta[k] for k in fields})


def token(plan):
    # Bind the challenge sent BEFORE data collection to this specific setup.
    # Timing estimates, output hashes and derived results are never inputs.
    char=plan['characterization']
    context=[plan['schema'],plan['identity'],char['capture_id'],char['image_sha256'],char['span_us'],
             plan['issued']['capture_id'],plan['issued']['image_sha256']]
    return hashlib.sha256(json.dumps(context,sort_keys=True,separators=(',',':')).encode()).digest()


def header(blob,plan):
    check(len(blob)>=HEAD.size,'short receiver trace')
    magic,challenge,elf,device,version,width,count,total,overflow,skipped,errors,cost=HEAD.unpack_from(blob)
    check((magic,version,width)==(b'GR86RX10',1,ROW.size),'trace version or width')
    check(challenge==token(plan) and device==int(plan['identity']['box'],16),'trace setup or challenge')
    check(elf.hex()==PROFILE['elf_sha256'] and
          plan['characterization']['image_sha256']==PROFILE['application_sha256'],'trace running image')
    check(not (overflow or skipped or errors) and 0<count==total<=16384,'trace loss or overflow')
    return count,cost


def records(blob,plan):
    count,cost=header(blob,plan)
    check(len(blob)==HEAD.size+count*ROW.size+4,'short or trailing receiver trace')
    check(zlib.crc32(blob[:-4])==int.from_bytes(blob[-4:],'little'),'trace CRC')
    events=list(ROW.iter_unpack(blob[HEAD.size:-4]))
    check(max(r[-2] for r in events)==cost,'trace overhead counter')
    return events,cost


class Timebase:
    def __init__(self,spec,meta):
        check(set(spec)=={'common_epoch_us','ppm','error_us','clock','units'} and
              spec['units']=='us' and spec['clock']==meta['channels']['analyzer'],
              'trace clock channel or units')
        self.epoch=D(spec['common_epoch_us'])
        self.error=D(spec['error_us'])
        check(abs(D(spec['ppm']))<=250 and 0<self.error<=D(meta['time_error_us']),
              'trace clock uncertainty')
        self.scale=1+D(spec['ppm'])/1000000

    def common(self,stamp):
        return int((self.epoch+stamp*self.scale).to_integral_value(rounding=ROUND_HALF_EVEN))


def frame_crc(packet):
    return zlib.crc32(WIRE_HEADER.pack(0x8653,1,packet.kind,len(packet.payload),
                                       packet.flags,packet.seq,packet.stamp)+packet.payload)


def oil_bound(scope):
    # The issued logger exports the since-boot maximum, not an interval
    # counter. The same upper bound is valid for every interval on this boot.
    match=re.fullmatch(r'Oil timing: acquisition=10ms publish=20ms max_service_or_acquisition_us=(\d+) violations=0 \(fault bit7\)\r?\n',
                       scope['oil_reply'])
    error=D(scope['oil_error_us'])
    check(match and int(match[1])>0 and 0<error<=5000-int(match[1]),'logger oil service or uncertainty')
    return int(match[1])+error


def oil_rows(scope,rows,error):
    maximum=oil_bound(scope)
    for r in rows:
        packet=decode(r,2*D(error),external=True)
        if packet.direction=='logger' and packet.kind==3:
            yield dict(t_us=r['t_us'],sequence=packet.seq,oil_gap_upper_us=maximum)


def export(plan,blob,rows,wires,oil,meta):
    """Decode measured columns. No synthetic service-time or age defaults."""
    events,cost=records(blob,plan)
    char=plan['characterization']
    oil_max=oil_bound(char)
    clock=Timebase(char['mapping'],meta)
    allowance=D(meta['bus_edge_error_us'])+clock.error
    check(len(rows)>0 and len(wires)==len(oil),'trace external coverage')
    span=char['span_us']
    check(type(span) is int and 60000000<=span<=120000000,'trace span')
    guard=D(char['extra_cost_upper_us'])
    ab=D(char['ab_shift_us'])
    check(guard>0 and ab>=0 and cost+guard<=40 and ab+guard<=40,'observer effect budget')
    analyzer=[]
    batches=[]
    anchors=[]
    previous=hello=first=None
    ordinal=0
    for index,row in enumerate(rows):
        packet=decode(row,2*D(meta['bus_edge_error_us']),external=True)
        line=dict(row,rx_us='',late_us='',service_us='')
        analyzer.append(line)
        if packet.direction=='display':
            continue
        check(ordinal<len(events),'missing receiver event')
        (call,boot,i,seq,crc,kind,prior,loop,now,acquired,last_hello,value,age,
         validity,tx_begin,tx_end,elapsed,reply)=events[ordinal]
        check((i,seq,kind,crc)==(ordinal,packet.seq,packet.kind,frame_crc(packet)),
              'trace sequence or frame CRC')
        ordinal+=1
        if first is None:
            first=call
        late=(loop-prior)&MASK
        service=(call-loop)&MASK
        check((previous is None or previous<call) and call-first<2**31 and
              late<=1500 and service<=250000,'trace service or local clock')
        check(((now-call//1000)&MASK) in (0,1) and
              (now==((call//1000)&MASK) or call%1000+guard>=1000),
              'trace dashboard milliseconds')
        previous=call
        rx=clock.common(call)
        check(packet.end-allowance<=rx<=packet.end+late+service+allowance, 'trace clock alignment')
        line.update(rx_us=str(rx),late_us=str(late),service_us=str(service))
        if kind==1:
            check(boot==int.from_bytes(packet.payload[:8],'little') and now==last_hello,
                  'trace HELLO or boot')
            hello=rx,last_hello,boot
        check(hello and (last_hello,boot)==hello[1:] and boot!=0, 'trace HELLO history')
        if kind==0x20:
            check(reply==1 and index+1<len(rows) and rows[index+1]['direction']=='display',
                  'trace missing grant response')
            tx=decode(rows[index+1],2*D(meta['bus_edge_error_us']),external=True)
            # A valid firmware reply is timestamped with the exact millis()
            # argument passed to Dash.frame. Serial1.write and flush bracket
            # the independent analyzer's first start and last stop bit.
            begin=(tx_begin-call)&MASK
            length=(tx_end-tx_begin)&MASK
            check(tx.stamp==now*1000 and begin>=240 and 0<length<12000 and begin+length<12000,
                  'trace reply clock or TX duration')
            left=tx.start-clock.common(call+begin)
            right=clock.common(call+begin+length)-tx.end
            check(-allowance<=left<=allowance+40 and -allowance<=right<=allowance+40,
                  'trace TX clock brackets')
            check((call-first>=span)==(ordinal==len(events)-1), 'trace terminal grant')
            anchors.append(rx)
        else:
            check(not (reply or tx_begin or tx_end), 'trace spurious reply')
        if kind!=3:
            continue
        n=len(batches)
        check(n<len(wires),'trace batch count')
        wire=wires[n]
        gap=oil[n]
        _,pa,_,expected=pressure(decode(line,2*D(meta['bus_edge_error_us'])))
        check(now==acquired and validity==1 and value==pa and age==expected and age<=250000,
              'trace measured decoder age or pressure')
        check(gap['sequence']==wire['sequence']==str(seq) and D(gap['t_us'])==packet.end and
              D(gap['oil_gap_upper_us'])==oil_max, 'trace oil service evidence')
        batches.append(dict(t_us=str(rx),id=wire['id'],pressure_Pa=str(value),
            boot=f'{boot:016X}',accepted='1',validity='1',quality='0',hello_us=str(hello[0]),
            age_us=str(age),oil_gap_upper_us=gap['oil_gap_upper_us'],sequence=str(seq),
            frame_sha256=packet.sha))
    t0,t1=map(D,meta['window_us'])
    check(ordinal==len(events) and len(events)>=3 and events[-2][5]==0x20
          and events[-1][5]!=0x20 and len(wires)==len(batches) and
          len(anchors)>=2 and anchors[0]<=t0 and anchors[-1]>=t1,
          'trace coverage or clock anchors')
    return analyzer,batches,dict(trace_events=ordinal,clock_anchors=len(anchors),
        max_observer_store_us=cost,observer_upper_us=float(max(cost,ab)+guard))


def verify(plan,paths,read,meta,char_result):
    expected=identity(meta,paths['configuration'],plan['identity']['box'])
    check(plan['schema']=='GR86-BOX-2' and plan['identity']==expected, 'display unit or configuration')
    issued,char=plan['issued'],plan['characterization']
    check(issued['image_sha256']==meta['display_sha'] and
          issued['image_sha256']!=PROFILE['application_sha256'] and
          char['image_sha256']==PROFILE['application_sha256'],'issued or characterization image')
    identifiers=set()
    for name,scope,keys in [('issued',issued,PUBLIC_FILES),('characterization',char,CHAR_FILES)]:
        capture=scope['capture_id']
        check(scope['role']==name and re.fullmatch('[0-9a-f]{32}',capture) and int(capture,16)
              and capture not in identifiers,'display capture role or identity')
        identifiers.add(capture)
        check(scope['sha256']=={k:meta['artifacts'][k]['sha256'] for k in keys},name+' capture digest')
    check(issued['capture_id']==meta['artifacts']['issued_presentation']['acquisition_id'] and
          char['capture_id']==meta['artifacts']['presentation']['acquisition_id'],
          'display acquisition receipts')
    check(char['logger_boot']==char_result['logger_boot'] and issued['logger_boot']!=char['logger_boot']
          and issued['sha256']['issued_camera']!=char['sha256']['camera'], 'substituted display run')
    analyzer,batches,summary=export(plan,paths['trace_binary'].read_bytes(),read('trace_wire'),
                                      read('display_wire'),read('trace_oil'),meta)
    check(read('analyzer')==analyzer and read('receiver')==batches, 'unobserved or guessed receiver fields')
    return summary

"""Reconcile a continuous E9 analyzer capture, receiver and dashboard.

The trigger clock is aligned to logger boot microseconds. The optional
origin shift is common to the entire display capture, never fitted per row.
"""
from dataclasses import dataclass
from decimal import Decimal
import hashlib
import re
import struct
import zlib

from inspect_run import check, D

# rev1_wire.h, frame.cpp, endpoint.cpp, ports.cpp and dash.h / dash.ino
HEADER=struct.Struct('<HBBHHIQ')
SAMPLE=struct.Struct('<HBBiI')
BYTE_US=40
GRANT=12000
MAX_FRAME=283
DEFAULT=(2,9,27,31)
SUBSCRIBED=(2,1,3,4,9,30)


def uint(value, label):
    check(isinstance(value,str) and re.fullmatch(r'0|[1-9][0-9]*',value),label)
    return int(value)


@dataclass(frozen=True)
class Packet:
    direction: str
    start: Decimal
    end: Decimal
    size: int
    sha: str
    kind: int
    flags: int
    seq: int
    stamp: int
    payload: bytes
    received: Decimal | None
    late: int
    service: int

    @property
    def elapsed(self):
        return self.late+self.service


def decode(row, error, *, external=False):
    """Decode the actual COBS bytes including the terminating zero."""
    text=row['frame_hex']
    size=uint(row['byte_count'],'analyzer byte count')
    check(26<=size<=MAX_FRAME and len(text)==2*size and re.fullmatch('[0-9a-fA-F]+',text),
          'analyzer byte count or hex')
    wire=bytes.fromhex(text)
    check(wire[-1]==0 and 0 not in wire[:-1],'wire frame delimiter')
    raw=bytearray()
    i=0
    while i<size-1:
        code=wire[i]
        check(i+code<=size-1,'COBS length')
        raw.extend(wire[i+1:i+code])
        i+=code
        if code!=255 and i<size-1:
            raw.append(0)
    check(24<=len(raw)<=280,'wire raw length')
    magic,version,kind,n,flags,seq,stamp=HEADER.unpack_from(raw)
    check((magic,version)==(0x8653,1) and n==len(raw)-24 and flags<=3,'wire header')
    check(zlib.crc32(raw[:-4])==int.from_bytes(raw[-4:],'little'),'wire CRC')
    start,end=D(row['start_us']),D(row['t_us'])
    check(start<end and abs((end-start)-BYTE_US*size)<=error,'encoded frame duration')
    owner=row['direction']
    check(owner in ('logger','display'),'analyzer direction')
    if external:
        check(set(row)=={'start_us','t_us','direction','byte_count','frame_hex'},
              'issued run cannot supply receiver internals')
        received=None
        late=service=0
    elif owner=='logger':
        check(row['rx_us'] and row['late_us'] and row['service_us'],'missing receiver service or wrong direction')
        received=D(row['rx_us'])
        late,service=(uint(row[k],'receiver service') for k in ('late_us','service_us'))
        # The sketch discards buffered frames after a loop stall. elapsedUs
        # spans the previous loop entry through the actual Dash.frame call.
        check(late<=1500 and end-error<=received<=end+late+service+error,
              'receiver service or stale buffered frame')
    else:
        check(not any(row[k] for k in ('rx_us','late_us','service_us')),'reply direction')
        received=None
        late=service=0
    return Packet(owner,start,end,size,hashlib.sha256(wire).hexdigest(),kind,flags,
                  seq,stamp,bytes(raw[20:-4]),received,late,service)


def pressure(packet):
    payload=packet.payload
    check(packet.flags==0 and len(payload)>=4,'batch header')
    count,reserved=struct.unpack_from('<HH',payload)
    check(not reserved and 1<=count<=21 and len(payload)==4+12*count,'batch length')
    samples=list(SAMPLE.iter_unpack(payload[4:]))
    channels=tuple(x[0] for x in samples)
    check(channels in (DEFAULT,SUBSCRIBED),'dashboard subscription')
    _,valid,quality,value,age=samples[0]
    check(valid==1 and quality==0 and age<=250000 and packet.stamp>age,
          'invalid transmitted pressure age, validity or quality')
    # Use Dash.frame's upper bound, independent of the measured wire length.
    raw=HEADER.size+len(payload)+4
    transit=BYTE_US*(raw+raw//254+2)
    return channels,value,age,age+transit+packet.elapsed


def grant(poll, reply, resume, turn, error, origin):
    payload=poll.payload
    check(poll.flags==2 and len(payload)==16,'poll header')
    request,opcode,length,duration,limit,reserved=struct.unpack('<IHHIHH',payload)
    check((opcode,length,duration,limit,reserved)==(127,8,GRANT,MAX_FRAME,0)
          and uint(turn['poll'],'poll order')==request,'poll order or grant')
    check(reply.direction=='display' and resume.direction=='logger' and reply.size<=limit,
          'reply direction or logger data during bus turnaround')
    subscribe=reply.kind==0x20
    if subscribe:
        check(reply.flags==2 and reply.payload==struct.pack('<IHHHH6H',request,2,16,32,6,*SUBSCRIBED),
              'subscription request or poll ID')
    else:
        check(reply.kind==0x21 and reply.flags==1
              and reply.payload==struct.pack('<IHHI',request,127,0,0),'poll ACK or reply ID')
    # Check BOTH the waveform and the independently entered turn log.
    actual=(poll.end,reply.start,reply.end,resume.start)
    observed=tuple(D(turn[k]) for k in ('t_us','start_us','end_us','resume_us'))
    guards=[]
    for stop,start,end,again in (actual,observed):
        check(stop<start<end<again,'bus guard or reply order')
        guards.extend((start-stop-error,min(stop+duration,again)-end-error))
        check(again-stop-error>=duration,'logger data during bus turnaround')
    check(min(guards)>=200,'rs485_min_guard_us')
    check(resume.stamp-origin>=poll.end+duration-error,
          'logger header inside grant')
    check(all(abs(a-b)<=error for a,b in zip(actual,observed)),
          'analyzer turn or logger resume mismatch')
    check(abs(observed[2]-observed[1]-BYTE_US*reply.size)<=error,'reply encoded length')
    if poll.received is None:
        return request,min(guards),subscribe
    check(poll.elapsed+BYTE_US*reply.size+600<=duration and
          reply.start>=poll.received+240-error and
          reply.start-poll.received+poll.service+BYTE_US*reply.size+400+error<duration,
          'dashboard service or grant budget')
    return request,min(guards),subscribe


def receiver_evidence(wires, frames, received, turns, analyzer, meta, m):
    t0,t1=map(D,meta['window_us'])
    edge=D(meta['bus_edge_error_us'])
    origin=meta['display_epoch_us']
    check(D(meta['time_error_us'])<=edge<=1000 and type(origin) is int,
          'analyzer uncertainty or logger time alignment')
    error=2*edge
    common=2*D(meta['time_error_us'])
    external=received is None
    check(external or len(wires)==len(received),'receiver coverage')
    packets=[decode(r,error,external=external) for r in analyzer]
    check(D(turns[0]['t_us'])<=t0 and D(turns[-1]['t_us'])>=t1,'incomplete bus capture')
    check(packets[0].kind==1 and packets[0].direction=='logger','missing initial HELLO')
    previous={}
    states={}
    guards=[]
    maximum=0
    boot=hello=last_request=last_poll=pending=None
    subscribed=False
    samples=0
    for i,p in enumerate(packets):
        check(i==0 or packets[i-1].end<=p.start,'overlapping RS-485 intervals')
        prior=previous.get(p.direction)
        if prior:
            check(p.seq==(prior.seq+1)%2**32,'missing or repeated wire sequence')
        previous[p.direction]=p
        if p.direction=='display':
            check(i and packets[i-1].kind==0x20 and packets[i-1].direction=='logger',
                  'unsolicited reply direction')
            # Dash.frame writes uint64_t(millis()) * 1000. The display
            # and the logger have independent epochs. Allow millis wrap.
            check(p.stamp%1000==0 and p.stamp//1000<2**32 and
                  (not prior or 0<(p.stamp//1000-prior.stamp//1000)%2**32<2**31),
                  'dashboard reply clock')
            continue
        check(p.stamp<=p.start+origin+error and
              (not prior or p.stamp>prior.stamp and (external or p.received>prior.received)),'logger clock or receiver order')
        observed=p.end if external else p.received
        if p.kind==1:
            check(not p.flags and len(p.payload)==16,'HELLO header')
            token,schema,revision,_=struct.unpack('<QIHH',p.payload)
            check(token and (schema,revision)==(0x8601,1) and boot in (None,token)
                  and (hello is None or observed-hello+error<=1800000),'HELLO expiry, schema or reboot')
            boot,hello=token,observed
            continue
        check(hello is not None and observed-hello+error<=1800000,'HELLO expiry')
        if p.kind==0x20:
            check(i+2<len(packets) and len(guards)<len(turns) and pending is None,
                  'incomplete grant or missing reply')
            request,lower,subscribe=grant(p,packets[i+1],packets[i+2],turns[len(guards)],error,origin)
            check(last_request is None or request==(last_request+1)%2**32
                  and p.stamp-last_poll>=100000,'poll order or cadence')
            guards.append(lower)
            last_request,last_poll=request,p.stamp
            if subscribe:
                check(not subscribed,'unexpected resubscription')
                pending=request
            else:
                subscribed=True
        elif p.kind==0x21:
            check(pending is not None and p.flags==1 and
                  p.payload==struct.pack('<IHHI',pending,2,0,0),'subscription acknowledgment')
            pending=None
            subscribed=True
        elif p.kind==0x30:
            check(not p.flags and len(p.payload)==32 and p.payload[0]==1,'storage frame')
        elif p.kind==5:
            check(not p.flags and len(p.payload)==28,'lap frame')
        elif p.kind==3:
            check(samples<len(wires) and pending is None,'unmatched analyzer batch')
            wire=wires[samples]
            samples+=1
            channels,value,tx_age,expected=pressure(p)
            check(channels==SUBSCRIBED or (not subscribed and p.end<t0),'negotiated batch layout')
            end,src=D(wire['t_us']),D(wire['source_us'])
            if external:
                check(wire['sequence']==str(p.seq) and wire['pressure_Pa']==str(value)
                      and wire['validity']=='1' and wire['quality']=='0' and abs(end-p.end)<=error
                      and abs(src+origin-(p.stamp-tx_age))<=common,
                      'issued wire sample or acquisition mismatch')
                states[wire['id']]=(p.end,hello)
                continue
            rx=received[samples-1]
            t,observed_hello,gap=map(D,(rx['t_us'],rx['hello_us'],rx['oil_gap_upper_us']))
            check(rx['id']==wire['id'] and rx['pressure_Pa']==wire['pressure_Pa']==str(value)
                  and rx['boot']==f'{boot:016X}' and rx['accepted']=='1'
                  and rx['validity']==wire['validity']=='1' and rx['quality']==wire['quality']=='0',
                  'unaccepted or mismatched receiver batch')
            check(rx['sequence']==wire['sequence']==str(p.seq) and rx['frame_sha256']==p.sha
                  and abs(end-p.end)<=error and abs(src+origin-(p.stamp-tx_age))<=common,
                  'receiver frame or transmitted acquisition mismatch')
            check(end+common<=t and observed_hello+common<=t and t-observed_hello+common<=1800000
                  and abs(observed_hello-hello)<=common and t-src+common<=250000,
                  'receiver timing or HELLO expiry')
            check(abs(t-p.received)<=common,'frame before or different receiver timestamp')
            age=uint(rx['age_us'],'decoder age')
            check(age==expected and age<=250000,'decoder age or expired transmission')
            check(0<gap<=5000,'oil service gap')
            maximum=max(maximum,gap)
            states[rx['id']]=t,age,observed_hello
        else:
            raise ValueError('unsupported analyzer frame or direction')
    check(samples==len(wires) and len(turns)==len(guards) and pending is None,
          'analyzer batches or poll coverage')
    for frame in frames:
        if external:
            packet_end,hello=states[frame['id']]
            at=D(frame['t_us'])
            check(at>=packet_end+common and at-hello+common<=1800000,'issued frame or HELLO expiry')
            continue
        t,age,hello=states[frame['id']]
        at=D(frame['t_us'])
        check(at-t>=common and age+at-t+common<=250000 and at-hello+common<=1800000,
              'frame before receiver or expired')
    check(D(m['rs485_min_guard_us'])==min(guards),'rs485_min_guard_us')
    if external:
        return dict(logger_boot=f'{boot:016X}',turns=len(turns),analyzer_frames=len(packets),
                    min_guard_us=float(min(guards)),receiver_internals='unobserved')
    return dict(logger_boot=f'{boot:016X}',receiver_batches=len(states),max_oil_service_us=float(maximum),
                turns=len(turns),analyzer_frames=len(packets),min_guard_us=float(min(guards)))

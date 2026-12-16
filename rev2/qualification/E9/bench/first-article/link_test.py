"""Synthetic RS-485 records through the public first-article inspector."""
import hashlib
import struct
import zlib

ORIGIN=2000000


def packet(kind,flags,seq,stamp,payload):
    """Standalone fixture encoder. The loaded test uses the actual C++ encoder."""
    raw=struct.pack('<HBBHHIQ',0x8653,1,kind,len(payload),flags,seq,stamp)+payload
    raw+=struct.pack('<I',zlib.crc32(raw))
    parts=raw.split(b'\0')
    assert max(map(len,parts))<254
    return b''.join(bytes([len(s)+1])+s for s in parts)+b'\0'


def stimulus(i):
    return round((30+i%100/10)*6894.757)


def link():
    """One complete handshake and continuous post-join traffic."""
    bus=[]
    batches=[]
    receivers=[]
    turns=[]
    def send(start,kind,flags,payload,seq=0,service=80,late=200,direction='logger'):
        stamp=start+ORIGIN if direction=='logger' else (start-240+ORIGIN)//1000*1000
        data=packet(kind,flags,seq,stamp,payload)
        end=start+len(data)*40
        outgoing=direction=='logger'
        row=dict(t_us=end,start_us=start,direction=direction,byte_count=len(data),frame_hex=data.hex(),
                 rx_us=end+service if outgoing else '',late_us=late if outgoing else '',
                 service_us=service if outgoing else '')
        bus.append(row)
        return row
    for t in range(-82000,60000000,1000000):
        send(t-1760,1,0,struct.pack('<QIHH',1,0x8601,1,31))
    for t in range(13000,60000000,250000):
        send(t,5,0,bytes(28))
    for t in range(16100,60000000,1000000):
        send(t,0x30,0,b'\1\2'+bytes(30))
    for i in range(-1,1200):
        source=i*50000
        start=source+5920
        data=struct.pack('<HH',6,0)
        for channel,value in zip((2,1,3,4,9,30),(stimulus(i),3000+i,8500,9100,20000,1)):
            data+=struct.pack('<HBBiI',channel,1,0,value,start-source)
        row=send(start,3,0,data,late=1500,service=500)
        row['rx_us']+=1500
        assert row['t_us']==source+10000
        batches.append(dict(t_us=row['t_us'],id=i,pressure_Pa=stimulus(i),source_us=source,
                            validity=1,quality=0))
    for i,t in enumerate(range(-75000,60100000,100000)):
        poll=(0xfffffffe+i)%2**32
        send(t-1680,0x20,2,struct.pack('<IHHIHH',poll,127,8,12000,283,0),service=8)
        if i==0:
            payload=struct.pack('<IHHHH6H',poll,2,16,32,6,2,1,3,4,9,30)
            reply=send(t+248,0x20,2,payload,i,direction='display')
            send(t+13000,0x21,1,struct.pack('<IHHI',poll,2,0,0))
        else:
            reply=send(t+248,0x21,1,struct.pack('<IHHI',poll,127,0,0),i,direction='display')
        turns.append(dict(t_us=t,poll=poll,start_us=t+248,end_us=reply['t_us'],resume_us=None))
    send(turns[-1]['t_us']+13000,5,0,bytes(28))
    bus.sort(key=lambda r:r['start_us'])
    sequence=0xfffffffa
    turn=0
    for i,r in enumerate(bus):
        if r['direction']=='display':
            turns[turn]['resume_us']=bus[i+1]['start_us']
            turn+=1
            continue
        # Apply actual logger sequence numbers after interleaving all streams.
        data=bytes.fromhex(r['frame_hex'])
        raw=uncobs(data)
        r['frame_hex']=packet(raw[3],int.from_bytes(raw[6:8],'little'),sequence,
                              r['start_us']+ORIGIN,raw[20:-4]).hex()
        if raw[3]==1:
            hello=r['rx_us']
        if raw[3]==3:
            b=batches[len(receivers)]
            b['sequence']=sequence
            receivers.append(dict(t_us=r['rx_us'],id=b['id'],pressure_Pa=b['pressure_Pa'],
                boot='0000000000000001',accepted=1,validity=1,quality=0,hello_us=hello,age_us=12000,
                oil_gap_upper_us=5000,sequence=sequence,frame_sha256=sha(r)))
        sequence=(sequence+1)%2**32
    return dict(analyzer=bus,display_wire=batches,receiver=receivers,bus_turns=turns)


def sha(row):
    return hashlib.sha256(bytes.fromhex(row['frame_hex'])).hexdigest()


def uncobs(data):
    chunks=[]
    while data!=b'\0':
        n=data[0]
        assert n and n<255
        chunks.append(data[1:n])
        data=data[n:]
    return b'\0'.join(chunks)


def modify(row,offset,update):
    raw=bytearray(uncobs(bytes.fromhex(row['frame_hex'])))
    raw[offset:offset+len(update)]=update
    _,_,kind,_,flags,sequence,stamp=struct.unpack_from('<HBBHHIQ',raw)
    row['frame_hex']=packet(kind,flags,sequence,stamp,raw[20:-4]).hex()


def check_link(trial):
    def row_case(key,n,**change):
        rows=trial.rows(key)
        rows[n].update(change)
        return {key:rows}
    trial('D1 59900 us resume, 60000 us batch end','logger resume',
          row_case('bus_turns',1,resume_us=59900))
    trial('D1 zero age','decoder age',row_case('receiver',1,age_us=0))
    trial('D1 recorded acceptance and exact transport age',changes=link())
    bus=trial.rows('analyzer')
    batch=next(i for i,r in enumerate(bus) if r['t_us']=='60000')
    poll=next(i for i,r in enumerate(bus) if r['t_us']=='25000')
    for name,index,changes,why in [
            ('duration too short',batch,dict(start_us=59900),'frame duration'),
            ('short count',batch,dict(byte_count=101),'byte count'),
            ('batch direction',batch,dict(direction='display',rx_us='',late_us='',service_us=''),'reply direction'),
            ('reply direction',poll+1,dict(direction='logger',rx_us=26900,late_us=200,service_us=100),'reply direction'),
            ('delimiter',batch,dict(frame_hex=bus[batch]['frame_hex'][:-2]+'01'),'delimiter'),
            ('skipped loop',batch,dict(late_us=1501),'receiver service'),
            ('insufficient elapsed',batch,dict(service_us=1),'receiver service'),
            ('age off by 1',batch,dict(service_us=501),'decoder age'),
            ('poll duration',poll,dict(start_us=23349),'frame duration'),
            ('reply length',poll+1,dict(t_us=26739),'frame duration'),
            ('mismatched frame',batch,dict(frame_hex=bus[batch-1]['frame_hex']),'byte count')]:
        trial('D1 '+name,why,row_case('analyzer',index,**changes))
    raw=bytearray.fromhex(bus[batch]['frame_hex'])
    raw[-2]^=1 if raw[-2]!=1 else 2
    trial('D1 bad frame CRC','wire CRC',row_case('analyzer',batch,frame_hex=raw.hex()))
    for label,idx,at,value,why in [
            ('bad grant',poll,28,struct.pack('<I',11999),'poll order or grant'),
            ('bad reply ID',poll+1,20,struct.pack('<I',1234),'reply ID'),
            ('broken subscription',1+1,32,b'\x07','subscription'),
            ('bad batch count',batch,20,b'\x05','batch length'),
            ('wrong channel',batch,24,b'\x03','subscription'),
            ('wrong quality',batch,27,b'\x01','transmitted pressure'),
            ('different age with valid CRC',batch,32,struct.pack('<I',6000),'transmitted acquisition'),
            ('wrong batch sequence',batch,8,struct.pack('<I',12345),'wire sequence')]:
        rows=trial.rows('analyzer')
        modify(rows[idx],at,value)
        args=dict(analyzer=rows)
        if idx==batch:
            rx=trial.rows('receiver')
            rx[2]['frame_sha256']=sha(rows[idx])
            args.update(receiver=rx)
        trial('D1 '+label,why,args)
    rows=trial.rows('analyzer')
    ack=next(i for i,r in enumerate(rows) if r['t_us']=='-60480')
    modify(rows[ack],12,struct.pack('<Q',ORIGIN-69000))
    trial('D1 logger ACK timestamp during grant','logger header inside grant',dict(analyzer=rows))
    trial('D1 receiver copied between batches','receiver frame',
          row_case('receiver',2,frame_sha256=trial.rows('receiver')[1]['frame_sha256']))
    for value in (0xffffffffffffffff,2**32*1000,1925000):
        altered=trial.rows('analyzer')
        modify(altered[poll+1],12,struct.pack('<Q',value))
        trial(f'D1 dashboard header us {value}','dashboard reply clock',dict(analyzer=altered))
    altered=trial.rows('analyzer')
    for reply in altered:
        if reply['direction']=='display':
            ms=(int(reply['start_us'])-240+ORIGIN)//1000
            modify(reply,12,struct.pack('<Q',(ms-1975)%2**32*1000))
    from box_test import with_observer
    trial('D1 continuous dashboard millis wrap',
          changes=with_observer(trial,dict(analyzer=altered),(2**32)*1000+ORIGIN-1975000))
    row=trial.rows('analyzer')
    row[batch]['service_us']=1350
    rx=trial.rows('receiver')
    rx[2]['age_us']=12850
    trial('D1 valid longer service and poll wrap',changes=with_observer(trial,dict(analyzer=row,receiver=rx)))
    # The logger cannot resume during a grant, even when the nominal
    # turn log and reply still leave the minimum guard on both sides.
    trial('D1 early logger even with reply finished','bus turnaround',
          row_case('bus_turns',1,resume_us=36999))

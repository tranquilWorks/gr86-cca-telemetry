"""Disposable boot challenges and deterministic SD bus observations for the CLI."""
import csv
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import zlib

from inspect_run import digest
from sd_start import context, challenge, closing


def prefix(mac, token, mount):
    from pressure import firmware
    source=int(json.loads((firmware/'SOURCE_MANIFEST.json').read_bytes())['input_sha256'][:16],16)
    seed=zlib.crc32(struct.pack('<IQ',4,mount))
    def raw(tag,flags,n,t,data,previous=b''):
        b=struct.pack('<3sBIQ12s',tag,flags,n,t,data)
        return b+struct.pack('<I',zlib.crc32(previous+b))
    h=raw(b'GH2',1,seed,mount,struct.pack('<QHH',source,7,2))
    b=raw(b'GB1',1,4,token,struct.pack('<QHBB',mac,0,1,0))
    first=raw(b'GK1',3,0,mount+1000,struct.pack('<II4B',1,5,3,3,0,4),struct.pack('<I',seed))
    return (h+b+first).hex()


def close(packet):
    packet['close_command']=closing(packet)
    packet['close_reply']=packet['boot_reply'].replace(packet['commands'][0][9:-1],packet['close_command'][9:-1])


def capture(meta,histories,*,override_epoch=None,correction=0,boot=None):
    """Use independent mock UART and bus streams. No physical evidence."""
    data={}
    for key,records in histories.items():
        identity=context(meta,key)
        salt=hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()[:32]
        command=challenge(identity,salt)
        mac=int.from_bytes(bytes.fromhex(meta['unit'].replace(':','')),'little')
        token=int(boot or salt[:16],16)
        a=records[-1]
        epoch=override_epoch if override_epoch is not None else a['worker']-9000
        def raw(t):
            return round((t-epoch)/(1+correction/1000000)) if t else 0
        w,en,card,write,sync=(raw(a[k]) for k in ('worker','enable','mount','write','sync'))
        request=a['sync']+10000
        content=['=== CCA Stats ===',
                 'IO budget: log_queued=1400 log_high=3400 log_dropped_bytes=0 max_loop_gap_us=1333 cli_commands=2',
                 f'Uptime:         {raw(request+100)//1000} ms',
                 f'SD start us worker={w} enable={en} card={card} data={write} synced_data={sync}',
                 f'SD attempts={len(records)} lost=0']
        for i,r in enumerate(records,1):
            stages=tuple(raw(r[k]) for k in ('detect','enable','access','mount','write','sync'))
            content.append(('SD attempt %d us detect=%d enable=%d access=%d mount=%d data=%d sync=%d')%((i,)+stages))
        failures=sum(bool(x['access'] and not x['mount']) for x in records)
        opens=sum(not x['access'] for x in records)
        cause=next((x['media_error'] for x in records if x.get('media_error')),None)
        seated=int(cause in ('EAGAIN','ETIMEDOUT'))
        slow=int(failures==1 or seated)
        errors=int(failures>1 or seated)
        errno={'EAGAIN':11,'ETIMEDOUT':116}.get(cause,0)
        content+=['SD I/O: max_write_us=965 max_sync_us=7751',
                  'SD queue: depth=16384 pending=0 memory=PSRAM',
                  f'SD recovery: seated_retries={seated} last_errno={errno} backoff_ms=500',
                  f'SD mount: last_ceiling_kHz={10000 if slow else 20000} mount_failures={failures} slower_attempts={int(bool(failures)) or seated}',
                  f'Session SD: active=1 events=499 offline=3 queue_full=0 written=490 abandoned=0 errors={errors} interrupted_insertions={opens}',
                  '=================']
        data[key]=dict(context=identity,salt=salt,commands=[command+'\n','SHOW STATS\n'],lost=0,
            boot_reply=f'BOOT {command[9:]} {mac:016X} {token:016X}\n',stats_reply='\n'.join(content)+'\n',
            opening_end_us=request-2000,closing_end_us=request+475000,
            request_end_us=request,response_start_us=request+500,response_end_us=request+450000,
            mapping=dict(epoch_us=epoch,ppm=correction,residual_us=2,rate_error_ppm=0.5),
            bus=dict(cycle=key,clock=identity['clock'],attempt=len(records),
                     acquisition_id=identity['acquisition_id'],prefix_hex=prefix(mac,token,card),
                     header_complete_us=a['mount']+2500,first_data_complete_us=a['write']-10))
        close(data[key])
    return data


def refresh(folder,meta):
    path=folder/'startup_uart'
    path.write_text(json.dumps(capture(meta,json.loads((folder/'attempts').read_bytes()))))
    meta['artifacts']['startup_uart']['sha256']=digest(path)


def compiled(meta, delay):
    """Print actual production attempt rows and read the first three records."""
    from pressure import firmware
    import test_storage_worker as fixture
    source=json.loads((firmware/'SOURCE_MANIFEST.json').read_bytes())['input_sha256'][:16]
    salt=hashlib.sha256(json.dumps(context(meta,'B'),sort_keys=True).encode()).hexdigest()[:32]
    mac=int.from_bytes(bytes.fromhex(meta['unit'].replace(':','')),'little')
    old=fixture.FIXTURE
    old_header=fixture.HEADERS['Arduino.h']
    text=old
    # The worker starts 9 ms after the mock timer epoch. This is a change
    # of origin from the archived fixture, leaving all intervals unchanged.
    for a,b in [
        ('#include "recording/recorder.cpp"',f'#undef GR86_SOURCE_ID\n#define GR86_SOURCE_ID 0x{source}ULL\n#include "recording/recorder.cpp"'),
        ('++mountAttempts;',f'++mountAttempts; clockMs+={delay};'),
        ('>1750',f'>{1750+delay}'),
        ('UINT64_C(200000)','UINT64_C(9000)'),
        ('workerUs==200000','workerUs==9000'),
        ('scenario=argv[1];',f'scenario=argv[1]; identify(0x{mac:x}ULL,0x{salt[:16]}ULL,1);'),
        (' assert(ticks==20);',''' assert(ticks==20);
 static bool captured=false;
 if(healthyUs && !captured){
   Print port; printStatus(port); captured=true;
 }
''')]:
        assert text.count(a)==1,a
        text=text.replace(a,b)
    try:
        fixture.HEADERS['Arduino.h']=old_header.replace('void printf(const char*,Args...){}',
            'void printf(const char* f,Args... a){std::printf(f,a...);}')
        fixture.FIXTURE=text
        fixture.StorageWorker.setUpClass()
        with tempfile.TemporaryDirectory() as folder:
            d=Path(folder)
            (d/'AABBCCDD.GR1').write_text('old')
            log=subprocess.check_output([fixture.StorageWorker.e9,'normal'],cwd=d,text=True)
            gr,=[p for p in d.glob('*.GR1') if p.stat().st_size>=96]
            prefix=gr.read_bytes()[:96]
    finally:
        fixture.FIXTURE=old
        fixture.HEADERS['Arduino.h']=old_header
        fixture.StorageWorker.tearDownClass()
    block,head,tail=log.partition('worker,')
    row,=csv.DictReader((head+tail).splitlines())
    raw={k:int(v) for k,v in row.items()}
    assert raw['sync']-raw['mount']==1008000 and raw['worker']==9000
    print(f"E910 | SD worker delay {delay} ms | {block.splitlines()[2]} | elapsed from F1 with errors {raw['sync']+3396000-2999000+20} us")
    return raw,block,prefix


def scenario(trial, trace, delay=0, write=15, interval=1008000):
    # Cycle B was translated by 1 s in all channels for status readout.
    history=trial.doc('attempts')
    good=history['B'][0]
    mount=4069000+1000*delay
    sync=mount+interval
    good.update(mount=mount,write=mount+1000*write,sync=sync)
    data=list(csv.DictReader(trace(bw=1069+delay+write,lag=interval//1000-write,extend=max(2,5001000//1000-sync//1000+1))))
    for r in data:
        if r['cycle']=='B':
            t=int(r['t_us'])
            r['card_ready']=int(t>=mount)
            r['recording_ready']=int(t>=sync)
    if sync%1000:
        i=next(i for i,r in enumerate(data) if int(r['t_us'])>sync)
        data.insert(i,dict(data[i],t_us=sync))
    return dict(attempts=history,reset_and_bulk=data,startup_uart=capture(trial.run,history))


def raw_cli(trial):
    from calibrate import Simulation
    with tempfile.TemporaryDirectory() as tmp:
        home=Path(tmp)
        draft=home/'draft.json'
        draft.write_text(json.dumps(trial.run))
        command=[sys.executable,Path(__file__).with_name('sd_start.py'),draft,'B']
        plan=home/'plan'
        plan.write_bytes(subprocess.check_output(command))
        obj=json.loads(plan.read_bytes())
        logs=trial.doc('startup_uart')
        old=logs['B']
        fixture=Simulation()
        fixture.device=trial.run['unit']
        fixture.boot=int(old['boot_reply'].split()[-1],16)
        fixture.power_on()
        def answer(name,tx):
            path=home/name
            path.write_bytes((fixture.command(tx.rstrip())+'\r\n').encode())
            return path
        opening=answer('opening',obj['commands'][0])
        stats=home/'original'
        stats.write_bytes(old['stats_reply'].replace('\n','\r\n').encode('ascii'))
        command+=['--close',plan,opening,stats]
        close_command=subprocess.check_output(command).decode()
        last=answer('finish',close_command)
        fixture.off()
        packet=json.loads(subprocess.check_output([*command,'--reply',last]))
        assert packet['stats_reply'].encode()==stats.read_bytes()
        assert packet['boot_reply'].encode()==opening.read_bytes() and packet['close_reply'].encode()==last.read_bytes()
        for k in ('bus','mapping','lost','opening_end_us','request_end_us','response_start_us',
                  'response_end_us','closing_end_us'):
            packet[k]=old[k]
        logs['B']=packet
        trial('SD CLI nonce, original CRLF readout and closing proof',changes=dict(startup_uart=logs),prefix='E910')


def sd_checks(trial,trace,extra=False):
    def run(label,case,why=''):
        sync=case['attempts']['B'][0]['sync']
        trial('SD '+label,why,case,sd_s=max(1.87302,min(5,(sync-2999000+20)/1e6)),prefix='E910')
    if extra:
        # The timer's start tick can be <1 ms before its measured argument.
        for t,reason in [(1000000,''),(999999,'durable sync timer')]:
            case=scenario(trial,trace,interval=t)
            case['startup_uart']['B']['bus']['header_complete_us']=4069400
            run(f'tick floor {t}',case,reason)
        # Same native millisecond as initialization, half a tick later.
        # A fixed 1,000,000 us elapsed floor would reject a legal sync.
        for t,reason in [(999500,''),(999499,'durable sync timer')]:
            case=scenario(trial,trace,interval=t)
            p=capture(trial.run,{'B':case['attempts']['B']},override_epoch=3395500)['B']
            p['bus']['header_complete_us']=4069400
            case['startup_uart']['B']=p
            run(f'half tick phase, elapsed {t}',case,reason)
        for t,reason in [(4078019,''),(4078020,'header timer')]:
            case=scenario(trial,trace)
            case['startup_uart']['B']['bus']['header_complete_us']=t
            run(f'header completion {t}',case,reason)
        for t,reason in [(4999980,''),(4999981,'late recording')]:
            case=scenario(trial,trace,delay=1922,interval=t-1070000-1922000)
            run(f'mount deadline {t+20}',case,reason)
        for ppm,reason in [(249.5,''),(-249.5,''),(249.501,'clock drift')]:
            case=scenario(trial,trace)
            case['startup_uart']=capture(trial.run,case['attempts'],correction=ppm)
            run(f'calibrated clock {ppm} ppm + 0.5 ppm uncertainty',case,reason)
        case=scenario(trial,trace)
        case['startup_uart']['B']['bus'].update(header_complete_us=4069100,first_data_complete_us=4069500)
        run('bus transfer predates first record',case,'SD header or data bus order')
        case=scenario(trial,trace)
        case['startup_uart']['B']['close_reply']=case['startup_uart']['A']['close_reply']
        run('closing reply from other boot',case,'closing proof')
        case=scenario(trial,trace)
        case['startup_uart']['B']['mapping']['rate_error_ppm']=30
        run('uncertainty dominates',case,'clock uncertainty')
        return
    raw_cli(trial)
    for delay in (0,3100):
        raw,block,record=compiled(trial.run,delay)
        case=scenario(trial,trace,delay=delay)
        packet=case['startup_uart']['B']
        assert all(case['attempts']['B'][0][k]==t+3396000 for k,t in raw.items())
        original=packet['stats_reply']
        packet['stats_reply']=original[:original.index('SD start us')]+block+'=================\n'
        packet['bus']['prefix_hex']=record.hex()
        close(packet)
        run(f'compiled {delay} ms delay',case,'late recording' if delay else '')
    for delay,ms in [(0,25),(0,40),(3100,25)]:
        run(f'mount +{delay} ms claimed sync after {ms} ms',
            scenario(trial,trace,delay,interval=ms*1000),'durable sync timer')
    run('late first write, sync 1 ms later',scenario(trial,trace,write=1007))
    for label,old,new,why in [
            ('same stamps, replaced status bytes','log_queued=1400','log_queued=1401','closing proof'),
            ('copied summary','synced_data=1681000','synced_data=1680100','summary disagrees'),
            ('early header','sync=1681000','sync=673000','SD UART attempt sync'),
            ('write stamp','sync=1681000','sync=688000','SD UART attempt sync'),
            ('lost records','lost=0','lost=1','UART attempt loss'),
            ('saturated','mount=673000','mount=4294967295','saturated'),
            ('attempt reorder','attempt 1','attempt 2','attempt index'),
            ('loss on console','dropped_bytes=0','dropped_bytes=7','console loss'),
            ('queue overflow','queue_full=0','queue_full=1','SD queue overflow'),
            ('missing data','written=490','written=0','inactive or no durable'),
            ('missing active session','active=1','active=0','inactive or no durable')]:
        case=scenario(trial,trace)
        packet=case['startup_uart']['B']
        assert packet['stats_reply'].count(old)==1,old
        packet['stats_reply']=packet['stats_reply'].replace(old,new)
        run(label,case,why)
    case=scenario(trial,trace)
    case['startup_uart']['A']=case['startup_uart']['B']
    run('other cycle',case,'cycle or capture')
    case=scenario(trial,trace)
    case['startup_uart']['B']['bus']['prefix_hex']=case['startup_uart']['A']['bus']['prefix_hex']
    run('other boot on bus',case,'recording identity')
    case=scenario(trial,trace)
    case['startup_uart']['B']['mapping']['epoch_us']+=1
    run('bad alignment',case,'worker alignment')
    case=scenario(trial,trace)
    case['startup_uart']['B']['request_end_us']+=10000
    run('status outside uptime',case,'response timing')

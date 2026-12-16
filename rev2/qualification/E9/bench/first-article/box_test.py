"""Protocol producer and public-CLI controls. Disposable synthetic data only."""
import copy
import csv
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import zlib

from inspect_run import root, digest, loads, display_acceptance
from pressure_test import encode
from link_test import link, modify, packet, uncobs
from box_capture import plan_for
from box_trace import PROFILE, CHAR_FILES, PUBLIC_FILES, PUBLIC_KEYS, HEAD, ROW, token
from retest_test import receipt

tools=Path(__file__).parent
_cache=None


def observer():
    global _cache
    if _cache is None:
        _cache=tempfile.TemporaryDirectory()
        source=root/'firmware-source/firmware/rev1/cca_telemetry/src/protocol'
        subprocess.run(['c++','-std=c++17','-O2','-Wall','-Wextra','-Werror','-fsanitize=undefined',
                        '-I'+str(source),'-I'+str(root/'display/dash'),str(source/'frame.cpp'),
                        str(tools/'trace/replay.cpp'),'-o',_cache.name+'/observe'],check=True)
    return _cache.name+'/observe'


def produce(rows,plan,offset):
    # Only input bytes and the two independent simulated hardware clocks
    # enter the C++ observer. No precomputed ages or expected decoder state.
    events=[]
    for n,row in enumerate(rows):
        if row['direction']!='logger':
            continue
        reply='-'
        start=end=0
        if n+1<len(rows) and rows[n+1]['direction']=='display':
            tx=rows[n+1]
            start=(int(tx['start_us'])+offset)%(1<<32)
            end=(int(tx['t_us'])+offset)%(1<<32)
            reply=tx['frame_hex']
        events.append((int(row['rx_us'])+offset,row['late_us'],row['service_us'],start,end,
                       row['frame_hex'],reply))
    args=[token(plan).hex(),PROFILE['elf_sha256'],int(plan['identity']['box'],16),
          plan['characterization']['span_us']]
    text='\n'.join(' '.join(map(str,r)) for r in [args]+events)+'\n'
    return subprocess.check_output([observer()],input=text.encode())


def binary(value):
    if isinstance(value,list):value=encode(value)
    if isinstance(value,dict):value=json.dumps(value)
    return value if isinstance(value,bytes) else value.encode()


def bind(plan,values,folder):
    for role,keys in [('issued',PUBLIC_FILES),('characterization',CHAR_FILES)]:
        plan[role]['sha256']={k:hashlib.sha256(binary(values[k])).hexdigest()
                             if k in values else digest(folder/k) for k in keys}
    values['display_runs']=plan


def public_bus(rows):
    return [{k:r[k] for k in PUBLIC_KEYS} for r in rows]


def instrument(folder,plan,rows,rx,values,offset):
    values.update(trace_wire=public_bus(rows),trace_oil=[
        dict(t_us=row['t_us'],sequence=r['sequence'],oil_gap_upper_us=r['oil_gap_upper_us'])
        for r,row in zip(rx,[s for s in rows if s['direction']=='logger' and uncobs(bytes.fromhex(s['frame_hex']))[3]==3],strict=True)])
    calls=[int(r['rx_us']) for r in rows if r['direction']=='logger']
    span=calls[-2]-calls[0]-10000
    assert 60000000<=span<120000000
    c=plan['characterization']
    maximum=min(int(r['oil_gap_upper_us']) for r in rx)-10
    c.update(oil_reply=f'Oil timing: acquisition=10ms publish=20ms max_service_or_acquisition_us={maximum} violations=0 (fault bit7)\n',
             oil_error_us=10,logger_boot=rx[0]['boot'],span_us=span,extra_cost_upper_us=4,ab_shift_us=8)
    c['mapping'].update(common_epoch_us=-offset,ppm=0,error_us=4)
    values['trace_binary']=produce(rows,plan,offset)
    bind(plan,values,folder)


def with_observer(trial,changes,offset=None):
    def read(k):
        return changes[k] if k in changes else trial.rows(k)
    plan=trial.doc('display_runs')
    instrument(trial.folder,plan,read('analyzer'),read('receiver'),changes,
               trial.run['display_epoch_us'] if offset is None else offset)
    return changes


def return_run(id,n):
    def wire(end,kind,seq,stamp,payload):
        data=packet(kind,0,seq,stamp,payload)
        return dict(t_us=str(end),start_us=str(end-len(data)*40),direction='logger',
                    byte_count=str(len(data)),frame_hex=data.hex())
    hello=wire(2900000,1,1,890000,struct.pack('<QIHH',50+n,0x8601,1,31))
    data=struct.pack('<HH',4,0)+b''.join(struct.pack('<HBBiI',k,1,0,206843,5000) for k in (2,9,27,31))
    sample=wire(3965000,3,2,1955000,data)
    return dict(case=['at_hello','after_hello'][n],capture_id=id,automatic=True,
                previous_hello_us=100000-50000*n,old_source_us=50000,cut_us=100000,last_live_us=285000,
                expired_us=299992,expired_glyph='STALE',good_us=1000000,fresh_visible_us=3999992,
                hello=hello,sample=sample,source_us=3950000,logger_epoch_us=-2000000,
                clean_us=[3910000,3920000,3930000],glyph_psi='30.0')


def setup(folder,run,case,observer_id=None):
    """One issued workload and a distinct characterization boot."""
    capture=observer_id or receipt(run,'A06-observer')['acquisition_id']
    run['artifacts']['presentation']['acquisition_id']=capture
    plan=plan_for(run,folder/'configuration','00004567891234AB',capture,61200000)
    issued=link()
    # Another run. The original image only exposes the wire and display.
    for r in issued['analyzer']:
        if r['direction']=='logger' and uncobs(bytes.fromhex(r['frame_hex']))[3]==1:
            modify(r,20,struct.pack('<Q',42))
    public=plan['issued']
    public.update(logger_boot='000000000000002A',window_us=run['window_us'],time_error_us=4,
                  bus_edge_error_us=14,display_epoch_us=2000000,concurrent_load=True,
                  oil_reply='Oil timing: acquisition=10ms publish=20ms max_service_or_acquisition_us=4990 violations=0 (fault bit7)\n',
                  oil_error_us=10)
    public['metrics']={k:run['measured_bounds'][k] for k in public['metrics']}
    changes=dict(issued_analyzer=public_bus(issued['analyzer']),issued_display_wire=issued['display_wire'],
                 issued_bus_turns=issued['bus_turns'],issued_presentation=(folder/'presentation').read_bytes(),
                 issued_camera=b'issued camera original, synthetic A06',
                 issued_recovery=dict(cycles=[return_run(public['capture_id'],n) for n in range(2)]))
    instrument(folder,plan,case['analyzer'],case['receiver'],changes,run['display_epoch_us'])
    for k,v in changes.items():
        (folder/k).write_bytes(binary(v))
        run['artifacts'][k]['sha256']=digest(folder/k)


def cli_round_trip(trial):
    """Use a PTY as the USB endpoint, including the binary arm handshake."""
    import os
    import pty
    import select
    import shutil
    with tempfile.TemporaryDirectory() as temp:
        d=Path(temp)/trial.folder.name
        shutil.copytree(trial.folder,d)
        draft=copy.deepcopy(trial.run)
        (d/'run.json').unlink()
        plan=trial.doc('display_runs')
        for key in ('analyzer','receiver','trace_binary','display_runs'):
            (d/key).unlink()
        def cli(action,*args):
            return subprocess.check_output([sys.executable,tools/'box_capture.py',action,d,*args],text=True)
        def write():
            (d/'draft.json').write_text(json.dumps(draft))
        write()
        cli('prepare',plan['identity']['box'],'--span-us',str(plan['characterization']['span_us']))
        capture=loads((d/'box-plan.json').read_bytes())['characterization']['capture_id']
        plan['characterization']['capture_id']=capture
        draft['artifacts']['presentation']['acquisition_id']=capture
        previous=trial.run['artifacts']['presentation']['acquisition_id']
        write()
        (d/'box-plan.json').write_text(json.dumps(plan))
        # The issued-only command works with no observer files present.
        external=loads(cli('issued'))
        assert external['characterization']=='PENDING' and not external['automatic_release']
        raw=produce(trial.rows('analyzer'),plan,trial.run['display_epoch_us'])
        m,s=pty.openpty()
        cmd=[sys.executable,tools/'box_capture.py','collect',d,'--port',os.ttyname(s),
             '--observed-sha256',PROFILE['application_sha256']]
        p=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            expected=b'!'+token(plan)+struct.pack('<I',plan['characterization']['span_us'])
            request=b''
            while len(request)<len(expected):
                assert select.select([m],[],[],5)[0],p.poll()
                request+=os.read(m,37)
            assert request==expected
            view=memoryview(b'GR86RX10 ARMED\r\n'+raw)
            while view:
                assert select.select([],[m],[],5)[1],p.poll()
                view=view[os.write(m,view[:2048]):]
            out,err=p.communicate(timeout=10)
            assert not p.returncode and b'ARMED' in out,(out,err)
        finally:
            if p.poll() is None:p.kill();p.wait()
            os.close(m)
            os.close(s)
        assert (d/'trace_binary').read_bytes()==raw
        (d/'trace_oil').unlink()
        cli('oil')
        assert (d/'trace_oil').read_bytes()==(trial.folder/'trace_oil').read_bytes()
        stats=loads(cli('export'))
        cli('index')
        changes={k:(d/k).read_bytes() for k in ('analyzer','receiver','display_runs','trace_binary')}
        try:
            trial.run['artifacts']['presentation']['acquisition_id']=capture
            trial('D1 prepare, CDC, oil, export, index, inspect',changes=changes,prefix='E910')
        finally:
            trial.run['artifacts']['presentation']['acquisition_id']=previous
        print('E910 | D1 issued-only PENDING | observer CLI events',stats['trace_events'],
              'clock anchors',stats['clock_anchors'])


def schedules(trial):
    """Reproduce the review with both original Dash.frame inputs and traced calls."""
    import loaded_test as demo
    from decimal import ROUND_FLOOR,Decimal
    orig=demo.PROGRAM
    previous={k:trial.run[k] for k in ('window_us','display_epoch_us','bus_edge_error_us')}
    public=[]
    ages=[]
    try:
        trial.run.update(window_us=[1000000,61000000],display_epoch_us=0,bus_edge_error_us=4)
        for late in (300,400):
            demo.PROGRAM=orig.replace('late=300,service=80',f'late={late},service=80')
            case=demo.capture()
            for r in case['analyzer']:
                if r['direction']=='logger':r['late_us']=late
            public.append(hashlib.sha256(json.dumps([public_bus(case['analyzer']),
                     case['bus_turns'],case['presentation']],sort_keys=True).encode()).hexdigest())
            metrics={}
            display_acceptance(case['display_wire'],case['presentation'],metrics,trial.run,derive=True)
            bounds={k:float(Decimal(v).quantize(Decimal('.001'),rounding=ROUND_FLOOR))
                    if k.endswith('Hz') else float(v) for k,v in metrics.items()}
            with_observer(trial,case)
            blob=case['trace_binary']
            samples=[r[12] for r in ROW.iter_unpack(blob[HEAD.size:-4]) if r[5]==3]
            assert samples==[r['age_us'] for r in case['receiver']]
            ages.append(samples)
            trial(f'D1 schedule {late} us, first age {samples[0]} us',changes=case,
                  prefix='E910',rs485_min_guard_us=312,**bounds)
        assert public[0]==public[1]=='ca2ef9717e79330c03c187e78b6022ff08f6043f68aee44fb12f6eb54aacb472'
        assert len(ages[0])==1914 and all(x+100==y for x,y in zip(*ages,strict=True))
        print('E910 | D1 identical public trace',public[0],'| 1914 observed ages differ')
    finally:
        demo.PROGRAM=orig
        trial.run.update(previous)


def box_checks(trial,extra=False):
    def case(label,why,changes=None,role=None,**fields):
        changes=changes or {}
        plan=trial.doc('display_runs')
        if role:plan[role].update(fields)
        bind(plan,changes,trial.folder)
        trial('D1 '+label,why,changes,prefix='E910')
    original=(trial.folder/'trace_binary').read_bytes()
    def corrupt(label,why,offset,fmt,value):
        raw=bytearray(original)
        struct.pack_into('<'+fmt,raw,offset,value)
        struct.pack_into('<I',raw,len(raw)-4,zlib.crc32(raw[:-4]))
        case(label,why,dict(trace_binary=bytes(raw)))
    if extra:
        for shift,reason in [(36,''),(36.001,'observer effect')]:
            case(f'paired shift {shift}',reason,role='characterization',ab_shift_us=shift)
        corrupt('repeated frame ordinal','trace sequence',HEAD.size+ROW.size+16,'I',0)
        corrupt('wrong ELF fingerprint','running image',40,'32s',bytes(32))
        altered=trial.rows('issued_analyzer')
        altered[0]['rx_us']='1'
        for r in altered[1:]:r['rx_us']=''
        case('inferred issued service','cannot supply receiver',dict(issued_analyzer=altered))
        rec=trial.doc('issued_recovery')
        rec['cycles'][0]['clean_us'][0]=1500000
        case('conversion before reboot','recovery source',dict(issued_recovery=rec))
        rec=trial.doc('issued_recovery')
        rec['cycles'][1]['clean_us'].pop()
        case('rejoin after only two conversions','recovery source',dict(issued_recovery=rec))
        for stamp,why in [(299992,''),(299993,'stale display')]:
            rec=trial.doc('issued_recovery')
            rec['cycles'][0]['expired_us']=stamp
            case(f'confirmed invalid age {stamp-50000+8} us',why,dict(issued_recovery=rec))
        # Swap late against service with the sum and reported age unchanged.
        rows=trial.rows('analyzer')
        rows[0].update(late_us='190',service_us='90')
        case('age-preserving guess','guessed receiver',dict(analyzer=rows))
        return
    cli_round_trip(trial)
    schedules(trial)
    for role,other in [('issued','characterization'),('characterization','issued')]:
        case(role+' wrong app','issued or characterization image',role=role,
             image_sha256=trial.doc('display_runs')[other]['image_sha256'])
    case('other unit','display unit',role='identity',serial='WRONG')
    case('other configuration','display unit',role='identity',configuration_sha256='f'*64)
    case('truncated raw','short or trailing',dict(trace_binary=original[:-ROW.size]))
    case('issued as characterization','trace version',dict(trace_binary=(trial.folder/'issued_analyzer').read_bytes()))
    corrupt('cross-run challenge','trace setup',8,'32s',bytes(32))
    corrupt('overflow','trace loss',96,'I',1)
    corrupt('dropped record','trace loss',92,'I',1)
    corrupt('skipped receive','trace loss',100,'I',1)
    corrupt('wire mismatch','frame CRC',HEAD.size+24,'I',42)
    sample=next(n for n,r in enumerate(ROW.iter_unpack(original[HEAD.size:-4])) if r[5]==3)
    corrupt('raw age substitution','measured decoder',HEAD.size+sample*ROW.size+56,'I',0)
    mapping=trial.doc('display_runs')['characterization']['mapping']
    case('clock drift','clock uncertainty',role='characterization',mapping=dict(mapping,ppm=251))
    case('common clock shifted','clock alignment',role='characterization',
         mapping=dict(mapping,common_epoch_us=mapping['common_epoch_us']+2000))
    rows=trial.rows('trace_oil')
    case('missing oil service','external coverage',dict(trace_oil=rows[1:]))
    rows[0]['oil_gap_upper_us']='1'
    case('understated oil service','oil service evidence',dict(trace_oil=rows))
    case('issued oil service uncertainty','logger oil service',role='issued',oil_error_us=10.001)
    wrong=trial.rows('analyzer')
    wrong[0]['service_us']='90'
    case('guessed service','guessed receiver',dict(analyzer=wrong))
    issued=trial.rows('issued_presentation')
    issued[20]['glyph_psi']='10.3'
    case('incorrect production glyph','camera does not match',dict(issued_presentation=issued))
    case('characterization camera substituted','substituted display',
         dict(issued_camera=(trial.folder/'camera').read_bytes()))
    for field,value,reason in [('last_live_us',310000,'stale display'),
                               ('automatic',False,'manual restart'),
                               ('glyph_psi','9.9','automatic display rejoin')]:
        rec=trial.doc('issued_recovery')
        rec['cycles'][0][field]=value
        case('issued '+field,reason,dict(issued_recovery=rec))

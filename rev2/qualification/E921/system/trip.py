"""Integrated ignition-to-remount run, separating peripheral timing from measured time."""
from pathlib import Path
from tempfile import TemporaryDirectory
import csv,io,json,hashlib,struct,zlib,subprocess,sys,os

P=Path(__file__).resolve().parent
E=P.parent
sys.path.insert(0,str(E/'recorder'))
import recovery as worker
F=worker.d.F
pin_faults="pin-reset pin-dir tx-low pin-enable pin-oe pin-data pin-route pin-drive standby-after reattach".split()

def stage(folder):
    sketch=(F/'cca_telemetry/cca_telemetry.ino').read_text()
    def span(a,b):
        assert sketch.count(a)==1 and sketch.count(b)==1,(a,b)
        return sketch[sketch.index(a):sketch.index(b)]
    source=span('static inline bool timeReached','static inline uint32_t elapsedMs')
    source+=span('static bool g_canDriverInstalled','struct CanSlot {')
    source+=span('static void updateCanStatus','static bool sendCanSlot')
    (folder/'lifecycle.inc').write_text(source)
    fixture=worker.adapter.split('bool kind(const char* prefix){')[0]
    # Stimulus comes only from observe() on the peripheral clock.
    marker="if(produce++<50){twai_message_t can{};can.identifier=0x321;capture(can);}"
    assert fixture.count(marker)==1
    fixture=fixture.replace(marker,'')
    fixture=fixture.replace('*total=4096*1024;*free=1024*1024;', '*total=32ULL<<30;*free=28ULL<<30;')
    fixture=fixture.replace('scenario!="psram"', 'scenario!="long"')
    assert "*free=28ULL" in fixture and 'scenario!="long"' in fixture
    # Advance the deterministic clock only when the worker needs to wait.
    # Return from the fake RTOS wait on the first real producer enqueue.
    wait='if(scenario=="short-pulse" && now()>=998 && now()<1000)tick(20);\\n else tick(1);'.replace('\\n','\n')
    assert fixture.count(wait)==1
    fixture=fixture.replace(wait,'for(unsigned i=0; i<ticks && fifo.empty() && media::valid(); ++i)tick(1);')
    fixture=fixture.replace('if(fifo.empty()){tick(ticks);return 0;}','if(fifo.empty())return 0;')
    fixture+=(P/'trip.cpp').read_text()
    worker.build(folder,fixture)

def run(folder,scenario,length):
    wd=folder/scenario
    wd.mkdir()
    old=wd/'AABBCCDD.GR1'
    old.write_bytes(b'prior-file-proof')
    cmd=subprocess.run([folder/'worker',scenario,str(length)],cwd=wd,capture_output=True,text=True,timeout=180)
    if cmd.returncode:raise RuntimeError((scenario,cmd.returncode,cmd.stdout[-240:],cmd.stderr[-850:]))
    assert old.read_bytes()==b'prior-file-proof'
    csvrows=csv.reader(io.StringIO(cmd.stdout))
    q,=[list(map(int,row[1:])) for row in csvrows if row[0]=='RESULT']
    files=sorted(wd.glob('0000*.GR1'))
    assert len(files)==q[1] and q[10]==0 and sum(q[9:13])==q[13]
    plan={'joined':(1,3),'stale':(1,2),'standby':(501,1),'live-remap':(1,2)}
    plan.update({name:(501,2) for name in ["start","retry",*pin_faults]})
    assert (q[3],q[4])==plan.get(scenario,(1,1)), q
    result=[]
    for i,p in enumerate(files):
        assert p.stem==f'{0x1235+i:08X}'
        scan=verify(p,i,scenario=='joined',scenario=='live-remap')
        result.append(scan)
    visible_loss=0
    if len(files)>1:
        # This host FS retains the complete, written-but-unsynced tail.
        # Only the omitted records should be absent from the raw stream.
        visible_loss=result[1][0]-result[0][1]-1
        assert visible_loss==q[9]+q[11]>0 and q[12]>0
        assert q[-1]-6307000<5000000
    if scenario=='long': assert result[0][3]>2**32
    assert result[-1][3]>=(length+200-110)*1000 and result[0][2]<q[8]<=5000000
    return [scenario,*q,visible_loss,*map(sum,zip(*(r[4:] for r in result))),
            hashlib.sha256(b''.join(p.read_bytes() for p in files)).hexdigest()]


def verify(path,index,joint,remap):
    """Independent fixed-width and wire stimulus oracle. No logger codec imports."""
    raw=path.read_bytes()
    assert len(raw)%32==0
    identity=json.loads((F/'SOURCE_MANIFEST.json').read_bytes())['input_sha256'][:16]
    magic,flag,seed,open_us,source,board,harness=struct.unpack_from('<3sBIQQHH',raw)
    assert (magic,flag,source,board,harness)==(b'GH2',1,int(identity,16),7,2)
    assert struct.unpack_from('<3sBIQQHBB',raw,32)==(b'GB1',5,int(path.stem,16),0xabcdef,0x123456,0,index+1,0)
    for start in (0,32):
        assert zlib.crc32(raw[start:start+28])==int.from_bytes(raw[start+28:start+32],'little')
    prior=struct.pack('<I',seed)
    first=struct.unpack_from('<I',raw,68)[0]
    start=struct.unpack_from('<Q',raw,72)[0]
    assert open_us<=start and start-open_us<20000
    fixes={}
    hist={}
    can=flex=pps=withdrawn=0
    last=first-1
    latest=0
    head=6300 if index else 760
    expect_rpm=6510 if index else 760
    expect_side=(expect_rpm+99)//100*100
    extras=(0x710,0x779,0x8001ff00,0x40000456)
    side=0
    parser=struct.Struct('<3sBIQIII')
    for i in range(64,len(raw),32):
        crc=raw[i+28:i+32]
        assert zlib.crc32(prior+raw[i:i+28])==int.from_bytes(crc,'little')
        prior=crc
        tag,flags,seq,stamp,a,b,c=parser.unpack_from(raw,i)
        assert seq==last+1
        last=seq
        latest=max(stamp,latest)
        tick=stamp//1000-200
        if tag==b'GC1':
            assert flags==8 and stamp%1000==0
            if a==0x40:
                assert tick==expect_rpm and b&65535==0
                expect_rpm+=10
                if joint and expect_rpm==12510:expect_rpm+=500
                if remap and expect_rpm==4510:expect_rpm+=500
            else:
                assert tick==expect_side and a==extras[side] and (b&65535)==(42 if side!=3 else 0)
                side=(side+1)%4
                if not side:
                    expect_side+=100
                    if joint and expect_side==12600:expect_side+=500
                    if remap and expect_side==4600:expect_side+=500
            if a==0x40000456:assert (b,c)==(0,0)
            else:assert b>>16==1200+tick//10%5500 and c==tick
            can+=1
        elif tag==b'GE1':
            assert tick==head+flex*20 and a==tick//20-1
            assert flags==(tick//20)%2 and (b,c)==(20000,1)
            flex+=1
        elif tag==b'GP1':
            assert tick==1000*(pps+1+6*index) and c==tick//1000
            assert a==(1000000 if tick>1000 else 0) and b==1 and flags==(tick>2000)
            pps+=1
        elif tag==b'GY1':
            assert a>hist.get(flags,0) and b==0 and c==0
            hist[flags]=a
        elif tag==b'GT2':
            assert flags==1 and (a,b,c)==(20260810,tick,tick//100)
            assert c not in fixes and raw[i+32:i+35]==b'GL1' and raw[i+64:i+67]==b'GV1'
            assert tick==(6300 if index else 800)+100*len(fixes)
            fixes[c]=None
        elif tag in (b'GL1',b'GV1'):
            assert c in fixes
            assert (flags,tick)==(1,c*100)
            assert (a,b)==((335000000,2**32-1118000000) if tag==b'GL1' else (26389,90000))
        else:
            assert tag==b'GZ1' and c in fixes and (a,b)==(20260810,c*100)
            if tick==b:
                assert flags==(tick%1700!=0) and stamp%1000==5 and fixes[c] is None
            else:
                assert flags==0 and tick-b==100 and tick%4700==200 and stamp%1000==8 and fixes[c]==1
            fixes[c]=flags
            withdrawn+=int(not flags)
    # The abrupt end may leave an unconfirmed observation. No credit for it.
    assert latest<=(expect_rpm+200)*1000+8 and len(fixes)>25 and withdrawn>0
    assert hist[0]==hist[1]*2>0
    if index: assert hist[2]==4 and hist[3]==1
    else: assert set(hist)=={0,1}
    prefix=path.with_suffix('.prefix')
    r=subprocess.run([sys.executable,'-B',F/'tools/read_session.py','--family',path,
                      '--recover',prefix,'--timing'],check=True,capture_output=True)
    assert not r.stderr and prefix.read_bytes()==raw
    t=json.loads(r.stdout)
    assert t['complete_visible_prefix'] and not t['sequence_gap_events']
    assert t['pps']['records']==pps and t['flex_gpio']['edges']==flex
    rm=t['rmc']
    valid=sum(v==1 for v in fixes.values())
    assert (rm['records'],rm['valid_fix_epochs'],rm['withdrawn'])==(len(fixes),valid,withdrawn)
    assert not rm['epoch_discontinuities'] and rm['exact_100ms_intervals']==len(fixes)-1
    return first,last,start,latest,last-first+1,can,flex,pps,len(fixes),valid,withdrawn


if __name__=='__main__':
    with TemporaryDirectory() as temp:
        path=Path(temp)
        stage(path)
        rows=[]
        for scenario in ['alone','phone','joined','stale','start','retry',*pin_faults,'standby','live-remap','long']:
            row=run(path,scenario,4400000 if scenario=='long' else 20000)
            rows.append(row)
            print(row[0],row[17],'raw records in host file',row[14],'flagged',row[16],'absent',flush=True)
        assert rows[0][-1]==rows[1][-1] and not rows[0][8] and rows[1][8]==2000
        # Stop the comparison at the last common tick. A different fill
        # phase at power-off can leave a different unsynced tail.
        remap,=[r for r in rows if r[0]=='live-remap']
        def window(case):
            fields=struct.iter_unpack('<3sBIQIIII',(path/case/'00001235.GR1').read_bytes()[64:])
            return [(kind,t//1000-200,a,b,c) for kind,flag,seq,t,a,b,c,crc in fields
                    if kind!=b'GY1' and t//1000-200<=19900]
        base=window('alone')
        expected=[r for r in base if not (r[0]==b'GC1' and 4510<=r[1]<5010)]
        assert len(base)-len(expected)==70 and expected==window('live-remap')
        assert rows[0][18]-remap[18]==76 and rows[0][19]-remap[19]==2
        assert rows[0][20:24]==remap[20:24]
        from recovery_test import replay
        replay(path/'joined/00001235.GR1',path)
        out=io.StringIO()
        w=csv.writer(out,lineterminator='\n')
        w.writerow(('scenario duration_ms mounts first_can_ms_from_worker initial_enable_ms attempts rx_data '
                    'filtered forwarded first_telemetry_sync_boot_us offline overflow abandoned unconfirmed '
                    'warned last_mount_sync_boot_us missing records can flex pps epochs confirmed withdrawn sha256').split())
        w.writerows(rows)
        dest=P/'trip-HOLD.csv'
        if '--write' in sys.argv:dest.write_text(out.getvalue())
        else:assert dest.read_text()==out.getvalue()
        print('PASS independent CRC, ordinal, payload, boot, host timing reader, BOX warning and USB file controls')

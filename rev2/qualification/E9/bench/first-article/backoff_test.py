"""Synthetic SD contact edges and real worker observations for the public CLI."""
from contextlib import contextmanager
import copy
import csv
import errno
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import zlib

from sd_start import context
from sd_test import capture, close


@contextmanager
def worker(meta):
    """Alter only the disposable mock. Include the unedited logger translation unit."""
    import test_storage_worker as harness
    from pressure import firmware
    source=json.loads((firmware/'SOURCE_MANIFEST.json').read_bytes())['input_sha256'][:16]
    salt=hashlib.sha256(json.dumps(context(meta,'A'),sort_keys=True).encode()).hexdigest()[:32]
    mac=int.from_bytes(bytes.fromhex(meta['unit'].replace(':','')),'little')
    old=harness.FIXTURE
    header=harness.HEADERS['Arduino.h']
    modified=old
    for before,after in [
        ('#include "recording/recorder.cpp"', f'''#include <cstdlib>
#undef GR86_SOURCE_ID
#define GR86_SOURCE_ID 0x{source}ULL
#include "recording/recorder.cpp"
unsigned setting(const char* key){{return unsigned(std::atoi(std::getenv(key)));}}'''),
        ('scenario=argv[1];',f'scenario=argv[1]; identify(0x{mac:x}ULL,0x{salt[:16]}ULL,1);'),
        ('UINT64_C(0xfffe0000)','UINT64_C(9000)'),
        (' const uint32_t elapsed=clockMs-started;',r''' const uint32_t elapsed=clockMs-started;
 if(mountAttempts==setting("WHEN")){
   unsigned dt=clockMs-poweredOffAt;
   if(!socketPower && dt>=setting("OPEN") && dt<setting("CLOSE"))return HIGH;
 }'''),
        ('socketPower=v;',r'''socketPower=v;
 printf("POWER %d %lld\n",v,(long long)esp_timer_get_time());'''),
        ('if(powerCycles>=2 && (ms==100 || ms==150))throw Finished{};',
         'if(uint32_t(clockMs-started)>6000)throw Finished{};'),
        ('assert(freq==(slow?10000u:20000u));',r'printf("FREQ %u\n",freq);'),
        ('if(slow && scenario.rfind("seated-",0)==0)assert(uint32_t(clockMs-poweredOffAt)>=500);',
         'if(slow && freq==10000 && !setting("INIT"))assert(uint32_t(clockMs-poweredOffAt)>=500);'),
        ('++mountAttempts;', '++mountAttempts; if(setting("INIT") & (1u<<mountAttempts)){clockMs+=6;return false;}'),
        ('''if((scenario=="seated-data" && mountAttempts==1 && writeCount==3) ||
    (scenario=="seated-persistent" && lseek(fd,0,SEEK_CUR)>=32)){
   errno=ETIMEDOUT;return -1;''',
         '''if(mountAttempts<=setting("FAILURES") && writeCount==3*mountAttempts){
   errno=setting(mountAttempts==1 ? "CAUSE" : "NEXT");return -1;'''),
        (' assert(ticks==20);',' assert(ticks==20); if(healthyUs)throw Finished{};'),
        ('(mountAttempts==1 ? 25u : 65u)','(25u*mountAttempts)'),
        ('assert(seatedRetries==1 && slowerMountAttempts==1 && mountAttempts==2);',
         'assert(healthyUs && session.load()); Print port; printStatus(port); return 0;')]:
        assert modified.count(before)==1,before
        modified=modified.replace(before,after)
    try:
        harness.HEADERS['Arduino.h']=header.replace('void printf(const char*,Args...){}',
            'void printf(const char* f,Args... a){std::printf(f,a...);}')
        harness.FIXTURE=modified
        harness.StorageWorker.setUpClass()
        yield harness.StorageWorker.e9
    finally:
        harness.FIXTURE=old
        harness.HEADERS['Arduino.h']=header
        harness.StorageWorker.tearDownClass()


def record(exe, cause='ETIMEDOUT', opened=25, closed=75, when=1, second=None, init=0):
    env=dict(os.environ, WHEN=str(when), OPEN=str(opened), CLOSE=str(closed), INIT=str(init),
             CAUSE=str(getattr(errno,cause,0)), NEXT=str(getattr(errno,second or '',0)),
             FAILURES=str(2 if second else int(bool(cause))))
    with tempfile.TemporaryDirectory() as d:
        log=subprocess.check_output([exe,'seated-data'],cwd=d,env=env,text=True,timeout=10)
        prefix,=[f.read_bytes()[:96] for f in Path(d).glob('*.GR1') if f.stat().st_size>=96]
    return log,prefix


def mutation(case, old, new):
    altered=copy.deepcopy(case)
    packet=altered['startup_uart']['A']
    assert packet['stats_reply'].count(old)==1, old
    packet['stats_reply']=packet['stats_reply'].replace(old,new)
    close(packet)
    return altered


def exercise(trial, label, case, why='', hold=True):
    good=case['attempts']['A'][-1]
    report=trial('SD '+label,why,case,sd_s=max(2078020,good['sync']+1020)/1000000,
                 prefix='E911',renew=True)
    if not why:
        sd=report['results']['sd_recovery']
        assert (sd['A']['contact_disposition']=='HOLD')==hold
        assert sd['B']['contact_disposition']=='no interruption observed'
    return report


def probe(trial,trace):
    """Exact 2402935 timestamps and GB1 remount identity, correct and corrupted."""
    from recovery_test import media_case
    case=media_case(trial,trace,detected=1027000)
    case['attempts']['A'][0]['media_error']='ETIMEDOUT'
    assert case['attempts']['A'][1]['enable']==1062000
    for row in case['reset_and_bulk']:
        if row['cycle']=='A' and 900000<=int(row['t_us'])<950000:
            row['detect']=0
    case['startup_uart']=capture(trial.run,case['attempts'])
    packet=case['startup_uart']['A']
    raw=bytearray.fromhex(packet['bus']['prefix_hex'])
    raw[58]=2
    struct.pack_into('<I',raw,60,zlib.crc32(raw[32:60]))
    packet['bus']['prefix_hex']=raw.hex()
    case=mutation(case,'last_ceiling_kHz=10000','last_ceiling_kHz=20000')
    return mutation(case,'slower_attempts=1','slower_attempts=0')


def replay(exe,trial,trace,label,expected,*,cause='ETIMEDOUT',opened=25,closed=75,
           when=1,second=None,init=0,why=''):
    """Use real C++ attempt and summary lines, card bytes, errors and clock choices."""
    log,prefix=record(exe,cause,opened,closed,when,second,init)
    origin=191000
    off=[int(t)+origin for t in re.findall(r'^POWER 0 (\d+)',log,re.M)][1:]
    opening=off[when-1]+opened*1000 if when else None
    closure=off[when-1]+closed*1000 if when else None
    power=iter(off)
    attempts=[]
    for line in log.splitlines():
        if line.startswith('SD attempt '):
            i,*native=map(int,re.findall(r'\d+',line))
            assert len(native)==6 and i==len(attempts)+1
            a=dict(zip('detect enable access mount write sync'.split(),
                       [u+origin if u else None for u in native],strict=True))
            a.update(attempt=i,lost=0,worker=200000)
            if not a['sync']:
                a['abort']=next(power) if a['enable'] else opening
                if a['mount']:
                    a['media_error']=cause if i==1 else second
            attempts.append(a)
    assert next(power,None) is None
    enabled=[int(t)+origin for t in re.findall(r'^POWER 1 (\d+)',log,re.M)]
    assert enabled==[a['enable'] for a in attempts if a['enable']]
    freq=list(map(int,re.findall(r'^FREQ (\d+)',log,re.M)))
    summary=tuple(int(re.search(k+r'=(\d+)',log)[1]) for k in
        ('seated_retries','slower_attempts','last_ceiling_kHz','last_errno',' errors','interrupted_insertions'))
    assert summary==expected and summary[1]==freq.count(10000) and summary[2]==freq[-1],(label,log)
    assert len(freq)==sum(a['access'] is not None for a in attempts)
    status=log[log.index('SD start us'):]
    # Only this constant differs between the Linux mock and pinned newlib.
    status=status.replace(f'last_errno={errno.ETIMEDOUT} ', 'last_errno=116 ')
    print(f'E911 | compiled {label} | clocks {freq} kHz | seated,slow,final,host_errno,errors,interrupted {summary}')
    history=trial.doc('attempts')
    history['A']=attempts
    for k in 'worker detect enable access mount write sync'.split():
        history['B'][0][k]+=2000000
    radio=trial.rows('ble_events')
    radio[1]['t_us']=6998980
    final=attempts[-1]
    rows=list(csv.DictReader(trace(wr=final['sync']//1000-993)))
    for row in rows:
        t=int(row['t_us'])
        if row['cycle']=='B':
            row['t_us']=t+2000000
            continue
        if when and opening<=t<closure:
            row['detect']=0
        for field in ('sd','io_seen','card_ready','write','recording_ready'):
            row[field]=0
        for a in attempts:
            if a['enable'] and a['enable']<=t<a.get('abort',10**10):
                for field,stage in zip(('sd','io_seen','card_ready','write','recording_ready'),
                                       ('enable','access','mount','write','sync'),strict=True):
                    row[field]=int(a[stage] is not None and t>=a[stage])
    packets=capture(trial.run,history)
    p=packets['A']
    p['stats_reply']=p['stats_reply'].split('SD start us')[0]+status+'=================\n'
    p['bus'].update(prefix_hex=prefix.hex(), header_complete_us=final['mount']+500)
    close(p)
    case=dict(attempts=history,ble_events=radio,reset_and_bulk=rows,startup_uart=packets)
    exercise(trial,label,case,why,hold=bool(when))
    return case


def checks(trial,trace,extra):
    case=probe(trial,trace)
    with worker(trial.run) as exe:
        if not extra:
            out=exercise(trial,'875 off, open [900,950), detect 1027, sync 2095 ms, contact HOLD',case)
            assert out['results']['sd_recovery']['A']==dict(
                seated=1,slower=0,ceiling=20000,interrupted=0,errors=1,
                errno='ETIMEDOUT',contact_disposition='HOLD')
            exercise(trial,'only count changed to zero',
                     mutation(case,'seated_retries=1','seated_retries=0'),'SD retry counters')
            for name in ('ETIMEDOUT','EAGAIN'):
                code=getattr(errno,name)
                replay(exe,trial,trace,name+' open 25-75 ms',(1,0,20000,code,1,0),cause=name)
                replay(exe,trial,trace,name+' stable',(1,1,10000,code,1,0),cause=name,when=0)
            for name in ('EIO','ENOSPC'):
                replay(exe,trial,trace,name+' removed and reinserted',
                       (0,0,20000,getattr(errno,name),1,0),cause=name,opened=20,closed=140)
            replay(exe,trial,trace,'second mounted timeout then removal',(1,1,20000,errno.ETIMEDOUT,2,0),
                   when=2,second='ETIMEDOUT',opened=20,closed=140)
            replay(exe,trial,trace,'slower init failed, removal clears errno',(1,1,20000,0,2,0),
                   when=2,init=4,opened=20,closed=140)
            return
        replay(exe,trial,trace,'open before entry read, unresolved switch timing',
               (0,0,20000,errno.ETIMEDOUT,1,0),opened=0,why='failed mount contact or shutdown')
        replay(exe,trial,trace,'open +500 ms, cannot resolve completion',
               (1,0,20000,errno.ETIMEDOUT,1,0),opened=500,closed=550,why='SD ambiguous backoff')
        replay(exe,trial,trace,'open +510 ms after next detect, no slower mount',
               (1,0,20000,errno.ETIMEDOUT,1,1),opened=510,closed=555)
        replay(exe,trial,trace,'init cancellation counts interruption',
               (0,0,20000,0,0,1),init=2,cause='')
        twice=replay(exe,trial,trace,'second error retained after reinsertion',
            (1,1,20000,errno.EIO,2,0),second='EIO',when=2,opened=20,closed=140)
        exercise(trial,'retaining first errno after second error',
                 mutation(twice,'last_errno=5','last_errno=116'),'SD retry errno')
        exercise(trial,'invent extra backoff on second failure',
                 mutation(twice,'seated_retries=1','seated_retries=2'),'SD retry counters')
        replay(exe,trial,trace,'+395 ms opening captured before deadline',
               (1,0,20000,errno.ETIMEDOUT,1,0),opened=395,closed=440)
        replay(exe,trial,trace,'+505 ms at last mock poll',
               (1,0,20000,errno.ETIMEDOUT,1,0),opened=505,closed=540,why='SD ambiguous backoff')
    for target,old,new,reason in [
        ('Linux timeout','last_errno=116','last_errno=110','SD retry errno'),
        ('busy instead of timeout','last_errno=116','last_errno=11','SD retry errno'),
        ('error erased on reinsertion','last_errno=116','last_errno=0','SD retry errno'),
        ('extra error',' errors=1',' errors=2','SD retry counters'),
        ('extra interruption','interrupted_insertions=0','interrupted_insertions=1','SD retry counters'),
        ('extra mount failure','mount_failures=0','mount_failures=1','SD retry counters'),
        ('invent 10 MHz','last_ceiling_kHz=20000','last_ceiling_kHz=10000','SD retry counters'),
        ('invent slower mount','slower_attempts=0','slower_attempts=1','SD retry counters'),
        ('two entries','seated_retries=1','seated_retries=2','SD retry counters'),
        ('short backoff policy','backoff_ms=500','backoff_ms=499','SD inactive')]:
        exercise(trial,target,mutation(case,old,new),reason)
    for symbolic in ('EUNKNOWN','EWOULDBLOCK','EABCD116'):
        changed=copy.deepcopy(case)
        changed['attempts']['A'][0]['media_error']=symbolic
        exercise(trial,'unsupported '+symbolic,changed,'SD unsupported media errno')
    for a,b,why in [
        (877020,950000,'SD ambiguous backoff'), # next−opening+2e = 150 ms
        (877021,950000,''),                     # separated by one more µs
        (900000,905019,'SD ambiguous backoff'),
        (900000,905020,''),
        (900000,1026981,'SD uncertain reinsertion'),
        (900000,1026980,''),
        (900000,900000,'early retry')]:
        changed=copy.deepcopy(case)
        rows=changed['reset_and_bulk']
        for t in (a,b):
            if t%1000:
                i=next(i for i,r in enumerate(rows) if int(r['t_us'])>t)
                rows.insert(i,dict(rows[i-1],t_us=t))
        for r in rows:
            if r['cycle']=='A' and int(r['t_us'])>=875000:
                r['detect']=int(not a<=int(r['t_us'])<b)
        exercise(trial,f'contact [{a},{b}) us',changed,why)
    changed=copy.deepcopy(case)
    next_attempt=changed['attempts']['A'][1]
    next_attempt['detect']=1025019
    changed['attempts']['A'][0]['abort']-=20
    p=changed['startup_uart']['A']
    changed=mutation(changed,'detect=836000','detect=834019')
    exercise(trial,'physical off governs 149999 us discharge',changed,'early retry')
    healthy=trial.doc('startup_uart')
    for old,new,why in [('last_errno=0','last_errno=116','SD retry errno'),
                        (' errors=0',' errors=1','SD retry counters')]:
        exercise(trial,'no error but '+new.strip(),mutation(dict(startup_uart=healthy,
                 attempts=trial.doc('attempts')),old,new),why)

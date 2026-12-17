"""Rebuild the SD worker and check the timed capture contract through inspect_run."""
import copy
import csv
from pathlib import Path
import re
import subprocess
import tempfile


def worker_bounce():
    # Port of the f450351 probe. Only the host clock, observation duration
    # and tracing change. Compile the released worker from the source tree.
    import test_storage_worker as harness
    source = harness.FIXTURE
    marker = 'if(scenario=="power-bounce" || scenario=="detect-bounce"){'
    dump = r'''
    printf("worker,detect,enable,access,mount,write,sync\n");
    for (size_t i=0;i<attemptCount;++i) {
      const auto& a=attempts[i];
      printf("%u,%u,%u,%u,%u,%u,%u\n",workerUs.load(),a.detect.load(),a.enable.load(),
             a.access.load(),a.mounted.load(),a.data.load(),a.sync.load());
    }
    '''
    try:
        for old,new in [('scenario=="normal" ? UINT64_C(200000)','true ? UINT64_C(200000)'),
                        ('>1750','>2300'),
                        ('socketPower=v;',r'printf("SD enabled=%u t=%lld\n",v,(long long)esp_timer_get_time()); socketPower=v;'),
                        (marker,dump+marker)]:
            assert harness.FIXTURE.count(old)==1
            harness.FIXTURE = harness.FIXTURE.replace(old,new)
        harness.StorageWorker.setUpClass()
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/'AABBCCDD.GR1').write_text('old')
            log = subprocess.check_output([harness.StorageWorker.e9,'power-bounce'],cwd=d,text=True)
    finally:
        harness.FIXTURE = source
        harness.StorageWorker.tearDownClass()
    powers = [(int(level),int(t)) for level,t in re.findall(r'SD enabled=(\d) t=(\d+)',log)]
    assert powers == [(0,200000),(1,839000),(0,849000),(1,1036000),(0,2510000)]
    attempts = []
    for row in csv.DictReader(log[log.index('worker,'):].splitlines()):
        attempts.append(dict({k:int(v) or None for k,v in row.items()},attempt=len(attempts)+1,lost=0))
    failed, good = attempts
    assert failed['access'] is None and good['detect']==1001000 and good['sync']==2069000
    failed['abort'] = powers[2][1]
    print('Compiled worker, synthetic switch and UART captures\n'+log, end='')
    return attempts


def powered_case(trial, trace, attempts):
    records = trial.doc('attempts')
    records['A'] = attempts
    for key in 'worker detect enable access mount write sync'.split():
        records['B'][0][key] += 2000000
    radio = trial.rows('ble_events')
    radio[1]['t_us'] = 6998980
    rows = list(csv.DictReader(trace(sd=1036,wr=1076)))
    for row in rows:
        t = int(row['t_us'])
        if row['cycle']=='B':
            row['t_us'] = t+2000000
        else:
            row.update(sd=int(839000<=t<849000 or t>=1036000),
                       detect=int(100000<=t<847000 or t>=882000))
    return dict(attempts=records,ble_events=radio,reset_and_bulk=rows)


def check_recovery(trial, trace):
    valid = powered_case(trial, trace, worker_bounce())
    trial('P3 SD enable 839, open 847, off 849, detect 1001, sync 2069 ms', changes=valid)
    for label, reason, start, end, change in [
            ('opening erased','pre-access opening',847,882,dict(detect=1)),
            ('before enable','early SD enable',838,847,dict(detect=0)),
            ('at enable','early SD enable',839,847,dict(detect=0)),
            ('shutdown missing','powered contact loss',849,1036,dict(sd=1)),
            ('worker delay too long','powered contact loss',842,847,dict(detect=0)),
            ('I/O after loss','powered contact loss',848,849,dict(io_seen=1)),
            ('write after loss','early first write',848,849,dict(write=1)),
            ('opening at access','powered contact loss',1061,1062,dict(detect=0)),
            ('absent final bus activity','missing edge',1061,2072,dict(io_seen=0)),
            ('lost final sync','missing edge',2069,2072,dict(recording_ready=0))]:
        case = copy.deepcopy(valid)
        for row in case['reset_and_bulk']:
            if start*1000<=int(row['t_us'])<end*1000:
                row.update(change)
        trial('P3 SD '+label,reason,case)
    for t,reason in [(999019,'early retry'),(999020,''),(999021,'')]:
        case = copy.deepcopy(valid)
        case['attempts']['A'][1]['detect'] = t
        trial(f'P3 SD corrected discharge {t-849020} us',reason,case)
    # Barely aligned earlier annotation must not shorten the physical wait.
    case = copy.deepcopy(valid)
    case['attempts']['A'][0]['abort'] -= 20
    case['attempts']['A'][1]['detect'] = 999010
    trial('P3 SD late measured off governs discharge','early retry',case)
    case = copy.deepcopy(valid)
    case['attempts']['A'][0]['access'] = 848000
    trial('P3 SD fabricated access during power bounce','attempt access',case)

    trial('P3 SD third seated initialization','second mount failure needs removal',
          media_case(trial,trace,repeated=True),sd_s=2.66902)
    for cause,detected,why in [(None,1375020,'missing media error'),
            ('ENOSPC',1375020,'unauthorized seated'),('EIO',1375020,'unauthorized seated'),
            ('EAGAIN',1375019,'early retry'),('ETIMEDOUT',1375020,''),('EAGAIN',1375021,'')]:
        case=media_case(trial,trace,detected=detected)
        if cause:
            case['attempts']['A'][0]['media_error']=cause
        trial(f'P3 SD media retry {cause} at {detected}',why,case,sd_s=2.44402)

    def radio_case(label,t,reason='',rows=None,cycle=0):
        radio = trial.rows('ble_events')
        radio[cycle]['t_us'] = t
        changes = dict(ble_events=radio)
        if rows is not None:
            changes['reset_and_bulk'] = rows
        upper = max(int(r['t_us'])-origin+20 for r,origin in zip(radio,[-1000,2999000]))
        trial('P3 BLE '+label,reason,changes,ble_s=upper/1e6)
    radio_case('before sync',1100000)
    radio_case('after sync with power held',1872600)
    radio_case('last covered microsecond',1872980)
    radio_case('capture edge ambiguous',1872981,'powered BLE')
    radio_case('A in B',3030000,'powered BLE')
    radio_case('next reset before',3394999,'powered BLE')
    radio_case('next reset after',3395001,'powered BLE')
    radio_case('overlapping own reset',190020,'unsupported BLE')
    radio_case('own reset cleared',190021)
    rows = list(csv.DictReader(trace(extend=2922)))
    radio_case('post-sync exactly 5 seconds',7998980,rows=rows,cycle=1)
    for signal in ('ignition','sense','reset_n','gate','input_good'):
        altered = [dict(row) for row in rows]
        for row in altered:
            if row['t_us']=='5010000':
                row[signal]='0'
                if signal=='input_good':
                    row.update(F1_lower_V=11)
        radio_case('loss of '+signal,7998980,'F1 threshold' if signal=='ignition' else 'early pulse',
                   altered,1)


def media_case(trial,trace,*,repeated=False,detected=1375020):
    """Seated timeout after mount, or a pair of failed initialization attempts."""
    records=trial.doc('attempts')
    good=records['A'][0]
    if repeated:
        failed=[dict(good,mount=None,write=None,sync=None,abort=870000),
                dict(good,attempt=2,detect=1024000,enable=1059000,access=1084000,
                     mount=None,write=None,sync=None,abort=1090000)]
        detected=1600000
        enable=1635000
    else:
        failed=[dict(good,write=None,sync=None,abort=875000)]
        enable=(detected//1000+35)*1000
    final=dict(good,attempt=len(failed)+1,detect=detected,enable=enable,
               access=enable+25000,mount=enable+25000,write=enable+40000,sync=enable+1033000)
    records['A']=failed+[final]
    for key in 'worker detect enable access mount write sync'.split():
        records['B'][0][key]+=2000000
    radio=trial.rows('ble_events')
    radio[1]['t_us']=6998980
    rows=list(csv.DictReader(trace(sd=enable//1000,wr=enable//1000+40)))
    for row in rows:
        t=int(row['t_us'])
        if row['cycle']=='B':
            row['t_us']=t+2000000
        else:
            for attempt in failed:
                if attempt['enable']<=t<attempt['abort']:
                    row.update(sd=1,io_seen=int(t>=attempt['access']),
                               card_ready=int(attempt['mount'] is not None and t>=attempt['mount']))
    return dict(attempts=records,ble_events=radio,reset_and_bulk=rows)

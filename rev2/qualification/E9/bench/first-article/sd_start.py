"""Validate boot-relative SD telemetry against an independently timed capture.

Only reads files. The challenge CLI prints the command to put on UART0.
The physical operator retains the analyzer original and both directions.
"""
import argparse
from decimal import Decimal, ROUND_HALF_EVEN
import hashlib
import json
from pathlib import Path
import re
import secrets
import struct
import zlib

from inspect_run import D, check, loads

STAGES = 'detect enable access mount write sync'.split()
SUMMARY = 'worker enable mount write sync'.split()
MAX = (1 << 32) - 1
N = r'(0|[1-9]\d{0,9})'
START = 'SD start us worker={} enable={} card={} data={} synced_data={}'
ATTEMPT = 'SD attempt {} us detect={} enable={} access={} mount={} data={} sync={}'
ERRORS = {'EIO': 5, 'EAGAIN': 11, 'ENOSPC': 28, 'ETIMEDOUT': 116}  # Pinned ESP32 newlib, not Linux errno.


def context(meta, cycle):
    keys = 'serial lot unit logger_sha media run_id utc_date'.split()
    check(cycle in meta['cycle_ids'] and all(isinstance(meta[k], str) and meta[k].strip() for k in keys),
          'SD capture identity')
    check(isinstance(meta['channels']['reset_and_bulk'],str) and meta['channels']['reset_and_bulk'].strip(),
          'SD trigger channel')
    receipt = meta['artifacts']['reset_and_bulk']['acquisition_id']
    check(re.fullmatch('[0-9a-f]{32}', receipt) and int(receipt,16), 'SD acquisition receipt')
    return dict(version=1, cycle=cycle, acquisition_id=receipt,
                clock=meta['channels']['reset_and_bulk'], **{k:meta[k] for k in keys})


def challenge(identity, salt):
    check(re.fullmatch('[0-9a-f]{32}', salt), 'SD challenge salt')
    data = json.dumps([identity, salt], sort_keys=True, separators=(',', ':')).encode('ascii')
    return 'CAL BOOT ' + hashlib.sha256(data).hexdigest()[:16].upper()


def closing(packet):
    # The issued SHOW STATS reply contains no challenge field. Bind its
    # original bytes and the opening BOOT reply into a second fresh command.
    data=[packet[k] for k in ('context','salt','commands','boot_reply','stats_reply')]
    proof=json.dumps(data,sort_keys=True,separators=(',',':')).encode('ascii')
    return 'CAL BOOT '+hashlib.sha256(proof).hexdigest()[:16].upper()+'\n'


def status(raw):
    """Parse one complete SHOW STATS reply, preserving the ordered SD block."""
    raw.encode('ascii')
    check(raw.endswith('\n') and '\r' not in raw.replace('\r\n','') and
          all(c in '\r\n' or 32 <= ord(c) < 127 for c in raw), 'SD UART encoding')
    lines = raw.splitlines()
    check(lines[0]=='=== CCA Stats ===' and lines[-1]=='=================' and
          lines.count(lines[0])==lines.count(lines[-1])==1, 'SD incomplete SHOW STATS')
    def one(prefix, regex):
        rows=[x for x in lines if x.startswith(prefix)]
        m=len(rows)==1 and re.fullmatch(regex,rows[0])
        check(m,'SD UART '+prefix)
        return int(m[1])
    check(one('IO budget:',r'IO budget: log_queued=\d+ log_high=\d+ log_dropped_bytes=(\d+) max_loop_gap_us=\d+ cli_commands=\d+')==0,
          'SD console loss')
    uptime=one('Uptime:',r'Uptime: +(\d+) ms')
    indices=[i for i,s in enumerate(lines) if s.startswith(('SD ', 'Session SD:'))]
    check(indices and indices==list(range(indices[0],indices[-1]+1)), 'SD UART block')
    block=iter(lines[i] for i in indices)
    def take(fmt):
        m=re.fullmatch(fmt.replace('{}',N),next(block,''))
        check(m,'SD UART '+fmt.split(' {')[0])
        values=tuple(map(int,m.groups()))
        check(all(0<=x<MAX for x in values),'SD saturated stamp')
        return values
    summary=dict(zip(SUMMARY,take(START),strict=True))
    count,lost=take('SD attempts={} lost={}')
    check(1<=count<=8 and not lost, 'SD UART attempt loss')
    attempts=[]
    for i in range(1,count+1):
        index,*values=take(ATTEMPT)
        check(index==i, 'SD UART attempt index')
        attempts.append(dict(zip(STAGES,values,strict=True)))
    take('SD I/O: max_write_us={} max_sync_us={}')
    check(re.fullmatch(r'SD queue: depth=[1-9]\d* pending=\d+ memory=(PSRAM|internal)',next(block,'')),
          'SD UART queue')
    retries,errno,wait=take('SD recovery: seated_retries={} last_errno={} backoff_ms={}')
    ceiling,failures,slower=take('SD mount: last_ceiling_kHz={} mount_failures={} slower_attempts={}')
    active,_,_,full,written,_,errors,interrupted=take(
        'Session SD: active={} events={} offline={} queue_full={} written={} abandoned={} errors={} interrupted_insertions={}')
    check(not full, 'SD queue overflow')
    check(next(block,None) is None and active==1 and written>0 and wait==500 and
          ceiling in (10000,20000) and all(summary.values()),'SD inactive or no durable data')
    return dict(summary=summary, attempts=attempts, uptime=uptime, retries=retries, errno=errno,
                failures=failures, slower=slower, errors=errors, interrupted=interrupted, ceiling=ceiling)


class Clock:
    """Common microseconds = epoch + native_us * (1 + correction_ppm/1e6)."""
    def __init__(self, mapping, tick):
        check(set(mapping)=={'epoch_us','ppm','residual_us','rate_error_ppm'},'SD clock fields')
        self.origin=D(mapping['epoch_us'])
        correction=D(mapping['ppm'])
        self.error=D(mapping['rate_error_ppm'])
        self.offset=D(mapping['residual_us'])
        check(self.offset>0 and self.error>0 and abs(correction)+self.error<=250,
              'SD clock drift or alignment')
        self.scale=1+correction/1000000
        self.tick=tick

    def __call__(self, raw):
        # One native microsecond plus nearest-us export and measured residual.
        check(Decimal('1.501')+self.offset+self.error*raw/1000000<=self.tick,
              'SD clock uncertainty')
        return (self.origin+self.scale*raw).to_integral_value(rounding=ROUND_HALF_EVEN)


def verify_prefix(bus, mac, boot, mount, write, remount):
    from pressure import firmware, gr
    original = bytes.fromhex(bus['prefix_hex'])
    check(len(original)==96, 'SD bus missing data prefix')
    h=gr.decode(original[:32])
    b=gr.decode(original[32:64])
    check(h.get('chain_seed') is not None and b.get('kind')=='identity' and b['segment']==0 and
          b['start'] in (('initial','remount') if remount else ('initial',)), 'SD recording prefix')
    expected=loads((firmware/'SOURCE_MANIFEST.json').read_bytes())['input_sha256'][:16]
    check((h['source_id'],h['board_profile'],h['harness_contract'])==(expected,7,2) and
          b['unit']==f'{mac:016x}' and b['boot']==boot.lower(), 'SD recording identity')
    check(h['chain_seed']==zlib.crc32(struct.pack('<IQ',int(b['family'],16),h['mono_us']))
          and mount<=h['mono_us']<=write, 'SD recording family or mount')
    first=gr.decode(original[64:],h['chain_seed'])
    check(first['kind'] not in ('header','identity') and first['mono_us']<=write, 'SD first data record')
    return h['mono_us'],first['mono_us']


def verify_cycle(packet, meta, key, history, edge, tick, seen, retry):
    """All common-clock inputs here are integer microseconds, including tick."""
    identity=context(meta,key)
    check(packet['context']==identity and packet['lost']==0 and type(packet['lost']) is int,
          'SD cycle or capture identity')
    cmd=challenge(identity,packet['salt'])
    check(packet['commands']==[cmd+'\n','SHOW STATS\n'], 'SD raw challenge')
    mac=int.from_bytes(bytes.fromhex(meta['unit'].replace(':','')),'little')
    boot=re.fullmatch(rf'BOOT {cmd[9:]} {mac:016X} ([0-9A-F]{{16}})\r?\n', packet['boot_reply'])
    check(boot and int(boot[1],16) and boot[1] not in seen and cmd not in seen,
          'SD boot identity or replay')
    seen.update((boot[1],cmd))
    result=status(packet['stats_reply'])
    attempts=result['attempts']
    summary=result['summary']
    check(len(attempts)==len(history), 'SD UART attempt count')
    clock=Clock(packet['mapping'], tick)
    check(edge['reset_n']<=clock.origin+tick and clock(summary['worker'])==edge['worker'],
          'SD UART worker alignment')
    for i,(raw,a) in enumerate(zip(attempts,history,strict=True),1):
        for k,value in raw.items():
            check((value==0 and a[k] is None) or
                  (value and type(a[k]) is int and clock(value)==a[k]), 'SD UART attempt '+k)
        check(a['attempt']==i and a['worker']==clock(summary['worker']), 'SD UART attempt identity')
        check((i==len(history))==bool(raw['sync']), 'SD UART synced attempt')
    final=attempts[-1]
    # The summary loads a second stamp after each attempt stamp. Neither
    # the header fsync nor a successful write sets healthyUs.
    for k in SUMMARY[1:]:
        check(0<final[k]<=summary[k] and clock(summary[k])-clock(final[k])<=2*tick,
              'SD summary disagrees with successful attempt')
    check(result['failures']==sum(bool(a['access'] and not a['mount']) for a in attempts)
          and result['slower']==retry['slower'] and result['retries']==retry['seated']
          and result['ceiling']==retry['ceiling'] and result['interrupted']==retry['interrupted']
          and result['errors']==retry['errors'],
          'SD retry counters')
    check(result['errno']==(ERRORS[retry['errno']] if retry['errno'] else 0), 'SD retry errno')
    # Arduino ESP32 3.3.6 millis() truncates esp_timer_get_time()/1000.
    # lastSync cannot start before mount, or before the header has finished.
    # A late first data write does not start a second one-second timer.
    mount,write,sync=(final[k] for k in ('mount','write','sync'))
    check(sync//1000 >= mount//1000+1000, 'SD impossible durable sync timer')
    bus=packet['bus']
    header,data=map(D,(bus['header_complete_us'],bus['first_data_complete_us']))
    check(bus['cycle']==key and type(bus['attempt']) is int and bus['attempt']==len(history)
          and bus['clock']==identity['clock'] and bus['acquisition_id']==identity['acquisition_id'], 'SD bus capture identity or data')
    stamp,first=verify_prefix(bus,mac,boot[1],mount,write,any(a['mount'] for a in attempts[:-1]))
    check(max(edge['io_seen'],clock(stamp))<=header+2*tick and
          clock(first)<=data+2*tick and header+2*tick<=data<=clock(sync)+2*tick
          and header<=clock(write)+2*tick,
          'SD header or data bus order')
    # Invert the most favorable possible header completion to bound the
    # earliest tick. Use integer microseconds and a measured drift budget.
    earliest=(header-2*tick-clock.origin)/clock.scale
    check(sync//1000>=int(earliest//1000)+1000, 'SD sync before header timer')
    check(abs(edge['recording_ready']-clock(sync))<=2*tick,'SD sync edge mismatch')
    actual=max(clock(summary['sync']),clock(sync),edge['recording_ready'])
    check(abs(actual-edge['recording_ready'])<=2*tick,'SD recording_ready disagrees with UART')
    check(actual-edge['input_good']+2*tick<=5000000,'late recording')
    start,first,end=[D(packet[k]) for k in ('request_end_us','response_start_us','response_end_us')]
    uptime=result['uptime']*1000
    check(start>=actual+2*tick and first>=start and
          start<=clock(uptime+999)+2*tick and clock(uptime)<=first+2*tick and
          end-first+2*tick>=len(packet['stats_reply'])*10*1000000//115230,
          'SD UART response timing or uptime')
    close=closing(packet)
    check(packet['close_command']==close and close.rstrip() not in seen and
          re.fullmatch(rf'BOOT {close[9:-1]} {mac:016X} {boot[1]}\r?\n',packet['close_reply']),
          'SD closing proof or reboot')
    seen.add(close.rstrip())
    opened,closed=D(packet['opening_end_us']),D(packet['closing_end_us'])
    check(clock.origin<=opened<=start and
          start-opened+2*tick>=len('SHOW STATS\n')*10000000//115230 and
          closed-end+2*tick>=(len(close)+len(packet['close_reply']))*10000000//115230,
          'SD boot challenge timing')
    return actual,closed


def routine_meta(unit,receipt,channel):
    check(isinstance(channel,str) and channel.strip(),'startup clock channel')
    cfg=unit['configuration']
    return dict(unit,run_id=unit['serial'],media=cfg['media'],logger_sha=cfg['logger_sha'],
                cycle_ids=['functional'],channels=dict(reset_and_bulk=channel),
                artifacts=dict(reset_and_bulk=dict(acquisition_id=receipt)))


def functional(record,startup):
    # The abbreviated routine route allows one uneventful mount. A retry
    # needs the full A01 switch, discharge and contact evidence.
    meta=routine_meta(record,startup['acquisition_id'],startup['clock'])
    a=startup['attempt']
    error=D(startup['edge_error_us'])
    start,reset,worker,io,sync=(D(startup[k+'_us']) for k in
                               ('good','reset_n','worker','io_seen','sync'))
    check(0<error<=1000 and set(a)=={'attempt','lost','worker',*STAGES} and
          type(a['attempt']) is type(a['lost']) is int and a['attempt']==1 and a['lost']==0 and
          start+2*error<=reset and reset+2*error<=worker and
          worker+600000+2*error<=a['detect'] and a['detect']+30000+2*error<=a['enable'] and
          a['enable']+20000+2*error<=a['access']<=a['mount'] and
          a['access']-2*error<=io<=a['mount']+2*error and
          a['mount']+2*error<=a['write']<=sync-2*error, 'routine SD sequence or retry')
    seen=set()
    verify_cycle(startup['uart'],meta,'functional',[a],dict(input_good=start,reset_n=reset,
                 worker=worker,io_seen=io,recording_ready=sync),error,seen,
                 dict(slower=0,ceiling=20000,seated=0,interrupted=0,errno=None,errors=0))
    check(startup['boot'] in seen,'functional SD boot mismatch')


def main():
    parser=argparse.ArgumentParser(description='Prepare a unique SD UART0 challenge. Prints only, no hardware I/O.')
    parser.add_argument('draft',type=Path,help='run draft with A01 receipt and reset_and_bulk channel')
    parser.add_argument('cycle',help='exact cycle_ids entry')
    parser.add_argument('--routine',nargs=2,metavar=('RECEIPT','CLOCK'),
                        help='use the routine unit-draft.json, functional cycle, startup receipt and clock')
    parser.add_argument('--close',nargs=3,type=Path,metavar=('PLAN','OPEN_REPLY','STATS_REPLY'),
                        help='derive closing BOOT challenge from exact response files')
    parser.add_argument('--reply',type=Path,help='include exact final BOOT reply with --close')
    args=parser.parse_args()
    meta=loads(args.draft.read_bytes())
    if args.routine:
        meta=routine_meta(meta,*args.routine)
    ident=context(meta,args.cycle)
    if args.close:
        plan,opening,stats=args.close
        packet=loads(plan.read_bytes())
        check(packet['context']==ident and
              packet['commands']==[challenge(ident,packet['salt'])+'\n','SHOW STATS\n'],'SD raw challenge')
        packet.update(boot_reply=opening.read_bytes().decode('ascii'),stats_reply=stats.read_bytes().decode('ascii'))
        packet['close_command']=closing(packet)
        if not args.reply:
            print(packet['close_command'],end='')
            return
        packet.update(close_reply=args.reply.read_bytes().decode('ascii'),lost=None,
            opening_end_us=None,request_end_us=None,response_start_us=None,response_end_us=None,closing_end_us=None,
            mapping=dict.fromkeys(['epoch_us','ppm','residual_us','rate_error_ppm']),
            bus=dict(clock=ident['clock'],cycle=args.cycle,acquisition_id=ident['acquisition_id'],
                     attempt=None,prefix_hex=None,header_complete_us=None,first_data_complete_us=None))
        print(json.dumps(packet,indent=2))
        return
    check(not args.reply,'--reply requires --close')
    salt=secrets.token_hex(16)
    print(json.dumps(dict(context=ident,salt=salt,commands=[challenge(ident,salt)+'\n','SHOW STATS\n']),indent=2))


if __name__=='__main__':
    main()

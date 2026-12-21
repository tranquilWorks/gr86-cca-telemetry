"""Explicit E9.20 timing deltas for a private copy of the pinned station.

The new 9.4 nF CT requires 110 ms from each enable to the first access.
The host's 5 ms polling and 2 ms guard yield 114 ms to the first clock and at least 115 ms to mount. A normal
synthetic mount is 90 ms later than
E9.18 for each powered attempt that completes this dwell. The 150 ms
off interval, 30 ms detect qualification, 20 ms rail dwell, 5 s F1
deadlines and all clock, tick and contact error tests are unchanged.
"""
import re
from pathlib import Path
import shutil

HEALTHY="200000,804000,839000,953000,954000,969000,1962000"


def literals(text,pairs):
    # A single simultaneous substitution avoids cascading shifted timestamps.
    table={str(a):str(b) for a,b in pairs}
    data=table.copy()
    def replace(m):
        table.pop(m[0],None)
        return data[m[0]]
    result=re.sub(r"(?<!\d)(?:"+"|".join(map(re.escape,table))+r")(?!\d)",replace,text)
    if table:
        raise ValueError(("stale stimulus literals",table))
    return result


def adjust(path,text):
    name=path.name
    if name=="inspect_run.py":
        for message in ("early first write","early card ready","early SD traffic","attempt access"):
            old="-2*tick>=20,'"+message+"'"
            if text.count(old)!=1:
                raise ValueError("stale inspector "+message)
            text=text.replace(old,old.replace(">=20",">=110"))
        text=text.replace("tick*1000,seen,retry.expected)",
            "tick*1000,seen,dict(retry.expected,openings=sum(end is not None and end>=edge['worker']-2*tick for _,end in contacts)))")
        text=text.replace("        failures=iter(aborted)", "        socket_io={}\n        failures=iter(aborted)")
        text=text.replace("                    next_detect=D(history", "                    socket_io[i]=io*1000\n                    next_detect=D(history")
        text=text.replace("        projected,console_end=verify_cycle(", "        socket_io[len(history)]=edge['io_seen']*1000\n        projected,console_end=verify_cycle(")
        text=text.replace("dict(retry.expected,openings=", "dict(retry.expected,socket_io=socket_io,openings=")
    elif name=="sd_backoff.py":
        # A falling PG or sub-debounce contact bounce cannot grant a new allowance.
        text=text.replace("            closed, = edges", """            closed, = edges
            check(closed-opening >= 32+pair, 'SD unverified removal')""")
        text=text.replace("opening+150+pair","opening+32+150+pair")
    elif name=="sd_start.py":
        shutil.copyfile(Path(__file__).with_name("sd_timing.py"),path.with_name("sd_timing.py"))
        text=text.replace("attempt=None,prefix_hex=None","attempt=None,socket=[],prefix_hex=None")
        text=text.replace("    return actual,closed", """    from sd_timing import verify as verify_socket
    verify_socket(bus.get('socket'),history,retry.get('socket_io',{1:edge['io_seen']}),tick,check)
    return actual,closed""")
        text=text.replace("    summary=dict(zip(SUMMARY", """    trips,opened=take('SD invalidations pg={} contact={}')
    check(trips==0,'SD PG invalidation')
    summary=dict(zip(SUMMARY""")
        text=text.replace("return dict(summary=summary, attempts=attempts", "return dict(summary=summary, opened=opened, attempts=attempts")
        text=text.replace("    attempts=result['attempts']", """    # The successful boot cannot hide a PG withdrawal. A captured
    # contact edge remains on HOLD even if no IRQ was counted.
    check(result['opened']<=retry.get('openings',0),'SD unobserved contact invalidation')
    attempts=result['attempts']""")
        text=text.replace("    check(not full, 'SD queue overflow')", """    generation,session_sync=take('SD session generation={} first_data_sync_us={}')
    check(1<=generation<=sum(bool(a['mount']) for a in attempts) and
          generation>=sum(bool(a['write']) for a in attempts),'SD session generation')
    check(not full, 'SD queue overflow')""")
        text=text.replace("return dict(summary=summary, opened=opened,", "return dict(summary=summary, generation=generation, session_sync=session_sync, opened=opened,")
        text=text.replace("    check(result['failures']==", """    check(final['sync']==summary['sync']==result['session_sync'],'SD session sync')
    check(result['failures']==""")
        text=text.replace("    check(max(edge['io_seen']", """    from pressure import gr
    generation=gr.decode(bytes.fromhex(bus['prefix_hex'])[32:64])['start']
    check(generation==('initial' if result['generation']==1 else 'remount'),'SD session family')
    check(max(edge['io_seen']""")
        old="a['enable']+20000+2*error<=a['access']"
        if text.count(old)!=1:
            raise ValueError("stale functional wait")
        text=text.replace(old,old.replace("+20000","+110000"))
    elif name=="test.py":
        text=text.replace("ready=25","ready=115")
        # A forced mount failure incurs two waits. Shorten injected sync lag
        # exactly once for the guarded 4,999/5,000 ms durable recording pair.
        text=literals(text,[
            ("2.07802","2.16802"),("2.01702","2.10702"),("2.09302","2.27302"),
            (7045,6955),(3914,3824),(3915,3825),(870000,960000),(871000,961000),
            (1024000,1114000),(1059000,1149000),(1084000,1264000),
            (1099000,1279000),(2092000,2272000),(1059,1149),(1099,1279),
            (864000,954000),(1872000,1962000)])
        text=text.replace("{int(i>=-1)},{int(i>=start+ready)}", "{int(i>=-1)},{int(i>=start+ready-(ready==115))}")
        text=text.replace("access=1264000","access=1263000").replace(
            "io_seen=int(954000<=t<960000 or t>=1264000)","io_seen=int(953000<=t<960000 or t>=1263000)")
        text=text.replace("replace('954000','859000'","replace('953000','859000'")
        text=text.replace("ready=20))","ready=110))").replace("630/20 ms","630/110 ms")
        old="    print('PASS cold worker,"
        text=text.replace(old, """    bad_file('reset_and_rail',lambda _: '\\n'.join(trace(ready=25))+'\\n','early card ready')
    bad_file('attempts',lambda x:x.replace('953000','864000',1),'attempt access')
    bad_file('reset_and_rail',lambda _: '\\n'.join(trace(ready=95))+'\\n','early card ready')
    print('PASS rejected legacy 25 ms access on the 9.4 nF switch and E9.19 95 ms access')
"""+old)
    elif name=="routine_test.py":
        text=literals(text,[(864000,954000),(879000,969000),(1872000,1962000),
                            (889000,979000),(1681000,1771000),(698000,788000)])
        text=text.replace("access=954000","access=953000").replace("io_seen_us=954000","io_seen_us=953000")
    elif name=="backoff_test.py":
        text=text.replace("(900000,905019,'SD ambiguous backoff')", """(900000,905019,'SD unverified removal'),
        (900000,932019,'SD unverified removal'),
        (900000,932020,'')""")
        text=text.replace("(900000,905020,'')","(900000,905020,'SD unverified removal')")
        text=text.replace("index('SD start us')","index('SD invalidations')").replace(
            "split('SD start us')","split('SD invalidations')")
        # Preserve the independent contact, uncertainty, abort and retry edges
        # relative to the first powered failure. No changes to the compiled mock.
        text=literals(text,[(2078020,2168020),(2095,2275),(875,965),(900,990),
            (950,1040),(1027,1117)]+[(t,t+90000) for t in (
            932019,932020,
            1027000,1062000,900000,950000,877020,877021,905019,905020,
            1026981,1026980,875000,1025019,836000,834019)])
        text=text.replace("Exact 2402935 timestamps","2402935 relative contact timestamps")
    elif name=="recovery_test.py":
        text=text.replace(">1750",">1800")
        # A pre-mount withdrawal does not invoke MountedCard::end(). The
        # unmodified E9.20 worker drives GPIO42 low before any unmount.
        # Instrument GPIO edges, keep both original power assertions and
        # count the one actual mounted-card teardown independently.
        text=text.replace("        for old,new in [", """        if 'void MountedCard::end(){++powerCycles;}' in source:
            for before,after in [
                ('poweredOffAt=clockMs;}socketPower=v;',
                 'if(socketPower)++powerCycles;poweredOffAt=clockMs;}socketPower=v;'),
                ('void MountedCard::end(){++powerCycles;}',
                 'unsigned unmounts=0;void MountedCard::end(){assert(!socketPower);++unmounts;}'),
                ('assert(powerUps==(scenario==',
                 'assert(unmounts==1);assert(powerUps==(scenario==')]:
                assert harness.FIXTURE.count(before)==1,before
                harness.FIXTURE=harness.FIXTURE.replace(before,after)
        for old,new in [""")
        # Bounce interrupts the first power-on at 10 ms. Only the second
        # attempt incurs the added delay. Both mounted retries incur it.
        text=literals(text,[(2510000,2516000),(2069000,2159000),(2069,2159),(1076,1166),(1061,1150),
            (1062,1151),(2072,2162),(1872600,1962600),(1872980,1962980),
            (1872981,1962981),("2.66902","2.93902"),("2.44402","2.62402"),
            (1375020,1465020),(1375019,1465019),(1375021,1465021),
            (870000,960000),(1024000,1114000),(1059000,1149000),
            (1084000,1264000),(1090000,1270000),(1600000,1780000),
            (1635000,1815000),(875000,965000),(25000,115000),(40000,130000),
            (1033000,1123000)])
        text=text.replace("access=enable+115000","access=enable+114000").replace("access=1264000","access=1263000")
        text=text.replace("wr=enable//1000+40","wr=enable//1000+130")
        # The E9.20 worker isolates the socket on withdrawal, close and
        # teardown. Preserve all three low writes at the same terminal tick.
        text=text.replace("(0,2516000)]","(0,2516000),(0,2516000),(0,2516000)]")
    elif name=="sd_test.py":
        text=text.replace("def capture(meta,histories", """def socket_fixture(records):
    # Synthetic waveforms only. Do not infer this evidence from UART on hardware.
    items=[]
    prior=None
    for i,r in enumerate(records,1):
        if r.get("access"):
            en=r["enable"]
            clk=r["access"]
            items.append(dict(attempt=i,off_us=prior+135000 if prior else en-10000,
                off_max_mv=200,error_mv=20,t10_us=en+35000,v05_us=en+37000,
                t90_us=en+54000,stable_us=en+57000,min_mv=3100,max_mv=3400,
                through_us=(r["sync"] or r["abort"])+100,cmd_us=clk+500,cmd_index=0,cmd_arg=0,
                edge_error_ns=10,rising_ns=[clk*1000+n*3000 for n in range(75)],
                monotone=True,cmd_high=True))
        if r.get("enable"):
            prior=r.get("abort")
    return items


def capture(meta,histories""")
        text=text.replace("bus=dict(cycle=key,", "bus=dict(cycle=key,socket=socket_fixture(records),")
        text=text.replace("    raw_cli(trial)", """    raw_cli(trial)
    for label,mod,why in [
            ("missing waveform",{"socket":None},"access coverage"),
            ("duplicate waveform",{"socket":"duplicate"},"access coverage"),
            ("misnumbered attempt",{"attempt":2},"fields or order"),
            ("floating voltage",{"min_mv":3100.5},"fields or order"),
            ("unbounded voltage error",{"error_mv":0},"J801 discharge"),
            ("VDD dip",{"min_mv":2719},"VDD coverage"),
            ("VDD high",{"max_mv":3581},"VDD coverage"),
            ("last sample before sync",{"through_us":1},"VDD coverage"),
            ("rebound before enable",{"off_max_mv":281},"J801 discharge"),
            ("nonmonotonic ramp",{"monotone":False},"fields or order"),
            ("short ramp",{"t90_us":"half+60","stable_us":"half+119"},"ramp duration"),
            ("ramp floor",{"t90_us":"half+60","stable_us":"half+120"},""),
            ("ramp ceiling",{"stable_us":"half+34980"},""),
            ("slow ramp",{"stable_us":"half+34981"},"ramp duration"),
            ("90 percent after stable",{"t90_us":"half+20000"},"ramp order"),
            ("late supply entry",{"v05_us":"clk-40999","t90_us":"clk-21000",
                "stable_us":"clk-20019"},"uninterrupted dwell"),
            ("exact stable dwell",{"v05_us":"clk-40999","t90_us":"clk-21000",
                "stable_us":"clk-20020"},""),
            ("CMD low before preamble",{"cmd_high":False},"fields or order"),
            ("73 startup periods",{"rising_ns":73},"clock periods"),
            ("75-period padded list",{"rising_ns":75},"clock periods"),
            ("startup glitch",{"rising_ns":"glitch"},"clock periods"),
            ("frequency error",{"edge_error_ns":251},"clock periods"),
            ("first edge uncorrelated",{"rising_ns":"shift"},"first activity"),
            ("CMD52 before CMD0",{"cmd_index":52},"initial CMD0"),
            ("unexpected CMD0 argument",{"cmd_arg":1},"initial CMD0"),
            ("command too early",{"cmd_us":"clk+241"},"command order"),
            ("command after mount",{"cmd_us":"clk+1001"},"command order")]:
        case=scenario(trial,trace)
        bus=case['startup_uart']['B']['bus']
        row=bus['socket'][0]
        half=row['v05_us']
        clk=case['attempts']['B'][0]['access']
        for k,v in mod.items():
            if k=='socket':
                bus[k]=None if v is None else [row,row]
            elif k=='rising_ns':
                if v=='glitch':
                    row[k][43]+=481
                elif v=='shift':
                    row[k]=[x+20001 for x in row[k]]
                else:
                    row[k]=[clk*1000+n*3000 for n in range(v+1)]
            elif type(v) is str:
                row[k]=(half if v.startswith('half') else clk)+int(v[4 if v.startswith('half') else 3:])
            else:
                row[k]=v
        run("J801 "+label,case,why)""")
        text=text.replace("1750+delay","1800+delay").replace(">1750",">1800")
        text=text.replace("        request=a['sync']+10000","        generation=sum(bool(r['mount']) for r in records)\n        request=a['sync']+10000")
        text=text.replace("prefix(mac, token, mount)","prefix(mac, token, mount, generation=1)")
        text=text.replace("mac,0,1,0","mac,0,1 if generation==1 else 2,0")
        text=text.replace("prefix(mac,token,card)","prefix(mac,token,card,generation)")
        text=text.replace("                  '=================']", """                  f'SD session generation={generation} first_data_sync_us={sync}',
                  '=================']""")
        text=text.replace("                 f'SD start us worker=",
             "                 'SD invalidations pg=0 contact=0',\n                 f'SD start us worker=")
        text=text.replace("index('SD start us')","index('SD invalidations')").replace("block.splitlines()[2]","block.splitlines()[3]")
        text=text.replace("            ('copied summary',","""            ('missing active generation','SD session generation=1','missing','SD UART SD session'),
            ('invented active generation','generation=1','generation=2','SD session generation'),
            ('zero active generation','generation=1','generation=0','SD session generation'),
            ('missing session sync','first_data_sync_us=1771000','first_data_sync_us=0','SD session sync'),
            ('stale session sync','first_data_sync_us=1771000','first_data_sync_us=1770999','SD session sync'),
            ('PG loss despite healthy sync','pg=0','pg=1','SD PG invalidation'),
            ('missing invalidation counters','SD invalidations pg=0 contact=0','legacy','SD UART SD invalidations'),
            ('unobserved contact','contact=0','contact=1','SD unobserved contact invalidation'),
            ('copied summary',""")
        # Preserve exact sync timer and F1 boundaries by reducing the
        # deliberate mount delay by the same 90 ms added in the worker.
        text=literals(text,[("1.87302","1.96302"),(4069000,4159000),
            (1069,1159),(4069400,4159400),(4078019,4168019),(4078020,4168020),
            (1922,1832),(1070000,1160000),(1922000,1832000),(4069100,4159100),
            (4069500,4159500),(1681000,1771000),(1680100,1770100),
            (673000,763000),(688000,778000)])
    return text

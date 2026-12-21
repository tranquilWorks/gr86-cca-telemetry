"""Explicit E9.19 timing deltas for a private copy of the pinned station.

The new 9.4 nF CT requires 90 ms from each enable to the first access.
The host's 5 ms polling and 2 ms guard yield 95 ms, 70 ms later than
E9.18 for each powered attempt that completes this dwell. The 150 ms
off interval, 30 ms detect qualification, 20 ms rail dwell, 5 s F1
deadlines and all clock, tick and contact error tests are unchanged.
"""
import re

HEALTHY="200000,804000,839000,934000,934000,949000,1942000"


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
            text=text.replace(old,old.replace(">=20",">=90"))
        text=text.replace("tick*1000,seen,retry.expected)",
            "tick*1000,seen,dict(retry.expected,openings=sum(end is not None and end>=edge['worker']-2*tick for _,end in contacts)))")
    elif name=="sd_start.py":
        text=text.replace("    summary=dict(zip(SUMMARY", """    trips,opened=take('SD invalidations pg={} contact={}')
    check(trips==0,'SD PG invalidation')
    summary=dict(zip(SUMMARY""")
        text=text.replace("return dict(summary=summary, attempts=attempts", "return dict(summary=summary, opened=opened, attempts=attempts")
        text=text.replace("    attempts=result['attempts']", """    # The successful boot cannot hide a PG withdrawal. A captured
    # contact edge remains on HOLD even if no IRQ was counted.
    check(result['opened']<=retry.get('openings',0),'SD unobserved contact invalidation')
    attempts=result['attempts']""")
        old="a['enable']+20000+2*error<=a['access']"
        if text.count(old)!=1:
            raise ValueError("stale functional wait")
        text=text.replace(old,old.replace("+20000","+90000"))
    elif name=="test.py":
        text=text.replace("ready=25","ready=95")
        # A forced mount failure incurs two waits. Shorten injected sync lag
        # exactly once for the guarded 4,999/5,000 ms durable recording pair.
        text=literals(text,[
            ("2.07802","2.14802"),("2.01702","2.08702"),("2.09302","2.23302"),
            (7045,6975),(3914,3844),(3915,3845),(870000,940000),(871000,941000),
            (1024000,1094000),(1059000,1129000),(1084000,1224000),
            (1099000,1239000),(2092000,2232000),(1059,1129),(1099,1239),
            (864000,934000),(1872000,1942000)])
        text=text.replace("ready=20))","ready=90))").replace("630/20 ms","630/90 ms")
        old="    print('PASS cold worker,"
        text=text.replace(old, """    bad_file('reset_and_rail',lambda _: '\\n'.join(trace(ready=25))+'\\n','early card ready')
    bad_file('attempts',lambda x:x.replace('934000','864000',1),'attempt access')
    print('PASS rejected legacy 25 ms access on the 9.4 nF switch')
"""+old)
    elif name=="routine_test.py":
        text=literals(text,[(864000,934000),(879000,949000),(1872000,1942000),
                            (889000,959000),(1681000,1751000),(698000,768000)])
    elif name=="backoff_test.py":
        text=text.replace("index('SD start us')","index('SD invalidations')").replace(
            "split('SD start us')","split('SD invalidations')")
        # Preserve the independent contact, uncertainty, abort and retry edges
        # relative to the first powered failure. No changes to the compiled mock.
        text=literals(text,[(2078020,2148020),(2095,2235),(875,945),(900,970),
            (950,1020),(1027,1097)]+[(t,t+70000) for t in (
            1027000,1062000,900000,950000,877020,877021,905019,905020,
            1026981,1026980,875000,1025019,836000,834019)])
        text=text.replace("Exact 2402935 timestamps","2402935 relative contact timestamps")
    elif name=="recovery_test.py":
        # A pre-mount withdrawal does not invoke MountedCard::end(). The
        # unmodified E9.19 worker drives GPIO42 low before any unmount.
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
        text=literals(text,[(2510000,2517000),(2069000,2139000),(2069,2139),(1076,1146),(1061,1131),
            (1062,1132),(2072,2142),(1872600,1942600),(1872980,1942980),
            (1872981,1942981),("2.66902","2.87902"),("2.44402","2.58402"),
            (1375020,1445020),(1375019,1445019),(1375021,1445021),
            (870000,940000),(1024000,1094000),(1059000,1129000),
            (1084000,1224000),(1090000,1230000),(1600000,1740000),
            (1635000,1775000),(875000,945000),(25000,95000),(40000,110000),
            (1033000,1103000)])
        text=text.replace("wr=enable//1000+40","wr=enable//1000+110")
        # The E9.19 worker isolates the socket on withdrawal, close and
        # teardown. Preserve all three low writes at the same terminal tick.
        text=text.replace("(0,2517000)]","(0,2517000),(0,2517000),(0,2517000)]")
    elif name=="sd_test.py":
        text=text.replace("                 f'SD start us worker=",
             "                 'SD invalidations pg=0 contact=0',\n                 f'SD start us worker=")
        text=text.replace("index('SD start us')","index('SD invalidations')").replace("block.splitlines()[2]","block.splitlines()[3]")
        text=text.replace("            ('copied summary',","""            ('PG loss despite healthy sync','pg=0','pg=1','SD PG invalidation'),
            ('missing invalidation counters','SD invalidations pg=0 contact=0','legacy','SD UART SD invalidations'),
            ('unobserved contact','contact=0','contact=1','SD unobserved contact invalidation'),
            ('copied summary',""")
        # Preserve exact sync timer and F1 boundaries by reducing the
        # deliberate mount delay by the same 70 ms added in the worker.
        text=literals(text,[("1.87302","1.94302"),(4069000,4139000),
            (1069,1139),(4069400,4139400),(4078019,4148019),(4078020,4148020),
            (1922,1852),(1070000,1140000),(1922000,1852000),(4069100,4139100),
            (4069500,4139500),(1681000,1751000),(1680100,1750100),
            (673000,743000),(688000,758000)])
    return text

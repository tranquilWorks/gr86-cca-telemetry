"""Explicit E9.20 timing deltas for a private copy of the pinned station.

The new 9.4 nF CT requires 110 ms from each enable to the first access.
The host's 5 ms polling and 2 ms guard yield 114 ms to the first clock and a separate
41 ms mock enumeration for a successful mount. The original 1 ms
mock remains an independent compressed control. Only the disposable host
timings change. No synthetic duration is a physical measurement. The 150 ms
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
        text=text.replace("if prev is None:kind=r['kind']", "if prev is None:kind=r['kind'];capture_start=t")
        text=text.replace("{k:t*1000 for k,t in edge.items()}","dict({k:t*1000 for k,t in edge.items()},capture_start=capture_start*1000)")
        for message in ("early first write","early card ready","early SD traffic","attempt access"):
            old="-2*tick>=20,'"+message+"'"
            if text.count(old)!=1:
                raise ValueError("stale inspector "+message)
            text=text.replace(old,old.replace(">=20",">=110"))
        text=text.replace("tick*1000,seen,retry.expected)",
            "tick*1000,seen,dict(retry.expected,openings=sum(end is not None and end>=edge['worker']-2*tick for _,end in contacts)))")
        text=text.replace("            retry.attempt(len(present))", """            retry.attempt(len(present),opening,contacts,
                D(history[i]['detect'])/1000 if i<len(history) else None)""")
        text=text.replace("        failures=iter(aborted)", "        socket_io={}\n        failures=iter(aborted)")
        text=text.replace("                    next_detect=D(history", "                    socket_io[i]=io*1000\n                    next_detect=D(history")
        text=text.replace("        projected,console_end=verify_cycle(", "        socket_io[len(history)]=edge['io_seen']*1000\n        projected,console_end=verify_cycle(")
        text=text.replace("dict(retry.expected,openings=", "dict(retry.expected,socket_io=socket_io,openings=")
    elif name=="sd_backoff.py":
        # A falling PG or sub-debounce contact bounce cannot grant a new allowance.
        # Preserve a spent retry and its 10MHz ceiling through a short opening
        # during a subsequent detect or pre-access dwell.
        start=text.index("    def attempt(self, length):")
        stop=text.index("        self.expected['ceiling']",start)
        text=text[:start]+"""    def attempt(self,length,opening,contacts,next_detect):
        if length < 3:
            self.expected['interrupted']+=1
            if self.slow or self.used:
                pair=self.pair
                check(opening is not None and next_detect is not None,'SD missing retry interruption')
                edges=[start for start,_ in contacts if opening<start<=next_detect+pair]
                check(len(edges)==1 and opening+pair<=edges[0]<=next_detect-pair,
                      'SD unresolved retry interruption')
                span=edges[0]-opening
                if span>=32+pair:
                    self.slow=self.used=False
                else:
                    check(span+pair<32,'SD ambiguous retry interruption')
            return
"""+text[stop:]

        text=text.replace("            closed, = edges", """            closed, = edges
            check(closed-opening >= 32+pair, 'SD unverified removal')""")
        text=text.replace("opening+150+pair","opening+32+150+pair")
    elif name=="sd_start.py":
        shutil.copyfile(Path(__file__).with_name("sd_timing.py"),path.with_name("sd_timing.py"))
        text=text.replace("attempt=None,prefix_hex=None","attempt=None,socket=[],prefix_hex=None")
        text=text.replace("    return actual,closed", """    from sd_timing import verify as verify_socket
    verify_socket(bus.get('socket'),history,retry.get('socket_io',{1:edge['io_seen']}),tick,check,edge['worker'],actual,closed)
    from sensor import verify as verify_sensor
    verify_sensor(bus,dict(edge,recording_ready=actual,closing_end=closed),tick)
    return actual,closed""")
        text=text.replace("active,_,_,full,written,_,errors,interrupted=take(",
                          "active,events,offline,full,written,abandoned,errors,interrupted=take(")
        begin=text.index("    check(re.fullmatch(r'SD queue:")
        end=text.index("    retries,errno,wait=",begin)
        text=text[:begin]+r"""    queue=re.fullmatch(r'SD queue: depth=([1-9]\d*) pending=(0|[1-9]\d*) memory=(PSRAM|internal)',next(block,''))
    check(queue and int(queue[1])=={'PSRAM':16384,'internal':256}[queue[3]]
          and int(queue[2])<=int(queue[1]),'SD UART queue')
"""+text[end:]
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
    check(not full, 'SD queue overflow')
    # A deliberate failed data attempt may leave abandoned entries. An
    # uninterrupted startup or one with only an initialization failure cannot.
    check(not abandoned or generation>=2,'SD abandoned before remount')
    check(offline+written+abandoned<=events,'SD impossible record counts')
    # The worker may drain the queue before the later written count is
    # printed. Offline entries never entered this queue, and at least
    # one record was already synced before pending was sampled.
    check(offline+int(queue[2])<events,'SD pending above admitted')""")
        text=text.replace("return dict(summary=summary, opened=opened,", "return dict(summary=summary, generation=generation, session_sync=session_sync, opened=opened,")
        text=text.replace("    check(result['failures']==", """    check(final['sync']==summary['sync']==result['session_sync'],'SD session sync')
    check(result['failures']==""")
        text=text.replace("    check(max(edge['io_seen']", """    from pressure import gr
    generation=gr.decode(bytes.fromhex(bus['prefix_hex'])[32:64])['start']
    check(generation==('initial' if result['generation']==1 else 'remount'),'SD session family')
    check(max(edge['io_seen']""")
        text=text.replace("    check(clock.origin<=opened<=start and", """    # One boot challenge and its full BOOT reply must fit between
    # durable recovery and the last opening bit even at the fastest
    # accepted line rate. The raw command edge remains a scope check.
    wire=len(packet["commands"][0])+len(packet["boot_reply"])
    check(opened-actual>2*tick and (opened-actual+2*tick)*115230>=wire*10000000,
          'SD opening before recovery')
    check(clock.origin<=opened<=start and""")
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
        # Keep the original F1 crossings, worker, sense and all SD stamps.
        # A 3 ms gate-to-SENSE illustration (also used by startup_test)
        # leaves room for the new 10 nF SS and 3 uA fast corner.
        text=text.replace("in range(-3,end+limit","in range(-5,end+limit")
        text=text.replace("if crossing>0 else 0}","if crossing>0 else 11.95 if i>=-3 else 0}")
        text=text.replace("{int(i>=-2)},{int(i>=-1)}","{int(i>=-4)},{int(i>=-3)}")
        # Remove every gate-high sample through -1 ms in the old missing
        # gate control. Its original edge mutation remains in the test.
        text=text.replace("lambda x:x.replace('-1000,A,0,0,0,0,0,0,",
            "lambda x:x.replace(',cold,0,11.95,0,0,.70,0,1,1',',cold,0,11.95,0,0,.70,0,1,0').replace('-1000,A,0,0,0,0,0,0,")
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
        text=text.replace("    modified=old","    from sd_test import clean_worker\n    modified=clean_worker(old)")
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
        text=text.replace("            for name in ('EIO','ENOSPC'):", """            retained=replay(exe,trial,trace,'19 ms opening during retry detect',
                    (1,1,10000,errno.ETIMEDOUT,1,1),opened=510,closed=529)
            forged=mutation(retained,'last_ceiling_kHz=10000','last_ceiling_kHz=20000')
            forged=mutation(forged,'slower_attempts=1','slower_attempts=0')
            exercise(trial,'forged fast retry after bounce',forged,'SD retry counters')
            for name in ('EIO','ENOSPC'):""")
        text=text.replace("    for symbolic in (", """    for offset,why in [(-20,''),(-19,'SD J801 overlapping discharge'),
                          (0,'SD J801 overlapping discharge'),(5000,'SD J801 impossible shutdown')]:
        conflict=copy.deepcopy(case)
        previous,current=conflict['startup_uart']['A']['bus']['socket']
        previous['through_us']=current['off_us']+offset
        exercise(trial,f"J801 retry VDD through off {offset:+d} us",conflict,why)
    for symbolic in (""")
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
        # Consume that first millisecond with no producer instead of a made-up
        # stale element. The separate unchanged adapter now has to be refused.
        text=text.replace("def compiled(meta, delay):", """def clean_worker(source):
    stale="if(!produce)fifo.push_back(Pending{event('P',0,1),99});"
    assert source.count(stale)==1 and source.count("abandoned==1 && recordsWritten")==1
    return source.replace(stale,"if(!produce)++clockMs;").replace(
        "abandoned==1 && recordsWritten","abandoned==0 && recordsWritten")


def compiled(meta, delay, stale=False):""")
        text=text.replace("    text=old\n","    text=old if stale else clean_worker(old)\n")
        text=text.replace("    for delay in (0,3100):", "    for delay,stale in ((0,False),(0,True),(3100,False)):")
        text=text.replace("compiled(trial.run,delay)","compiled(trial.run,delay,stale)")
        text=text.replace("        run(f'compiled {delay} ms delay',case,'late recording' if delay else '')",
                          """        if stale:
            run('compiled abandoned queue',case,'SD abandoned before remount')
        else:
            run(f'compiled {delay} ms delay',case,'late recording' if delay else '')""")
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
                idle_end_us=clk+1500 if r["mount"] else 0,
                if_cond_us=clk+22000 if r["mount"] else 0,
                id_last_us=clk+32000 if r["mount"] else clk+900,
                edge_error_ns=5,rising_ns=[clk*1000+n*3125 for n in range(75)],
                link=dict(link_sample_ps=20,link_threshold_ps=15,link_quant_ps=5,link_skew_ps=20,link_ppm=10,
                    link_level_uv=60000,link_error_uv=10000,link_card_ff=9800,link_total_ff=39500,link_err_ff=200,
                    link_period_min_ps=3125000,link_period_max_ps=3125000,link_high_ps=1540000,link_low_ps=1540000,
                    link_rise_ps=8300,link_fall_ps=9100,link_setup_ps=5101,link_hold_ps=5101,link_tod_min_ps=100,
                    link_tod_max_ps=49899,link_rx_setup_ps=5100,link_rx_hold_ps=101,
                    link_tx_edges=48*16 if r["mount"] else 48,
                    link_rx_edges=2*136+10*48+82 if r["mount"] else 0,link_unresolved=0),
                park_ns=8000,parked_mv=280,socket_idle_mv=280,stray_clk=0,
                monotone=True,cmd_high=True))
            if not r["mount"]:
                for field in ("link_tod_min_ps","link_tod_max_ps","link_rx_setup_ps","link_rx_hold_ps"):
                    items[-1]["link"][field]=0
        if r.get("enable"):
            prior=r.get("abort")
    return items


from dry_unit import excitation,regulator\n\ndef capture(meta,histories""")
        text=text.replace("bus=dict(cycle=key,", "bus=dict(cycle=key,socket=socket_fixture(records),excitation=excitation(identity,a),regulator=regulator(identity,a),")
        text=text.replace("    raw_cli(trial)", """    raw_cli(trial)
    for label,mod,why in [
            ("omitted",None,"U1402 capture identity"),
            ("reset span",{"vdd_lo":"-9000000","vdd_hi":"17000000"},"U1402 early excitation"),
            ("SENSE",{"vdd_lo":"-1600000","vdd_hi":"-1200000"},"U1402 inconsistent SENSE edge"),
            ("other capture",{"cycle":"A"},"U1402 capture identity"),
            ("probe",{"node_upper_fF":50001},"U1402 probe loading"),
            ("loaded node",{"node_upper_fF":45661},"U1402 probe loading"),
            ("FB lower",{"fb_trough_uv":793999},"U1402 settled feedback"),
            ("FB upper",{"fb_crest_uv":806001},"U1402 settled feedback"),
            ("FB over",{"dump_fb_max_uv":11990000},"U1402 discharge prebias"),
            ("buffer probe",{"node_upper_fF":47001},"U1402 probe loading"),
            ("C1412",{"c1412_error_fF":0},"U1402 enable load"),
            ("C1412 corner",{"c1412_max_fF":33511},"U1402 enable load"),
            ("C1412 added",{"probe_fF":12001},"U1402 enable load"),
            ("EN sum",{"node_upper_fF":44549},"U1402 enable load"),
            ("warm hold",{"dump_dwell_ns":11000199},"U1402 warm discharge"),
            ("warm drive",{"dump_high_uv":2509999},"U1402 warm discharge"),
            ("cold substitution",{"dump_cold":1,"dump_dwell_ns":0,"dump_high_uv":0,"dump_before_uv":0},"U1402 unproven cold start"),
            ("shunt timing",{"dump_clear_lead_ns":250},"U1402 discharge nonoverlap"),
            ("shunt active",{"dump_active_uv":140001},"U1402 discharge nonoverlap"),
            ("shunt glitch",{"dump_glitch":1},"U1402 discharge nonoverlap"),
            ("shunt residual",{"dump_residual_uv":340001},"U1402 discharge prebias"),
            ("negative FB",{"dump_fb_min_uv":-290000},"U1402 discharge prebias"),
            ("shunt equality",{"dump_residual_uv":340000,"dump_fb_min_uv":-289999,"dump_active_uv":140000,
                              "dump_clear_lead_ns":251,"dump_high_uv":2510000,"dump_dwell_ns":11000200},""),
            ("chatter",{"enable_rises":2},"U1402 chatter"),
            ("PG withdrew",{"withdrawn":1},"U1402 chatter"),
            ("zero error",{"en_err_ns":0},"U1402 uncertainty"),
            ("prebias",{"blocked_max":660000},"U1402 enable level"),
            ("EN limits",{"en_min":910000,"en_max":1290000},""),
            ("EN low",{"en_min":909999},"U1402 enable level"),
            ("EN excess",{"en_max":1290001},"U1402 enable level"),
            ("old divided EN",{"en_min":1350000,"en_max":1690000},"U1402 enable level"),
            ("3 V stress",{"vdd_min":3000000},"U1402 local supply"),
            ("DC limit",{"source_dc_min":3282000},""),
            ("DC",{"source_dc_min":3281999},"U1402 source supply"),
            ("transient",{"source_min":3251999},"U1402 source supply"),
            ("ripple",{"source_ripple":28001},"U1402 source supply"),
            ("VDD limit",{"vdd_min":3126051,"pin_rising":3203952},""),
            ("VDD",{"vdd_min":3126050},"U1402 local supply"),
            ("threshold",{"pin_rising":3203951},"U1402 local supply"),
            ("CORE",{"core_min":2403999},"U1402 CORE level"),
            ("primary MR span",{"primary_mr_err_ns":0},"U1402 primary MR edge"),
            ("primary MR low",{"primary_mr_min_uv":2403999},"U1402 primary MR valid"),
            ("primary MR absolute",{"primary_mr_max_uv":5990001},"U1402 primary MR valid"),
            ("load X",{"active_x_min_uv":4849999},"U1402 active minimum"),
            ("load RUN",{"active_run_min_uv":3349999},"U1402 active minimum"),
            ("load MR",{"active_mr_min_uv":3209999},"U1402 active minimum"),
            ("load droop",{"active_mr_drop_uv":195001},"U1402 active minimum"),
            ("transient RUN",{"run_min_uv":3010999},"U1402 active minimum"),
            ("early limit",{"en_lo":"12001400","en_hi":"12007500","release_lo":"12000000","release_hi":"12000100",
                             "mr_lo":"12000500","mr_hi":"12001200","model_review":1},""),
            ("late limit",{"en_lo":"25953500","en_hi":"25959600","tp_ready":"29000000","release_lo":"25949650",
                            "release_hi":"25949650","mr_lo":"25950400","mr_hi":"25951100"},""),
            ("early",{"en_lo":"10050399"},"U1402 early excitation"),
            ("late",{"en_hi":"25959601","tp_ready":"29000000"},"U1402 late excitation"),
            ("MR load",{"mr_upper_fF":50001},"U1402 supervisor uncertainty"),
            ("release time",{"release_err_ns":0},"U1402 supervisor uncertainty"),
            ("MR time",{"mr_err_ns":0},"U1402 supervisor uncertainty"),
            ("short delay",{"release_lo":"10050349"},"U1402 primary release"),
            ("long delay",{"release_hi":"25949651"},"U1402 primary release"),
            ("late MR",{"mr_hi":"23253801"},"U1402 MR propagation"),
            ("premature MR",{"mr_lo":"23250299"},"U1402 MR propagation"),
            ("late auxiliary",{"auxiliary_ready_ns":"23250500"},"U1402 MR propagation"),
            ("late rise",{"en_hi":"23264751"},"U1402 enable propagation"),
            ("early rise",{"en_lo":"23250349"},"U1402 enable propagation"),
            ("auxiliary low",{"auxiliary_min_uv":3126050},"U1402 receiver levels"),
            ("MR high",{"mr_high_uv":2410999},"U1402 receiver levels"),
            ("MR low",{"mr_low_uv":470001},"U1402 receiver levels"),
            ("VOL",{"supervisor_low_uv":390001},"U1402 receiver levels"),
            ("ground",{"sensor_ground_uv":70001},"U1402 receiver levels"),
            ("ESP drive boundary",{"esp_low_uv":590000,"esp_spare_uv":10000,
                                   "esp_delay_ns":1950,"esp_load_ff":50000,"raw_load_ff":40000},""),
            ("ESP late",{"esp_delay_ns":1951},"U1402 ESP reset"),
            ("ESP low",{"esp_low_uv":590001},"U1402 ESP reset"),
            ("ESP high",{"esp_high_uv":2582499},"U1402 ESP reset"),
            ("ESP dynamic",{"esp_spare_uv":9999},"U1402 ESP reset"),
            ("ESP rebound",{"esp_rebounds":1},"U1402 ESP reset"),
            ("ESP aperture",{"esp_err_ns":0},"U1402 ESP reset"),
            ("ESP armed",{"gpio42_pre_uv":723001},"U1402 reset loading or permission"),
            ("ESP load",{"esp_load_ff":50001},"U1402 reset loading or permission"),
            ("RAW load",{"raw_load_ff":40001},"U1402 reset loading or permission"),
            ("RAW permission",{"raw_preserve_uv":440001},"U1402 reset loading or permission"),
            ("CPU low",{"reset_low_uv":240001},"U1402 CPU levels"),
            ("CPU high",{"reset_high_uv":2582499},"U1402 CPU levels"),
            ("CT missing",{"ct_err_pf":0},"U1402 CT envelope"),
            ("CT minimum",{"ct_min_pf":241579},"U1402 CT envelope"),
            ("CT maximum",{"ct_max_pf":250421},"U1402 CT envelope"),
            ("CT leakage",{"ct_leak_pa":23001},"U1402 CT envelope"),
            ("CT residue",{"ct_residual_uv":901},"U1402 unreported model departure"),
            ("flagged CT",{"ct_residual_uv":901,"model_review":1},""),
            ("spurious flag",{"model_review":1},"U1402 unreported model departure"),
            ("TP505",{"tp_min":4909999},"U1402 TP505 envelope"),
            ("remote",{"remote_max":5240001},"U1402 remote envelope"),
            ("through sync",{"through":"26500000"},"U1402 TP505 time coverage")]:
        case=scenario(trial,trace)
        bus=case["startup_uart"]["B"]["bus"]
        if mod is None:
            bus.pop("excitation")
        else:
            x=bus["excitation"]
            for k,v in mod.items():
                x[k]=x["pg_lo"]+int(v) if type(v) is str and k!="cycle" else v
        run("U1402 "+label,case,why)
    for label,mod,why in [
            ("absent",None,"U151 capture identity"),
            ("cycle",{"cycle":"A"},"U151 capture identity"),
            ("PH loading",{"ph_upper_fF":5001},"U151 probe loading"),
            ("SS loading",{"ss_upper_fF":25001},"U151 probe loading"),
            ("before gate",{"enable_lo_ns":-3000000},"U151 enable order"),
            ("order",{"enable_hi_ns":0},"U151 enable order"),
            ("no uncertainty",{"sw_err_ns":0},"U151 uncertainty"),
            ("startup Y",{"vin_min":4589999},"U151 supply"),
            ("loaded Y",{"vin_loaded":4709999},"U151 supply"),
            ("release Y",{"vin_enable":4679999},"U151 supply"),
            ("prebias",{"prebias_max":290001},"U151 enable or prebias"),
            ("prebias edge",{"prebias_max":90000},""),
            ("prebias over",{"prebias_max":90001},"U151 enable or prebias"),
            ("L151 valley",{"valley_ua":-730001},"U151 L151 current"),
            ("L151 peak",{"peak_ua":2880000},"U151 L151 current"),
            ("quarter late",{"fb_300_ns":-2134000},"U151 foldback too late"),
            ("half late",{"fb_550_ns":-1532000},"U151 foldback too late"),
            ("feedback order",{"fb_550_ns":-700000},"U151 foldback threshold order"),
            ("EN low",{"en_low":890001},"U151 enable or prebias"),
            ("EN high",{"en_high":1659999},"U151 enable or prebias"),
            ("PG low",{"pg_low":290001},"U151 PG qualification"),
            ("PG high",{"fb_min":780449},"U151 PG qualification"),
            ("upper PG",{"fb_max":835301},"U151 PG qualification"),
            ("SS reset edge",{"ss_reset":29999},""),
            ("SS reset full",{"ss_reset":30000},"U151 soft start reset"),
            ("SS reset",{"ss_reset":50000},"U151 soft start reset"),
            ("SS capacitor",{"cap_hi_pf":10601},"U151 soft start reset"),
            ("SS early",{"ss_200_ns":-2990000},"U151 soft start order"),
            ("SS 20.1ms",{"ss_1100_ns":20100000},"U151 soft start crossover current"),
            ("SS late",{"ss_1100_ns":25300000},"U151 soft start order"),
            ("SS fast",{"ss_600_ns":-974000},"U151 soft start current"),
            ("SS slow",{"ss_200_ns":-2810000,"ss_600_ns":1220000,"ss_1100_ns":6000000},"U151 soft start current"),
            ("SS crossover fast",{"ss_1100_ns":700000},"U151 soft start crossover current"),
            ("SS crossover slow",{"ss_1100_ns":4400000},"U151 soft start crossover current"),
            ("SS onset",{"ss_200_ns":-2850000},"U151 impossible soft start onset"),
            ("SS range",{"ctrl_max":1089999},"U151 inconsistent control extrema"),
            ("boot inconsistent",{"boot_min":1500000},"U151 inconsistent bootstrap extrema"),
            ("boot",{"boot_max":6990001},"U151 PH or bootstrap"),
            ("PH overshoot",{"ph_max":9990001},"U151 PH or bootstrap"),
            ("PH undershoot",{"ph_min":-1990001},"U151 PH or bootstrap"),
            ("PH missing overshoot",{"ph_max":6990001},"U151 PH transient accounting"),
            ("withdrawal",{"withdrawals":1},"U151 interrupted"),
            ("raw gap",{"lost":1},"U151 interrupted"),
            ("slip",{"slips":1},"U151 interrupted"),
            ("last PH boundary",{"period":1260},""),
            ("last PH drift",{"period":1261},"U151 PH modulation"),
            ("last PH missed",{"period":2500},"U151 late foldback"),
            ("PH duration",{"duration":8},"U151 PH transient duration"),
            ("stale waveform",{"digest":"0"*64},"U151 trace integrity"),
            ("shifted capture",{"first_ns":-3000000},"U151 PH startup order"),
            ("truncated",{"first_ns":-2880000},"U151 clock coverage")]:
        case=scenario(trial,trace)
        bus=case["startup_uart"]["B"]["bus"]
        if mod is None:
            bus.pop("regulator")
        else:
            x=bus["regulator"]
            for k,v in mod.items():
                if k in ("period","duration"):
                    from clock_capture import decode,encode
                    epochs=list(decode(x["trace"]))
                    n,p,h,u,z=epochs.pop()
                    epochs.extend([(n-1,p,h,u,z),(1,v if k=="period" else p,h,v if k=="duration" else u,z)])
                    x["trace"]=encode(x["trace"]["first_ns"],epochs)
                    continue
                if k in ("first_ns","enable_lo_ns","enable_hi_ns","ss_200_ns","ss_600_ns","ss_1100_ns","fb_300_ns","fb_550_ns","fb_85_ns"):
                    v+=bus["excitation"]["pg_lo"]-2000000
                if k in x:
                    x[k]=v
                else:
                    x["trace"][k]=v
        run("U151 "+label,case,why)
    for label,mod,why in [
            ("missing waveform",{"socket":None},"access coverage"),
            ("duplicate waveform",{"socket":"duplicate"},"access coverage"),
            ("misnumbered attempt",{"attempt":2},"fields or order"),
            ("floating voltage",{"min_mv":3100.5},"fields or order"),
            ("preworker discharge",{"off_us":-1000000},"J801 discharge"),
            ("unbounded voltage error",{"error_mv":0},"J801 discharge"),
            ("VDD dip",{"min_mv":2719},"VDD coverage"),
            ("VDD high",{"max_mv":3581},"VDD coverage"),
            ("beyond close",{"through_us":99900000},"VDD coverage"),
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
            ("frequency error",{"edge_error_ns":313},"clock periods"),
            ("previous 251 ns error",{"edge_error_ns":251},"selector period"),
            ("former 333 kHz fixture",{"rising_ns":"old"},"selector average"),
            ("low selector",{"rising_ns":"slow"},"selector average"),
            ("short one edge",{"rising_ns":"single"},"selector period"),
            ("fitted pulse reserve",{"rising_ns":"guarded"},""),
            ("large pulse error",{"edge_error_ns":8},"selector period"),
            ("guarded pulse error",{"edge_error_ns":7},""),
            ("first edge uncorrelated",{"rising_ns":"shift"},"first activity"),
            ("CMD52 before CMD0",{"cmd_index":52},"initial CMD0"),
            ("unexpected CMD0 argument",{"cmd_arg":1},"initial CMD0"),
            ("command too early",{"cmd_us":"clk+241"},"command order"),
            ('stub high', {'parked_mv': 281}, 'clock parking'),
            ('missed park', {'park_ns': 10}, 'clock parking'),
            ('park boundary', {'park_ns': 11}, ''),
            ('socket residual', {'socket_idle_mv': 281}, 'clock parking'),
            ('socket pre-edge', {'stray_clk': 1}, 'clock parking'),
            ('floating park', {'park_ns': 8.5}, 'fields or order'),
            ('compressed enumeration', {'idle_end_us':'clk+975','if_cond_us':'clk+980','id_last_us':'clk+999'},'identification order'),
            ('unbounded command count', {'link_tx_edges':10**12}, 'identification capacity'),
            ('unbounded reply count', {'link_rx_edges':10**12}, 'identification capacity'),
            ('partial first command', {'link_tx_edges':1}, 'driver idle'),
            ('truncated command', {'link_tx_edges':767}, 'identification frames'),
            ('missing command', {'link_tx_edges':624}, 'identification frames'),
            ('half duplex collision', {'link_tx_edges':2976}, 'response interval'),
            ('truncated reply', {'link_rx_edges':689}, 'identification frames'),
            ('no driver observation', {'idle_end_us':0,'if_cond_us':0}, 'missing driver chronology'),
            ('no quiet interval', {'if_cond_us':'clk+20515'}, 'idle interval'),
            ('quiet interval guarded', {'if_cond_us':'clk+20516'}, ''),
            ('short response', {'id_last_us':'clk+24500'}, 'response interval'),
            ('CMD0 just before mount', {'cmd_us':'clk+40980'}, 'identification order'),
            ('late identification', {'id_last_us':'clk+40981'}, 'identification order'),
            ('unobserved aperture', {'link_rx_hold_ps': 100}, 'SD link host aperture'),
            ('setup guard', {'link_setup_ps': 5100}, 'SD link card timing'),
            ('hold guard', {'link_hold_ps': 5100}, 'SD link card timing'),
            ('startup response', {'link_tod_max_ps': 49900}, 'SD link response delay'),
            ('missing response', {'link_rx_edges': 0, 'link_tod_min_ps': 0, 'link_tod_max_ps': 0, 'link_rx_setup_ps': 0, 'link_rx_hold_ps': 0}, 'SD link missing response'),
            ('total load', {'link_total_ff': 39801}, 'SD link load'),
            ('card load', {'link_card_ff': 9801}, 'SD link load'),
            ('narrow pulse', {'link_high_ps': 10100}, 'SD link clock'),
            ('overlong edge', {'link_fall_ps': 9900}, 'SD link clock'),
            ('bad crossing', {'link_level_uv': 10000}, 'SD link threshold'),
            ('capture skip', {'link_unresolved': 1}, 'SD link coverage'),
            ('zero skew error', {'link_skew_ps': 0}, 'SD link uncertainty'),
            ('missing ppm', {'link_ppm': 0}, 'SD link uncertainty'),
            ('mixed pulses', {'link_period_min_ps': 3136000, 'link_period_max_ps': 3136000}, 'pulse mismatch'),
            ('not identification', {'link_period_min_ps': 50000, 'link_period_max_ps': 50000}, 'SD link period'),
            ("command after mount",{"cmd_us":"clk+1001"},"command order")]:
        case=scenario(trial,trace)
        bus=case['startup_uart']['B']['bus']
        row=bus['socket'][0]
        half=row['v05_us']
        clk=case['attempts']['B'][0]['access']
        for k,v in mod.items():
            if k=='socket':
                bus[k]=None if v is None else [row,row]
            elif k.startswith('link_'):
                row['link'][k]=v
            elif k=='rising_ns':
                if v=='glitch':
                    row[k][43]+=626
                elif v in ('single','guarded'):
                    row[k][43]+=6 if v=='single' else 5
                elif v in ('old','slow'):
                    row[k]=[clk*1000+n*(3000 if v=='old' else 3141) for n in range(75)]
                elif v=='shift':
                    row[k]=[x+20001 for x in row[k]]
                else:
                    row[k]=[clk*1000+n*3125 for n in range(v+1)]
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
        text=text.replace("            ('copied summary',","""            ('abandoned on clean boot','abandoned=0','abandoned=1','SD abandoned before remount'),
            ('written above captured','events=499','events=492','SD impossible record counts'),
            ('offline beyond total','offline=3','offline=510','SD impossible record counts'),
            ('impossible depth','depth=16384','depth=32768','SD UART queue'),
            ('allocator mismatch','memory=PSRAM','memory=internal','SD UART queue'),
            ('impossible backlog','pending=0','pending=16385','SD UART queue'),
            ('queued beyond reported','pending=0','pending=16384','SD pending above admitted'),
            ('no room for synced record','pending=0','pending=496','SD pending above admitted'),
            ('missing active generation','SD session generation=1','missing','SD UART SD session'),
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
    return enumeration(name,synthetic_cycle(name,text))


def synthetic_cycle(name,text):
    """Adjust only staged stimuli. Preserve compiled SD events and every F1 deadline."""
    if name=="test.py":
        # Cascaded supervisors move the working A example from 190 to 245 ms.
        # Move only A's simulated rail origin and upstream edges back 55 ms.
        # All observed worker stamps and cycle B timestamps stay fixed.
        text=text.replace("reset_delay_min_ms=190","reset_delay_min_ms=245")
        text=text.replace("crossing=slow if slow and cycle=='B' else -1",
                          "advance=55 if cycle=='A' else 0\n                    crossing=slow if slow and cycle=='B' else -1-advance")
        text=text.replace("range(-5,end+limit","range(-5-advance,end+limit")
        text=text.replace("for x in (0,reset,","for x in (-advance,reset,")
        text=text.replace("if i>=90 else","if i>=90-advance else")
        for x in ("-3","-4","0"):
            text=text.replace("i>="+x+" else","i>="+x+"-advance else").replace("int(i>="+x+")","int(i>="+x+"-advance)")
        text=text.replace("3000 if cycle=='B' else 0)","3000 if cycle=='B' else -55)")
        text=text.replace("-1000,A,0,0,0,0,0,0","-56000,A,0,0,0,0,0,0")
        text=text.replace("m['sd_s']=2.27302","m['sd_s']=2.32802")
        text=text.replace("    bad_file('reset_and_rail',lambda x:reset_change(x,'B',420)",
             "    bad_file('reset_and_rail',lambda x:reset_change(x,'A',190),'U1402 MR reset release')\n"
             "    bad_file('reset_and_rail',lambda x:reset_change(x,'B',420)")
        assert text.count("advance=55")==1
    elif name=="startup_test.py":
        text=text.replace("if sense)","if sense)+55")
        text=text.replace("at t=0","at −55 ms").replace("max(ms,-1)","max(ms,-56)")
        text=text.replace("int(r['t_us'])==at","at is not None and int(r['t_us'])==at-55000")
        text=text.replace("==[-2000,-1000]","==[-57000,-56000]").replace("==-39000","==-94000").replace("==-47000","==-102000")
    elif name=="routine_test.py":
        # The production sample starts at the original external trigger.
        # Shift all its observed reset/worker/media events together.
        text=literals(text,[(x,x+55000) for x in (
            190000,200000,804000,839000,953000,954000,969000,1962000,979000)])
    elif name=="backoff_test.py":
        text=text.replace("good['sync']+1020","good['sync']+56020")
    elif name=="recovery_test.py":
        text=text.replace("zip(radio,[-1000,2999000])","zip(radio,[-56000,2999000])")
        text=text.replace("sd_s=2.93902","sd_s=2.99402").replace("sd_s=2.62402","sd_s=2.67902")
        text=text.replace("sync 2159 ms', changes=valid","sync 2159 ms', changes=valid,sd_s=2.21502")
        text=text.replace("trial('P3 SD '+label,reason,case)","trial('P3 SD '+label,reason,case,sd_s=2.21502)")
        text=text.replace("us',reason,case)","us',reason,case,sd_s=2.21502)")
    elif name=="sd_test.py":
        text=text.replace("max(1.96302,min(","max(2.01802,min(")
    return text


def enumeration(name,text):
    """Keep the old mock as a negative. Compile the same worker with a 41 ms card stub.

    All adjustments below are to generated synthetic test files only. A
    failed mock initialization still consumes its original six milliseconds.
    Every validator sees the same schema and deadlines, with no mock flag.
    """
    if name=="sd_test.py":
        text=text.replace("def clean_worker(source):",r'''
def mounted_worker(source):
    old=" ++clockMs;\n#endif\n if(scenario==\"retry-failed\""
    assert source.count(old)==1
    return source.replace(old,old.replace("++clockMs;","clockMs+=41;"))


def clean_worker(source):''')
        text=text.replace("text=old if stale else clean_worker(old)",
                          "text=mounted_worker(old if stale else clean_worker(old))")
        text=literals(text,[(x,x+40000) for x in (
            4159000,4159400,4168019,4168020,1160000,4159100,4159500,
            1771000,1770100,1770999,763000,778000)]+[
            (1159,1199),(1832,1792),(1832000,1792000),("2.01802","2.05802")])
        text=text.replace('clk+1001','clk+41001').replace("1800+delay","1840+delay")
    elif name=="test.py":
        text=text.replace("    stamps,=csv.DictReader(worker.splitlines())", """    # Retain and compare the compressed worker above, including its
    # immutable timestamps. The old trace has only one millisecond
    # for all commands. It cannot support a physical identification.
    import sd_timing
    from sd_test import socket_fixture
    sample,=csv.DictReader(worker.splitlines())
    sample={k:int(v) for k,v in sample.items()}
    snap,=socket_fixture([sample])
    snap.update(idle_end_us=0,if_cond_us=0,id_last_us=sample["mount"]-100)
    snap["link"].update(link_tx_edges=70,link_rx_edges=42)
    try:
        sd_timing.identification(snap,sample,20,check)
    except ValueError as error:
        assert str(error)=="SD J801 missing driver chronology",error
    else:
        raise AssertionError("compressed initialisation counted as physical")
    print("PASS compressed 1 ms worker withheld from physical evidence")
    # Give the positive mock its own mount time.
    import test_storage_worker as harness
    from sd_test import mounted_worker
    before=harness.FIXTURE
    try:
        harness.FIXTURE=mounted_worker(before.replace(">1800",">1840"))
        StorageWorker.setUpClass()
        with tempfile.TemporaryDirectory() as scratch:
            (Path(scratch)/'AABBCCDD.GR1').write_text('old')
            projected=subprocess.check_output([StorageWorker.e9,'normal'],cwd=scratch,text=True)
    finally:
        harness.FIXTURE=before
        StorageWorker.tmp.cleanup()
    stamps,=csv.DictReader(projected.splitlines())
    compressed,=csv.DictReader(worker.splitlines())
    assert all(int(stamps[k])-int(v)==(40000 if k in ('mount','write','sync') else 0) for k,v in compressed.items())""")
        text=literals(text,[("2.16802","2.20802"),("2.10702","2.14702"),
            ("2.32802","2.36802"),(3824,3784),(3825,3785),(1279,1319),
            (6955,6915),(1264000,1304000),(1279000,1319000),(2272000,2312000),
            (1962000,2002000)])
        text=text.replace('ready=115','ready=155').replace('start+ready-(ready==115)',
                                                               'start+(114 if ready==155 else ready)')
    elif name=="routine_test.py":
        text=literals(text,[(x,x+40000) for x in (1009000,1024000,2017000,
                                                 1034000,1771000,788000)])
    elif name=="backoff_test.py":
        text=text.replace("from sd_test import clean_worker","from sd_test import clean_worker,mounted_worker")
        text=text.replace("modified=clean_worker(old)","modified=mounted_worker(clean_worker(old))")
        # This path mounts once before the simulated write fault and once
        # after the retry. Move every contact challenge with its failed mount.
        text=literals(text,[(2168020,2208020),(2275,2355),(965,1005),(990,1030),
            (1040,1080),(1117,1157)]+[(t,t+40000) for t in (
            1022019,1022020,1117000,1152000,990000,1040000,967020,967021,
            995019,995020,1116981,1116980,965000,1115019,926000,924019)])
    elif name=="recovery_test.py":
        text=text.replace("        harness.StorageWorker.setUpClass()","""        from sd_test import mounted_worker
        harness.FIXTURE=mounted_worker(harness.FIXTURE)
        harness.StorageWorker.setUpClass()""")
        text=literals(text,[(2300,2340),(2516000,2556000),(2159,2199),(2162,2202),(2159000,2199000),(1166,1206),
            ("2.21502","2.25502"),("2.99402","3.03402"),("2.67902","2.75902"),
            (965000,1005000),(115000,155000),(130000,170000),(1123000,1163000),
            (130,170)]+[(t,t+40000) for t in (
            1465019,1465020,1465021,1962600,1962980,1962981)])
    return text

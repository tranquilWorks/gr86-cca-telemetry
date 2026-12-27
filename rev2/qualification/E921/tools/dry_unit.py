"""Disposable fixtures only. Never imported by an operator command."""
import datetime as dt
from contextlib import contextmanager
import os
import sqlite3
import tempfile
import json
import zipfile
import hashlib
from functools import lru_cache
from pathlib import Path
from flash_check import PROFILES, read_bundle, validate, ROOT
from sequence import BLANK, FLAGS, FUNCTIONS, LOADED, TARGETS
from utc_time import stamp, parse
from prewrite import DESIGN, roster, erased, encode, digest, ID


mock=None


def synthetic_station():
    """Create only a disposable ledger for signed-history fault injection."""
    global mock,vault
    vault=tempfile.TemporaryDirectory(prefix="synthetic-scope-")
    os.environ["GR86_A08_RAW"]=str(Path(vault.name).resolve())
    mock=tempfile.TemporaryDirectory(prefix="synthetic-custody-")
    root=Path(mock.name).resolve()
    os.environ["GR86_I05_CUSTODY"]=str(root)
    key=b"Disposable test ledger. No signing authority."
    (root/"quality.pub").write_bytes(key)
    with sqlite3.connect(root/"ledger.sqlite3") as db:
        db.execute("CREATE TABLE anchor(id INTEGER PRIMARY KEY,sha TEXT)")
        db.execute("INSERT INTO anchor VALUES(1,?)",(hashlib.sha256(key).hexdigest(),))
        db.execute("CREATE TABLE packs(pair TEXT PRIMARY KEY,archive TEXT UNIQUE)")
        db.execute("CREATE TABLE owners(name TEXT PRIMARY KEY,run TEXT)")
        db.execute("CREATE TABLE runs(run TEXT PRIMARY KEY,path TEXT,acq TEXT UNIQUE,pair BLOB,phase INTEGER,hold_sha TEXT,events TEXT,parent TEXT)")


@contextmanager
def distinct_station():
    """Each unrelated simulated date correction has a different disposable unit history."""
    global mock,vault
    old=mock
    keep=vault
    previous=os.environ["GR86_I05_CUSTODY"]
    synthetic_station()
    try:
        yield
    finally:
        mock.cleanup()
        vault.cleanup()
        vault=keep
        os.environ["GR86_A08_RAW"]=str(Path(vault.name).resolve())
        mock=old
        os.environ["GR86_I05_CUSTODY"]=previous


def display_mac(meta):
    return "02:10:00:00:00:"+meta["unit"][-2:]


def ident(meta,row):
    return dict(lot=meta["lot"],serial=meta["serial"],acquisition_id=row["acquisition_id"])


@lru_cache(maxsize=2)
def merged(k):
    label,mb=PROFILES[k][:2]
    manifest,data=validate(k,label,mb,read_bundle(ROOT/(k+"-blank-HOLD.zip")))
    return bytes(data)


def blank(folder,meta,before,row,station):
    t=parse(before["captured_utc"])
    blank=dict(ident(meta,before),trace_id="SYNTHETIC-ONLY",checks=dict.fromkeys(BLANK,True),
               off_utc=stamp(t-dt.timedelta(seconds=2)),
               upper=dict(F1_A=.47,F101_A=.45,F1101_A=0,U121_A=.32,D101_V=.67))
    (folder/"blank_currents").write_text(json.dumps(blank))
    times=iter(stamp(t+dt.timedelta(seconds=i)) for i in range(2,41,2))
    targets={}
    doc=dict(ident(meta,row),design_sha256=DESIGN,unit=meta["unit"],after_i04=before["acquisition_id"],
             i04_utc=before["captured_utc"],targets=targets)
    with zipfile.ZipFile(folder/"provision","w",compression=zipfile.ZIP_DEFLATED,compresslevel=1) as archive:
        for k in TARGETS:
            label,mb,_,app,_,_=PROFILES[k]
            archive.writestr(k+"-initial.bin", b"\xff"*(mb<<20))
            archive.writestr(k+"-readback.bin", merged(k))
            opened=next(times)
            first,checked,claimed=next(times),next(times),next(times)
            targets[k]=dict(identity=label,capacity_MiB=mb,mac=meta["unit"] if k=="logger" else display_mac(meta),
                app_sha256=app,probe_id="SYNTHETIC",first_read_utc=first,write_utc=next(times),
                readback_utc=next(times),verified_utc=next(times),released_utc=next(times),checks=dict.fromkeys(FLAGS,True))
            a=targets[k]
            req=dict(roster=roster(doc,k),nonce=digest([k,first,"read",doc["acquisition_id"]]),opened_utc=opened)
            capture=dict(target=k,nonce=req["nonce"],first_read_utc=first,rom_held=True,initial_sha256=erased(k),
                         **{f:a[f] for f in ID})
            gate=dict(request=req,capture=capture,checked_utc=checked,initial_sha256=erased(k))
            claim=dict(target=k,mac=a["mac"],probe_id=a["probe_id"],preflight_sha256=digest(gate),
                       claimed_utc=claimed,nonce=digest([k,claimed,"write",doc["acquisition_id"]]))
            a["claim_sha256"]=digest(claim)
            archive.writestr(k+"-preflight.json",encode(gate))
            archive.writestr(k+"-claim.json",encode(claim))
            if k=="logger":
                doc["logger_power_removed_utc"]=next(times)
        doc["power_removed_utc"]=next(times)
        assert parse(doc["power_removed_utc"])<parse(station["started_utc"])
        archive.writestr("journal.json",json.dumps(doc))
    if mock is not None:
        from custody import identity, owner_keys, STEPS, observe
        with sqlite3.connect(Path(mock.name)/"ledger.sqlite3") as db:
            who=identity(doc)
            path="synthetic/"+who["acquisition_id"]
            rid=digest([path,who])
            # The lot-audit challenge deliberately duplicates serials or MACs.
            # Such drafts cannot be registered. They are still constructed in full
            # and the routine inspector must reject each identity independently.
            occupied=db.execute("SELECT run FROM owners WHERE name IN (?,?,?)",owner_keys(who)).fetchall()
            if occupied:
                return
            events=[]
            with zipfile.ZipFile(folder/"provision") as z:
                for k in TARGETS:
                    gate=json.loads(z.read(k+"-preflight.json"))
                    with tempfile.TemporaryDirectory() as td:
                        origin=Path(td)
                        (origin/"journal.json").write_bytes(encode(doc))
                        (origin/(k+"-initial.bin")).write_bytes(z.read(k+"-initial.bin"))
                        for field in ("request","preflight","capture","claim"):
                            name=k+"-"+field+".json"
                            if field in ("capture","request"):
                                data=encode(gate[field])
                                (origin/name).write_bytes(data)
                            else:
                                data=z.read(name)
                            events.append([name,hashlib.sha256(data).hexdigest()])
                        if not (Path(mock.name)/(rid+"-"+k+"-initial")).exists():
                            # Timestamp only this synthetic station observation
                            # between the staged capture and preflight UTCs.
                            from unittest.mock import patch
                            start=parse(gate["capture"]["first_read_utc"])
                            mid=start+(parse(gate["checked_utc"])-start)/2
                            with patch("custody.now",return_value=mid):
                                observe(Path(mock.name),origin,rid,k)
            db.execute("INSERT INTO runs VALUES(?,?,?,?,?,NULL,?,NULL)",
                       (rid,path,who["acquisition_id"],encode(who),len(STEPS),json.dumps(events)))
            db.executemany("INSERT INTO owners VALUES(?,?)",[(k,rid) for k in owner_keys(who)])
            db.execute("INSERT INTO packs VALUES(?,?)",(digest(identity(doc)),
                        hashlib.sha256((folder/"provision").read_bytes()).hexdigest()))


def post(folder,meta,receipt,i05,boots):
    t=parse(receipt["captured_utc"])
    cfg=meta.get("configuration",meta)
    start=t-dt.timedelta(seconds=240 if "functional" in boots else 45)
    data=dict(ident(meta,receipt),unit=meta["unit"],media=cfg["media"],harness=cfg["harness"],
        after_i05=i05["acquisition_id"],boots=boots,sd_off={k:dict(max_V=.10,error_V=.01) for k in boots},display_mac=display_mac(meta),
        trigger_utc=stamp(start),power_on_utc=stamp(start+dt.timedelta(seconds=2)),
        finished_utc=stamp(t-dt.timedelta(seconds=3)),checks=dict.fromkeys(LOADED,True),
        observations={k:"synthetic "+k+" observed boot "+next(iter(boots.values())) for k in FUNCTIONS})
    if "functional" not in boots:
        data["load_index"]=supply(meta,receipt["acquisition_id"],boots)
    usb_fixture(data)
    (folder/"postflash").write_text(json.dumps(data))


def usb_fixture(data):
    import vbus_screen
    raw=Path(os.environ["GR86_A08_RAW"])
    assert raw.name.startswith("synthetic-scope-")
    screen=dict(boot=next(iter(data["boots"].values())),orientation="A",instrument="synthetic USB fixture",
        checks=dict.fromkeys(vbus_screen.CONDITIONS,True),rise_lo_uv=4560000,rise_hi_uv=4562000,
        fall_lo_uv=4545000,fall_hi_uv=4547000,error_uv=1000,ref_min_uv=1238000,ref_max_uv=1241000,
        ref_error_uv=200,rise_ns=6100000000,fall_ns=6600000000,rearmed_ns=7300000000,
        removed_ns=8000000000,low_ns=8001200000,time_error_ns=5000)
    block=json.dumps(["synthetic USB",data["acquisition_id"],data["serial"],data["unit"],
                      data["lot"],data["after_i05"],screen],sort_keys=True).encode()
    key=hashlib.sha256(block).hexdigest()
    data["usb_screen"]=dict(screen,scope=key)
    for suffix,payload in ((".scope",block),(".owner.json",json.dumps(vbus_screen.owner(data)).encode())):
        path=raw/(key+suffix)
        if not path.exists():path.write_bytes(payload)
        assert path.read_bytes()==payload


def supply(meta,token,boots):
    import fuse_sweep
    raw=Path(os.environ["GR86_A08_RAW"])
    assert raw.name.startswith("synthetic-scope-")
    def store(doc,suffix):
        block=json.dumps(doc,sort_keys=True,separators=(",",":")).encode()
        sha=hashlib.sha256(block).hexdigest()
        path=raw/(sha+suffix)
        if path.exists():
            assert path.read_bytes()==block
        else:
            with path.open("xb")as fp:fp.write(block)
        return sha
    stamp=fuse_sweep.identity(meta,token,boots)
    docs=[]
    for label in ["cycle/"+k for k in meta["cycle_ids"]]+list(fuse_sweep.PROFILES):
        s=dict(first_ns=-2000000000,last_ns=32000000000,time_error_ns=11000,voltage_error_uv=10000,
               raw_low_uv=12010000,raw_high_uv=15990000,local_low_uv=10010000,local_high_uv=15400000,
               box_low_uv=7010000,box_high_uv=15900000,ambient_mc=-21000 if label=="cold_service" else 61000,
               ambient_error_mc=1000,supported_cold_mc=-20000,supported_hot_mc=60000,
               raw_pp_uv=41000,local_pp_uv=57000,box_pp_uv=52000,
               box_peak_ua=880000,box_rms_ua=628000,box_ripple_pp_ua=123000,box_error_ua=10000,
               dips=2 if label=="repeated_dips" else 0,loss=0,clips=0,resets=0,missed_gaps=0,unqualified=0)
        def branch(peak,rms,hot,limit):
            t=s["last_ns"]-s["first_ns"]
            return dict(peak_ua=peak,rms_ua=rms,hot_rms_ua=hot,roll100_ua=hot,ripple_pp_ua=50000,
                        error_ua=10000,hot_limit_ua=limit,i2t_a2ns=rms*rms*t//10**12,
                        pulse_a2ns=70000,pulse_error_a2ns=5000,pulse_limit_a2ns=75000)
        docs.append(dict(scope=store(["SYNTHETIC NO INSTRUMENT",stamp,label],".scope"),
            phase=label,samples=s,checks=dict.fromkeys(fuse_sweep.FLAGS,True),
            branches=dict(F1=branch(1670000,1100000,1200000,1800000),
                          F101=branch(790000,500000,590000,600000),
                          F1101=branch(890000,650000,740000,750000))))
    index=store(dict(identity=stamp,windows=docs),".json")
    for slot,w in enumerate(docs):
        key=raw/(w["scope"]+".owner.json")
        owner=dict(index=index,slot=slot,step="A01")
        if key.exists():
            assert json.loads(key.read_bytes())==owner
        else:
            with key.open("x")as fp:json.dump(owner,fp)
    return index


def representative(folder,meta,rows,first=False):
    a={r["test_id"]:r for r in rows}
    if first:
        blank(folder,meta,a["I04"],a["I05"],json.loads((folder/"station").read_bytes()))
    uart=json.loads((folder/"startup_uart").read_bytes())
    post(folder,meta,a["A01"],a["I05"],{k:v["boot_reply"].split()[-1] for k,v in uart.items()})
    paired_cards(folder,meta,uart)
    if first:
        attach_oil(folder,meta,a["A07"]["acquisition_id"])
    for k in ("blank_currents","provision","postflash","gap_proof"):
        meta["artifacts"][k].update(file=k,sha256=hashlib.sha256((folder/k).read_bytes()).hexdigest())


def utc_partial(folder,meta,rows,station):
    from retest_test import receipt,observation
    a={r["test_id"]:r for r in rows}
    initial=a["I03"]
    initial.update(receipt(meta,"I03"),result="PASS",measured="synthetic",scope="isolation",evidence="continuity assembly")
    initial["captured_utc"]=stamp(parse(station["started_utc"])-dt.timedelta(seconds=60))
    (folder/"continuity").write_text(observation(meta,"I03"))
    meta["artifacts"]["continuity"].update(file="continuity",acquisition_id=initial["acquisition_id"])
    before=a["I04"]
    before.update(receipt(meta,"I04"),result="PASS",measured="synthetic",scope="blank",evidence="rails blank_currents")
    before["captured_utc"]=stamp(parse(station["started_utc"])-dt.timedelta(seconds=50))
    (folder/"rails").write_text(observation(meta,"I04"))
    meta["artifacts"]["rails"]["acquisition_id"]=before["acquisition_id"]
    blank(folder,meta,before,a["I05"],station)
    a["I05"]["evidence"]+=" provision"
    for k in ("blank_currents","provision","rails"):
        meta["artifacts"][k]["file"]=k


def serial(folder,meta,station):
    a,b,start=(json.loads((folder/k).read_bytes()) for k in ("I04","I05","startup"))
    blank(folder,meta,a,b,station)
    post(folder,meta,start,b,{"functional":start["boot"]})
    # A third distinct unit exercises the last admissible BLE microsecond.
    ble=5000980 if meta["serial"]=="THIRD" else 1300000
    start.update(ble_us=ble,ble_automatic=True,ble_boot=start["boot"],ble_clock=start["clock"],synced=True)
    (folder/"startup").write_text(json.dumps(start))


def paired_cards(folder,meta,uart):
    """Dispose with the rest of the two-cycle test. Match the independently checked SD prefixes."""
    import struct
    import zlib
    import gap_archive
    post=json.loads((folder/"postflash").read_bytes())
    keys=meta["cycle_ids"]
    assert keys==["A","B"]
    # Shift this synthetic trigger 40 ms earlier to match the positive
    # card mock. This preserves the UTC phase of its initial GR1 header
    # and the two PPS observations before the simulated shutdown.
    origin=gap_archive.microseconds(post["power_on_utc"])+660000
    witness=gap_archive.draft(keys)
    witness.update(serial=meta["serial"],acquisition_id=post["acquisition_id"],
                   clock=meta["channels"]["reset_and_rail"],zero_utc_us=origin,
                   alignment_error_us=50,edge_us=100)
    import csv
    with (folder/"reset_and_rail").open() as trace:
        rows=list(csv.DictReader(trace))
        recovery=min(round(float(r["t_us"])) for r in rows
                     if r["cycle"]=="B" and r["input_good"]=="1")
    witness["outages"][0].update(utc_start=origin+recovery-150000,utc_end=origin+recovery+1000)
    for key in keys:
        reset=next(float(r["t_us"]) for r in rows if r["cycle"]==key and r["reset_n"]=="1")
        # Independent synthetic scope continues through UART close and GNSS lock.
        through=recovery-151000 if key=="A" else gap_archive.microseconds(post["finished_utc"])-origin-500
        witness["windows"][key].update(boot=post["boots"][key],mapping=uart[key]["mapping"],
                                       reset_release_us=reset,powered_through_us=through,
                                       edge_error_us=meta["measured_bounds"]["time_uncertainty_ms"]*1000)
    plan=dict(trip="synthetic-"+post["acquisition_id"],sessions=[],
              unit="%016x"%int.from_bytes(bytes.fromhex(meta["unit"].replace(":","")),"little"))
    blobs={}
    for index,key in enumerate(keys):
        p=uart[key]
        blob=bytearray.fromhex(p["bus"]["prefix_hex"])
        family,=struct.unpack_from("<I",blob,36)
        seq=struct.unpack_from("<I",blob,68)[0]+1
        def add(tag,t,*data,fmt="III"):
            nonlocal seq
            packet=struct.pack("<3sBIQ"+fmt,tag,1,seq,t,*data)
            assert len(packet)==28
            blob.extend(packet+struct.pack("<I",zlib.crc32(blob[-4:]+packet)))
            seq+=1
        initial,=struct.unpack_from("<Q",blob,72)
        constants=struct.pack("<12f",.1,3.2,.2,4.6,.001,.1,3.2,.2,4.6,.001,.1,.9)
        for i in range(4 if blob[64:67]==b"GK1" else 0):
            packet=struct.pack("<3sBIQ12s",b"GQ1",i,seq,initial,constants[12*i:12*i+12])
            blob.extend(packet+struct.pack("<I",zlib.crc32(blob[-4:]+packet)))
            seq+=1
        # Begin the synthetic fix series on the next UTC second after mount.
        phase=int((origin+p["mapping"]["epoch_us"]+initial*1.00025)//1000000)+1
        for i in range(12):
            common=phase*1000000+i*100000-origin
            t=round((common-p["mapping"]["epoch_us"])/(1+p["mapping"]["ppm"]*1e-6))
            utc=gap_archive.EPOCH+dt.timedelta(microseconds=origin+common)
            day=int(utc.strftime("%Y%m%d"))
            ms=(utc.hour*3600+utc.minute*60+utc.second)*1000+utc.microsecond//1000
            if not i%10:
                add(b"GP1",t,1000000,1,1+i//10)
            if i:
                add(b"GZ1",t+110000,day,ms-100,i)
            add(b"GT2",t+110000,day,ms,i+1)
            add(b"GL1",t+110000,332000000,-1120000000,i+1,fmt="iiI")
            add(b"GV1",t+110000,10000,0,i+1)
        name=f"{family:08X}.GR1"
        blobs[name]=blob
        plan["sessions"].append(dict(trip=plan["trip"],folder=name[:8],boot=post["boots"][key].lower(),
                                     sha256=[hashlib.sha256(blob).hexdigest()]))
    for s in plan["sessions"]:
        s["folder"]="%03d-%s"%(sorted(blobs).index(s["folder"]+".GR1"),s["folder"])
    with zipfile.ZipFile(folder/"gap_proof","w") as z:
        z.writestr(zipfile.ZipInfo("trip.json"),json.dumps(plan))
        z.writestr(zipfile.ZipInfo("scope.json"),json.dumps(witness))
        for name,b in blobs.items():
            z.writestr(zipfile.ZipInfo(name),b)


def interlock_index(meta,token,phase):
    """Write only disposable scope objects on the private dry station."""
    from interlock import MATRIX, identify, CUTS, R812_NV, SLOPE, veto
    raw=Path(os.environ["GR86_A08_RAW"])
    def store(name,b):
        path=raw/name
        if path.exists():
            assert path.read_bytes()==b
        else:
            with path.open('xb') as output:output.write(b)
    stamp=identify(meta,token,phase)
    def event(offset,mode,opened=0):
        held=mode=="held"
        end=1290 if held else 2190
        period=100000 if speed==10000 else 50000
        turn={"020":1,"100":-1}.get(stim,0)
        return dict(link_first_ns=-4000000,link_last_ns=-1500,
            link_sample_ps=20,link_threshold_ps=15,link_quant_ps=5,link_skew_ps=20,link_ppm=10,
            link_level_uv=60000,link_error_uv=10000,link_card_ff=9800,link_total_ff=39500,link_err_ff=200,
            link_period_min_ps=period-40,link_period_max_ps=period+40,link_high_ps=period//2-5000,
            link_low_ps=period//2-5500,link_rise_ps=8300,link_fall_ps=9100,
            link_setup_ps=5101,link_hold_ps=5101,link_tod_min_ps=100,link_tod_max_ps=13899,
            link_rx_setup_ps=5100,link_rx_hold_ps=101,link_tx_edges=3120,link_rx_edges=3212,
            link_unresolved=0,od15_ns=0 if stim=="pg" else 155,
            trigger_err_uv=0 if stim=="pg" else 50,slew_floor_uv_us=SLOPE.get(stim,225000),
            logic_valid_ns=-170000000,arm_ns=-149999988,
            tap_abs_uv=7800,pwm_late_uv=39800,pwm_early_uv=41800,rail_err_uv=200,
            diff_a_uv=4900,diff_b_uv=4900,diff_err_uv=100,
            c810_ff=493400,ref_extra_ff=24900,ref_cap_err_ff=100,
            tau_low_ns=3610,tau_high_ns=4240,tau_err_ns=10,
            c811_ff=16270,mon_ff=24950,mon_err_ff=50,
            input_mid_ff=350,ref_mid_ff=1450,return_ff=1450,mid_err_ff=50,
            core75_ns=115,switch_idle_ns=24200,switch_err_ns=12,switch_peak_ua=95,
            switch_err_ua=5,switch_through_ns=141000000,switch_unresolved=0,
            clear_low_uv=790000,start_ns=-180000000,core_ns=275,clear_ns=310,q_ns=469,on_ns=580,
            clock_sel_ns=end-68,clock_open_ns=end-28,clock_vil_ns=end,
        clock_supply_min_uv=2710000,clock_supply_max_uv=3450000,select_high_margin_uv=14600,vil_margin_uv=12500,
        clk_pin_high_uv=3590000,clk_over_uv=280000,clk_low_uv=10000,clk_peak_ua=39500,clk_err_ua=500,
        slew_mv_ns=2990,slew_err_mv_ns=10,
        base_pf=34475900,c812_pf=155900,c806_pf=155900,socket_cap_err_pf=100,
        legacy_feed_na=10900,selector_feed_na=1900,clock_leak_na=12900,clock_load_na=49900,feed_err_na=100,
        clk_off_ns=end+200,off_until_ns=141000000,off_clk_uv=290000,clamp_unresolved=0,
        r809_mohm=1063025,r809_err_mohm=100,sel4_ns=730,sel10_ns=745,bus_open_ns=end,last_pass_ns=end-1,
            edge_err_ns=4,origin_err_ns=4,skew_ns=2,through_ns=11000000,
            valid_to_ns=2500,logic_min_uv=3140000,logic_max_uv=3440000,level_err_uv=10000,
            on_max_uv=340000,sel_max_uv=440000,u803_low_uv=340000,
            gpio_offset_ps=offset,gpio_err_ps=500,tx_busy_ns=4310,
            permission_offset_ps=offset+7800,permission_err_ps=490,
            permission_active_uv=2400000,permission_off_uv=70000,
            lost=0,slips=0,rearm=0,credited=0,open_before_q=opened,
            host_turn=turn,turn_begin_ps=-2000 if turn else 0,turn_end_ps=2900 if turn else 0,
            turn_err_ps=80 if turn else 0,clk_open_high=int(stim=="250"),
            host_rises=(99 if speed==10000 else 198) if stim in ("020","100","250","20225") else 0,
            socket_extra=0,socket_unresolved=0)
    plan=[(20000,'actual',m) for m in ('held','release')]
    if phase==CUTS[0]:plan.extend(MATRIX)
    doc=dict(identity=stamp,cases=[])
    for speed,stim,mode in plan:
        wave=encode(['SYNTHETIC NO INSTRUMENT',stamp,speed,stim,mode])
        sha=hashlib.sha256(wave).hexdigest()
        store(sha+'.scope',wave)
        points=([event(5000000,mode)] if mode=='held' else
                [event(-300000,mode,1)]+[event(i*4000,mode)for i in range(-28,27)])
        if stim in veto.TRIGGERS:
            base=0 if stim=="gate" else 196
            points[0].update(od15_ns=0,clock_sel_ns=base,clock_open_ns=base+25,
                clock_vil_ns=base+61,core75_ns=base+98,core_ns=base+181,clear_ns=base+219,q_ns=base+247,
                on_ns=base+270,bus_open_ns=base+56,last_pass_ns=base+36,sel4_ns=base,sel10_ns=base,
                gpio_offset_ps=200000000,permission_offset_ps=200007800,origin_err_ns=20,slew_floor_uv_us=1900 if stim=="card010" else 2500,
                trigger_err_uv=38 if stim=="card010" else 50,
                gate_active_uv=25000,gate_cp_low_uv=260000,gate_cp_high_uv=2900000,
                gate_mr_low_uv=260000,gate_mr_high_uv=2910000,gate_q_high_uv=2710000,
                gate_q_low_uv=160000,gate_pg_uv=380000,gate_rail_delta_uv=275000,gate_shunt_uv=210000,
                clock_supply_min_uv=3000000,gate_sink_dc_ua=580,gate_sink_peak_ua=13500,gate_sink_err_ua=140,
                gate_slew_uv_us={"gate":0,"card010":10100,"card030":30100}[stim],
                gate_slew_err_uv_us=0 if stim=="gate" else 100,gate_cp_low_ps=780000000,
                gate_cp_high_ps=200000000,gate_mr_low_ps=181000000000,gate_recovery_ps=700000000,
                gate_d_setup_ps=700000000,gate_d_hold_ps=700000000,gate_edge_ps=2100,gate_skew_ps=100,
                gate_ack_ps=5000,gate_clear_ps=4200,gate_set_ns=base+19,gate_sink_ns=base+49,
                gate_low_ns=198000,gate_stub_uv=120000,gate_park_ns=211000,gate_pg_return_ns=500000,
                gate_enable_ns=195000000,gate_sync_ns=2110000000,gate_time_err_ns=10000,
                gate_span_ns=2300000000,gate_early=0,gate_rebound=0,gate_mask_errors=0,
                gate_unresolved=0,gate_reset=0,gate_false_credit=0)
        trigger=veto.TRIGGERS.get(stim,0 if stim=="pg" else R812_NV)
        doc['cases'].append(dict(speed_khz=speed,stimulus=stim,mode=mode,trigger_nv=trigger,raw_sha256=sha,events=points))
    data=encode(doc)
    index=hashlib.sha256(data).hexdigest()
    store(index+'.json',data)
    for i,case in enumerate(doc['cases']):
        store(case['raw_sha256']+'.owner.json',encode(dict(index=index,slot=i)))
    return index


def cuts(meta,token):
    """Synthetic A08 extrema through the next power application."""
    import csv
    import io
    from rails import CUTS
    from sensor import DROP, LOW, STOP, FAST
    output=io.StringIO()
    w=csv.writer(output,lineterminator="\n")
    w.writerow("phase t_us source_max_V bus_max_V error_V reset_n sd_active en_over_vin_upper_V restore_next sd_max_V sd_io_backfeed en_lower_V vin_upper_V en_prebias_max_V en_prebias_error_V".split()+DROP+LOW+STOP+FAST+["interlock_index"])
    for phase in CUTS:
        for t in [*range(0,5501,100),*range(6500,151501,1000)]:
            v=round(max(.06,3.35*(1-t/4000)),4)
            # Independent synthetic origins include long PG-only lead time.
            lead=255 if phase!="loss" else -50000000
            delay=4020+100-(lead-100)
            run_loss=16000 if phase=="write" else 200
            fast=[100,280000,300,520,760,910,1440,1970,3230,1510,40,delay,int(delay>20000),
                  391000,330000,376000,190000,260000,310000,250000,15000,
                  45300,45500,46000,46300,48400,1400000,20,15000,5110000,
                  1020000,2600000,3050000,3350000,0,0,2810000,3950,5030,5150,11030,
                  3040000,310000,28500,41500,500,110,660,7210,15210,0,0,
                  321000000,333000000,14850,50,3130000,201000,310000,95000,0,0,
                  532000,25000,1970,300000,0,510000,4600,480000000,477000000,
                  215000,0,0,1,1,0,402000000,
                  1940000,2250000,940000,1150000,920000,78000,12000,14400,4010,100,
                  6930,410,0,1090,50,1030,80,3400,120,0,295,18,11800,500,21000,1500,
                  100,11000,15300,15900,13800,520000,1940000,2290000,920000,1210000,910000,
                  250000,200000,150000,213000,3170000,0,50,10000200,9633000,477000250,478450250,
                  4300000,4900000,230,20,408000,20000,912000,18000,
                  500-run_loss,1250-run_loss,245,80000,675000,1400000,
                  500,19500,29500,59500,24500,27040,52040,59500,2799500,
                  499000,503000,477000,481000,1000,13999,13999,1000,299000,
                  789000,11000,49920,0,50100,100,285000,1700,49920,12500,13100,14420,18440,
                  12600,19700,27500,0,
                  2515000,4200080+run_loss,0,0,2515000,4250000,0,0]
            assert len(fast)==len(FAST)
            w.writerow([phase,t,v,v-.01,.01,int(t==0),int(t==0 and lead>=0),-.10 if t==0 else .2,int(t==151500),round(max(.04,3.3*(1-t/91000)),4),0,.10 if t==0 else -.20,16 if t==0 else 2]+
                       (["0.090","0.010"] if t==151500 else ["",""])+
                       ([lead,lead+115,850,4020,100,100,10000,1290000 if phase=="loss" else 1200000,3140000 if lead>=0 else 212000] if t==0 else [0]*6+[10000,176000,170000])+
                       ([run_loss,500,1250,12000,40,45,10,2070000] if t==0 else [0]*7+[580000])+(fast if t==0 else [0]*len(FAST))+[interlock_index(meta,token,phase) if t==0 else ""])
    return output.getvalue()

def charge_trace(mode):
    """Synthetic interval extrema from a first-order charge and linear discharge."""
    import math
    first=mode=="first"
    charge,off,cap=(2,10,.2961) if first else (300,1800.025,.2961)
    from rails import GATE
    sample=[3030,3670,30,7900,34120,200,7900,34120,200,98000,160000,20000,
            20000000,900000,299999975,299999987,300000002,500,1,
            205000,3330000,4300000,4900000,4900000,10000,
            1450000,50000,1499900,3500100,100,0,
            405000,393000,380000,20000,178000,12000,
            915000,15000,18600,500,
            2000,300,19600,200,29000,1000,47200,2800]
    assert len(sample)==len(GATE)
    # Repeat the earlier terminal trajectory with the added 300 ms gate
    # delay. The model uses a modestly higher in-spec charging voltage.
    lag=.300
    feed=.036+(3.435-.036)*math.expm1(-charge/(cap*180))/math.expm1(-(charge-lag)/(cap*180))
    if first:
        feed=3.435
    def charging(t):
        return (feed-.00020*180)*(1-math.exp(-max(0,t-lag)/(cap*180)))
    top=charging(charge)
    end=(.088 if first else 2.15)+.0132
    def level(t):
        return charging(t+charge) if t<0 else top+(end-top)*t/off
    n=-charge*1000-10
    while n<round(off*1000):
        step=10 if first or -1000<=n<=1000 or n<=-charge*1000 else min(1000,-1000-n if n<0 else round(off*1000)-n)
        if n==20:
            step=5
        if n==25:
            step=5
        delay=n+charge*1000
        if delay<299:
            step=min(step,299-delay)
        elif delay<=303:
            step=1
        elif delay<(310 if first else 1010):
            step=min(step,(310 if first else 1010)-delay)
        a=n/1000
        n+=step
        b=n/1000
        empty=b<=-charge
        powered=not empty and b<=0
        on=powered and delay>=300
        initial=delay==300
        s,t=(0.,0.) if empty else (level(a),level(b))
        v,h=min(s,t),max(s,t)
        drop=lambda x:min(.0132,x)
        if on:
            lo=hi=feed
            current=lambda x:1e6*(feed-x)/180
            cold,hot=current(h),current(v)
            if initial:
                lo=cold=0
        else:
            # R414 to ground and 1 µA of other draw at the charger node.
            # Solve Vout = Vstore + 180 Ω * I413; all maxima are guards.
            def bleed(x):
                return -(x+1)/(1+.00018)
            cold,hot=(0,0) if b<=0 else (bleed(h),bleed(v))
            lo,hi=v+.00018*hot,h+.00018*cold
        def retained(t):
            return 4.9 if t<0 else 4.9*math.exp(-t/4)
        yield dict(start_s=a,end_s=b,vin_min_V=3.3 if powered else 0,vin_max_V=3.3 if powered else 0,
            backup_min_V=round(v-drop(v),10),backup_max_V=round(h-drop(h),10),
            u405_in_min_V=(4.30 if initial else retained(b)) if not empty else 0,u405_in_max_V=retained(a) if not empty else 0,
            u405_en_min_V=3.3 if on and not initial else 0,u405_en_max_V=3.3 if on else 0,
            u405_out_min_V=lo,u405_out_max_V=hi,c407_min_V=v,c407_max_V=h,
            r413_min_uA=cold,r413_max_uA=hot,r413_error_uA=.2,
            r412_drop_min_mV=drop(v)*1000,r412_drop_max_mV=drop(h)*1000,r412_error_mV=.1,
            r412_ohm=330,r412_error_ohm=10.89,c406_upper_nF=156,c406_fall_upper_V_s=.01,
            pg_edge_us=0,en_edge_us=0,edge_error_us=.1,raw_fell=1,raw_edge_us=1300,
            **dict(zip(GATE,sample if empty else [0]*len(GATE))),
            c409_min_uF=1.55,c409_max_uF=7.282,c409_error_uF=.05,
            c409_esr_ohm=.19,c409_esr_error_ohm=.01,c407_esr_ohm=.79,c407_esr_error_ohm=.01,
            c406_measured_max_nF=155,c406_error_nF=1,r413_ohm=180,r413_error_ohm=9,
            r414_kohm=1000,r414_error_kohm=33,
            u405_source_max_uA=.20 if a>=0 else 0,u405_source_error_uA=.05 if a>=0 else 0,
            other_sink_max_uA=3.90 if a>=0 else 0,other_sink_error_uA=.10 if a>=0 else 0)


def excitation(identity,attempt):
    """Synthetic only. All times on the acquisition clock in ns."""
    t=sense_origin(identity,attempt)
    q=t+(25250000 if identity['cycle']=='B' else 20000000)
    return dict(cycle=identity['cycle'],acquisition_id=identity['acquisition_id'],clock=identity['clock'],
        vdd_lo=t-50000,vdd_hi=t+50000,pg_lo=t+2000000,pg_hi=t+2001000,
        primary_mr_lo=t-3000000,primary_mr_hi=t-2990000,primary_mr_err_ns=100,
        primary_mr_min_uv=2980000,primary_mr_max_uv=4950000,
        active_x_min_uv=4900000,active_run_min_uv=4250000,active_mr_min_uv=3370000,
        active_mr_drop_uv=105000,run_min_uv=3260000,
        release_lo=q,release_hi=q+100,mr_lo=q+500,mr_hi=q+1200,release_err_ns=100,mr_err_ns=100,
        mr_upper_fF=48000,mr_low_uv=325000,mr_high_uv=2890000,supervisor_low_uv=310000,
        sensor_ground_uv=46000,auxiliary_min_uv=3170000,auxiliary_max_uv=3420000,
        auxiliary_ready_ns=t-100000,reset_low_uv=155000,reset_high_uv=3150000,
        esp_low_uv=535000,esp_high_uv=3170000,esp_spare_uv=112000,esp_rebounds=0,
        esp_delay_ns=1340,esp_err_ns=50,esp_load_ff=47500,raw_load_ff=36000,
        gpio42_pre_uv=440000,raw_preserve_uv=237000,
        ct_min_pf=242000,ct_max_pf=250000,ct_err_pf=500,ct_leak_pa=19000,ct_leak_err_pa=2000,
        ct_residual_uv=550,ct_residual_err_uv=100,model_review=0,
        en_lo=q+4000,en_hi=q+6700,tp_ready=q+3000000,through=attempt['sync']*1000+200000,
        vdd_err_ns=250,core_err_ns=250,en_err_ns=150,tp_err_ns=250,error_uv=10000,
        dump_clear_lead_ns=1150,dump_err_ns=100,dump_active_uv=105000,dump_residual_uv=250000,
        dump_high_uv=0 if identity['cycle']=='A' else 2600000,dump_fb_min_uv=-210000,
        dump_dwell_ns=0 if identity['cycle']=='A' else 11400000,dump_glitch=0,
        dump_cold=int(identity['cycle']=='A'),dump_before_uv=75000 if identity['cycle']=='A' else 4130000,
        probe_fF=11000,c1412_min_fF=32600,c1412_max_fF=33400,c1412_error_fF=150,
        fb_trough_uv=796000,fb_crest_uv=805000,fb_error_uv=2000,dump_fb_max_uv=916000,
        node_upper_fF=45000,enable_rises=1,lost=0,withdrawn=0,load_low_uA=0,load_high_uA=75000,
        source_dc_min=3310000,source_min=3280000,source_max=3420000,source_ripple=18000,source_err_uv=2000,
        pin_rising=3250000,vdd_min=3150000,vdd_max=3410000,core_min=2610000,en_min=965000,en_max=1180000,
        blocked_max=180000,tp_min=4950000,tp_max=5050000,remote_min=4900000,remote_max=5100000)


def sense_origin(identity,attempt):
    # Synthetic reset profile only. The local supervisor threshold is crossed
    # at the SENSE stimulus. No operator input is reconstructed this way.
    return (attempt['worker']-{'A':255000,'B':405000,'functional':250000}[identity['cycle']])*1000


def regulator(identity,attempt):
    """Fast SS challenge next to the frozen 3 ms illustrative gate-to-SENSE edge."""
    from clock_capture import encode
    t=sense_origin(identity,attempt)
    first=t-2830000
    n=(attempt['sync']*1000+240000-first-1300000)//1250
    sequence=[(140,5000,620,3,0),(240,2500,1050,0,0),(n,1250,890,0,0)]
    return dict(cycle=identity['cycle'],acquisition_id=identity['acquisition_id'],clock=identity['clock'],
        enable_lo_ns=t-2920000,enable_hi_ns=t-2919000,enable_err_ns=150,alignment_ns=300,
        sw_err_ns=1,ss_err_ns=1500,clock_ppm=20,ph_upper_fF=4800,ss_upper_fF=20500,
        error_uv=10000,vin_min=4660000,vin_enable=4700000,vin_loaded=4760000,vin_max=5000000,
        en_min=1000,pg_min=1000,pg_max=3310000,boot_abs_min=1000,ctrl_min=0,ctrl_max=2150000,rt_min=0,rt_max=1600000,
        en_low=560000,en_high=1780000,en_max=2950000,prebias_max=82000,pg_low=240000,
        fb_ready=788000,fb_min=786000,fb_max=819000,
        ph_min=-1270000,ph_max=6650000,boot_min=10000,boot_max=5760000,
        ss_reset=20000,ss_200_ns=t-2260000,ss_600_ns=t-880000,ss_1100_ns=t+830000,
        fb_300_ns=t-2100000,fb_550_ns=t-1240000,fb_85_ns=t-790000,fb_err_ns=1500,
        valley_ua=-520000,peak_ua=1300000,current_err_ua=20000,
        cap_lo_pf=9950,cap_hi_pf=10050,
        rises=1,lost=0,withdrawals=0,slips=0,trace=encode(first,sequence))


def attach_oil(folder,meta,token,unbound=None):
    # The mock is only installed alongside this module in the disposable
    # station. Blank and programming checks do not load acquisition mocks.
    from oil_mock import attach_oil as inject
    return inject(folder,meta,token,unbound)

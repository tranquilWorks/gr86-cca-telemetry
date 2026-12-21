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
    (folder/"postflash").write_text(json.dumps(data))


def representative(folder,meta,rows,first=False):
    a={r["test_id"]:r for r in rows}
    if first:
        blank(folder,meta,a["I04"],a["I05"],json.loads((folder/"station").read_bytes()))
    uart=json.loads((folder/"startup_uart").read_bytes())
    post(folder,meta,a["A01"],a["I05"],{k:v["boot_reply"].split()[-1] for k,v in uart.items()})
    paired_cards(folder,meta,uart)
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
    origin=gap_archive.microseconds(post["power_on_utc"])+700000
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
    from interlock import MATRIX, identify, CUTS, R812_NV, SLOPE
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
        return dict(od15_ns=0 if stim=="pg" else 155,
            trigger_err_uv=0 if stim=="pg" else 50,slew_floor_uv_us=SLOPE.get(stim,225000),
            logic_valid_ns=-170000000,arm_ns=-149999988,
            tap_abs_uv=7800,pwm_late_uv=39800,pwm_early_uv=41800,rail_err_uv=200,
            diff_a_uv=4900,diff_b_uv=4900,diff_err_uv=100,
            c810_ff=493400,ref_extra_ff=24900,ref_cap_err_ff=100,
            tau_low_ns=3610,tau_high_ns=4240,tau_err_ns=10,
            c811_ff=16270,mon_ff=24950,mon_err_ff=50,
            input_mid_ff=350,ref_mid_ff=1450,return_ff=1450,mid_err_ff=50,
            clear_low_uv=790000,start_ns=-180000000,core_ns=275,clear_ns=310,q_ns=469,on_ns=580,
            sel1_ns=720,sel4_ns=730,sel10_ns=745,bus_open_ns=end,last_pass_ns=end-1,
            edge_err_ns=4,origin_err_ns=4,skew_ns=2,through_ns=11000000,
            valid_to_ns=2500,logic_min_uv=3140000,logic_max_uv=3440000,level_err_uv=10000,
            on_max_uv=340000,sel_max_uv=440000,u803_low_uv=340000,
            gpio_offset_ps=offset,gpio_err_ps=500,tx_busy_ns=4310,
            lost=0,slips=0,rearm=0,credited=0,open_before_q=opened,
            clk_open_high=int(stim=="250"),host_rises=(99 if speed==10000 else 198) if stim=="250" else 0,
            socket_extra=0,socket_unresolved=0)
    plan=[(20000,'actual',m) for m in ('held','release')]
    if phase==CUTS[0]:plan.extend(MATRIX)
    doc=dict(identity=stamp,cases=[])
    for speed,stim,mode in plan:
        wave=encode(['SYNTHETIC NO INSTRUMENT',stamp,speed,stim,mode])
        sha=hashlib.sha256(wave).hexdigest()
        store(sha+'.scope',wave)
        points=([event(5000000,mode)] if mode=='held' else
                [event(-300000,mode,1)]+[event(i*4000,mode)for i in range(-26,27)])
        doc['cases'].append(dict(speed_khz=speed,stimulus=stim,mode=mode,trigger_nv=0 if stim=="pg" else R812_NV,raw_sha256=sha,events=points))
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
    from sensor import DROP, LOW, STOP
    output=io.StringIO()
    w=csv.writer(output,lineterminator="\n")
    w.writerow("phase t_us source_max_V bus_max_V error_V reset_n sd_active en_over_vin_upper_V restore_next sd_max_V sd_io_backfeed en_lower_V vin_upper_V en_prebias_max_V en_prebias_error_V".split()+DROP+LOW+STOP+["interlock_index"])
    for phase in CUTS:
        for t in [*range(0,5501,100),*range(6500,151501,1000)]:
            v=round(max(.06,3.35*(1-t/4000)),4)
            w.writerow([phase,t,v,v-.01,.01,int(t==0),int(t==0),-.10 if t==0 else .2,int(t==151500),round(max(.04,3.3*(1-t/91000)),4),0,.10 if t==0 else -.20,16 if t==0 else 2]+
                       (["0.090","0.010"] if t==151500 else ["",""])+
                       ([230,345,850,4020,100,100,10000,1500000,3140000] if t==0 else [0]*6+[10000,176000,170000])+
                       ([200,500,1250,12000,40,45,10,2070000] if t==0 else [0]*7+[580000])+[interlock_index(meta,token,phase) if t==0 else ""])
    return output.getvalue()

def charge_trace(mode):
    """Synthetic interval extrema from a first-order charge and linear discharge."""
    import math
    first=mode=="first"
    charge,off,cap=(2,10,.35) if first else (300,1800.025,.2961)
    feed=3.435
    def charging(t):
        return (feed-.00020*180)*(1-math.exp(-t/(cap*180)))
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
        a=n/1000
        n+=step
        b=n/1000
        empty=b<=-charge
        on=not empty and b<=0
        s,t=(0.,0.) if empty else (level(a),level(b))
        v,h=min(s,t),max(s,t)
        drop=lambda x:min(.0132,x)
        if on:
            lo=hi=feed
            current=lambda x:1e6*(feed-x)/180
            cold,hot=current(h),current(v)
        else:
            # R414 to ground and 1 µA of other draw at the charger node.
            # Solve Vout = Vstore + 180 Ω * I413; all maxima are guards.
            def bleed(x):
                return -(x+1)/(1+.00018)
            cold,hot=(0,0) if empty else (bleed(h),bleed(v))
            lo,hi=v+.00018*hot,h+.00018*cold
        def retained(t):
            return 4.9 if t<0 else 4.9*math.exp(-t/4)
        yield dict(start_s=a,end_s=b,vin_min_V=3.3 if on else 0,vin_max_V=3.3 if on else 0,
            backup_min_V=round(v-drop(v),10),backup_max_V=round(h-drop(h),10),
            u405_in_min_V=retained(b) if not empty else 0,u405_in_max_V=retained(a) if not empty else 0,
            u405_en_min_V=3.3 if on else 0,u405_en_max_V=3.3 if on else 0,
            u405_out_min_V=lo,u405_out_max_V=hi,c407_min_V=v,c407_max_V=h,
            r413_min_uA=cold,r413_max_uA=hot,r413_error_uA=.2,
            r412_drop_min_mV=drop(v)*1000,r412_drop_max_mV=drop(h)*1000,r412_error_mV=.1,
            r412_ohm=330,r412_error_ohm=10.89,c406_upper_nF=156,c406_fall_upper_V_s=.01,
            pg_edge_us=0,en_edge_us=0,edge_error_us=.1,
            c409_min_uF=1.55,c409_max_uF=7.282,c409_error_uF=.05,
            c409_esr_ohm=.19,c409_esr_error_ohm=.01,c407_esr_ohm=.79,c407_esr_error_ohm=.01,
            c406_measured_max_nF=155,c406_error_nF=1,r413_ohm=180,r413_error_ohm=9,
            r414_kohm=1000,r414_error_kohm=33,
            u405_source_max_uA=.20 if a>=0 else 0,u405_source_error_uA=.05 if a>=0 else 0,
            other_sink_max_uA=3.90 if a>=0 else 0,other_sink_error_uA=.10 if a>=0 else 0)


def excitation(identity,attempt):
    """Synthetic only. All times on the acquisition clock in ns."""
    t=sense_origin(identity,attempt)
    return dict(cycle=identity['cycle'],acquisition_id=identity['acquisition_id'],clock=identity['clock'],
        vdd_lo=t-50000,vdd_hi=t+50000,mr_lo=t+2000000,mr_hi=t+2001000,
        en_lo=t+20000000,en_hi=t+20001000,tp_ready=t+23000000,through=attempt['sync']*1000+200000,
        vdd_err_ns=250,core_err_ns=250,en_err_ns=150,tp_err_ns=250,error_uv=10000,
        node_upper_fF=48000,enable_rises=1,lost=0,withdrawn=0,load_low_uA=0,load_high_uA=75000,
        source_dc_min=3310000,source_min=3280000,source_max=3420000,source_ripple=18000,source_err_uv=2000,
        pin_rising=3250000,vdd_min=3150000,vdd_max=3410000,core_min=2610000,en_min=1350000,en_max=1690000,
        blocked_max=180000,tp_min=4950000,tp_max=5050000,remote_min=4900000,remote_max=5100000)


def sense_origin(identity,attempt):
    # Synthetic reset profile only. The local supervisor threshold is crossed
    # at the SENSE stimulus. No operator input is reconstructed this way.
    return (attempt['worker']-{'A':200000,'B':405000,'functional':195000}[identity['cycle']])*1000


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

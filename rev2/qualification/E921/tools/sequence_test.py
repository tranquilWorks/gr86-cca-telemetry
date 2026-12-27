"""Exercise the staged inspector on discarded captures. No bench, no authority."""
import copy
import hashlib
import io
import json
import zipfile

from review_test import reviews


def bad_usb(status, change, label):
    # Keep the raw scope in the separate vault. Recompute the station
    # receipt and each downstream digest after altering the readings.
    fields=status["usb_screen"]
    for edit,why in [
        (dict(rise_lo_uv=4699000,rise_hi_uv=4699001),"trip outside fresh window"),
        (dict(fall_lo_uv=4400999,fall_hi_uv=4401000),"trip outside fresh window"),
        (dict(rise_lo_uv=4549000,rise_hi_uv=4550000),"overlapping thresholds"),
        (dict(error_uv=4001),"edge uncertainty"),
        (dict(ref_min_uv=1225199),"reference range"),
        (dict(ref_max_uv=1253801),"reference range"),
        (dict(low_ns=8002990001),"slow withdrawal"),
        (dict(removed_ns=7300010000),"event order"),
        (dict(time_error_ns=True),"integer readings"),
        (dict(boot="0"*16),"powered boot or orientation"),
        (dict(checks=dict(fields["checks"],clean_edges=False)),"uncontrolled capture"),
        (dict(orientation="B"),"scope ownership")]:
        change("postflash",json.dumps(dict(status,usb_screen=fields|edit)).encode(),"USB "+why)
    change("postflash",json.dumps({k:v for k,v in status.items() if k!="usb_screen"}).encode(),
           "USB screen required")
    print("PASS",label,"13 USB screen refusals")


def challenge(folder,run,cli):
    errors=[]
    def trial(k,data,why,*,accept=False):
        path=folder/k
        original=path.read_bytes()
        path.write_bytes(data)
        run["artifacts"][k]["sha256"]=hashlib.sha256(data).hexdigest()
        try:
            # Recompute both downstream review receipts. Exercise evidence validation itself.
            reviews(folder,run)
            answer=cli(accept,"MANUAL REVIEW REQUIRED" if accept else why)
            assert not answer["automatic_release"]
            if accept:
                print("PASS",k,why,"manual review only")
            else:
                errors.append(answer["reason"])
                print("REFUSED",k,answer["reason"])
        finally:
            path.write_bytes(original)
            run["artifacts"][k]["sha256"]=hashlib.sha256(original).hexdigest()
            reviews(folder,run)

    def doc(k):
        return json.loads((folder/k).read_bytes())
    with zipfile.ZipFile(folder/"provision") as z:
        raw={k:z.read(k) for k in z.namelist()}
    journal=json.loads(raw["journal.json"])

    def flash(why,discard=None,flip=None,log=None):
        out=io.BytesIO()
        with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
            for k,data in raw.items():
                if k==discard:
                    continue
                if k==flip:
                    data=data[:-1]+bytes([data[-1]^1])
                if k=="journal.json" and log:
                    data=json.dumps(log).encode()
                z.writestr(k,data)
        trial("provision",out.getvalue(),why)

    for k in ("logger","display"):
        flash("missing or ambiguous readback",discard=k+"-readback.bin")
        flash("pre-boot readback mismatch",flip=k+"-readback.bin")
        flash("nonblank flash",flip=k+"-initial.bin")
    for field,value,why in (
            ("identity",journal["targets"]["display"]["identity"],"wrong target"),
            ("mac",journal["targets"]["display"]["mac"],"target MAC"),
            ("capacity_MiB",16,"wrong target"),
            ("app_sha256",run["display_sha"],"wrong target"),
            ("first_read_utc",run["utc_date"]+"T07:10:00Z","sequence clock"),
            ("released_utc",journal["targets"]["logger"]["verified_utc"],"sequence clock")):
        data=copy.deepcopy(journal)
        data["targets"]["logger"][field]=value
        flash(why,log=data)
    for flag in journal["targets"]["display"]["checks"]:
        data=copy.deepcopy(journal)
        data["targets"]["display"]["checks"][flag]=False
        flash("unapproved target",log=data)
    flash("premature receipt",log=dict(journal,power_removed_utc=doc("station")["started_utc"]))
    underreported=doc("station")
    underreported["equipment"]["uncertainty_V"]=.0009
    trial("station",json.dumps(underreported).encode(),"installed fit ratio exceeds 0.00130")
    a=doc("blank_currents")
    a["upper"]["F101_A"]=.800001
    trial("blank_currents",json.dumps(a).encode(),"blank branch limits")
    a=doc("blank_currents")
    a["checks"]["off"]=False
    trial("blank_currents",json.dumps(a).encode(),"blank interlocks")
    a=doc("blank_currents")
    a["off_utc"]=run["utc_date"]+"T07:01:00Z"
    trial("blank_currents",json.dumps(a).encode(),"blank shutdown receipt")
    a=doc("postflash")
    bad_usb(a,trial,"representative")
    for change,why in (
            (dict(boots={}),"postflash identity"),
            (dict(load_index="0"*64),"A01 load index"),
            (dict(boots=dict(a["boots"],A=doc("station")["after_boot"])),"postflash identity"),
            (dict(after_i05="0"*32),"postflash identity"),
            (dict(observations={}),"missing postflash observation"),
            (dict(checks=dict(a["checks"],independent_bus=False)),"missing postflash setup"),
            (dict(trigger_utc=run["utc_date"]+"T07:12:00Z"),"sequence clock"),
            (dict(finished_utc=a["power_on_utc"][:19]+".000002Z"),"capture exceeds powered interval"),
            (dict(finished_utc=run["utc_date"]+"T07:16:00Z"),"premature receipt")):
        trial("postflash",json.dumps(dict(a,**change)).encode(),why)
    import os
    from pathlib import Path
    scope=Path(os.environ["GR86_A08_RAW"])
    assert scope.name.startswith("synthetic-scope-")
    f=doc("phase")
    oil=json.loads((scope/(f["oil_index"]+".json")).read_bytes())
    trial("phase",json.dumps({k:v for k,v in f.items() if k!="oil_index"}).encode(),
          "A07 oil missing waveform index")
    for label,patch7 in [
            ("identity",lambda d:d["identity"].update(serial="other")),
            ("profile count",lambda d:d["profiles"].pop()),
            ("coverage",lambda d:d["profiles"][2]["checks"].update(station_restored=False)),
            ("boot binding",lambda d:d["profiles"][3].update(boot=d["profiles"][2]["boot"])),
            ("boot or calibration witness",lambda d:d["profiles"][4].update(uart=d["profiles"][1]["uart"])),
            ("rate",lambda d:d["profiles"][3].update(uart=d["profiles"][3]["uart"].replace("rate=2000","rate=20"))),
            ("F1 to excitation",lambda d:d["profiles"][1]["values"].update(high_ns=929999891)),
            ("three second F1 deadline",lambda d:d["profiles"][0]["values"].update(answer_ns=3499999999,fault_ns=3501000000)),
            ("C501 C533 effective",lambda d:d["profiles"][0]["values"].update(life_nf=9599)),
            ("warm prebias",lambda d:d["profiles"][2]["values"].update(cold_uv=-3751)),
            ("dVdT discharge",lambda d:d["profiles"][3]["protection"].update(dvdt_peak_ua=9901)),
            ("U502 input current",lambda d:d["profiles"][0]["protection"].update(peak5_ua=981)),
            ("stimulus dwell",lambda d:d["profiles"][2]["protection"].update(minus_dwell_ns=10000399)),
            ("excitation skew",lambda d:d["profiles"][3]["protection"].update(plus_span_uv=761)),
            ("stimulus dwell",lambda d:d["profiles"][0]["protection"].update(plus_dwell_ns=99999999999)),
            ("U502 extrema",lambda d:d["profiles"][1]["protection"].update(low3_uv=810000)),
            ("U502 supply tail",lambda d:d["profiles"][4]["protection"].update(supply_min_uv=395001)),
            ("U502 forced input",lambda d:d["profiles"][2]["protection"].update(bias3_pos_na=1,bias_err_na=999)),
            ("U502 voltage",lambda d:d["profiles"][1]["protection"].update(over6_uv=295001)),
            ("U502 input current",lambda d:d["profiles"][2]["protection"].update(peak2_ua=981)),
            ("U502 test settings",lambda d:d["profiles"][3]["protection"].update(sender_set_uv=5250000)),
            ("U502 return reversal",lambda d:d["profiles"][0]["protection"].update(before_uv=-44999)),
            ("U502 forced input",lambda d:d["profiles"][4]["protection"].update(bias5_neg_na=-979)),
            ("coverage",lambda d:d["profiles"][4]["checks"].update(common_return_reversal=False)),
            ("socket excitation",lambda d:d["profiles"][4]["steps"]["J704"]["down_1us"].update(low_uv=4904999)),
            ("duplicate or missing waveform",lambda d:d["profiles"][1].update(scope=d["profiles"][0]["scope"])),
            ("waveform ownership",lambda d:d["profiles"][0]["values"].update(first_ns=-9999999))]:
        attempt=copy.deepcopy(oil)
        patch7(attempt)
        data=json.dumps(attempt).encode()
        index=hashlib.sha256(data).hexdigest()
        (scope/(index+".json")).write_bytes(data)
        trial("phase",json.dumps(dict(f,oil_index=index)).encode(),"A07 oil "+label)
    raw7=scope/(oil["profiles"][4]["scope"]+".scope")
    original7=raw7.read_bytes()
    try:
        raw7.write_bytes(original7+b" ")
        trial("phase",json.dumps(f).encode(),"interlock waveform digest")
    finally:
        raw7.write_bytes(original7)
    valid=json.loads((scope/(a["load_index"]+".json")).read_bytes())
    def excess(b,k,ua):
        w=b["windows"][0]
        src=w["branches"]["F1"]
        src[k+"_ua"]=ua
        if k=="rms":
            d=w["samples"]
            src["i2t_a2ns"]=ua*ua*(d["last_ns"]-d["first_ns"])//10**12
    for label,edit in [
            ("binding",lambda b:b["identity"].update(sku="other")),
            ("window count",lambda b:b["windows"].pop()),
            ("duplicate or empty waveform",lambda b:b["windows"][1].update(scope=b["windows"][0]["scope"])),
            ("interlock raw file missing or linked",lambda b:b["windows"][0].update(scope="1"*64)),
            ("coverage",lambda b:b["windows"][0]["checks"].update(actual_harness=False)),
            ("dip coverage",lambda b:b["windows"][-2]["samples"].update(dips=1)),
            ("service voltage",lambda b:b["windows"][0]["samples"].update(raw_low_uv=12009999)),
            ("service voltage",lambda b:b["windows"][0]["samples"].update(local_low_uv=10009999)),
            ("service voltage",lambda b:b["windows"][0]["samples"].update(box_low_uv=7009999)),
            ("scope owner",lambda b:b["windows"][0]["samples"].update(local_pp_uv=55000)),
            ("temperature",lambda b:b["windows"][-4]["samples"].update(ambient_mc=60999)),
            ("temperature",lambda b:b["windows"][-5]["samples"].update(ambient_mc=-20999)),
            ("temperature",lambda b:b["windows"][-5]["samples"].update(ambient_mc=-999,supported_cold_mc=3000)),
            ("pulse energy F101",lambda b:b["windows"][0]["branches"]["F101"].update(pulse_error_a2ns=1783)),
            ("deployment envelope",lambda b:b["windows"][-1]["samples"].update(supported_hot_mc=60001)),
            ("remote display current",lambda b:b["windows"][0]["samples"].update(box_error_ua=9999)),
            ("voltage ripple",lambda b:b["windows"][0]["samples"].update(local_pp_uv=0)),
            ("hot RMS F101",lambda b:b["windows"][0]["branches"]["F101"].update(hot_rms_ua=590001)),
            ("hot RMS F1101",lambda b:b["windows"][0]["branches"]["F1101"].update(hot_rms_ua=740001)),
            ("current peak or ripple F1",lambda b:b["windows"][0]["branches"]["F1"].update(peak_ua=1790001)),
            ("current peak or ripple F101",lambda b:b["windows"][0]["branches"]["F101"].update(peak_ua=790001)),
            ("current peak or ripple F1101",lambda b:b["windows"][0]["branches"]["F1101"].update(peak_ua=890001)),
            ("pulse energy F1101",lambda b:b["windows"][0]["branches"]["F1101"].update(pulse_limit_a2ns=74999)),
            ("source exceeds branches peak",lambda b:excess(b,"peak",1710001)),
            ("source exceeds branches rms",lambda b:excess(b,"rms",1180001)),
            ("source exceeds branches hot_rms",lambda b:excess(b,"hot_rms",1360001)),
            ("source exceeds branches roll100",lambda b:excess(b,"roll100",1360001)),
            ("integral or RMS F101",lambda b:b["windows"][0]["branches"]["F101"].update(i2t_a2ns=1))]:
        k=copy.deepcopy(valid)
        edit(k)
        block=json.dumps(k).encode()
        sha=hashlib.sha256(block).hexdigest()
        (scope/(sha+".json")).write_bytes(block)
        trial("postflash",json.dumps(dict(a,load_index=sha)).encode(),
              label if label.startswith("interlock")else "A01 load "+label)
    a=doc("startup_uart")
    b=copy.deepcopy(a)
    b["B"]["opening_end_us"]=b["B"]["mapping"]["epoch_us"]
    trial("startup_uart",json.dumps(b).encode(),"SD opening before recovery")
    for token in [doc("station")["before_boot"],doc("station")["after_boot"],
                  run["installed_boot"],a["A"]["boot_reply"].split()[-1]]:
        b=copy.deepcopy(a)
        raw_reply=b["B"]["boot_reply"]
        b["B"]["boot_reply"]=raw_reply.replace(raw_reply.split()[-1],token)
        trial("startup_uart",json.dumps(b).encode(),"SD boot identity or replay")
    del a["B"]
    trial("startup_uart",json.dumps(a).encode(),"SD UART cycle coverage")
    trial("ble_events",b"t_us,cycle,automatic\n1000000,A,1\n4998980,C,1\n","missing BLE cycle")
    trial("ble_events",b"t_us,cycle,automatic\n1000000,A,1\n8000000,B,1\n","late or unsupported BLE")
    old=run["artifacts"].pop("postflash")
    try:
        cli(False,"evidence scope")
        print("REFUSED missing postflash artifact")
    finally:
        run["artifacts"]["postflash"]=old
    old=run["artifacts"].pop("gap_proof")
    try:
        cli(False,"evidence scope")
        print("REFUSED missing gap archive")
    finally:
        run["artifacts"]["gap_proof"]=old
    with zipfile.ZipFile(folder/"gap_proof") as z:
        parts={k:z.read(k) for k in z.namelist()}
    def altered(why,changes):
        tmp=io.BytesIO()
        with zipfile.ZipFile(tmp,"w") as z:
            for name,item in dict(parts,**changes).items():
                if item is not None:
                    z.writestr(name,item)
        trial("gap_proof",tmp.getvalue(),why)
    w=json.loads(parts["scope.json"])
    bound=w["outages"][0]
    for change,reason in [
        (dict(acquisition_id="0"*32),"gap acquisition"),
        (dict(clock="unrelated"),"gap acquisition"),
        (dict(edge_us=False),"gap scope fields"),
        (dict(alignment_error_us=0),"gap scope fields"),
        (dict(outages=[]),"gap scope fields"),
        (dict(outages=[dict(bound,before="B")]),"gap cycle order"),
        (dict(outages=[dict(bound,utc_start=bound["utc_start"]-1000000)]),"outside verified gap"),
        (dict(outages=[dict(bound,utc_end=bound["utc_end"]-100000)]),"guarded F1 recovery"),
        (dict(zero_utc_us=w["zero_utc_us"]-10000),"GPS and scope clock disagreement")]:
        altered(reason,{"scope.json":json.dumps(dict(w,**change))})
    segment=next(k for k in parts if k.endswith(".GR1"))
    altered("gap archive members",{"trip.json":None})
    altered("gap archive format",{"../other":b"test"})
    altered("fresh decode or clock join",{segment:parts[segment][:-1]})
    # Regenerate the trip digests after changing a valid GB1 field and CRC.
    # The fresh join alone would accept these bytes. The bus must disagree.
    import struct,zlib
    changed=bytearray(parts[segment])
    changed[35]=3
    changed[60:64]=struct.pack("<I",zlib.crc32(changed[32:60]))
    trip=json.loads(parts["trip.json"])
    for session in trip["sessions"]:
        if session["folder"].endswith(segment[:8]):
            session["sha256"]=[hashlib.sha256(changed).hexdigest()]
    altered("does not match first SD bus bytes",{segment:changed,"trip.json":json.dumps(trip)})
    # Perturb valid chains, then independently recompute trip hashes and the
    # outer A01 receipt so failures must be attributed to the local timestamps.
    def with_records(*events,delay=0):
        plan=json.loads(parts["trip.json"])
        blobs={}
        for i,t in events:
            name=plan["sessions"][i]["folder"].split("-")[1]+".GR1"
            b=parts[name]
            seq=struct.unpack_from("<I",b,len(b)-28)[0]+1
            frame=struct.pack("<3sBIQIII",b"GC1",1,seq,t,64,0,0)
            blobs[name]=b+frame+struct.pack("<I",zlib.crc32(b[-4:]+frame))
        if delay:
            # Slide only the GNSS sequence on B. Preserve the first SD bytes,
            # PPS count, phase, and duration. Keep all UTC calendar data valid.
            name=plan["sessions"][1]["folder"].split("-")[1]+".GR1"
            b=bytearray(parts[name])
            seen=False
            for pos in range(96,len(b),32):
                if b[pos:pos+3]==b"GP1":
                    seen=True
                if not seen:
                    continue
                t=struct.unpack_from("<Q",b,pos+8)[0]
                struct.pack_into("<Q",b,pos+8,t+delay)
                if b[pos:pos+3] in (b"GT2",b"GZ1"):
                    ms=struct.unpack_from("<I",b,pos+20)[0]
                    assert ms+delay//1000<86400000
                    struct.pack_into("<I",b,pos+20,ms+delay//1000)
                struct.pack_into("<I",b,pos+28,zlib.crc32(b[pos-4:pos+28]))
            blobs[name]=b
        for row in plan["sessions"]:
            name=row["folder"].split("-")[1]+".GR1"
            if name in blobs:
                row["sha256"]=[hashlib.sha256(blobs[name]).hexdigest()]
        return dict(blobs,**{"trip.json":json.dumps(plan)})

    def seal(changes,reason=None):
        from pathlib import Path
        import tempfile
        import subprocess
        import sys
        handler=Path(__file__).resolve().parents[1]/"operator/gap_archive.py"
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            card=root/"card"
            card.mkdir()
            for name,value in dict(parts,**changes).items():
                target=(root if name.endswith(".json") else card)/name
                target.write_bytes(value.encode() if isinstance(value,str) else value)
            output=root/"gap_proof"
            cmd=[sys.executable,"-B",handler,card,root/"trip.json",root/"scope.json",output]
            job=subprocess.run(cmd,text=True,capture_output=True,timeout=30)
            if reason:
                assert job.returncode==1 and job.stderr.strip()=="REJECT "+reason and not output.exists(),job
                print("REFUSED archive CLI",reason)
                return
            assert job.returncode==0,job
            result=json.loads(job.stdout)
            archive=output.read_bytes()
            assert not result["automatic_release"] and result["sha256"]==hashlib.sha256(archive).hexdigest()
            with zipfile.ZipFile(output) as z:
                assert set(z.namelist())==set(parts) and z.testzip() is None
            return archive

    def accepted(changes,label):
        archive=seal(changes)
        path=folder/"gap_proof"
        original=path.read_bytes()
        try:
            path.write_bytes(archive)
            run["artifacts"]["gap_proof"]["sha256"]=hashlib.sha256(path.read_bytes()).hexdigest()
            result=cli(True,"MANUAL REVIEW REQUIRED")
            assert not result["automatic_release"]
            print("REVIEW ONLY",label)
        finally:
            path.write_bytes(original)
            run["artifacts"]["gap_proof"]["sha256"]=hashlib.sha256(original).hexdigest()
            reviews(folder,run)

    def bounded(reason,changes):
        if reason in ("prior boot records overlap outage or reset",
                      "session exceeds powered reset window","outage too late for restored boot"):
            seal(changes,reason)
        altered(reason,changes)
        assert errors[-1]==reason,(errors[-1],reason)
    reset="prior boot records overlap outage or reset"
    exceeded="session exceeds powered reset window"
    bounded(reset,with_records((0,3155000)))
    bounded(exceeded,with_records((1,60000000)))
    bounded(reset,with_records((0,3155000),(1,60000000)))
    # The simulated acquisitions are 40 s and epoch B is 4.056 s in that
    # interval. Tick, alignment and accumulated drift must all be included.
    wb=w["windows"]["B"]
    assert wb["mapping"]["epoch_us"]==3396000
    assert w["windows"]["A"]["mapping"]["epoch_us"]==191000
    from decimal import Decimal
    latest=int((Decimal(wb["powered_through_us"]-wb["mapping"]["epoch_us"])
                -Decimal(str(wb["edge_error_us"]))-Decimal("3.501"))/Decimal("1.0000005"))
    accepted(with_records((1,latest)),"last guarded B record")
    bounded(exceeded,with_records((1,latest+1)))
    accepted(with_records(delay=8000000),"delayed GNSS lock with timely SD and BLE")
    late=copy.deepcopy(w)
    late["outages"][0].update(utc_start=w["zero_utc_us"]+3396000+6700000,
                              utc_end=w["zero_utc_us"]+3396000+7200000)
    bounded("outage too late for restored boot",
            dict(with_records(delay=8000000),**{"scope.json":json.dumps(late)}))
    for change,reason in (
            (dict(reset_release_us=3396000),"boot before guarded reset release"),
            (dict(reset_release_us=3394999),"gap UART or reset alignment"),
            (dict(powered_through_us=40000000),"gap window outside powered acquisition"),
            (dict(boot="0"*16),"gap window identity"),
            (dict(mapping=dict(wb["mapping"],rate_error_ppm=251)),"gap clock drift or alignment"),
            (dict(mapping=dict(wb["mapping"],ppm=200)),"gap UART or reset alignment"),
            (dict(edge_error_us=1),"gap UART or reset alignment")):
        changed=copy.deepcopy(w)
        changed["windows"]["B"].update(change)
        bounded(reason,{"scope.json":json.dumps(changed)})
    changed=copy.deepcopy(w)
    changed["windows"]["A"]["mapping"]["epoch_us"]+=375
    changed["windows"]["B"]["mapping"]["epoch_us"]-=375
    bounded("no shared UTC alignment",{"scope.json":json.dumps(changed)})
    bounded("missing powered reset windows",{"scope.json":json.dumps({k:v for k,v in w.items() if k!="windows"})})
    native_faults(folder,run,trial,cli)
    prewrite_cases(folder,trial)
    ok=cli(True,"MANUAL REVIEW REQUIRED")
    print("PASS representative blank -> two targets -> station -> A01 -> installed phase,",
          len(errors)+2,"refusals, automatic release",ok["automatic_release"])


def routine_cases(unit, changed):
    prewrite_cases(unit,changed)
    start=json.loads((unit/"startup").read_bytes())
    from sd_start import functional
    from sd_test import close
    record=json.loads((unit/"unit.json").read_bytes())
    packet=start["uart"]
    # Run the same socket checks on a later routine unit and require
    # rejection by the actual archive reader, not just the helper.
    row=packet["bus"]["socket"][0]
    for key,value,why in [
            ("link_tx_edges",624,"identification frames"),
            ("link_rx_edges",689,"identification frames"),
            ("link_tx_edges",10**12,"identification capacity"),
            ("link_rx_edges",10**12,"identification capacity"),
            ("cmd_us",start["attempt"]["mount"]-20,"identification order"),
            ("id_last_us",start["attempt"]["mount"]-19,"identification order"),
            ("if_cond_us",row["idle_end_us"]+19015,"idle interval")]:
        candidate=copy.deepcopy(start)
        socket=candidate["uart"]["bus"]["socket"][0]
        (socket["link"] if key.startswith("link_") else socket)[key]=value
        changed("startup",json.dumps(candidate).encode(),"SD J801 "+why)
    candidate=copy.deepcopy(start)
    candidate["uart"]["bus"]["socket"][0]["if_cond_us"]=row["idle_end_us"]+19016
    functional(record,candidate)
    print("PASS 7 routine identification refusals and tick neighbor")
    wire=(len(packet["commands"][0])+len(packet["boot_reply"]))*10000000
    first=start["sync_us"]+(wire+115229)//115230-2*start["edge_error_us"]
    functional(record,dict(start,uart=dict(packet,opening_end_us=first)))
    for t in (packet["mapping"]["epoch_us"],start["sync_us"]+2*start["edge_error_us"],first-1):
        changed("startup",json.dumps(dict(start,uart=dict(packet,opening_end_us=t))).encode(),
                "SD opening before recovery")
    # A queue can drain between its sample and the later written
    # count. But 499 generated, three offline and one already synced
    # cannot leave 496 queued in this acquisition.
    for pending in (495,496):
        b=dict(packet,stats_reply=packet["stats_reply"].replace("pending=0","pending="+str(pending)))
        close(b)
        if pending==495:
            functional(record,dict(start,uart=b))
        else:
            changed("startup",json.dumps(dict(start,uart=b)).encode(),"SD pending above admitted")
    print("PASS 4 routine recovery and pending count refusals with limiting neighbors")
    for patch,why in [
        (dict(synced=False),"routine BLE or sync deadline"),
        (dict(ble_automatic=False),"routine BLE or sync deadline"),
        (dict(ble_us=5000981),"routine BLE or sync deadline"),
        (dict(ble_boot="0"*16),"routine BLE or sync deadline"),
        (dict(ble_clock="other"),"routine BLE or sync deadline"),
        (dict(sync_us=5000981),"startup or automatic sync"),
        (dict(automatic=False),"startup or automatic sync")]:
        changed("startup",json.dumps(dict(start,**patch)).encode(),why)
    status=json.loads((unit/"postflash").read_bytes())
    bad_usb(status,changed,"routine")
    for patch,why in [
            (dict(observations={}),"missing postflash observation"),
            (dict(sd_off=dict(functional=dict(max_V=.291,error_V=.01))),"SD residual before enable"),
            (dict(checks=dict(status["checks"],sd_no_backfeed=False)),"missing postflash setup"),
            (dict(checks=dict(status["checks"],rails_ready=False)),"missing postflash setup"),
            (dict(finished_utc=start["captured_utc"]),"premature receipt"),
            (dict(power_on_utc=start["captured_utc"][:10]+"T10:23:00Z"),"functional boot chronology")]:
        changed("postflash",json.dumps(dict(status,**patch)).encode(),why)
    print("PASS 13 routine BLE, failed or late sync, receipt, rail and setup refusals")


def prewrite_cases(folder, test):
    # Recompute outer archives and reviews to exercise the inner control.
    with zipfile.ZipFile(folder/"provision") as z:
        members={n:z.read(n) for n in z.namelist()}
    count=0
    def alter(why, name, contents):
        nonlocal count
        out=io.BytesIO()
        with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
            for key,value in members.items():
                data=contents if name==key else value
                if data is not None:
                    z.writestr(key,json.dumps(data) if isinstance(data,dict) else data)
        test("provision",out.getvalue(),why)
        count+=1

    j=json.loads(members["journal.json"])
    for k,other in (("logger","display"),("display","logger")):
        p=k+"-preflight.json"
        c=k+"-claim.json"
        i=k+"-initial.bin"
        alter("missing or ambiguous readback",p,None)
        alter("missing or ambiguous readback",c,None)
        alter("missing or ambiguous readback",i,None)
        alter("full dump length",i,members[i][1:])
        alter("full dump length",i,b"\x00"+members[i][2:])
        alter("full dump length",i,members[i]+b"\xff")
        alter("full dump length",i,members[other+"-initial.bin"])
        alter("nonblank flash",i,members[i][:-1]+b"\x7f")
        alter("stale or swapped preflight",p,members[other+"-preflight.json"])
        alter("write claim mismatch",c,members[other+"-claim.json"])
        stale=json.loads(members[p])
        stale["request"]["roster"]["acquisition_id"]="0"*32
        alter("stale or swapped preflight",p,stale)
        bad=json.loads(members[p])
        bad["capture"]["initial_sha256"]="0"*64
        alter("capture identity or dump mismatch",p,bad)
        bad=json.loads(members[p])
        bad["checked_utc"]=j["targets"][k]["write_utc"]
        alter("sequence clock",p,bad)
        bad=copy.deepcopy(j)
        bad["targets"][k]["claim_sha256"]="f"*64
        alter("write not bound to claim","journal.json",bad)
    alter("I04/I05 binding","journal.json",{k:v for k,v in j.items() if k!="logger_power_removed_utc"})
    for at in (j["targets"]["logger"]["released_utc"],j["targets"]["display"]["first_read_utc"],j["power_removed_utc"]):
        alter("sequence clock","journal.json",dict(j,logger_power_removed_utc=at))
    alter("sequence clock","journal.json",dict(j,power_removed_utc=j["targets"]["display"]["released_utc"]))
    alter("premature receipt","journal.json",dict(j,power_removed_utc=json.loads((folder/"station").read_bytes())["started_utc"]))
    # Same nine members, a different envelope and regenerated outer hashes.
    redo=io.BytesIO((folder/"provision").read_bytes())
    with zipfile.ZipFile(redo,"a") as z:
        z.comment=b"unregistered"
    test("provision",redo.getvalue(),"unregistered provision archive")
    print("PASS",count+1,"prewrite, raw, station custody and shutdown refusals")

def native_faults(folder,run,trial,cli):
    """Deliver each fresh capture to the actual first-article inspector."""
    import csv
    count=0
    def table(name,reason,at,*,accept=False,**changes):
        nonlocal count
        raw=list(csv.DictReader((folder/name).read_text().splitlines()))
        out=io.StringIO()
        writer=csv.DictWriter(out,[*raw[0],*(k for k in changes if k not in raw[0])],lineterminator="\n")
        writer.writeheader()
        hits=0
        for r in raw:
            if at(r):
                hits+=1
                r.update(changes)
            writer.writerow(r)
        assert hits>0
        trial(name,out.getvalue().encode(),reason,accept=accept)
        count+=int(not accept)
    for key,val in (("factory_qty","365"),("factory_qty","366"),("factory_qty","376"),
                    ("parts","1"*64),("stencil","d"*64),("reference_sha","a"*64),("design_sha256","a"*64)):
        cfg=json.loads((folder/"configuration").read_text())
        trial("configuration",json.dumps(dict(cfg,**{key:val})).encode(),"qualified configuration mismatch")
        count+=1
    # An attacker changing both manifest *and* configuration must not be able
    # to re-authorize a stale board while carrying forward signed row IDs.
    for key,val in (("factory_qty","365"),("factory_qty","366"),("factory_qty","376"),("design_sha256","c"*64),("reference_sha","c"*64)):
        old=run[key]
        cfg=json.loads((folder/"configuration").read_text())
        run[key]=val
        try:
            trial("configuration",json.dumps(dict(cfg,**{key:val})).encode(),"stale native "+key)
            count+=1
        finally:
            run[key]=old
            reviews(folder,run)
    def late(r):
        return r["cycle"]=="B" and int(r["t_us"])==4090000
    for reason,change in [("source rail overshoot",dict(source_peak_V="3.459001")),
                          ("lost rail readiness",dict(source_dc_V="3.280999")),
                          ("lost rail readiness",dict(u202_min_V="3.11705")),
                          ("lost rail readiness",dict(return_mV="-4.000001")),
                          ("lost rail readiness",dict(ripple_mV="29.000001")),
                          ("invalid rail measurement",dict(rail_u_mV="0")),
                          ("obsolete reservoir channels",dict(total_mA="3.4"))]:
        table("reset_and_rail",reason,late,**change)
    table("reset_and_rail","SD discharge before enable",
          lambda r:r["sd"]=="1",sd_pre_enable_upper_V=".300001")
    for key,val,why in (("switch_media_upper_mA","180.0001","socket media peak"),
                        ("switch_total_upper_mA","930.0001","inclusive switch peak"),
                        ("switch_total_upper_mA","930","unreconciled u121_total_peak_A")):
        table("reset_and_rail",why,lambda r:r["sd"]=="1",**{key:val})
    table("reset_and_rail","SD I/O backfeed",late,sd_io_backfeed="1")
    table("power_cuts","SD backfeed",lambda r:r["phase"]=="sync" and r["t_us"]=="4400",sd_io_backfeed="1")
    table("power_cuts","SD rebound",lambda r:r["phase"]=="sync" and r["t_us"]=="150500",sd_max_V=".290001")
    table("power_cuts","SD discharge before return",lambda r:r["phase"]=="loss",sd_max_V="1.8")
    # A short invalid prehistory cannot establish a complete dwell.
    table("reset_and_rail","missing guarded rail dwell",
          lambda r:r["cycle"]=="A" and int(r["t_us"])<171000,u202_min_V="3")
    for i,k in enumerate("PAST"):
        for bound,x in (("lower","4.9004999"),("upper","5.0995001")):
            table("power_peaks","5V service "+k,lambda r:r["phase"]=="retry",**{"v5"+k+"_"+bound+"_V":x})
    for why,change in (("EN relative maximum",dict(en_over_vin_upper_V=".300001")),
                       ("U202 traffic margin",dict(u202_lower_V="3.11605")),
                       ("obsolete reservoir channels",dict(charge_upper_mA=".1"))):
        table("power_peaks",why,lambda r:r["phase"]=="write",**change)
    for why,change in (("shutdown EN limit",dict(en_over_vin_upper_V=".300001")),
                       ("shutdown reset or traffic",dict(sd_active="1")),
                       ("shutdown trace gap",dict(t_us="4102")),
                       ("rail rebound",dict(source_max_V=".290001")),
                       ("rail rebound",dict(bus_max_V=".290001")),
                       ("shutdown terminal event",dict(restore_next="1"))):
        table("power_cuts",why,lambda r:r["phase"]=="sync" and r["t_us"]=="4400",**change)
    # Transfer to the next EN edge is independent of the rail at
    # vehicle-input restoration. Test every power-cut phase, including
    # the last, so accepting a single representative phase cannot pass.
    for phase in ("mount","write","sync","rollover","ble","loss"):
        table("power_cuts","restart prebias",
              lambda r:r["phase"]==phase and r["restore_next"]=="1",
              en_prebias_max_V="0.090001",en_prebias_error_V=".010")
    for why,change in (("missing restart prebias",dict(en_prebias_max_V="")),
                       ("missing restart prebias",dict(en_prebias_error_V="")),
                       ("restart prebias",dict(en_prebias_error_V=0)),
                       ("restart prebias",dict(en_prebias_max_V="-.001")),
                       ("restart prebias",dict(en_prebias_max_V=".1",en_prebias_error_V=".0000001"))):
        table("power_cuts",why,lambda r:r["phase"]=="write" and r["restore_next"]=="1",**change)
    table("power_cuts","premature restart prebias",
          lambda r:r["phase"]=="ble" and r["t_us"]=="4400",en_prebias_max_V=".070")
    # Preserve the measured early low sample, but omit the remainder
    # of the 140 ms observation. All six traces must still be complete.
    rows=list(csv.DictReader((folder/"power_cuts").read_text().splitlines()))
    short=io.StringIO()
    w=csv.DictWriter(short,list(rows[0]),lineterminator="\n")
    w.writeheader()
    for r in rows:
        if r["phase"]=="sync":
            if r["restore_next"]=="1":
                r["t_us"]="85500"
            elif int(r["t_us"])>=85500:
                continue
        w.writerow(r)
    trial("power_cuts",short.getvalue().encode(),"incomplete SD coverage")
    count+=1
    cut=lambda r:r["phase"]=="write" and r["t_us"]=="0"
    table("power_cuts","U1402 reset GPIO permission",cut,raw_return_ns="200000000",
          charger_live_ns="200000250",charger_steady_ns="201450250")
    table("power_cuts","U1402 enable before withdrawal",cut,
          en_hi_ns="100",en_lo_ns="100",legacy_core_to_en_ns="45")
    table("power_cuts","U1402 RUN orphan sensor",cut,orphan_en_ns="100")
    # Exercise the actual artifact reader. The raw bytes below belong
    # exclusively to the synthetic station created for this process.
    import os
    from pathlib import Path
    from rails import CUTS
    vault=Path(os.environ['GR86_A08_RAW'])
    assert vault.name.startswith("synthetic-scope-")
    initial={r["phase"]:r["interlock_index"] for r in csv.DictReader(
        (folder/"power_cuts").read_text().splitlines()) if r["t_us"]=="0"}
    for phase in CUTS:
        table("power_cuts","interlock index identity",
              lambda r:r["phase"]==phase and r["t_us"]=="0",interlock_index="")
    def first(r):
        return r["phase"]=="mount" and r["t_us"]=="0"
    table("power_cuts","interlock misplaced acquisition",
          lambda r:r["phase"]=="sync" and r["t_us"]=="100",interlock_index=initial["mount"])
    table("power_cuts","interlock unit or acquisition",first,interlock_index=initial["loss"])
    index=json.loads((vault/(initial["mount"]+".json")).read_bytes())
    for why,change in (("isolation deadline",dict(bus_open_ns=1291)),
                       ("nonpositive rail slack",dict(valid_to_ns=1302)),
                       ("short clock tail",dict(through_ns=11301)),
                       ("late socket clock",dict(socket_extra=1)),
                       ("late socket clock",dict(socket_unresolved=1)),
                       ("clock handoff interval",dict(host_turn=-1)),
                       ("SD link impossible transfer count",dict(link_rx_edges=10**12)),
                       ("clock clamp timing",dict(clock_sel_ns=1221)),
                       ("clock select and VIL",dict(vil_margin_uv=12499)),
                       ("clock terminal levels",dict(clk_over_uv=280001)),
                       ("clock drive",dict(slew_mv_ns=2991)),
                       ("clock drive",dict(clk_peak_ua=39501)),
                       ("switch idle before arm",dict(switch_idle_ns=-160000000)),
                       ("switch extinction",dict(core75_ns=288)),
                       ("switch extinction",dict(switch_idle_ns=25098)),
                       ("switch extinction",dict(switch_err_ns=0)),
                       ("switch residual",dict(switch_peak_ua=96)),
                       ("switch residual",dict(switch_err_ua=0)),
                       ("switch residual",dict(switch_through_ns=140000597)),
                       ("switch residual",dict(switch_unresolved=1)),
                       ("clock socket capacitance",dict(base_pf=34475901)),
                       ("clock socket capacitance",dict(c812_pf=155901)),
                       ("clock socket capacitance",dict(c806_pf=155901)),
                       ("clock leakage split",dict(legacy_feed_na=10901)),
                       ("clock leakage split",dict(selector_feed_na=1901)),
                       ("clock switch leakage",dict(clock_load_na=49901)),
                       ("clock switch leakage",dict(clock_leak_na=12901)),
                       ("partial-power clamp",dict(off_clk_uv=290001)),
                       ("partial-power clamp",dict(off_until_ns=140000591)),
                       ("R809 discharge load",dict(r809_mohm=1063026)),
                       ("trigger uncertainty",dict(trigger_err_uv=901)),
                       ("disable levels",dict(on_max_uv=340001)),
                       ("logic dwell",dict(logic_valid_ns=-169999999)),
                       ("rail distortion",dict(pwm_late_uv=39801)),
                       ("comparator margins",dict(diff_b_uv=4901)),
                       ("reference capacitance",dict(ref_extra_ff=24901)),
                       ("reference pole",dict(tau_low_ns=3609)),
                       ("loaded input capacitance",dict(mon_ff=24951)),
                       ('SD link card timing', {'link_setup_ps': 5100}),
                       ('SD link host aperture', {'link_rx_hold_ps': 100}),
                       ('SD link response delay', {'link_tod_max_ps': 13900}),
                       ('SD link coverage', {'link_unresolved': 1}),
                       ('SD link clock', {'link_low_ps': 10100}),
                       ('SD link load', {'link_total_ff': 39801}),
                       ('SD link threshold', {'link_level_uv': 10000}),
                       ('SD link trace span', {'link_last_ns': 1300}),
                       ('SD link uncertainty', {'link_threshold_ps': 0}),
                       ('SD link period', {'link_period_max_ps': 100600}),
                       ("permission trace span",dict(permission_err_ps=0)),
                       ("permission levels",dict(permission_off_uv=440001)),
                       ("permission levels",dict(permission_active_uv=1359999)),
                       ("early permission withdrawal",dict(permission_offset_ps=833490)),
                       ("divider capacitance",dict(return_ff=1451))):
        doc=copy.deepcopy(index)
        doc["cases"][0]["events"][0].update(change)
        payload=json.dumps(doc,sort_keys=True).encode()
        stamp=hashlib.sha256(payload).hexdigest()
        with (vault/(stamp+".json")).open("xb") as f:f.write(payload)
        table("power_cuts","interlock "+why,first,interlock_index=stamp)
    for slot,why,change in (
            (1, 'inconsistent permission control', {'permission_offset_ps': -490}),
            (3, 'selector open overlaps sweep', {'permission_offset_ps': -105180}),
            (26, 'veto logic levels', {'gate_active_uv': 17999}),
            (27, 'veto PG and shunt', {'gate_pg_uv': 791000}),
            (28, 'forced gate origin', {'gate_slew_uv_us': 10000}),
            (28, 'veto MCU withdrawal', {'gate_low_ns': -5000000}),
            (28, 'veto latency', {'gate_set_ns': -160000000}),
            (28, 'clock rises while parked', {'gate_low_ns': 0,'host_rises': 1}),
            (26, 'veto worker rearm', {'gate_enable_ns': 182000000}),
            (27, 'veto worker sync', {'gate_sync_ns': 305020000}),
            (28, 'veto header timer', {'off_until_ns': 2100000000}),
            (28, 'veto recovery overlap', {'switch_through_ns': 2200000000}),
            (28, 'veto recovery overlap', {'off_until_ns': 2200000000}),
            (28, 'veto rail mismatch', {'logic_max_uv': 3140000}),
            (28, 'clock clamp timing', {'clock_open_ns': 125,'bus_open_ns': 125,'clock_vil_ns': 61}),
            (29, 'veto rail mismatch', {'gate_rail_delta_uv': 280001}),
            (30, 'veto capture aperture', {'gate_edge_ps': 2801}),
            (31, 'veto clear timing', {'gate_clear_ps': 39801}),
            (26, 'veto latency', {'gate_set_ns': 225}),
            (27, 'veto signal isolation', {'bus_open_ns': 775}),
            (28, 'veto mask or continuity', {'gate_rebound': 1}),
            (29, 'veto MCU withdrawal', {'gate_stub_uv': 290001}),
            (30, 'veto automatic recovery', {'gate_sync_ns': 4999990000}),
            (31, 'veto shunt current', {'gate_sink_peak_ua': 24701}),
            (26, 'veto shunt current', {'gate_sink_peak_ua': 19861}),
            (29, 'veto shunt current', {'gate_sink_dc_ua': 2561}),
            (30, 'veto PG and shunt', {'gate_shunt_uv': 350001}),
            (31, 'veto logic levels', {'gate_q_high_uv': 2009999}),
            (27, 'veto slew coverage', {'gate_slew_err_uv_us': 101}),
            (26, 'veto differential slew', {'slew_floor_uv_us': 2500,'trigger_err_uv':50}),
            (27, 'veto differential slew', {'slew_floor_uv_us': 5701}),
            (29, 'trigger uncertainty', {'trigger_err_uv':39}),
    ):
        doc=copy.deepcopy(index)
        doc["cases"][slot]["events"][0].update(change)
        payload=json.dumps(doc,sort_keys=True).encode()
        stamp=hashlib.sha256(payload).hexdigest()
        with (vault/(stamp+".json")).open("xb") as f:f.write(payload)
        # Rebind only prior synthetic slots. They must pass before the
        # targeted defect is evaluated. Never modify the production vault.
        restore={}
        try:
            for i,c in enumerate(doc["cases"][:slot]):
                side=vault/(c["raw_sha256"]+".owner.json")
                restore[side]=side.read_bytes()
                assert json.loads(restore[side])==dict(index=initial["mount"],slot=i)
                side.write_text(json.dumps(dict(index=stamp,slot=i)))
            table("power_cuts","interlock "+why,first,interlock_index=stamp)
        finally:
            for side,contents in restore.items():
                side.write_bytes(contents)
    raw=vault/(index["cases"][0]["raw_sha256"]+".scope")
    original=raw.read_bytes()
    assert b"SYNTHETIC NO INSTRUMENT" in original
    try:
        raw.write_bytes(original+b" ")
        table("power_cuts","interlock waveform digest",first,interlock_index=initial["mount"])
    finally:
        raw.write_bytes(original)
    table("power_cuts","late discharge",
          lambda r:r["phase"]=="rollover" and 3100<=int(r["t_us"])<4200,bus_max_V=".31")
    for reason,change in (
            ("R415 installed resistance",dict(r415_min_mohm=3029)),
            ("R415 installed resistance",dict(r415_max_mohm=3671)),
            ("R415 installed resistance",dict(r415_error_mohm=0)),
            ("C408 installed capacitance",dict(c408_min_nf=7899)),
            ("C408 installed capacitance",dict(c408_max_nf=34121)),
            ("C408 installed capacitance",dict(c408_error_nf=0)),
            ("C411 installed capacitance",dict(c411_min_nf=7899)),
            ("C411 installed capacitance",dict(c411_max_nf=34121)),
            ("C411 installed capacitance",dict(c411_error_nf=0)),
            ("GNSS reservoir paths",dict(c408_path_uohm=21999)),
            ("GNSS reservoir paths",dict(c411_path_uohm=21999)),
            ("GNSS reservoir paths",dict(c408_path_uohm=100001)),
            ("GNSS reservoir paths",dict(c411_path_uohm=160001)),
            ("GNSS reservoir paths",dict(gps_path_error_uohm=0)),
            ("GNSS delayed reset",dict(gps_epoch_error_ns=0)),
            ("GNSS delayed reset",dict(gps_raw_ns=200000999)),
            ("GNSS delayed reset",dict(gps_raw_ns=439999001)),
            ("GNSS gate order",dict(gps_first_ns=299999976)),
            ("GNSS gate order",dict(gps_pg_ns=299999986)),
            ("GNSS gate order",dict(gps_valid_ns=300000074)),
            ("GNSS gate excursion",dict(gps_hold_uv=290001)),
            ("GNSS gate excursion",dict(gps_peak_uv=2009999)),
            ("GNSS gate excursion",dict(gps_spikes=1)),
            ("GNSS gate loading",dict(gps_injection_na=2601)),
            ("GNSS gate loading",dict(gps_injection_na=2600)),
            ("GNSS gate loading",dict(gps_injection_na=2001)),
            ("GNSS passive shutdown",dict(gps_orphan_ns=19601)),
            ("GNSS passive shutdown",dict(gps_lift_uv=29001)),
            ("GNSS passive shutdown",dict(gps_orphan_error_ns=0)),
            ("GNSS gate loading",dict(gps_gate_load_ff=47201)),
            ("GNSS input pulse",dict(gps_input_uv=2709999)),
            ("GNSS input pulse",dict(gps_input_2000_uv=4609999)),
            ("GNSS input pulse",dict(gps_input_1500_uv=5690001)),
            ("GNSS input pulse",dict(gps_input_2000_uv=5690001)),
            ("GNSS input pulse",dict(gps_recover_ns=1950001)),
            ("GNSS 1.5 ms review hold",dict(gps_input_1500_uv=4609999)),
            ("GNSS 1.5 ms review hold",dict(gps_recover_ns=1450001)),
            ("GNSS short pulse capture",dict(gps_window_ns=2000199)),
            ("GNSS late tail coverage",dict(gps_excess_end_ns=1499901)),
            ("GNSS late tail coverage",dict(gps_excess_end_ns=0)),
            ("GNSS late tail coverage",dict(gps_window_ns=3500099)),
            ("GNSS recovery order",dict(gps_input_1500_uv=4900001)),
            ("GNSS output peak",dict(gps_peak_ua=480001)),
            ("GNSS output peak",dict(gps_100ns_ua=405001)),
            ("GNSS output peak",dict(gps_1us_ua=393001)),
            ("GNSS output peak",dict(gps_peak_error_ua=0)),
            ("GNSS total peak",dict(r128_peak_ua=915001)),
            ("GNSS total peak",dict(r415_error_ua=0)),
            ("GNSS total peak",dict(r415_peak_ua=942001)),
            ("GNSS output charge",dict(c409_start_nc=27221)),
            ("GNSS output charge",dict(c409_start_nc=5479)),
            ("R415 peak inconsistent",dict(r415_peak_ua=93000))):
        table("retained",reason,lambda r:float(r["end_s"])==-300,**change)
    for mode,seconds in (("first",2),("retained",300)):
        table(mode,"GNSS early charge",lambda r:float(r["start_s"])==-seconds,u405_en_max_V=".290001")
        table(mode,"GNSS startup interval",lambda r:float(r["start_s"])==.301-seconds,
              u405_en_min_V="2.009999")
        table(mode,"misplaced GPS gate capture",lambda r:float(r["start_s"])==-seconds,gps_spikes=1)
        table(mode,"GNSS disable timing",lambda r:float(r["end_s"])==-seconds,raw_edge_us="-10000")
        table(mode,"GNSS reset observation",lambda r:float(r["end_s"])==-seconds,raw_fell=0)
        table(mode,"inconsistent GPS reset",lambda r:float(r["start_s"])==0,raw_edge_us="1301")
    table("retained","GNSS late charge dip",lambda r:float(r["start_s"])==-299.698,
          u405_in_min_V="4.609999")
    for why,change in (("GNSS charge interval",dict(u405_in_min_V="4.609999")),
                       ("GNSS charge interval",dict(u405_out_min_V="3.429999")),
                       ("GNSS charge envelope",dict(u405_out_max_V="3.770001")),
                       ("voltage extrema",dict(backup_max_V="4.240001"))):
        table("retained",why,lambda r:-100<=float(r["start_s"])<-90,**change)
    table("retained","below 2.05 V",lambda r:float(r["end_s"])==1800.025,backup_min_V="2.0599999")
    for reason,change in (
        ("charger enable during outage",dict(u405_in_min_V=4.8,u405_in_max_V=5.0,u405_en_min_V=3.2,
                                        u405_en_max_V=3.3,u405_out_min_V=3.55,u405_out_max_V=3.65,r413_min_uA=0,r413_max_uA=2000)),
        ("GNSS charge envelope",dict(c407_max_V=.01)),
        ("inconsistent R412 drop",dict(c407_min_V=.001,c407_max_V=.01))):
        table("retained",reason,lambda r:float(r["start_s"])>=0,**change)
    for reason,change in (("charger input during outage",dict(u405_in_max_V=4.8)),
                          ("R413 recharge or unresolved current",dict(r413_max_uA="-0.199999")),
                          ("R413 reverse leakage",dict(r413_min_uA="-9.800001")),
                          ("R412 current envelope",dict(r412_drop_max_mV="15.3")),
                          ("GNSS current measurement",dict(r413_error_uA=0)),
                          ("GNSS current measurement",dict(r412_error_mV=0))):
        table("retained",reason,lambda r:901<=float(r["start_s"])<902,**change)
    table("retained","R413 recharge or unresolved current",
          lambda r:float(r["start_s"])==.025,r413_max_uA=".1")
    # Both a short cold run and the full retention run need independent
    # disabled-source proof. The guarded synthetic edge starts 0.1 us before
    # GPS_3V3, making the 0–10 and 20–25 ms bins straddle both limits.
    for mode in ("first","retained"):
        table(mode,"U405 residual source",lambda r:float(r["start_s"])==0,u405_source_max_uA=".200001")
        table(mode,"GNSS disabled sinks",lambda r:float(r["start_s"])==.01,other_sink_error_uA=".100001")
        table(mode,"R413 recharge or unresolved current",lambda r:float(r["start_s"])==.02,r413_max_uA="-.199999")
    for reason,change in (
            ("GNSS disable timing",dict(pg_edge_us="-10000")),
            ("GNSS disable timing",dict(en_edge_us="10000")),
            ("GNSS disable timing",dict(edge_error_us="0")),
            ("inconsistent GNSS characterization",dict(pg_edge_us=".1")),
            ("C409 installed capacitance",dict(c409_min_uF="1.549999")),
            ("C409 installed capacitance",dict(c409_max_uF="7.282001")),
            ("C409 installed capacitance",dict(c409_error_uF="0")),
            ("C409 ESR",dict(c409_esr_ohm=".190001")),
            ("C407 ESR",dict(c407_esr_ohm=".790001")),
            ("C406 installed capacitance",dict(c406_measured_max_nF="155.000001")),
            ("R413 installed resistance",dict(r413_error_ohm="9.000001")),
            ("R414 installed resistance",dict(r414_error_kohm="33.000001")),
            ("GNSS leakage measurement",dict(u405_source_error_uA="0")),
            ("GNSS leakage measurement",dict(other_sink_max_uA="-.001")),
            ("U405 residual source",dict(u405_source_max_uA=".200001",other_sink_max_uA="0"))):
        table("retained",reason,lambda r:float(r["start_s"])==1500.01,**change)
    table("retained","off-only GNSS channels",lambda r:float(r["end_s"])==0,u405_source_max_uA="1")
    # The old artificial −1 µA charger branch cannot supply R414 at
    # 3.4 V. Ten 10 ms bins can each fit the endpoint errors individually.
    table("retained","C409 charge consistency",lambda r:.03<=float(r["start_s"])<.13,
          r413_min_uA="-1",r413_max_uA="-1")
    table("retained","C409 charge consistency",lambda r:float(r["start_s"])==1500.01,
          r413_min_uA="-9.8",r413_max_uA="-9.8")
    # At 319.11 ohm, a 14.35995 mV guarded R412 drop spends the entire
    # allocation. An asserted zero falling slew still conflicts with a
    # 1.2235869199 V drop over 1800.025 s, even with both 10 mV endpoints.
    def isolated(r):
        return float(r["start_s"])>=0
    table("retained","C406 infeasible fall",isolated,c406_fall_upper_V_s="0",
          r412_drop_min_mV="14.25995",r412_drop_max_mV="14.25995")
    table("retained","C406 infeasible fall",lambda r:900<=float(r["start_s"])<950,
          c406_fall_upper_V_s=".00005")
    table("retained","C406 infeasible fall",isolated,c406_fall_upper_V_s=".000668650113")
    table("retained","C406 fall inside",isolated,accept=True,c406_fall_upper_V_s=".000668650114")
    # Independent current check at 156 nF, 0.010 V/s and 0.100 mV error.
    for drop,why,ok in (("14.2594521883","C406 current inside",True),
                        ("14.2594521884","C406 current equal",True),
                        ("14.2594521885","U401 current with C406",False)):
        table("retained",why,isolated,accept=ok,r412_drop_min_mV=drop,r412_drop_max_mV=drop)
    # Rebuild the two independent false passes with genuine staged receipts.
    for kind in ("current","step","sliding"):
        raw=list(csv.DictReader((folder/"retained").read_text().splitlines()))
        out=io.StringIO()
        writer=csv.DictWriter(out,raw[0].keys(),lineterminator="\n")
        writer.writeheader()
        for r in raw:
            if float(r["start_s"])>=0:
                if kind=="current":
                    r.update(r412_drop_min_mV="15.20",r412_drop_max_mV="15.20",r412_error_mV=".10")
                for edge,when in (("min","end_s"),("max","start_s")):
                    t=float(r[when])
                    if kind=="current":
                        r["backup_"+edge+"_V"]=float(r["c407_"+edge+"_V"])-.0152
                    else:
                        # The sliding case removes 45 mV in five 9 mV increments.
                        # Each individual bin and the end-to-end decay are plausible.
                        shift=(.2*t/1500 if t<=1500.01 else 0) if kind=="step" else (
                            .045*t/1500.01 if t<=1500.01 else .009*max(0,1505.01-t))
                        for name in ("c407","u405_out","backup"):
                            key=name+"_"+edge+"_V"
                            r[key]=float(r[key])+shift
            writer.writerow(r)
        trial("retained",out.getvalue().encode(),
              "R412 current envelope" if kind=="current" else "C407 excess decay")
        count+=1
    for why,change in [
            ("R412 calibration",dict(r412_error_ohm="10.890001")),
            ("R412 calibration",dict(r412_error_ohm="0")),
            ("inconsistent GNSS calibration",dict(r412_error_ohm="10")),
            ("U401 current with C406",dict(c406_fall_upper_V_s="40")),
            ("C406 discharge bound",dict(c406_upper_nF="155.999")),
            ("C406 discharge bound",dict(c406_fall_upper_V_s="-1"))]:
        table("retained",why,lambda r: float(r["start_s"])>=-301 if why=="R412 calibration" or "c406_upper_nF" in change
              else float(r["start_s"])==1500.01,**change)
    # Repeat the exact two one-field-set challenges, then independently
    # exercise interrupted retention, residual charge and fresh-injection gates.
    table("retained","inconsistent R413 drop",lambda r:float(r["start_s"])>=0,
          u405_in_min_V=4.8,u405_out_min_V=3.55,u405_out_max_V=3.65)
    table("retained","input still present",lambda r:100<=float(r["start_s"])<101,vin_max_V=.091)
    table("retained","C407 recharge",lambda r:801<=float(r["start_s"])<802,c407_max_V=3.25)
    table("retained","trace gap or excessive interval",lambda r:801<=float(r["start_s"])<802,start_s=801.0100001)
    table("retained","GPS store not empty",lambda r:float(r["start_s"])<-300,c407_max_V=.091)
    table("first","GPS store not empty",lambda r:float(r["start_s"])<-2,c407_max_V=.091)
    table("first","charger enable during outage",lambda r:float(r["start_s"])==.01,
          u405_en_min_V=3.2,u405_en_max_V=3.3)
    table("power_peaks","EN absolute minimum",lambda r:r["phase"]=="retry",en_lower_V="-.33652")
    table("power_peaks","powered EN outside recommendation",lambda r:r["phase"]=="write",en_lower_V="-.207")
    table("power_cuts","EN absolute minimum",lambda r:r["t_us"]=="4400",en_lower_V="-.300001")
    table("power_cuts","powered EN outside recommendation",lambda r:r["t_us"]=="0",en_over_vin_upper_V=".000001")
    table("power_cuts","late SD discharge",lambda r:int(r["t_us"])<=140000,sd_max_V="1")
    assert not cli(True,"MANUAL REVIEW REQUIRED")["automatic_release"]
    print("PASS",count,"native binding, 5V, rail dwell, shutdown and GNSS refusals")

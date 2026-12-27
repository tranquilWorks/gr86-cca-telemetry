"""Offline I04 -> I05 -> powered receipt checks, staged next to the sealed inspection tools."""
import csv
import datetime as dt
from decimal import Decimal
from functools import lru_cache
from hashlib import sha256
import io
import re
import zipfile

from strict_records import loads
from prewrite import DESIGN, proof
from utc_time import observed, end
from flash_check import PROFILES, check

TARGETS = ("logger", "display")
FUNCTIONS = "imu storage passive_can navigation phone screen pressure".split()
FLAGS = "rom_held security_authorized writable no_auto_reset verified_regions".split()
MOVED = "ble_events attempts branch_currents power_peaks probe_zero sd_activity startup_uart reset_and_rail".split()
LIMITS = dict(F1_A="1.80", F101_A=".800", F1101_A=".900", U121_A=".930", D101_V=".720")
BLANK = "isolated interlocks reset polarity rails ripple no_heat no_backfeed no_card no_BOX off".split()
LOADED = "off_connection ignition automatic media_loaded CAN BLE SD display independent_bus rails_ready sd_no_backfeed zero_before zero_after".split()


def read(path):
    return loads(path.read_bytes())


def match(meta, row, data, keys):
    check(all(data[k] == meta[k] for k in keys.split()) and data["acquisition_id"] == row["acquisition_id"],
          "unbound acquisition")


def number(value):
    check(type(value) in (int,float,str) and re.fullmatch(r"-?\d+(?:\.\d+)?",str(value)), "invalid reading")
    return Decimal(str(value))


def chain(day, after, marks, receipt):
    for stamp in marks:
        check(stamp[:10] == day and observed(stamp) >= after, "sequence clock order or UTC day")
        after = end(stamp)
    check(receipt >= after, "premature receipt")


def electrical(meta, row, data, earlier):
    match(meta,row,data,"lot serial")
    check(set(data)=={"lot","serial","acquisition_id","checks","upper","trace_id","off_utc"}
          and set(data["checks"])==set(BLANK) and all(x is True for x in data["checks"].values()),
          "blank interlocks or shutdown")
    check(set(data["upper"])==set(LIMITS) and all(0 <= number(data["upper"][k]) <= Decimal(v)
          for k,v in LIMITS.items()) and all(number(data["upper"][k])>0 for k in LIMITS if k!="F1101_A"),
          "blank branch limits")
    check(data["trace_id"].strip() and data["off_utc"][:10]==meta["utc_date"] and
          end(earlier["captured_utc"])<=observed(data["off_utc"]) and
          end(data["off_utc"])<=observed(row["captured_utc"]), "blank shutdown receipt")


@lru_cache(maxsize=6)
def unpack_verified(raw):
    """No extraction. Exact-size initial and pre-boot images available to independent review."""
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        expected={"journal.json",*(f"{k}-{t}.bin" for k in TARGETS for t in ("initial","readback"))}
        expected.update(f"{k}-{kind}.json" for k in TARGETS for kind in ("preflight","claim"))
        check(set(archive.namelist())==expected and len(archive.namelist())==9,"missing or ambiguous readback")
        check(all(archive.getinfo(n).file_size<=65536 for n in expected if n.endswith(".json")),"journal length")
        for k in TARGETS:
            n=PROFILES[k][1]<<20
            for moment in ("initial","readback"):
                name=f"{k}-{moment}.bin"
                check(archive.getinfo(name).file_size==n,"full dump length")
                data=archive.read(name)
                if moment=="initial":
                    check(data.count(255)==n,"nonblank flash, segregate and preserve")
                else:
                    # The full image pin is independently reconstructed by flash_check.validate.
                    check(sha256(data).hexdigest()==PROFILES[k][-1],"pre-boot readback mismatch")
        return archive.read("journal.json")


def provision(meta, before, row, path, station):
    try:
        check(path.stat().st_size<=54<<20,"provision file length")
        raw=path.read_bytes()
        data=loads(unpack_verified(raw))
    except (zipfile.BadZipFile, RuntimeError, EOFError, NotImplementedError) as exc:
        raise ValueError("invalid provision archive") from exc
    match(meta,row,data,"lot serial unit")
    check(data.get("design_sha256")==DESIGN and set(data)=={"design_sha256","lot","serial","unit","acquisition_id","after_i04","targets","power_removed_utc","i04_utc","logger_power_removed_utc"}
          and data["i04_utc"]==before["captured_utc"] and data["after_i04"]==before["acquisition_id"] and set(data["targets"])==set(TARGETS),"I04/I05 binding")
    stamps=[]
    macs=set()
    fields={"identity","capacity_MiB","mac","app_sha256","probe_id","first_read_utc","write_utc",
            "readback_utc","verified_utc","released_utc","checks","claim_sha256"}
    for k in TARGETS:
        a=data["targets"][k]
        label,mb,_,app,_,_=PROFILES[k]
        check(set(a)==fields and a["identity"]==label and type(a["capacity_MiB"]) is int and
              a["capacity_MiB"]==mb and a["app_sha256"]==app==meta[k+"_sha"],"wrong target, capacity or image")
        mac=a["mac"]
        check(re.fullmatch(r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}",mac) and int(mac.replace(":",""),16)
              and not (int(mac[:2],16)&1) and mac not in macs and (k!="logger" or mac==meta["unit"]),
              "target MAC")
        macs.add(mac)
        check(a["probe_id"].strip() and set(a["checks"])==set(FLAGS)
              and all(x is True for x in a["checks"].values()),"unapproved target state or ROM release")
        stamps.extend(a[j+"_utc"] for j in ("first_read","write","readback","verified","released"))
        if k=="logger":
            stamps.append(data["logger_power_removed_utc"])
    stamps.append(data["power_removed_utc"])
    chain(meta["utc_date"],end(before["captured_utc"]),stamps,observed(station["started_utc"]))
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        proof(z,data)
    check(station["open_after_shutdown"] is True and station["outputs_off"] is True
          and station["before_boot"]!=station["after_boot"] and station["version"]==5
          and station["unit"]==meta["unit"] and station["serial"]==meta["serial"]
          and station["equipment"]["firmware_sha256"]==meta["logger_sha"]
          and end(station["finished_utc"])<=observed(row["captured_utc"]), "I05 station shutdown or boot identity")
    from custody import registered
    registered(path.parent,data,raw)
    return data["targets"]["display"]["mac"]


def loaded(meta, before, row, data, boot_map, mac, *, routine=False):
    match(meta,row,data,"lot serial unit media harness")
    fields={"lot","serial","unit","media","harness","acquisition_id","after_i05","display_mac",
            "trigger_utc","power_on_utc","finished_utc","boots","checks","observations","sd_off"}
    check("usb_screen" in data,"USB screen required")
    fields.add("usb_screen")
    if not routine:fields.add("load_index")
    check(set(data)==fields and data["after_i05"]==before["acquisition_id"] and data["display_mac"]==mac
          and data["boots"]==boot_map and bool(boot_map) and len(set(boot_map.values()))==len(boot_map)
          and all(re.fullmatch("[0-9A-F]{16}",v) and int(v,16) for v in boot_map.values()), "postflash identity")
    check(set(data["checks"])==set(LOADED) and all(v is True for v in data["checks"].values()),
          "missing postflash setup or capture")
    check(set(data["sd_off"])==set(boot_map),"SD discharge coverage")
    for sample in data["sd_off"].values():
        check(set(sample)=={"max_V","error_V"} and number(sample["error_V"])>0 and
              0<=number(sample["max_V"])<=Decimal("0.30")-number(sample["error_V"]),
              "SD residual before enable")
    notes=data["observations"]
    check(set(notes)==set(FUNCTIONS) and all(isinstance(v,str) and v.strip()
          and not v.startswith("<") and v.strip().casefold() not in {"pass","fail","n/a","unknown","pending"}
          for v in notes.values()),"missing postflash observation")
    chain(meta["utc_date"],end(before["captured_utc"]),
          [data[k] for k in ("trigger_utc","power_on_utc","finished_utc")],observed(row["captured_utc"]))
    if routine:
        err,good,reset,ble,sync=map(number,(row[k] for k in ("edge_error_us","good_us","reset_n_us","ble_us","sync_us")))
        check(row["ble_automatic"] is True and row["synced"] is True and row["ble_boot"]==row["boot"] and
              row["ble_clock"]==row["clock"] and err>0 and max(good,reset)+2*err<ble
              and max(ble,sync)-good+2*err<=5000000, "routine BLE or sync deadline")


def regulator_start(packet):
    # Include the actual clock trigger if it precedes F1 on a slow ramp.
    d=packet.get("bus",{}).get("regulator")
    check(type(d) is dict and type(d.get("trace")) is dict,"missing regulator trace")
    return min(number(d["trace"]["first_ns"]),number(d["enable_lo_ns"]))/1000


def coverage(data, span_us):
    interval=observed(data["finished_utc"])-end(data["power_on_utc"])
    check(0 < span_us <= interval//dt.timedelta(microseconds=1), "capture exceeds powered interval")


def review_history(generations):
    """Bind the new measurements to signed row IDs. Carried rows retain exact original captures."""
    seen=set()
    nonces=set()
    for meta,rows,paths in reversed(generations):
        check(meta["owner_refs"]=="U401","U401 only under this review")
        idx={r["test_id"]:r for r in rows}
        a,b,c=(idx[k] for k in ("I04","I05","A01"))
        if a["result"]=="PASS":
            check(idx["I03"]["result"]=="PASS","I04 requires unpowered checks")
            electrical(meta,a,read(paths["blank_currents"]),idx["I03"])
        if b["result"]=="PASS":
            check(a["result"]=="PASS","I05 requires I04")
            station=read(paths["station"])
            mac=provision(meta,a,b,paths["provision"],station)
            # Recompute every credited I05, including full parents before
            # A07 and linked reacquisitions. Retain failed attempts untouched.
            from calibrate import audit
            audit(station,dt.date.fromisoformat(meta["utc_date"]))
        if c["result"]!="PASS":
            continue
        check(b["result"]=="PASS" and all(k in paths for k in MOVED),"postflash acquisitions")
        packets=read(paths["startup_uart"])
        boots={k:v["boot_reply"].split()[-1] for k,v in packets.items()}
        check(set(boots)==set(meta["cycle_ids"]) and len(boots)>=2, "missing cold or restored capture")
        proof=read(paths["postflash"])
        loaded(meta,b,c,proof,boots,mac)
        good,release,ending,ignition={},{},{},{}
        with paths["reset_and_rail"].open(encoding="utf-8-sig",newline="") as trace:
            for r in csv.DictReader(trace):
                cycle=r["cycle"]
                ending[cycle]=number(r["t_us"])
                if r["ignition"]=="1":
                    ignition.setdefault(cycle,ending[cycle])
                if r["reset_n"]=="1":
                    release.setdefault(cycle,ending[cycle])
                if r["input_good"]=="1":
                    good.setdefault(r["cycle"],number(r["t_us"]))
        check(list(good)==list(release)==list(ending)==meta["cycle_ids"],"gap F1 coverage")
        earliest=min([*good.values(),*ignition.values(),*(regulator_start(pkt) for pkt in packets.values())])
        latest=max([*ending.values(),*(number(pkt["closing_end_us"]) for pkt in packets.values())])
        coverage(proof,latest-earliest+2000*number(meta["measured_bounds"]["time_uncertainty_ms"]))
        check(set(boots.values()).isdisjoint({station["before_boot"],station["after_boot"],meta.get("installed_boot")}),
              "postflash station boot replay")
        challenges=[value.strip() for v in packets.values() for value in (v["commands"][0],v["close_command"])]
        reserved=[cmd for cmd,_ in station["commands"] if cmd.startswith("CAL BOOT ")]
        if "phase" in paths:
            phase=read(paths["phase"])
            reserved.extend(phase[k]["command"] for k in ("begin","finish") if k in phase)
        check(len(set(challenges))==len(challenges) and set(reserved).isdisjoint(challenges),"postflash nonce replay")
        if c["acquisition_id"] not in seen:
            check(seen.isdisjoint(boots.values()) and nonces.isdisjoint(challenges),"postflash history replay")
        historical=seen|set(boots.values())
        seen.update([c["acquisition_id"],*boots.values(),station["before_boot"],station["after_boot"],meta.get("installed_boot")])
        nonces.update(challenges+reserved)
        import fuse_sweep
        err=1000*number(meta["measured_bounds"]["time_uncertainty_ms"])
        spans={k:(min(good[k],ignition[k],regulator_start(packets[k]))-err,
                  max(ending[k],number(packets[k]["closing_end_us"]))+err)
               for k in boots}
        available=observed(proof["finished_utc"])-end(proof["power_on_utc"])
        fuse_sweep.verify(paths["postflash"].parent,meta,c["acquisition_id"],boots,
                          proof["load_index"],spans,available//dt.timedelta(microseconds=1))
        import vbus_screen
        vbus_screen.verify(paths["postflash"].parent,proof,available//dt.timedelta(microseconds=1))
        import gap_archive
        gap_archive.verify(paths["gap_proof"],meta,c,proof,packets,good,release,ending)
        if idx["A07"]["result"]=="PASS":
            import oil_capture
            supplemental=oil_capture.verify(paths["phase"].parent,meta,idx["A07"]["acquisition_id"],
                                            phase,station,historical,proof["load_index"])
            seen.update(supplemental)


def serial(folder, record, proof):
    cfg=record["configuration"]
    check(cfg["owner_refs"]=="U401","U401 only under this review")
    meta=dict(record,**{k:cfg[k] for k in ("logger_sha","display_sha","media","harness")})
    a,b,start=(read(folder/k) for k in ("I04","I05","startup"))
    electrical(meta,a,read(folder/"blank_currents"),read(folder/"I03"))
    mac=provision(meta,a,b,folder/"provision",read(folder/"station"))
    data=read(folder/"postflash")
    loaded(meta,b,start,data,{"functional":start["boot"]},mac,routine=True)
    check(end(data["power_on_utc"])<=observed(proof["begin"]["started_utc"])
          and end(proof["finish"]["finished_utc"])<=observed(data["finished_utc"]),"functional boot chronology")
    first=min(number(start["good_us"]),regulator_start(start["uart"]))
    coverage(data,max(number(start["uart"]["closing_end_us"]),number(start["sync_us"]),
                      number(start["ble_us"]))-first+2*number(start["edge_error_us"]))
    import vbus_screen
    span=observed(data["finished_utc"])-end(data["power_on_utc"])
    vbus_screen.verify(folder,data,span//dt.timedelta(microseconds=1))
    return mac

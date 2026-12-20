"""Disposable fixtures only. Never imported by an operator command."""
import datetime as dt
import json
import zipfile
import hashlib
from functools import lru_cache
from pathlib import Path
from flash_check import PROFILES, read_bundle, validate, ROOT
from sequence import BLANK, FLAGS, FUNCTIONS, LOADED, TARGETS
from utc_time import stamp, parse
from prewrite import roster, erased, encode, digest, ID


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
    doc=dict(ident(meta,row),unit=meta["unit"],after_i04=before["acquisition_id"],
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


def post(folder,meta,receipt,i05,boots):
    t=parse(receipt["captured_utc"])
    cfg=meta.get("configuration",meta)
    start=t-dt.timedelta(seconds=240 if "functional" in boots else 45)
    data=dict(ident(meta,receipt),unit=meta["unit"],media=cfg["media"],harness=cfg["harness"],
        after_i05=i05["acquisition_id"],boots=boots,display_mac=display_mac(meta),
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
    for k in ("blank_currents","provision","postflash"):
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
    start.update(ble_us=1300000,ble_automatic=True,ble_boot=start["boot"],ble_clock=start["clock"],synced=True)
    (folder/"startup").write_text(json.dumps(start))

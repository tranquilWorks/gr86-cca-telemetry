"""Offline one-use recording interlock. No hardware access, signatures or erase path."""
from functools import lru_cache
from hashlib import sha256
import datetime as dt
import json
import os
from pathlib import Path
import re
import secrets

from flash_check import PROFILES, check, ROOT, validate, read_bundle
from strict_records import loads
from utc_time import now, stamp, observed, end

KEYS = ("lot", "serial", "unit", "acquisition_id", "after_i04", "i04_utc")
ID = ("identity", "capacity_MiB", "mac", "app_sha256", "probe_id")
PRE = ("rom_held", "security_authorized", "writable", "no_auto_reset")
MAX_DUMP = dt.timedelta(minutes=30)
MAX_WRITE = dt.timedelta(seconds=60)


def encode(data):
    return (json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def digest(data):
    return sha256(encode(data)).hexdigest()


def raw_file(path, size=None):
    check(path.is_file() and not path.is_symlink() and path.stat().st_nlink==1, "missing or linked raw file")
    if size is None:
        check(path.stat().st_size<=65536, "oversize metadata")
    else:
        check(path.stat().st_size==size, "full dump length")
    content=path.read_bytes()
    check(size is None or len(content)==size, "changed dump")
    return content


def save(path, data):
    with path.open("xb") as output:
        output.write(encode(data))
        output.flush()
        os.fsync(output.fileno())
    check(raw_file(path)==encode(data), "record write failed")


@lru_cache(maxsize=2)
def erased(k):
    return sha256(b"\xff"*(PROFILES[k][1]<<20)).hexdigest()


def untouched(k, blob):
    check(len(blob)==PROFILES[k][1]<<20, "full dump length")
    check(blob.count(255)==len(blob), "nonblank flash, quarantine intact")
    return sha256(blob).hexdigest()


def roster(j, k):
    a=j["targets"][k]
    label,mb,_,app,bootloader,image=PROFILES[k]
    check(all(isinstance(j.get(f),str) and j[f].strip() for f in KEYS)
          and j["acquisition_id"]!=j["after_i04"], "missing receipt or identity")
    check(type(a["capacity_MiB"]) is int and (a["identity"], a["capacity_MiB"],a["app_sha256"])==(label,mb,app),
          "wrong target, capacity or image")
    mac=a["mac"]
    check(re.fullmatch(r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}",mac) and int(mac.replace(":",""),16)
          and not (int(mac[:2],16)&1) and ((mac==j["unit"])==(k=="logger")), "target MAC")
    check(a["probe_id"].strip() and all(a["checks"].get(key) is True for key in PRE), "unsafe prewrite state")
    data={f:j[f] for f in KEYS}
    data.update({f:a[f] for f in ID})
    data.update(target=k, bootloader=bootloader, expected_readback=image,
                preceding_off=j["logger_power_removed_utc"] if k=="display" else None)
    if k=="display":
        data["logger_claim"]=j["targets"]["logger"]["claim_sha256"]
    return data


def ordered(start, *marks):
    for at in marks:
        check(start[:10]==at[:10] and end(start)<=observed(at), "sequence clock order or UTC day")
        start=at


def verify(j,k,gate,claim=None,complete=True):
    a=j["targets"][k]
    req=gate["request"]
    capture=gate["capture"]
    check(set(gate)=={"request","capture","checked_utc","initial_sha256"} and
          set(req)=={"roster","nonce","opened_utc"} and req["roster"]==roster(j,k)
          and digest(req["roster"])==digest(roster(j,k)) and
          re.fullmatch("[0-9a-f]{64}",req["nonce"]) and gate["initial_sha256"]==erased(k),
          "stale or swapped preflight")
    check(digest(capture)==digest(dict(target=k,nonce=req["nonce"],first_read_utc=a["first_read_utc"],
          initial_sha256=erased(k),rom_held=True,**{f:a[f] for f in ID})), "capture identity or dump mismatch")
    first=j["logger_power_removed_utc"] if k=="display" else j["i04_utc"]
    ordered(first,req["opened_utc"],a["first_read_utc"],gate["checked_utc"])
    check(end(gate["checked_utc"])-observed(req["opened_utc"])<=MAX_DUMP,"stale first read")
    if claim is None:
        check(not complete,"missing write claim")
        return
    if complete:
        ordered(gate["checked_utc"],a["write_utc"])
    check(set(claim)=={"preflight_sha256","target","mac","probe_id","claimed_utc","nonce"} and
          claim["preflight_sha256"]==digest(gate) and claim["target"]==k and
          claim["mac"]==a["mac"] and claim["probe_id"]==a["probe_id"] and
          re.fullmatch("[0-9a-f]{64}",claim["nonce"]) and claim["nonce"]!=req["nonce"], "write claim mismatch")
    ordered(gate["checked_utc"],claim["claimed_utc"])
    last=claim["claimed_utc"]
    if complete:
        check(a.get("claim_sha256")==digest(claim), "write not bound to claim")
        ordered(last,a["write_utc"],a["readback_utc"],a["verified_utc"],a["released_utc"])
        last=a["write_utc"]
    check(end(last)-observed(gate["checked_utc"])<=MAX_WRITE,"stale prewrite gate")


def proof(z,j):
    nonces=set()
    for k in ("logger","display"):
        g,c=(loads(z.read(k+"-"+suffix+".json")) for suffix in ("preflight","claim"))
        verify(j,k,g,c)
        nonces.update((g["request"]["nonce"],c["nonce"]))
    check(len(nonces)==4,"session nonce reuse")
    ordered(j["targets"]["logger"]["released_utc"],j["logger_power_removed_utc"],
            j["targets"]["display"]["first_read_utc"])
    ordered(j["targets"]["display"]["released_utc"],j["power_removed_utc"])


def available(folder):
    """One rejected dump stops both targets for this acquisition, even if later replaced."""
    check(folder.is_dir() and not folder.is_symlink() and
          not folder.resolve().is_relative_to(Path(__file__).resolve().parents[4]),"external records only")
    check(not any(folder.glob("*-quarantine.*")),"quarantined acquisition, preserve and segregate both targets")


def initial(folder,k,j):
    """Do not overwrite the capture or permit a retry on a different dump."""
    raw=raw_file(folder/(k+"-initial.bin"),PROFILES[k][1]<<20)
    if raw.count(255)!=len(raw):
        # Exclusive write before any further action. Even an incomplete
        # preservation attempt blocks future commands on this acquisition.
        snapshot=folder/(k+"-quarantine.bin")
        with snapshot.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        check(raw_file(snapshot,len(raw))==raw,"quarantine readback")
        a=j["targets"][k]
        receipt=dict(status="QUARANTINE",target=k,observed_utc=stamp(now()),bytes=len(raw),
                     initial_sha256=sha256(raw).hexdigest(),mac=a.get("mac"),probe_id=a.get("probe_id"),
                     acquisition_id=j.get("acquisition_id"),lot=j.get("lot"),serial=j.get("serial"))
        save(folder/(k+"-quarantine.json"),receipt)
        raise ValueError("nonblank flash, quarantine intact")
    return raw


def record(folder,k,operation,mac,probe):
    """Fixture supplies the fresh capture. Only a validated claim may precede a write."""
    folder=Path(folder)
    available(folder)
    j=loads(raw_file(folder/"journal.json"))
    a=j["targets"][k]
    r=roster(j,k)
    check(mac==a["mac"] and probe==a["probe_id"], "live identity mismatch")
    def file(suffix):
        return folder/(k+"-"+suffix)
    def missing(p):
        return not p.is_symlink() and not p.exists()
    def read(name):
        return loads(raw_file(file(name+".json")))
    check(not any(a.get(key) for key in ("claim_sha256","write_utc","readback_utc","verified_utc","released_utc"))
          and a["checks"].get("verified_regions") is not True and not j.get("power_removed_utc")
          and missing(file("readback.bin")) and missing(file("claim.json")), "already written or claimed")
    if k=="display":
        log=j["targets"]["logger"]
        prior=[loads(raw_file(folder/("logger-"+suffix+".json"))) for suffix in ("preflight","claim")]
        verify(j,"logger",*prior)
        ordered(log["released_utc"],j["logger_power_removed_utc"])
        check(log["checks"]["verified_regions"] is True, "logger verification missing")
        untouched("logger",initial(folder,"logger",j))
        check(sha256(raw_file(folder/"logger-readback.bin",8<<20)).hexdigest()==PROFILES["logger"][-1],
              "logger readback mismatch")
    else:
        check(not j.get("logger_power_removed_utc") and not any(folder.glob("display-*.bin")),
              "premature target change")
    validate(k,r["identity"],r["capacity_MiB"],read_bundle(ROOT/(k+"-blank-HOLD.zip")))
    raw=file("initial.bin")
    if operation=="begin":
        check(not a["first_read_utc"] and all(missing(p) for p in
              (raw,file("capture.json"),file("preflight.json"))), "existing acquisition")
        obj=dict(roster=r,nonce=secrets.token_hex(32),opened_utc=stamp(now()))
        ordered(j["logger_power_removed_utc"] if k=="display" else j["i04_utc"],obj["opened_utc"])
        save(file("request.json"),obj)
        return obj["nonce"]
    marker=untouched(k,initial(folder,k,j))
    request=read("request")
    capture=read("capture")
    if operation=="preflight":
        obj=dict(request=request,capture=capture,checked_utc=stamp(now()),initial_sha256=marker)
        verify(j,k,obj,complete=False)
        save(file("preflight.json"),obj)
    else:
        check(operation=="claim","unknown command")
        g=read("preflight")
        check(digest(g["capture"])==digest(capture) and digest(g["request"])==digest(request) and g["initial_sha256"]==marker,
              "acquisition changed after preflight")
        obj=dict(preflight_sha256=digest(g),target=k,mac=mac,probe_id=probe,
                 claimed_utc=stamp(now()),nonce=secrets.token_hex(32))
        verify(j,k,g,obj,complete=False)
        available(folder)
        save(file("claim.json"),obj)
    return digest(obj)

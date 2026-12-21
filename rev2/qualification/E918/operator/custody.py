"""Commissioned I05 custody. Never communicates with a probe.

The station service owns the ledger and its configuration. No operator command
clears a hold. Tests use independent temporary stations and temporary keys.
"""
from contextlib import contextmanager, closing
from hashlib import sha256
import json
import os
import re
from pathlib import Path
import hashlib
import sqlite3
import stat

from prewrite import DESIGN, check, digest, encode, raw_file, save, roster, PROFILES
from strict_records import loads
from utc_time import now, stamp, observed, end

STEPS=("logger-begin", "logger-preflight", "logger-claim",
       "display-begin", "display-preflight", "display-claim", "pack")
HOLD=-1


def identity(j):
    return dict(design_sha256=j["design_sha256"],serial=j["serial"],lot=j["lot"],unit=j["unit"],
                logger=j["targets"]["logger"]["mac"],display=j["targets"]["display"]["mac"],
                after_i04=j["after_i04"],i04_utc=j["i04_utc"],acquisition_id=j["acquisition_id"])


def storage(folder):
    raw=os.environ.get("GR86_I05_CUSTODY","")
    root=Path(raw)
    check(raw and root.is_absolute() and root.is_dir() and root.resolve()==root and
          not root.is_relative_to(Path(__file__).resolve().parents[4]) and
          not root.is_relative_to(folder) and not folder.is_relative_to(root),
          "independent station custody required")
    key=root/"quality.pub"
    check(key.is_file() and not key.is_symlink() and not (root/"ledger.sqlite3").is_symlink(),
          "station trust anchor required")
    db=root/"ledger.sqlite3"
    check((db.is_file() and db.stat().st_size>0 and db.stat().st_nlink==1) or
          (not db.exists() and set(root.iterdir())=={key}),
          "station ledger missing or incomplete")
    return root


def copy_evidence(src,dst):
    """First observation, never a retry. Stream oversized captures to disk."""
    if not src.exists() and not src.is_symlink():
        return dict(status="missing")
    kind=src.lstat()
    if not stat.S_ISREG(kind.st_mode) or kind.st_nlink!=1:
        return dict(status="linked or irregular")
    total=0
    ff=True
    h=sha256()
    with src.open("rb") as f,dst.open("xb") as g:
        while block:=f.read(1<<20):
            total+=len(block)
            ff=ff and block.count(255)==len(block)
            h.update(block)
            g.write(block)
        g.flush()
        os.fsync(g.fileno())
    with dst.open("rb") as f:
        check(total==kind.st_size==dst.stat().st_size and
              h.digest()==hashlib.file_digest(f,"sha256").digest(),
              "custody copy changed")
    return dict(status="preserved",bytes=total,sha256=h.hexdigest(),all_ff=ff)


def observe(root,folder,rid,k):
    # Snapshot the first read before length, contents *or* metadata validation.
    # Even a failure during this copy has already retired the request.
    target=root/(rid+"-"+k+"-initial")
    target.mkdir(mode=0o700)
    names=["journal.json",k+"-initial.bin",k+"-request.json",k+"-capture.json"]
    files={n:copy_evidence(folder/n,target/n) for n in names}
    save(target/"observation.json",dict(files=files,observed_utc=stamp(now())))
    return files


def same_observation(folder,k,files):
    entry=files[k+"-initial.bin"]
    check(entry["status"]=="preserved","missing or linked raw file")
    limit=PROFILES[k][1]<<20
    check(entry["bytes"]==limit,"full dump length")
    check(entry["all_ff"],"nonblank flash, quarantine intact")
    for name,record in files.items():
        data=raw_file(folder/name,limit if name.endswith(".bin") else None)
        check(record["status"]=="preserved" and sha256(data).hexdigest()==record["sha256"],
              "first observation changed")


def preserve(root,folder,rid,who,step,reason):
    # A durable pending hold was committed before opening any dump. Even if
    # storage fails here a second attempt cannot consume the same request.
    report=root/rid
    report.mkdir(mode=0o700)
    k=step.split("-")[0]
    names=["journal.json"]
    for t in ("logger","display"):
        names.extend(f"{t}-{s}" for s in ("initial.bin","capture.json","request.json",
                                        "preflight.json","claim.json","readback.bin"))
    first=root/(rid+"-"+k+"-initial")
    def source(name):
        if step.endswith("-preflight") and first.is_dir() and name in (
                "journal.json",k+"-capture.json",k+"-request.json",k+"-initial.bin"):
            return first/name
        return folder/name
    files={n:copy_evidence(source(n),report/n) for n in names}
    failed=files.get(k+"-initial.bin",{})
    probe=None
    try:
        probe=loads(raw_file(report/"journal.json"))["targets"][k]["probe_id"]
    except (ValueError,KeyError,TypeError,OSError):
        # Preserve even an unreadable or absent journal as observed.
        pass
    failure=dict(status="QUARANTINE",target=k,step=step,pair=who,files=files,
                 reason=str(reason),observed_utc=stamp(now()),mac=who.get(k),probe_id=probe,
                 bytes=failed.get("bytes"),initial_sha256=failed.get("sha256"))
    save(report/"hold.json",failure)
    if failed.get("status")=="preserved":
        item=copy_evidence(report/(k+"-initial.bin"),folder/(k+"-quarantine.bin"))
        check(item==failed,"quarantine readback")
    save(folder/(k+"-quarantine.json"),failure)
    return digest(failure)


def reacquire(db,root,folder,prior,who):
    """Narrow exception for an incomplete erased or missing *logger* first read.

    A nonblank byte, any prior claim or an unverified record requires a
    separate conversion decision. Those paths never pass this blank gate.
    """
    from signature import verify
    old=db.execute("SELECT phase,hold_sha FROM runs WHERE run=?",(prior,)).fetchone()
    check(old and old[0]==HOLD and old[1],"unit already registered, segregate pair")
    raw=raw_file(root/prior/"hold.json")
    held=loads(raw)
    check(sha256(raw).hexdigest()==old[1],"quarantine receipt changed")
    check(held["step"]=="logger-preflight","quarantined pair, separate disposition required")
    f=held["files"]["logger-initial.bin"]
    original=loads(raw_file(root/(prior+"-logger-initial")/"observation.json"))
    check(original["files"]["logger-initial.bin"]==f,"first observation not preserved")
    for name,rec in held["files"].items():
        if rec["status"]=="preserved":
            p=root/prior/name
            check(p.is_file() and not p.is_symlink(),"missing quarantine capture")
            with p.open("rb") as stream:
                check(hashlib.file_digest(stream,"sha256").hexdigest()==rec["sha256"],
                      "quarantine capture changed")
    partial=f["status"]=="preserved" and f["all_ff"] and f["bytes"]<PROFILES["logger"][1]<<20
    check((f["status"]=="missing" or partial)
          and held["pair"].get("design_sha256")==DESIGN
          and all(held["pair"][k]==who[k] for k in ("serial","lot","unit","logger","display"))
          and held["pair"]["after_i04"]!=who["after_i04"] and held["pair"]["acquisition_id"]!=who["acquisition_id"],
          "quarantined pair, separate disposition required")
    ticket=folder/"disposition.json"
    check(ticket.is_file(),"independent signed reacquisition required")
    raw=raw_file(ticket)
    verify(ticket,root/"quality.pub")
    auth=loads(raw)
    issued={k:v for k,v in who.items() if k!="i04_utc"}
    check(raw==raw_file(ticket) and set(auth)=={"decision","hold_sha256","new_request","reviewer","signed_utc"}
          and auth["decision"]=="REACQUIRE ONLY" and auth["hold_sha256"]==old[1] and
          auth["new_request"]==issued and isinstance(auth["reviewer"],str) and auth["reviewer"].strip() and
          end(held["observed_utc"])<=observed(auth["signed_utc"]) and
          end(auth["signed_utc"])<=observed(who["i04_utc"]),"wrong or stale reacquisition disposition")
    return prior


def receipts(who):
    # Same canonical namespace as acquisitions.validate and routine_order.
    ids=who["after_i04"],who["acquisition_id"]
    check(all(isinstance(x,str) and re.fullmatch("[a-f0-9]{32}",x) and int(x,16)
              for x in ids) and ids[0]!=ids[1],"invalid I04/I05 receipt")
    return ids


def history(db):
    """Validate *all* transactions, including failed holds and retired parents.

    Scan the retained runs table instead of consulting the replaceable current
    owner. This also checks a pre-upgrade ledger before a claim or packaging.
    BEGIN IMMEDIATE serializes admission with insertion of the durable HOLD.
    """
    used=set()
    runs={}
    rows=db.execute("SELECT run,path,acq,pair,phase,parent FROM runs ORDER BY rowid")
    for rid,path,acq,pair,phase,parent in rows:
        who=loads(pair)
        i04,i05=receipts(who)
        check(i04 not in used,"reused I04 receipt")
        check(i05 not in used,"reused I05 acquisition")
        check(acq==i05 and digest([path,who])==rid,"station history binding")
        if parent is not None:
            check(parent in runs and runs[parent][1]==HOLD and all(
                runs[parent][0][k]==who[k] for k in ("serial","lot","unit","logger","display")),
                "broken station reacquisition history")
        used.update((i04,i05))
        runs[rid]=(who,phase)
    return used,runs


def reserve(db,root,folder,who,used):
    i04,i05=receipts(who)
    check(i04 not in used,"reused I04 receipt")
    check(i05 not in used,"reused I05 acquisition")
    rid=digest([str(folder),who])
    keys=["serial:"+who["serial"].strip().casefold(),"mac:"+who["logger"],"mac:"+who["display"]]
    old={r[0] for r in db.execute("SELECT run FROM owners WHERE name IN (?,?,?)",keys)}
    check(len(old)<=1,"unit identity conflict")
    prior=reacquire(db,root,folder,next(iter(old)),who) if old else None
    db.execute("INSERT INTO runs VALUES(?,?,?,?,?,?,?,?)",
               (rid,str(folder),who["acquisition_id"],encode(who),HOLD,None,"[]",prior))
    for key in keys:
        db.execute("INSERT OR REPLACE INTO owners VALUES(?,?)",(key,rid))
    if prior:
        # Pin the exact disposition without rewriting the old evidence.
        for name in ("disposition.json","disposition.json.sig"):
            copy_evidence(folder/name,root/(rid+"-"+name))
    return rid


@contextmanager
def transition(folder,step,receipt=None):
    """Reserve both identities and retire each attempted step before reading."""
    folder=folder.resolve()
    root=storage(folder)
    ordinal=STEPS.index(step)
    first=not (root/"ledger.sqlite3").exists()
    check(not first or ordinal==0,"unknown acquisition, begin logger first")
    with closing(sqlite3.connect(root/"ledger.sqlite3",timeout=20)) as db:
        db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN IMMEDIATE")
        if not first:
            tables=set(x[0] for x in db.execute("SELECT name FROM sqlite_master WHERE type='table'"))
            check({"runs","owners","packs","anchor"}.issubset(tables),"station ledger missing or incomplete")
        db.execute("CREATE TABLE IF NOT EXISTS runs(run TEXT PRIMARY KEY,path TEXT UNIQUE,"
                   "acq TEXT UNIQUE,pair BLOB,phase INTEGER,hold_sha TEXT,events TEXT,parent TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS owners(name TEXT PRIMARY KEY,run TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS packs(pair TEXT PRIMARY KEY,archive TEXT UNIQUE)")
        db.execute("CREATE TABLE IF NOT EXISTS anchor(id INTEGER PRIMARY KEY,sha TEXT)")
        key=sha256(raw_file(root/"quality.pub")).hexdigest()
        if first:
            db.execute("INSERT OR IGNORE INTO anchor VALUES(1,?)",(key,))
        check(db.execute("SELECT sha FROM anchor WHERE id=1").fetchone()==(key,),
              "station trust anchor changed")
        if first:
            # Provision the empty schema even when the first roster is invalid.
            db.commit()
            db.execute("BEGIN IMMEDIATE")
        used,_=history(db)
        row=db.execute("SELECT run,pair,phase,events FROM runs WHERE path=?",(str(folder),)).fetchone()
        if row is None:
            check(ordinal==0,"unknown acquisition, begin logger first")
            j=loads(raw_file(folder/"journal.json"))
            # Display identity is reserved before permitting a logger dump.
            for k in ("logger","display"):
                roster(j,k,reserve_display=True)
            who=identity(j)
            rid=reserve(db,root,folder,who,used)
            events=[]
        else:
            rid,pair,phase,saved=row
            check(phase!=HOLD,"quarantined acquisition, preserve and segregate both targets")
            check(phase==ordinal,"already written or claimed, or operation out of order")
            who=loads(pair)
            check(who.get("design_sha256")==DESIGN,"wrong inspection design")
            events=loads(saved)
            db.execute("UPDATE runs SET phase=? WHERE run=?",(HOLD,rid))
        db.commit()
        try:
            captured=None
            if step.endswith("-preflight"):
                k=step.split("-")[0]
                captured=observe(root,folder,rid,k)
                same_observation(folder,k,captured)
            j=loads(raw_file(folder/"journal.json"))
            check(identity(j)==who,"changed pair or acquisition")
            for name,sha in events:
                reason="station record changed"
                if name.endswith("-capture.json"):
                    reason=("acquisition changed before pack" if step=="pack" else
                            "acquisition changed after preflight")
                check(sha256(raw_file(folder/name)).hexdigest()==sha,reason)
            yield j
            if captured is not None:
                same_observation(folder,k,captured)
            if step!="pack":
                k,op=step.split("-")
                name=k+"-"+("request" if op=="begin" else op)+".json"
                events.append((name,sha256(raw_file(folder/name)).hexdigest()))
                if op=="preflight":
                    name=k+"-capture.json"
                    events.append((name,captured[name]["sha256"]))
            else:
                db.execute("INSERT INTO packs VALUES(?,?)",(digest(who),receipt["sha256"]))
            db.execute("UPDATE runs SET phase=?,events=? WHERE run=?",(ordinal+1,json.dumps(events),rid))
            db.commit()
        except Exception as exc:
            db.rollback()
            hold_sha=preserve(root,folder,rid,who,step,exc)
            db.execute("UPDATE runs SET hold_sha=? WHERE run=?",(hold_sha,rid))
            db.commit()
            raise


def registered(folder,journal,payload):
    """The unit archive must match a completed pack in the station's ledger."""
    root=storage(folder.resolve())
    key=sha256(raw_file(root/"quality.pub")).hexdigest()
    try:
        db_path=(root/"ledger.sqlite3").as_uri()+"?mode=ro"
        with closing(sqlite3.connect(db_path,uri=True,timeout=10)) as db:
            db.execute("BEGIN")
            _,runs=history(db)
            check((identity(journal),len(STEPS)) in runs.values(),"unregistered provision archive")
            check(db.execute("SELECT sha FROM anchor WHERE id=1").fetchone()==(key,),
                  "station trust anchor changed")
            row=db.execute("SELECT 1 FROM packs WHERE pair=? AND archive=?",
                           (digest(identity(journal)),sha256(payload).hexdigest())).fetchone()
            check(row==(1,),"unregistered provision archive")
    except sqlite3.Error as exc:
        raise ValueError("station ledger unavailable") from exc

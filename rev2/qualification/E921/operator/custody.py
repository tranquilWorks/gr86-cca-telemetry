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
import io
import zipfile
import sqlite3
import stat

from prewrite import DESIGN, check, digest, encode, erased, raw_file, save, roster, PROFILES, ID, PRE, ordered, verify
from strict_records import loads
from utc_time import now, stamp, observed, end

STEPS=("logger-begin", "logger-preflight", "logger-claim",
       "display-begin", "display-preflight", "display-claim", "pack")
HOLD=-1
TARGETS=("logger","display")
DUMPS=("initial.bin","capture.json","request.json","preflight.json","claim.json","readback.bin")
TRACKED={"journal.json",*(f"{k}-{name}" for k in TARGETS for name in DUMPS)}
STATIONERY={"journal.json","blank_currents","postflash","scope.json","disposition.json","disposition.json.sig"}
DENY="quarantined pair, separate disposition required"
LATE=("claim_sha256","write_utc","readback_utc","verified_utc","released_utc")



def stationery(folder):
    """Admit only the unused A01 worksheet generated for this I05 plan."""
    # The same folder holds representative draft forms and raw dumps.
    # Classify an altered or linked survey as unexpected at admission,
    # first observation, quarantine, both write claims and packaging.
    path=folder/"load_survey.json"
    if not path.is_file():
        return STATIONERY
    from fuse_sweep import draft
    try:
        post=loads(raw_file(folder/"postflash"))
        cycles=post["boots"]
        if (type(cycles) is not dict or len(cycles)<2 or "functional" in cycles
                or any(not k.strip() or v is not None for k,v in cycles.items())
                or post["load_index"] is not None):
            return STATIONERY
        blank=(json.dumps(draft(cycles),indent=2)+"\n").encode()
        if raw_file(path,len(blank))==blank:
            return STATIONERY|{path.name}
    except (OSError,ValueError,TypeError,KeyError):
        pass
    return STATIONERY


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
    names={"journal.json",k+"-initial.bin",k+"-request.json",k+"-capture.json"}
    if k=="logger":
        # Capture even premature display files before processing the logger.
        names.update(TRACKED)
    unexpected=sorted({p.name for p in folder.iterdir()}-stationery(folder)-TRACKED)
    files={n:copy_evidence(folder/n,target/n) for n in sorted(names)}
    save(target/"observation.json",dict(files=files,observed_utc=stamp(now()),unexpected=unexpected))
    return files


def same_observation(folder,k,files):
    entry=files[k+"-initial.bin"]
    check(entry["status"]=="preserved","missing or linked raw file")
    limit=PROFILES[k][1]<<20
    check(entry["bytes"]==limit,"full dump length")
    check(entry["all_ff"],"nonblank flash, quarantine intact")
    for name,record in files.items():
        if name not in {"journal.json",k+"-initial.bin",k+"-capture.json",k+"-request.json"}:
            check(record=={"status":"missing"},"unexpected target evidence")
            continue
        data=raw_file(folder/name,limit if name.endswith(".bin") else None)
        check(record==dict(status="preserved",bytes=len(data),sha256=sha256(data).hexdigest(),
                           all_ff=data.count(255)==len(data)),"first observation changed")


def preserve(root,folder,rid,who,step,reason):
    # A durable pending hold was committed before opening any dump. Even if
    # storage fails here a second attempt cannot consume the same request.
    report=root/rid
    report.mkdir(mode=0o700)
    k=step.split("-")[0]
    names=sorted(TRACKED)
    first=root/(rid+"-"+k+"-initial")
    def source(name):
        if step.endswith("-preflight") and first.is_dir() and (first/name).is_file():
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
    observation=first/"observation.json"
    failure=dict(status="QUARANTINE",target=k,step=step,pair=who,files=files,
                 unexpected=sorted({p.name for p in folder.iterdir()}-stationery(folder)-TRACKED),
                 observation_sha256=sha256(raw_file(observation)).hexdigest() if observation.is_file() else None,
                 reason=str(reason),observed_utc=stamp(now()),mac=who.get(k),probe_id=probe,
                 bytes=failed.get("bytes"),initial_sha256=failed.get("sha256"))
    save(report/"hold.json",failure)
    if failed.get("status")=="preserved":
        item=copy_evidence(report/(k+"-initial.bin"),folder/(k+"-quarantine.bin"))
        check(item==failed,"quarantine readback")
    save(folder/(k+"-quarantine.json"),failure)
    return digest(failure)


def virgin(j,first=False):
    """No display access, logger programming or shutdown may have taken place."""
    check(set(j)=={"design_sha256","serial","lot","unit","acquisition_id","after_i04","i04_utc","targets",
                   "logger_power_removed_utc","power_removed_utc"} and set(j["targets"])==set(TARGETS)
          and j["logger_power_removed_utc"]==j["power_removed_utc"]=="",DENY)
    for k in TARGETS:
        a=j["targets"][k]
        check(set(a)=={*ID,*LATE,"first_read_utc","checks"} and set(a["checks"])=={*PRE,"verified_regions"}
              and all(a[x]=="" for x in LATE) and a["checks"]["verified_regions"] is None,DENY)
        if k=="display":
            check(all(a["checks"][x] is None for x in PRE) and a["first_read_utc"]=="",DENY)
        elif not first:
            check(a["first_read_utc"]=="",DENY)
        roster(j,k,reserve_display=True)


def isolated(db,root,prior):
    """Classify a retained logger hold from preserved bytes, never just its reason."""
    row=db.execute("SELECT phase,hold_sha,pair,events FROM runs WHERE run=?",(prior,)).fetchone()
    check(row and row[0]==HOLD and row[1],"unit already registered, segregate pair")
    saved=root/prior
    evidence=root/(prior+"-logger-initial")
    # An independent sibling is evidence too. Never admit an erased
    # logger if even an empty display observation survives for this run.
    check(not os.path.lexists(root/(prior+"-display-initial")),DENY)
    raw=raw_file(saved/"hold.json")
    held=loads(raw)
    check(sha256(raw).hexdigest()==row[1],"quarantine receipt changed")
    check(held["status"]=="QUARANTINE" and held["target"]=="logger" and held["step"]=="logger-preflight"
          and held["pair"]==loads(row[2]) and held["pair"].get("design_sha256")==DESIGN
          and held.get("unexpected")==[],DENY)
    files=held["files"]
    f=files["logger-initial.bin"]
    missing=f=={"status":"missing"}
    allowed={"journal.json","logger-request.json"}
    if not missing:
        allowed.update(("logger-initial.bin","logger-capture.json"))
    check(set(files)==TRACKED and all(files[k]=={"status":"missing"} for k in TRACKED-allowed),DENY)
    check((missing and held["reason"]=="missing or linked raw file") or
          (f["status"]=="preserved" and f["all_ff"] is True and 0<f["bytes"]<PROFILES["logger"][1]<<20
           and held["reason"]=="full dump length"),DENY)
    # Reopen both copies, their signed-by-digest inventory, the journal, the
    # original nonce and the actual bytes before crediting an all-FF short.
    snapshot=raw_file(evidence/"observation.json")
    observed_files=loads(snapshot)
    check(sha256(snapshot).hexdigest()==held["observation_sha256"] and
          observed_files["files"]==files and observed_files["unexpected"]==[] and
          loads(row[3])==[["logger-request.json",files["logger-request.json"]["sha256"]]],DENY)
    for folder,report in ((saved,"hold.json"),(evidence,"observation.json")):
        check(not folder.is_symlink() and {p.name for p in folder.iterdir()}==allowed|{report},DENY)
        for n in allowed:
            rec=files[n]
            content=raw_file(folder/n,f["bytes"] if n=="logger-initial.bin" else None)
            check(rec["status"]=="preserved" and len(content)==rec["bytes"] and
                  sha256(content).hexdigest()==rec["sha256"],"quarantine capture changed")
            if n=="logger-initial.bin":
                check(content.count(255)==len(content),DENY)
    j=loads(raw_file(saved/"journal.json"))
    check(identity(j)==held["pair"],DENY)
    virgin(j,first=not missing)
    req=loads(raw_file(saved/"logger-request.json"))
    check(set(req)=={"roster","nonce","opened_utc"} and re.fullmatch("[0-9a-f]{64}",req["nonce"])
          and req["roster"]==roster(j,"logger"),DENY)
    ordered(j["i04_utc"],req["opened_utc"])
    if not missing:
        a=j["targets"]["logger"]
        capture=loads(raw_file(saved/"logger-capture.json"))
        check(digest(capture)==digest(dict(target="logger",nonce=req["nonce"],rom_held=True,
              initial_sha256=f["sha256"],first_read_utc=a["first_read_utc"],**{k:a[k] for k in ID})),DENY)
        ordered(req["opened_utc"],a["first_read_utc"],held["observed_utc"])
    return held,row[1]


def disposition(root,ticket,who,held,previous):
    from signature import verify
    check(all(held["pair"][k]==who[k] for k in ("design_sha256","serial","lot","unit","logger","display"))
          and held["pair"]["after_i04"]!=who["after_i04"] and held["pair"]["acquisition_id"]!=who["acquisition_id"],DENY)
    check(ticket.is_file(),"independent signed reacquisition required")
    raw=raw_file(ticket)
    verify(ticket,root/"quality.pub")
    auth=loads(raw)
    issued={k:v for k,v in who.items() if k!="i04_utc"}
    check(raw==raw_file(ticket) and set(auth)=={"decision","hold_sha256","new_request","reviewer","signed_utc"}
          and auth["decision"]=="REACQUIRE ONLY" and auth["hold_sha256"]==previous and
          auth["new_request"]==issued and isinstance(auth["reviewer"],str) and auth["reviewer"].strip() and
          end(held["observed_utc"])<=observed(auth["signed_utc"]) and
          end(auth["signed_utc"])<=observed(who["i04_utc"]),"wrong or stale reacquisition disposition")


def ancestry(db,root,rid):
    """Reapply the narrow exception to each parent before any claim or pack."""
    past=set()
    while True:
        check(rid not in past,"cyclic station history")
        past.add(rid)
        row=db.execute("SELECT parent,pair FROM runs WHERE run=?",(rid,)).fetchone()
        check(row,"missing station history")
        parent,pair=row
        if parent is None:
            check(not (root/(rid+"-disposition.json")).exists(),"missing station history")
            return
        held,previous=isolated(db,root,parent)
        disposition(root,root/(rid+"-disposition.json"),loads(pair),held,previous)
        rid=parent


def reacquire(db,root,folder,prior,who):
    ancestry(db,root,prior)
    held,previous=isolated(db,root,prior)
    disposition(root,folder/"disposition.json",who,held,previous)
    return prior


def receipts(who):
    # Same canonical namespace as acquisitions.validate and routine_order.
    ids=who["after_i04"],who["acquisition_id"]
    check(all(isinstance(x,str) and re.fullmatch("[a-f0-9]{32}",x) and int(x,16)
              for x in ids) and ids[0]!=ids[1],"invalid I04/I05 receipt")
    return ids


def checked_events(saved,phase):
    """Do not open paths from a damaged index. Require the exact phase prefix."""
    order=[k+"-"+v+".json" for k in TARGETS for v in ("request","preflight","capture","claim")]
    check(type(saved) is str,"station event history mismatch")
    records=loads(saved)
    count=(0,1,3,4,5,7,8,8)[phase]
    check(type(records) is list and len(records)==count and all(
          type(item) is list and len(item)==2 and item[0]==name and type(item[1]) is str and
          re.fullmatch("[0-9a-f]{64}",item[1]) and int(item[1],16)
          for item,name in zip(records,order)),"station event history mismatch")
    return records


def history(db):
    """Validate *all* transactions, including failed holds and retired parents.

    Scan the retained runs table instead of consulting the replaceable current
    owner. This also checks a pre-upgrade ledger before a claim or packaging.
    BEGIN IMMEDIATE serializes admission with insertion of the durable HOLD.
    """
    used=set()
    runs={}
    owners={}
    rows=db.execute("SELECT run,path,acq,pair,phase,parent,hold_sha,events FROM runs ORDER BY rowid")
    for rid,path,acq,pair,phase,parent,hold_sha,saved in rows:
        who=loads(pair)
        i04,i05=receipts(who)
        check(i04 not in used,"reused I04 receipt")
        check(i05 not in used,"reused I05 acquisition")
        check(acq==i05 and digest([path,who])==rid,"station history binding")
        check(type(phase) is int and (phase==HOLD or 1<=phase<=len(STEPS)),"invalid station phase")
        if parent is not None:
            check(parent in runs and runs[parent][1]==HOLD and all(
                runs[parent][0][k]==who[k] for k in ("serial","lot","unit","logger","display")),
                "broken station reacquisition history")
        check(phase==HOLD or hold_sha is None,"inconsistent retained hold")
        if phase!=HOLD:
            checked_events(saved,phase)
        keys=owner_keys(who)
        check(all(owners.get(k)==parent for k in keys),"detached station history")
        for key in keys:
            owners[key]=rid
        used.update((i04,i05))
        runs[rid]=(who,phase)
    return used,runs


def owner_keys(who):
    return ("serial:"+who["serial"].strip().casefold(),
            "mac:"+who["logger"],"mac:"+who["display"])


def phase_inventory(db,root,runs):
    """Match the station-side files to each completed or interrupted phase.

    A pending write has a durable HOLD without a receipt. Until it is
    finalized it cannot be a parent and its current observation may be
    incomplete. Sealed holds must account for exactly what was observed.
    """
    observed={rid:set() for rid in runs}
    for path in root.iterdir():
        rid,_,suffix=path.name.partition("-")
        if rid in observed:
            observed[rid].add(suffix)
    for rid,parent,phase,seal,events in db.execute(
            "SELECT run,parent,phase,hold_sha,events FROM runs"):
        required={"disposition.json","disposition.json.sig"} if parent is not None else set()
        optional=set()
        if phase==HOLD:
            if seal is None:
                # The acquisition is retired before I/O. Preserve the
                # pending operation without allowing any later observation.
                count=len(loads(events))
                phase=(0,1,3,4,5,7,8).index(count)
                checked_events(events,phase)
                optional.add("")
                if STEPS[phase].endswith("-preflight"):
                    optional.add(STEPS[phase].split("-")[0]+"-initial")
            else:
                required.add("")
                raw=raw_file(root/rid/"hold.json")
                check(sha256(raw).hexdigest()==seal,"quarantine receipt changed")
                held=loads(raw)
                check(held["step"] in STEPS and held["pair"]==runs[rid][0],DENY)
                phase=STEPS.index(held["step"])
                checked_events(events,phase)
                if held["step"].endswith("-preflight") and held["observation_sha256"]:
                    required.add(held["step"].split("-")[0]+"-initial")
        for target in TARGETS:
            if phase>STEPS.index(target+"-preflight"):
                required.add(target+"-initial")
        check(required<=observed[rid]<=required|optional,DENY)


def consistent_history(db,root):
    """Check both indexes in the same transaction on admission and archive review."""
    used,runs=history(db)
    archived={entry.name[:64] for entry in root.iterdir()
              if re.match(r"^[0-9a-f]{64}(?:-|$)",entry.name)}
    check(archived<=runs.keys(),"orphaned station history")
    for entry in root.iterdir():
        if entry.name in ("quality.pub","ledger.sqlite3","ledger.sqlite3-journal","ledger.sqlite3-shm","ledger.sqlite3-wal"):
            continue
        rid,sep,tail=entry.name.partition("-")
        check(rid in runs and not entry.is_symlink(),"unclassified station record")
        if tail in ("disposition.json","disposition.json.sig"):
            check(entry.is_file() and entry.stat().st_nlink==1 and
                  db.execute("SELECT parent FROM runs WHERE run=?",(rid,)).fetchone()[0] is not None,
                  "orphaned station disposition")
        else:
            check(entry.is_dir() and ((not sep and runs[rid][1]==HOLD) or
                  tail in ("logger-initial","display-initial")),"unclassified station record")
    expected={}
    complete=set()
    for rid,(who,phase) in runs.items():
        keys=owner_keys(who)
        check(len(set(keys))==3,"unit identity conflict")
        for tag in keys:
            expected[tag]=rid
        if phase==len(STEPS):
            complete.add(digest(who))
    index=list(db.execute("SELECT name,run FROM owners"))
    check(len(index)==len(expected) and dict(index)==expected,"missing station ownership history")
    packs=list(db.execute("SELECT pair,archive FROM packs"))
    check(len(packs)==len(complete)==len({value for _,value in packs}) and
          set(dict(packs))==complete,"orphaned station pack")
    phase_inventory(db,root,runs)
    return used,runs


def reserve(db,root,folder,who,used):
    i04,i05=receipts(who)
    check(i04 not in used,"reused I04 receipt")
    check(i05 not in used,"reused I05 acquisition")
    rid=digest([str(folder),who])
    keys=owner_keys(who)
    old={r[0] for r in db.execute("SELECT run FROM owners WHERE name IN (?,?,?)",keys)}
    check(len(old)<=1,"unit identity conflict")
    check(old or not any(folder.glob("disposition.json*")),"missing disposition parent")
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
        used,runs=consistent_history(db,root)
        row=db.execute("SELECT run,pair,phase,events FROM runs WHERE path=?",(str(folder),)).fetchone()
        if row is None:
            check(ordinal==0,"unknown acquisition, begin logger first")
            j=loads(raw_file(folder/"journal.json"))
            # Display identity is reserved before permitting a logger dump.
            for k in ("logger","display"):
                roster(j,k,reserve_display=True)
            virgin(j)
            check({f.name for f in folder.iterdir()}<=stationery(folder),"unexpected evidence before request")
            who=identity(j)
            rid=reserve(db,root,folder,who,used)
            events=[]
        else:
            rid,pair,phase,saved=row
            check(phase!=HOLD,"quarantined acquisition, preserve and segregate both targets")
            check(phase==ordinal,"already written or claimed, or operation out of order")
            ancestry(db,root,rid)
            if step.endswith("-claim") or step=="pack":
                check({p.name for p in folder.iterdir()}<=stationery(folder)|TRACKED,"unclassified station evidence")
            who=loads(pair)
            check(who.get("design_sha256")==DESIGN,"wrong inspection design")
            events=checked_events(saved,phase)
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
            if step.startswith("logger-"):
                virgin(j,first=step!="logger-begin")
                check(not any(folder.glob("display-*")),"unexpected display evidence")
            for name,sha in events:
                reason="station record changed"
                if name.endswith("-capture.json"):
                    reason=("acquisition changed before pack" if step=="pack" else
                            "acquisition changed after preflight")
                check(sha256(raw_file(folder/name)).hexdigest()==sha,reason)
            if step.endswith("-claim") or step=="pack":
                verify_observations(root,rid,who,events,ordinal,lambda name:raw_file(folder/name))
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


def completed_evidence(db,root,rid,journal,payload):
    """Replay the ordered, sealed events and the two actual station observations."""
    saved=db.execute("SELECT events FROM runs WHERE run=?",(rid,)).fetchone()
    records=checked_events(saved[0],len(STEPS))
    names={"journal.json",*(k+"-"+f for k in TARGETS
           for f in ("initial.bin","readback.bin","preflight.json","claim.json"))}
    with zipfile.ZipFile(io.BytesIO(payload)) as z:
        check(len(z.namelist())==len(names) and set(z.namelist())==names,"incomplete station archive")
        def metadata(name):
            check(z.getinfo(name).file_size<=65536,"oversize metadata")
            return z.read(name)
        check(loads(metadata("journal.json"))==journal,"station journal mismatch")
        verify_observations(root,rid,identity(journal),records,len(STEPS),metadata)


def verify_observations(root,rid,who,records,phase,metadata):
    """Before a claim, pack or archive review, reopen both independent first reads as applicable."""
    events=[]
    for i,k in enumerate(TARGETS):
        progress=min(3,phase-3*i)
        if progress<2:
            break
        folder=root/(rid+"-"+k+"-initial")
        snapshot=loads(raw_file(folder/"observation.json"))
        keep={"journal.json",k+"-request.json",k+"-capture.json",k+"-initial.bin"}
        check(set(snapshot)=={"files","observed_utc","unexpected"} and snapshot["unexpected"]==[] and
              {p.name for p in folder.iterdir()}==keep|{"observation.json"} and
              set(snapshot["files"])==(TRACKED if k=="logger" else keep),
              "unexpected station observation")
        same_observation(folder,k,snapshot["files"])
        staged=loads(raw_file(folder/"journal.json"))
        check(identity(staged)==who,"station observation identity")
        gate=metadata(k+"-preflight.json")
        proof=loads(gate)
        # A copied journal can name the same board but a different probe.
        # Check it against the sealed roster and record the real read order.
        verify(staged,k,proof,complete=False)
        observed(snapshot["observed_utc"])
        ordered(proof["capture"]["first_read_utc"],snapshot["observed_utc"],proof["checked_utc"])
        for field in ("request","preflight","capture","claim"):
            if field=="claim" and progress<3:
                break
            name=k+"-"+field+".json"
            if field in ("request","capture"):
                data=raw_file(folder/name)
                check(digest(loads(data))==digest(proof[field]),"station archive observation mismatch")
            else:
                data=gate if field=="preflight" else metadata(name)
            events.append([name,sha256(data).hexdigest()])
        first=snapshot["files"][k+"-initial.bin"]
        check(first["sha256"]==proof["initial_sha256"]==erased(k),"nonblank station observation")
    check(records==events,"station event history mismatch")


def registered(folder,journal,payload):
    """The unit archive must match a completed pack in the station's ledger."""
    root=storage(folder.resolve())
    key=sha256(raw_file(root/"quality.pub")).hexdigest()
    try:
        db_path=(root/"ledger.sqlite3").as_uri()+"?mode=ro"
        with closing(sqlite3.connect(db_path,uri=True,timeout=10)) as db:
            db.execute("BEGIN")
            _,runs=consistent_history(db,root)
            match=[rid for rid,item in runs.items() if item==(identity(journal),len(STEPS))]
            check(len(match)==1,"unregistered provision archive")
            ancestry(db,root,match[0])
            check(db.execute("SELECT sha FROM anchor WHERE id=1").fetchone()==(key,),
                  "station trust anchor changed")
            row=db.execute("SELECT 1 FROM packs WHERE pair=? AND archive=?",
                           (digest(identity(journal)),sha256(payload).hexdigest())).fetchone()
            check(row==(1,),"unregistered provision archive")
            completed_evidence(db,root,match[0],journal,payload)
    except (KeyError,TypeError,zipfile.BadZipFile,OSError) as exc:
        raise ValueError("invalid station observation") from exc
    except sqlite3.Error as exc:
        raise ValueError("station ledger unavailable") from exc

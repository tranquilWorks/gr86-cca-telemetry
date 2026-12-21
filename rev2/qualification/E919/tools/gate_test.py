"""Real I05 CLI tests. All stations, keys and records are disposable."""
import copy
import datetime as dt
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

E=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(E/"operator")]
import evidence
from prewrite import ID, PRE, digest, erased, encode, verify, check, PROFILES, roster
from custody import identity
from utc_time import now, stamp
from dry_unit import merged

TARGETS=("logger","display")
REFUSALS=[]


def openssl(*args):
    subprocess.run(["openssl",*args],check=True,capture_output=True)


class Unit:
    def __init__(self,root,station,ordinal=1):
        self.folder=root/f"run-{ordinal}"
        self.station=station
        self.path=self.folder/"journal.json"
        self.cmd("draft","cold","restored")
        self.doc=json.loads(self.path.read_bytes())
        self.doc.update(lot="simulation",serial="DRY",unit="02:34:56:78:AB:CD",
                        acquisition_id=f"{ordinal:032x}",after_i04=f"{100+ordinal:032x}",
                        i04_utc=stamp(now()))
        for k in TARGETS:
            row=self.doc["targets"][k]
            mac=self.doc["unit"] if k=="logger" else "02:99:88:77:66:55"
            label,mb,_,app,_,_=PROFILES[k]
            row.update(mac=mac,identity=label,capacity_MiB=mb,app_sha256=app,probe_id=k+"-fixture")
            if k=="logger":
                row["checks"].update(dict.fromkeys(PRE,True))
        self.log()

    def log(self):
        self.path.write_bytes(encode(self.doc))

    def cmd(self,*args,why=None):
        job=subprocess.run([sys.executable,"-B",str(E/"operator/evidence.py"),args[0],
                            str(self.folder),*args[1:]],text=True,capture_output=True,timeout=30,
                           env=dict(os.environ,GR86_I05_CUSTODY=str(self.station)))
        if why:
            check(job.returncode==1 and job.stderr.strip()=="REJECT "+why and not job.stdout,
                  (args,why,job.returncode,job.stdout,job.stderr[-400:]))
            REFUSALS.append((args[0],why))
            return
        check(not job.returncode,(args,job.stderr[-480:]))
        return job.stdout.strip()

    def opt(self,k):
        row=self.doc["targets"][k]
        return (k,"--mac",row["mac"],"--probe",row["probe_id"])

    def file(self,k,name):
        return self.folder/(k+"-"+name)

    def read(self,k,suffix):
        return json.loads(self.file(k,suffix+".json").read_bytes())

    def begin(self,k):
        if k=="display":
            self.doc["targets"][k]["checks"].update(dict.fromkeys(PRE,True))
            self.log()
        opt=self.opt(k)
        nonce=self.cmd("begin",*opt)
        check(len(nonce)==64,"missing nonce")
        row=self.doc["targets"][k]
        row["first_read_utc"]=stamp(now())
        self.log()
        cap=dict(target=k,nonce=nonce,first_read_utc=row["first_read_utc"],rom_held=True,
                 initial_sha256=erased(k),**{f:row[f] for f in ID})
        self.file(k,"capture.json").write_bytes(encode(cap))
        self.file(k,"initial.bin").write_bytes(b"\xff"*(PROFILES[k][1]<<20))
        return nonce

    def claim(self,k):
        code=self.cmd("claim",*self.opt(k))
        row=self.doc["targets"][k]
        row["claim_sha256"]=code
        row["write_utc"]=stamp(now())
        self.file(k,"readback.bin").write_bytes(merged(k))
        row["readback_utc"]=stamp(now())
        row["checks"]["verified_regions"]=True
        self.log()
        row["verified_utc"]=stamp(now())
        self.log()
        row["released_utc"]=stamp(now())
        self.log()
        g,c=(self.read(k,name) for name in ("preflight","claim"))
        check(digest(c)==code,"claim binding")
        verify(self.doc,k,g,c)
        self.doc["logger_power_removed_utc" if k=="logger" else "power_removed_utc"]=stamp(now())
        self.log()

    def ok_target(self,k):
        self.begin(k)
        self.cmd("preflight",*self.opt(k))
        self.claim(k)


def stale_claim(unit,k):
    # Preserve real record shapes and intervals. Subtracting 65 s from a
    # live preflight just after midnight would test a different refusal.
    original=unit.read(k,"claim")
    when=dt.datetime.fromisoformat(original["claimed_utc"])
    midnight=when.replace(hour=0,minute=0,second=0,microsecond=0)-dt.timedelta(days=1)
    noon=midnight+dt.timedelta(hours=12)

    def replay(anchor,delay=0):
        j=copy.deepcopy(unit.doc)
        gate=unit.read(k,"preflight")
        def shifted(t,lead=0):
            return stamp(anchor+(dt.datetime.fromisoformat(t)-when)-dt.timedelta(seconds=lead))
        for field in ("i04_utc","logger_power_removed_utc"):
            if j[field]:
                j[field]=shifted(j[field],delay)
        a=j["targets"][k]
        a["first_read_utc"]=shifted(a["first_read_utc"],delay)
        for field in ("write_utc","readback_utc","verified_utc","released_utc"):
            a[field]=shifted(a[field])
        gate["request"]["roster"]=roster(j,k)
        gate["request"]["opened_utc"]=shifted(gate["request"]["opened_utc"],delay)
        gate["checked_utc"]=shifted(gate["checked_utc"],delay)
        gate["capture"]["first_read_utc"]=a["first_read_utc"]
        claim=dict(original,claimed_utc=stamp(anchor),preflight_sha256=digest(gate))
        a["claim_sha256"]=digest(claim)
        verify(j,k,gate,claim)

    replay(noon)
    replay(midnight+dt.timedelta(seconds=30))
    try:
        replay(midnight)
    except ValueError as exc:
        check(str(exc)=="sequence clock order or UTC day",exc)
    else:
        raise AssertionError("accepted UTC day rollover")
    try:
        replay(noon,65)
    except ValueError as exc:
        check(str(exc)=="stale prewrite gate",exc)
        REFUSALS.append(("stale claim",str(exc)))
    else:
        raise AssertionError("accepted expired gate")


def station(root,public):
    ledger=root/"station"
    ledger.mkdir(mode=0o700)
    shutil.copyfile(public,ledger/"quality.pub")
    return Unit(root,ledger)


def positive(root,public):
    u=station(root,public)
    order="already written or claimed, or operation out of order"
    old=u.station
    try:
        u.station="."
        u.cmd("begin",*u.opt("logger"),why="independent station custody required")
    finally:
        u.station=old
    u.cmd("begin",*u.opt("logger")[:-1],"wrong",why="live identity mismatch")
    u.cmd("begin",*u.opt("display"),why="unknown acquisition, begin logger first")
    for k in TARGETS:
        u.begin(k)
        u.cmd("claim",*u.opt(k),why=order)
        u.cmd("preflight",*u.opt(k))
        u.cmd("preflight",*u.opt(k),why=order)
        u.claim(k)
        u.cmd("claim",*u.opt(k),why=order)
        stale_claim(u,k)
    target=root/"provision"
    u.cmd("pack",str(target))
    with zipfile.ZipFile(target) as z:
        check(len(z.namelist())==9 and z.testzip() is None,"reopen")
        check(json.loads(evidence.unpack_verified(target.read_bytes()))==u.doc,"journal changed")
        evidence.proof(z,u.doc)
    from custody import registered
    before=os.environ.get("GR86_I05_CUSTODY")
    os.environ["GR86_I05_CUSTODY"]=str(u.station)
    try:
        registered(u.folder,u.doc,target.read_bytes())
    finally:
        if before is None:
            del os.environ["GR86_I05_CUSTODY"]
        else:
            os.environ["GR86_I05_CUSTODY"]=before
    u.cmd("pack",str(root/"again"),why=order)
    fresh=Unit(root,u.station,2)
    fresh.cmd("begin",*fresh.opt("logger"),why="unit already registered, segregate pair")
    print("PASS both target commands, single-use claims, verified readback, shutdown and 9 archive members")


def expired_or_changed(u,k,defect):
    """Apply exactly one fault after a real request. Hash the observed bytes."""
    opt=u.opt(k)
    raw=u.file(k,"initial.bin")
    cap=u.file(k,"capture.json")
    acquired=u.read(k,"capture")
    size=PROFILES[k][1]<<20
    step="preflight"
    length="full dump length"
    missing="missing or linked raw file"
    changed="capture identity or dump mismatch"
    nonblank="nonblank flash, quarantine intact"
    if defect.startswith("claim"):
        u.cmd("preflight",*opt)
        step="claim"
    if defect.startswith("pack"):
        u.cmd("preflight",*opt)
        u.claim(k)
        if k=="logger":
            u.ok_target("display")
        step="pack"
    if defect=="missing":
        raw.unlink()
        why=missing
    elif defect=="no-capture":
        cap.unlink()
        why=missing
    elif defect in ("short","empty","partial-nonblank","oversized","swapped","nonblank","claim-nonblank"):
        amount={"empty":0,"short":size-1,"partial-nonblank":size-1,"oversized":size+1,
                "swapped":(16<<20) if k=="logger" else (8<<20)}.get(defect,size)
        b=bytearray(b"\xff"*amount)
        if "nonblank" in defect:
            b[0]=0
        raw.write_bytes(b)
        if defect!="claim-nonblank":
            cap.write_bytes(encode(dict(acquired,initial_sha256=sha256(b).hexdigest())))
        why=nonblank if amount==size else length
    elif defect=="other-capture":
        cap.write_bytes(encode(dict(acquired,target="display" if k=="logger" else "logger")))
        why=changed
    elif defect=="nonce":
        cap.write_bytes(encode(dict(acquired,nonce="b"*64)))
        why=changed
    elif defect=="claim-capture":
        cap.write_bytes(encode(dict(acquired,rom_held=1)))
        why="acquisition changed after preflight"
    elif defect=="claim-probe":
        opt=(*opt[:-1],"other-probe")
        why="live identity mismatch"
    elif defect=="claim-prior":
        check(k=="display","prior fixture")
        u.file("logger","capture.json").write_text("{}")
        why="acquisition changed after preflight"
    elif defect=="claim-request":
        req=u.file(k,"request.json")
        req.write_bytes(encode(dict(u.read(k,"request"),nonce="a"*64)))
        why="station record changed"
    elif defect=="pack-capture":
        cap.write_text("{}")
        why="acquisition changed before pack"
    elif defect=="pack-link":
        # Place the alias outside the unit inventory. An in-folder alias
        # triggers the independent unexpected-file stop before the link test.
        (u.folder.parent/"alias").hardlink_to(raw)
        why=missing
    else:
        raise AssertionError(defect)
    observed=raw.read_bytes() if raw.is_file() else None
    metadata=cap.read_bytes() if cap.is_file() else None
    destination=u.folder.parent/"refused"
    u.cmd(step,*([str(destination)] if step=="pack" else opt),why=why)
    check(not destination.exists(),"invalid pack produced")
    if step!="pack":
        check(not u.file(k,"claim.json").exists(),"failed challenge issued a claim")
    hold=next(u.station.glob("*/hold.json"))
    info=json.loads(hold.read_bytes())
    check(info["step"]==("pack" if step=="pack" else k+"-"+step) and
          info["reason"]==why and info["pair"]==identity(u.doc),"missing hold identity")
    if metadata is not None:
        check((hold.parent/cap.name).read_bytes()==metadata,"lost original capture receipt")
    if observed is not None and defect!="pack-link":
        check((hold.parent/raw.name).read_bytes()==observed==raw.read_bytes(),"lost original dump")
        if step!="pack":
            check(info["bytes"]==len(observed) and info["initial_sha256"]==sha256(observed).hexdigest()
                  and u.file(k,"quarantine.bin").read_bytes()==observed,"quarantine bytes")
    if defect=="partial-nonblank" and k=="display":
        check((hold.parent/"logger-readback.bin").read_bytes()==merged("logger"),
              "prior logger evidence not preserved")
    if defect=="partial-nonblank":
        check(json.loads(metadata)["initial_sha256"]==info["initial_sha256"] and
              observed[0]==0 and len(observed)+1==size,"not the exact review defect")
    print("REFUSED",k,defect,why)
    return hold,acquired


def blocked(u,k,hold,acquired,thorough):
    raw=u.file(k,"initial.bin")
    raw.unlink(missing_ok=True)
    raw.write_bytes(b"\xff"*(PROFILES[k][1]<<20))
    u.file(k,"capture.json").write_bytes(encode(acquired))
    why="quarantined acquisition, preserve and segregate both targets"
    u.cmd("claim",*u.opt(k),why=why)
    if not thorough:
        return
    saved=hold.read_bytes()
    for target in TARGETS:
        for op in ("begin","preflight","claim"):
            u.cmd(op,*u.opt(target),why=why)
    u.cmd("pack",str(u.folder.parent/"refused"),why=why)
    # Discarding *local copies* does not discard the independent station lock.
    for path in u.folder.glob("*-quarantine.*"):
        path.unlink()
    u.cmd("claim",*u.opt(k),why=why)
    check(saved==hold.read_bytes(),"station preservation changed")
    fresh=Unit(u.folder.parent,u.station,2)
    fresh.cmd("begin",*fresh.opt("logger"),why="quarantined pair, separate disposition required")
    fresh.doc["serial"]="NEW"
    fresh.log()
    fresh.cmd("begin",*fresh.opt("logger"),why="quarantined pair, separate disposition required")
    fresh.doc["unit"]=fresh.doc["targets"]["logger"]["mac"]="02:01:02:03:04:05"
    fresh.log()
    fresh.cmd("begin",*fresh.opt("logger"),why="quarantined pair, separate disposition required")
    old=u.station/"ledger.sqlite3"
    old.rename(old.with_suffix(".saved"))
    fresh.cmd("begin",*fresh.opt("logger"),why="station ledger missing or incomplete")
    print("PASS",k,"partial nonblank held across FF replacement, both targets, fresh IDs and changed logger")


def disposition(u,hold,private):
    signed=stamp(now())
    fresh=Unit(u.folder.parent,u.station,2)
    fresh.cmd("begin",*fresh.opt("logger"),why="independent signed reacquisition required")
    proposal=dict(decision="REACQUIRE ONLY",hold_sha256=sha256(hold.read_bytes()).hexdigest(),
                  new_request={k:v for k,v in identity(fresh.doc).items() if k!="i04_utc"},reviewer="synthetic independent test",
                  signed_utc=signed)
    ticket=fresh.folder/"disposition.json"
    sig=str(ticket)+".sig"
    def sign(doc):
        ticket.write_bytes(encode(doc))
        openssl("pkeyutl","-sign","-inkey",private,"-rawin","-in",ticket,"-out",sig)
    sign(dict(proposal,hold_sha256="0"*64))
    fresh.cmd("begin",*fresh.opt("logger"),why="wrong or stale reacquisition disposition")
    ticket.write_bytes(encode(proposal))
    fresh.cmd("begin",*fresh.opt("logger"),why="signature verification failed")
    sign(proposal)
    fresh.ok_target("logger")
    check(fresh.read("logger","request")["nonce"]!=u.read("logger","request")["nonce"],
          "reused retired request")
    u.cmd("claim",*u.opt("logger"),why="quarantined acquisition, preserve and segregate both targets")
    print("PASS erased short logger reacquisition requires signed disposition and fresh request")


def station_call(u,k,op):
    return subprocess.run([sys.executable,"-B",str(E/"operator/evidence.py"),op,str(u.folder),*u.opt(k)],
                          text=True,capture_output=True,timeout=30,
                          env=dict(os.environ,GR86_I05_CUSTODY=str(u.station)))


def interrupted_and_concurrent(parent,public):
    from concurrent.futures import ThreadPoolExecutor
    for k in TARGETS:
        for case in ("simultaneous claims","interrupted preflight","changed journal"):
            base=parent/(k+"-"+case)
            base.mkdir()
            u=station(base,public)
            if k=="display":
                u.ok_target("logger")
            u.begin(k)
            if case=="simultaneous claims":
                u.cmd("preflight",*u.opt(k))
                with ThreadPoolExecutor(max_workers=4) as pool:
                    replies=list(pool.map(lambda _:station_call(u,k,"claim"),range(4)))
                assert sum(reply.returncode==0 for reply in replies)==1,replies
                accepted=next(reply.stdout.strip() for reply in replies if not reply.returncode)
                assert accepted==digest(u.read(k,"claim"))
                assert all(reply.returncode==1 and reply.stderr.strip() in (
                           "REJECT quarantined acquisition, preserve and segregate both targets",
                           "REJECT already written or claimed, or operation out of order")
                           for reply in replies if reply.returncode)
                print("PASS",k,case,"one valid result, three refused")
            elif case=="interrupted preflight":
                code="""import evidence,os,sys
from pathlib import Path
from custody import transition
with transition(Path(sys.argv[1]),sys.argv[2]):
    os._exit(43)
"""
                job=subprocess.run([sys.executable,"-B","-c",code,u.folder,k+"-preflight"],cwd=E/"operator",
                       timeout=12,env=dict(os.environ,GR86_I05_CUSTODY=str(u.station)))
                assert job.returncode==43
                for target in ("logger","display"):
                    result=station_call(u,target,"claim")
                    assert result.returncode==1 and result.stderr.startswith("REJECT quarantined acquisition")
                v=Unit(base,u.station,2)
                result=station_call(v,"logger","begin")
                assert result.returncode==1 and result.stderr.startswith("REJECT unit already registered")
                print("PASS",k,case,"pending hold retained and fresh run denied")
            elif case=="changed journal":
                u.doc["serial"]="SECOND"
                u.log()
                result=station_call(u,k,"preflight")
                assert result.returncode==1 and result.stderr.strip()=="REJECT changed pair or acquisition"
                u.doc["serial"]="DRY"
                u.log()
                result=station_call(u,k,"preflight")
                assert result.returncode==1 and result.stderr.startswith("REJECT quarantined acquisition")
                print("PASS",k,case,"changes rejected and pair locked against retry")


def test():
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp)
        private,public=base/"synthetic.private",base/"synthetic.pub"
        openssl("genpkey","-algorithm","Ed25519","-out",private)
        openssl("pkey","-in",private,"-pubout","-out",public)
        def disposable():
            return tempfile.TemporaryDirectory(dir=base)
        with disposable() as t:
            positive(Path(t),public)
        for k in TARGETS:
            extra=("claim-prior",) if k=="display" else ()
            for defect in ("partial-nonblank","missing","short","empty","oversized","swapped",
                           "other-capture","nonce","no-capture","nonblank","claim-nonblank",
                           "claim-capture","claim-probe","claim-request","pack-capture","pack-link",*extra):
                with disposable() as t:
                    u=station(Path(t),public)
                    if k=="display":
                        u.ok_target("logger")
                    u.begin(k)
                    hold,acquired=expired_or_changed(u,k,defect)
                    blocked(u,k,hold,acquired,defect=="partial-nonblank")
                    if k=="logger" and defect=="short":
                        disposition(u,hold,private)
        interrupted_and_concurrent(base,public)
    print("PASS",len(REFUSALS),"specific refusals, both actual offline CLIs. Synthetic captures only. No device I/O.")


if __name__=="__main__":
    check(__debug__,"disable optimization")
    test()

"""Disposable E9.20 signed station histories through the shipped offline CLI."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import zipfile

from gate_test import (E, PROFILES, Unit, station, station_call, digest, encode,
                       identity, sha256, openssl, stamp, now, check, TARGETS)
from custody import registered, HOLD, DENY

REUSE="reused I04 receipt"
UNKNOWN="unknown acquisition, begin logger first"


def erased_short(u):
    u.begin("logger")
    observed=set(u.station.glob("*/hold.json"))
    short=b"\xff"*((PROFILES["logger"][1]<<20)-1)
    cap=dict(u.read("logger","capture"),initial_sha256=sha256(short).hexdigest())
    u.file("logger","initial.bin").write_bytes(short)
    u.file("logger","capture.json").write_bytes(encode(cap))
    u.cmd("preflight",*u.opt("logger"),why="full dump length")
    hold,=set(u.station.glob("*/hold.json"))-observed
    assert (hold.parent/"logger-initial.bin").read_bytes()==short
    return hold


def authorized(u,ordinal,hold,key,reuse=None):
    signed=stamp(now())
    fresh=Unit(u.folder.parent,u.station,ordinal)
    if reuse:
        fresh.doc["after_i04"]=reuse
        fresh.log()
    ticket=fresh.folder/"disposition.json"
    ticket.write_bytes(encode(dict(
        decision="REACQUIRE ONLY",hold_sha256=sha256(hold.read_bytes()).hexdigest(),
        new_request={k:v for k,v in identity(fresh.doc).items() if k!="i04_utc"},
        reviewer="synthetic independent quality",signed_utc=signed)))
    openssl("pkeyutl","-sign","-inkey",key,"-rawin","-in",ticket,"-out",str(ticket)+".sig")
    openssl("pkeyutl","-verify","-pubin","-inkey",u.station/"quality.pub",
            "-rawin","-in",ticket,"-sigfile",str(ticket)+".sig")
    return fresh


def assert_no_claim(u):
    for k in TARGETS:
        for op in ("preflight","claim"):
            u.cmd(op,*u.opt(k),why=UNKNOWN)
        assert not u.file(k,"claim.json").exists()
    target=u.folder/"forbidden.zip"
    u.cmd("pack",str(target),why=UNKNOWN)
    assert not target.exists()


def other_pair(u,n):
    v=Unit(u.folder.parent,u.station,n)
    v.doc["unit"]=v.doc["targets"]["logger"]["mac"]=f"02:01:01:01:02:{n:02X}"
    v.doc["targets"]["display"]["mac"]=f"02:01:01:01:03:{n:02X}"
    v.doc.update(serial=f"ANOTHER-{n}",lot=f"LOT-{n}",after_i04=u.doc["after_i04"])
    v.log()
    return v


def recovered(u,key):
    a=u.doc["after_i04"]
    hold1=erased_short(u)
    b=authorized(u,2,hold1,key)
    hold2=erased_short(b)
    repeated=authorized(u,3,hold2,key,a)
    repeated.cmd("begin",*repeated.opt("logger"),why=REUSE)
    assert_no_claim(repeated)
    assert not repeated.file("logger","request.json").exists()
    print("REFUSED signed A -> B -> A. No requests, either claim or pack after two erased shorts.")
    # The same authority may commission a genuinely new acquisition. Race two
    # fully approved folders using the same new I04 but distinct I05 IDs.
    c=authorized(u,4,hold2,key)
    d=authorized(u,5,hold2,key,c.doc["after_i04"])
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda x:station_call(x,"logger","begin"),(c,d)))
    assert sorted(r.returncode for r in results)==[0,1]
    index=next(i for i,r in enumerate(results) if r.returncode==0)
    win,lose=(c,d) if index==0 else (d,c)
    assert results[1-index].stderr.strip()=="REJECT "+REUSE
    assert_no_claim(lose)
    k="logger"
    a0=win.doc["targets"][k]
    a0["first_read_utc"]=stamp(now())
    win.log()
    from prewrite import ID, erased
    raw=b"\xff"*(PROFILES[k][1]<<20)
    capture=dict(target=k,nonce=win.read(k,"request")["nonce"],first_read_utc=a0["first_read_utc"],
                 initial_sha256=erased(k),rom_held=True,**{f:a0[f] for f in ID})
    win.file(k,"initial.bin").write_bytes(raw)
    win.file(k,"capture.json").write_bytes(encode(capture))
    win.cmd("preflight",*win.opt(k))
    win.claim(k)
    win.ok_target("display")
    archive=win.folder.parent/"abc.zip"
    win.cmd("pack",str(archive))
    with zipfile.ZipFile(archive) as z:
        assert len(z.namelist())==9 and z.testzip() is None and json.loads(z.read("journal.json"))==win.doc
    os.environ["GR86_I05_CUSTODY"]=str(win.station)
    registered(win.folder,win.doc,archive.read_bytes())
    with sqlite3.connect(win.station/"ledger.sqlite3") as db:
        rows=db.execute("SELECT run,parent,pair FROM runs ORDER BY rowid").fetchall()
    assert len(rows)==3 and [p for r,p,m in rows]==[None,rows[0][0],rows[1][0]]
    assert [json.loads(m)["after_i04"] for r,p,m in rows]==[a,b.doc["after_i04"],win.doc["after_i04"]]
    assert len({json.loads(m)["acquisition_id"] for r,p,m in rows})==3
    assert hold1.exists() and hold2.exists()
    print("PASS signed A -> B -> C across process restarts. Two concurrent approvals yielded one request, both claims and one reopened archive.")
    for i,prior in enumerate((u,b,win),start=12):
        other=other_pair(prior,i)
        other.cmd("begin",*other.opt("logger"),why=REUSE)
    other.doc.update(after_i04="a"*32,acquisition_id=a)
    other.log()
    other.cmd("begin",*other.opt("logger"),why="reused I05 acquisition")
    for token in ("0"*32,"A"*32," "+a,a+" ",a.upper()[:-1]+"F"):
        other.doc.update(after_i04=token,acquisition_id="c"*32)
        other.log()
        other.cmd("begin",*other.opt("logger"),why="invalid I04/I05 receipt")
    print("REFUSED other lots reusing failed or complete receipts, cross-role IDs, noncanonical IDs and zero")
    archive_faults(win,archive.read_bytes())
    duplicate(win)
    try:
        registered(win.folder,win.doc,archive.read_bytes())
    except ValueError as e:
        assert str(e)==REUSE
    else:
        raise AssertionError("accepted a duplicated retained receipt on archive replay")
    print("REFUSED retained duplicate on archive replay")


def archive_faults(win,payload):
    """Reopen the signed, completed chain. Enforce exactly the live index."""
    path=win.station/"ledger.sqlite3"
    def deny(why):
        before=sha256(path.read_bytes()).digest()
        try:
            registered(win.folder,win.doc,payload)
        except ValueError as exc:
            assert str(exc)==why,exc
        else:
            raise AssertionError("accepted "+why)
        assert before==sha256(path.read_bytes()).digest()
        print("REFUSED archive",why)
    with sqlite3.connect(path) as db:
        for tag,rid in db.execute("SELECT name,run FROM owners ORDER BY name").fetchall():
            db.execute("DELETE FROM owners WHERE name=?",(tag,))
            db.commit()
            deny("missing station ownership history")
            db.execute("INSERT INTO owners VALUES(?,?)",(tag,rid))
            db.commit()
        db.execute("INSERT INTO packs VALUES(?,?)",("f"*64,"e"*64))
        db.commit()
        deny("orphaned station pack")
        db.execute("DELETE FROM packs WHERE pair=?",("f"*64,))
        db.commit()
    orphan=win.station/("f"*64+"-disposition.json")
    orphan.write_text("synthetic")
    deny("orphaned station history")
    orphan.unlink()
    with sqlite3.connect(path) as db:
        rid,parent,events=db.execute("SELECT run,parent,events FROM runs WHERE phase=7").fetchone()
        def alter(field,value,why):
            prior=db.execute("SELECT "+field+" FROM runs WHERE run=?",(rid,)).fetchone()[0]
            db.execute("UPDATE runs SET "+field+"=? WHERE run=?",(value,rid))
            db.commit()
            deny(why)
            db.execute("UPDATE runs SET "+field+"=? WHERE run=?",(prior,rid))
            db.commit()
        for invalid in ("[]",json.dumps(list(reversed(json.loads(events)))),
                        events.replace(json.loads(events)[1][1],"a"*64),events.replace("claim.json","other.json")):
            alter("events",invalid,"station event history mismatch")
        alter("phase",42,"invalid station phase")
        alter("hold_sha","a"*64,"inconsistent retained hold")
        assert parent
        hidden=[]
        for ext in ("-disposition.json","-disposition.json.sig"):
            original=win.station/(rid+ext)
            hidden.append((original.rename(win.folder.parent/original.name),original))
        alter("parent",None,"detached station history")
        for spare,original in hidden:
            spare.rename(original)
    for ext in ("-unclassified","-display-initial.bak"):
        extra=win.station/(rid+ext)
        extra.write_bytes(b"surplus")
        deny("unclassified station record")
        extra.unlink()
    for target in TARGETS:
        snapshot=win.station/(rid+"-"+target+"-initial")
        witness=snapshot/"observation.json"
        raw=witness.read_bytes()
        for ts,why in (("","invalid UTC timestamp"),
                       ("2100-01-01T00:00:00Z","future UTC timestamp"),
                       (win.doc["i04_utc"],"sequence clock order or UTC day"),
                       (win.doc["power_removed_utc"],"sequence clock order or UTC day")):
            witness.write_bytes(encode(dict(json.loads(raw),observed_utc=ts)))
            deny(why)
        journal=snapshot/"journal.json"
        original=journal.read_bytes()
        changed=json.loads(original)
        changed["targets"][target]["probe_id"]="other probe"
        data=encode(changed)
        journal.write_bytes(data)
        forged=json.loads(raw)
        forged["files"]["journal.json"].update(bytes=len(data),sha256=sha256(data).hexdigest())
        witness.write_bytes(encode(forged))
        deny("stale or swapped preflight")
        journal.write_bytes(original)
        witness.write_bytes(raw)
        first=snapshot/(target+"-initial.bin")
        backup=first.rename(win.folder.parent/first.name)
        deny("unexpected station observation")
        backup.rename(first)
        with first.open("r+b") as io:
            assert io.read(1)==b"\xff"
            io.seek(0)
            io.write(b"\x00")
        deny("first observation changed")
        with first.open("r+b") as io:
            io.write(b"\xff")
    registered(win.folder,win.doc,payload)
    print("PASS intact archive and read-only index controls")


def duplicate(u):
    # A pre-upgrade duplicate in a disposable station, with an internally
    # consistent row identity. There is no operator API to import such a row.
    who=dict(identity(u.doc),acquisition_id="e"*32)
    path=str(u.folder.parent/"older")
    with sqlite3.connect(u.station/"ledger.sqlite3") as db:
        db.execute("INSERT INTO runs VALUES(?,?,?,?,?,?,?,?)",
                   (digest([path,who]),path,who["acquisition_id"],encode(who),HOLD,None,"[]",None))


def corrupt(u,stage):
    if stage!="logger":
        u.ok_target("logger")
    if stage=="pack":
        u.ok_target("display")
    else:
        u.begin(stage)
        u.cmd("preflight",*u.opt(stage))
    duplicate(u)
    if stage=="pack":
        out=u.folder.parent/"forbidden"
        u.cmd("pack",str(out),why=REUSE)
        assert not out.exists()
    else:
        u.cmd("claim",*u.opt(stage),why=REUSE)
        assert not u.file(stage,"claim.json").exists()
    print("REFUSED pre-upgrade duplicate before",stage,"claim" if stage!="pack" else "archive")


def interrupted(u):
    code="""import sys,os,evidence
from pathlib import Path
from custody import transition
with transition(Path(sys.argv[1]),"logger-begin"):
    os._exit(67)
"""
    p=subprocess.run([sys.executable,"-B","-c",code,u.folder],cwd=E/"operator",
                     env=dict(os.environ,GR86_I05_CUSTODY=str(u.station)),timeout=20)
    assert p.returncode==67
    assert not u.file("logger","request.json").exists()
    other=other_pair(u,9)
    other.cmd("begin",*other.opt("logger"),why=REUSE)
    assert_no_claim(other)
    print("REFUSED interrupted admission receipt after process restart and changed pair")


def independent():
    # Execute the archived reproducer in fresh interpreters. The only variable
    # changed in memory is its target tree. No module cache crosses the boundary.
    source=E.parents[1]/"reviews/B3-E9/54cac7d/GR86_E917_Checks_54cac7d.py"
    assert sha256(source.read_bytes()).hexdigest()=="5297497b2990cdcf6c87d83320a8cd653b1eff570bbefb1255081c6a19b1c36a"
    code="""import importlib.util,sys
from pathlib import Path
spec=importlib.util.spec_from_file_location("independent",sys.argv[1])
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module.E=Path(sys.argv[2])
try:
    module.custody()
except ValueError as exc:
    step,message=exc.args[0]
    assert step[:2]==("begin","logger") and message=="REJECT reused I04 receipt\\n",exc
    print("REFUSED signed reuse on logger begin")
"""
    def replay(tree):
        job=subprocess.run([sys.executable,"-B","-c",code,source,tree],cwd=E.parents[2],timeout=60,
                           capture_output=True,text=True)
        assert job.returncode==0 and not job.stderr,job.stderr[-400:]
        return job.stdout
    assert re.fullmatch(r"after_i04 reused True Pack [a-f0-9]{64} provision\. Full inspection and chronology still required\.\n",
                        replay(E.with_name("E917")))
    assert replay(E)=="REFUSED signed reuse on logger begin\n"
    print("PASS unedited 54cac7d custody replay. E9.17 accepted the reused receipt through pack. E9.20 refused before logger request.")



def baseline():
    """Run the incoming two-byte display challenge with the candidate's station CLI."""
    import importlib.util
    source=E.parents[1]/"reviews/B3-E9/4633528/GR86_E918_Checks_4633528.py"
    assert sha256(source.read_bytes()).hexdigest()=="4ef33d7a29721a366fa655c1b684a18f8107abddd4a84e3288fbffc26500c5f1"
    spec=importlib.util.spec_from_file_location("review",source)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with tempfile.TemporaryDirectory() as name:
        root=Path(name)
        try:
            module.i918_custody(root)
        except ValueError as exc:
            args,reason=exc.args[0]
            assert args[:2]==("begin","logger") and reason=="REJECT "+DENY+"\n",exc
        else:
            raise AssertionError("mixed capture allowed")
        held,=(root/"station").glob("*/hold.json")
        for d in (held.parent,held.parent.with_name(held.parent.name+"-logger-initial")):
            assert (d/"display-initial.bin").read_bytes()==bytes([0,255])
        assert not list(root.rglob("*-claim.json")) and not (root/"simulated.zip").exists()
        assert not (root/"run-2/logger-request.json").exists()
    print("REFUSED exact 4633528 signed mixed read. Both 00 FF display copies intact. No request, claim or pack.")


def folder_hashes(root):
    return {str(p.relative_to(root)):sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file()}


def probe(u,case,key):
    u.begin("logger")
    raw=u.file("logger","initial.bin")
    cap=u.file("logger","capture.json")
    missing=case in ("missing","orphan")
    if missing:
        raw.unlink()
        if case=="missing":
            cap.unlink()
            u.doc["targets"]["logger"]["first_read_utc"]=""
            u.log()
    else:
        raw.write_bytes(b"" if case=="empty" else b"\xff"*1024)
        cap.write_bytes(encode(dict(u.read("logger","capture"),initial_sha256=sha256(raw.read_bytes()).hexdigest())))
    if case=="journal":
        u.doc["targets"]["logger"]["write_utc"]=stamp(now())
        u.log()
    if case=="display_state":
        u.doc["targets"]["display"]["checks"]["rom_held"]=True
        u.log()
    if case=="identity":
        u.doc["targets"]["logger"]["probe_id"]="other"
        u.log()
    if case in ("logger-claim.json","logger-readback.bin","logger-preflight.json","display-initial.bin",
                "display-request.json","display-capture.json","display-claim.json","display-readback.bin",
                "display-preflight.json","display-other.dat","unclassified","load_survey.json"):
        (u.folder/case).write_bytes(b"\xFF")
    u.cmd("preflight",*u.opt("logger"),why="missing or linked raw file" if missing else "full dump length")
    hold,=u.station.glob("*/hold.json")
    fresh=authorized(u,2,hold,key)
    if case=="missing":
        fresh.ok_target("logger")
        fresh.ok_target("display")
        archive=u.folder.parent/"reacquired.zip"
        fresh.cmd("pack",str(archive))
        assert zipfile.is_zipfile(archive)
        print("PASS isolated absent logger with no acquisition or claim, signed replacement, both targets and pack")
        return
    before=folder_hashes(u.folder.parent)
    fresh.cmd("begin",*fresh.opt("logger"),why=DENY)
    assert_no_claim(fresh)
    assert before==folder_hashes(u.folder.parent)
    print("REFUSED signed exception",case,"with no mutation")


def mixed_at_claim(u,stage,key):
    """An already admitted replacement must not grandfather a bad retained hold."""
    hold=erased_short(u)
    fresh=authorized(u,2,hold,key)
    if stage!="logger":
        fresh.ok_target("logger")
    if stage=="pack":
        fresh.ok_target("display")
    else:
        fresh.begin(stage)
        fresh.cmd("preflight",*fresh.opt(stage))
    hid=hold.parent.name
    mixed=bytes([0,255])
    # Model a legacy station that faithfully preserved the extra read.
    saved=json.loads(hold.read_bytes())
    saved["files"]["display-initial.bin"]=dict(status="preserved",bytes=2,all_ff=False,
                                               sha256=sha256(mixed).hexdigest())
    (hold.parent/"display-initial.bin").write_bytes(mixed)
    hold.write_bytes(encode(saved))
    with sqlite3.connect(u.station/"ledger.sqlite3") as db:
        db.execute("UPDATE runs SET hold_sha=? WHERE run=?",(sha256(hold.read_bytes()).hexdigest(),hid))
    before=folder_hashes(u.folder.parent)
    if stage=="pack":
        dest=u.folder.parent/"should-not-exist"
        fresh.cmd("pack",str(dest),why=DENY)
        assert not dest.exists()
    else:
        fresh.cmd("claim",*fresh.opt(stage),why=DENY)
        assert not fresh.file(stage,"claim.json").exists()
    assert folder_hashes(u.folder.parent)==before
    print("REFUSED retained mixed evidence before",stage,"with no mutation")


def missing_parent(u,key):
    hold=erased_short(u)
    fresh=authorized(u,2,hold,key)
    fresh.begin("logger")
    fresh.cmd("preflight",*fresh.opt("logger"))
    with sqlite3.connect(u.station/"ledger.sqlite3") as db:
        db.execute("DELETE FROM runs WHERE run=?",(hold.parent.name,))
    before=folder_hashes(u.folder.parent)
    fresh.cmd("claim",*fresh.opt("logger"),why="broken station reacquisition history")
    assert before==folder_hashes(u.folder.parent)
    print("REFUSED missing parent before logger claim with no mutation")


def incomplete(u,key,index):
    hold=erased_short(u)
    fresh=authorized(u,2,hold,key)
    fresh.begin("logger")
    fresh.cmd("preflight",*fresh.opt("logger"))
    if index:
        with sqlite3.connect(u.station/"ledger.sqlite3") as db:
            db.execute("DELETE FROM owners")
    else:
        (fresh.folder/"display-hidden.dat").write_bytes(bytes([0,255]))
    before=folder_hashes(u.folder.parent)
    fresh.cmd("claim",*fresh.opt("logger"),why="missing station ownership history" if index else "unclassified station evidence")
    assert before==folder_hashes(u.folder.parent)
    print("REFUSED incomplete owner index" if index else "REFUSED new unclassified evidence","before claim with no mutation")


def orphaned(u,key):
    hold=erased_short(u)
    fresh=authorized(u,2,hold,key)
    with sqlite3.connect(u.station/"ledger.sqlite3") as db:
        db.execute("DELETE FROM runs")
        db.execute("DELETE FROM owners")
    before=folder_hashes(u.folder.parent)
    fresh.cmd("begin",*fresh.opt("logger"),why="orphaned station history")
    assert before==folder_hashes(u.folder.parent)
    print("REFUSED orphaned station records after index and row deletion")


def extraneous_alias(u):
    u.ok_target("logger")
    u.ok_target("display")
    (u.folder/"alias").hardlink_to(u.file("logger","initial.bin"))
    dest=u.folder.parent/"should-not-exist"
    before=folder_hashes(u.folder.parent)
    u.cmd("pack",str(dest),why="unclassified station evidence")
    assert not dest.exists() and before==folder_hashes(u.folder.parent)
    print("REFUSED unexpected in-folder alias before pack with no mutation")


def station_change(u,stage):
    """The unit's local files remain valid while its station observation changes."""
    if stage!="logger":
        u.ok_target("logger")
    if stage=="pack":
        u.ok_target("display")
    else:
        u.begin(stage)
        u.cmd("preflight",*u.opt(stage))
    target="display" if stage=="pack" else stage
    saved,=u.station.glob("*-"+target+"-initial/"+target+"-initial.bin")
    assert saved.read_bytes()==u.file(target,"initial.bin").read_bytes()
    with saved.open("r+b") as f:
        f.write(b"\x00")
    if stage=="pack":
        archive=u.folder.parent/"forbidden.zip"
        u.cmd("pack",str(archive),why="first observation changed")
        assert not archive.exists()
    else:
        u.cmd("claim",*u.opt(stage),why="first observation changed")
        assert not u.file(stage,"claim.json").exists()
    print("REFUSED changed independent first observation before",stage)


def worksheet(u):
    form=u.folder/"load_survey.json"
    good=form.read_bytes()
    parsed=json.loads(good)
    parsed["windows"][0]["samples"]["first_ns"]=1
    dirty=encode(parsed)
    for bad in (b"\x00\xff",dirty,good+b" ",good.replace(b"cycle/cold",b"cycle/warm")):
        form.write_bytes(bad)
        u.cmd("begin",*u.opt("logger"),why="unexpected evidence before request")
        assert not u.file("logger","request.json").exists()
    other=u.folder.parent/"alias.json"
    other.write_bytes(good)
    form.unlink()
    for link in (form.symlink_to,form.hardlink_to):
        link(other)
        u.cmd("begin",*u.opt("logger"),why="unexpected evidence before request")
        form.unlink()
    form.write_bytes(good)
    u.begin("logger")
    u.cmd("preflight",*u.opt("logger"))
    form.write_bytes(dirty)
    before=folder_hashes(u.folder.parent)
    u.cmd("claim",*u.opt("logger"),why="unclassified station evidence")
    assert before==folder_hashes(u.folder.parent) and not u.file("logger","claim.json").exists()
    print("PASS exact blank A01 worksheet. REFUSED six altered or linked drafts and a post-read edit.")


def exception_controls(base,key,public):
    with tempfile.TemporaryDirectory(dir=base) as name:
        extraneous_alias(station(Path(name),public))
    with tempfile.TemporaryDirectory(dir=base) as name:
        orphaned(station(Path(name),public),key)
    for index in (False,True):
        with tempfile.TemporaryDirectory(dir=base) as name:
            incomplete(station(Path(name),public),key,index)
    for case in ("missing","orphan","empty","journal","display_state","identity","logger-claim.json","logger-readback.bin",
                 "logger-preflight.json","display-initial.bin","display-request.json","display-capture.json",
                 "display-claim.json","display-readback.bin","display-preflight.json","display-other.dat","unclassified","load_survey.json"):
        with tempfile.TemporaryDirectory(dir=base) as name:
            probe(station(Path(name),public),case,key)
    for stage in ("logger","display","pack"):
        with tempfile.TemporaryDirectory(dir=base) as name:
            mixed_at_claim(station(Path(name),public),stage,key)
        with tempfile.TemporaryDirectory(dir=base) as name:
            station_change(station(Path(name),public),stage)
    with tempfile.TemporaryDirectory(dir=base) as name:
        missing_parent(station(Path(name),public),key)


def test():
    baseline()
    independent()
    with tempfile.TemporaryDirectory() as d:
        base=Path(d)
        private,public=base/"synthetic.private",base/"synthetic.pub"
        openssl("genpkey","-algorithm","Ed25519","-out",private)
        openssl("pkey","-in",private,"-pubout","-out",public)
        with tempfile.TemporaryDirectory(dir=base) as name:
            worksheet(station(Path(name),public))
        exception_controls(base,private,public)
        for case in ("chain","interrupted","logger","display","pack"):
            with tempfile.TemporaryDirectory(dir=base) as name:
                u=station(Path(name),public)
                if case=="chain":
                    recovered(u,private)
                elif case=="interrupted":
                    interrupted(u)
                else:
                    corrupt(u,case)
    print("PASS full retained I04 history. No hardware access or release.")


if __name__=="__main__":
    check(__debug__,"disable optimization")
    test()

"""Disposable E9.18 signed station histories through the shipped offline CLI."""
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
from custody import registered, HOLD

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
    duplicate(win)
    try:
        registered(win.folder,win.doc,archive.read_bytes())
    except ValueError as e:
        assert str(e)==REUSE
    else:
        raise AssertionError("accepted a duplicated retained receipt on archive replay")
    print("REFUSED retained duplicate on archive replay")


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
    print("PASS unedited 54cac7d custody replay. E9.17 accepted the reused receipt through pack. E9.18 refused before logger request.")


def test():
    independent()
    with tempfile.TemporaryDirectory() as d:
        base=Path(d)
        private,public=base/"synthetic.private",base/"synthetic.pub"
        openssl("genpkey","-algorithm","Ed25519","-out",private)
        openssl("pkey","-in",private,"-pubout","-out",public)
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

"""Exercise the user-facing commands on throw-away, synthetic logger and BOX records."""
import copy
import datetime as dt
import json
from pathlib import Path
import subprocess
import shutil
from hashlib import sha256
import sys
import tempfile
import zipfile

E=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(E/"operator")]
import evidence
from prewrite import ID, PRE, digest, erased, encode, verify, check, PROFILES
from utc_time import now, stamp
from dry_unit import merged


def test():
    counter=0
    with tempfile.TemporaryDirectory() as temp:
        folder=Path(temp)/"record"
        def cmd(*args,why=None,where=folder):
            nonlocal counter
            job=subprocess.run([sys.executable,"-B",str(E/"operator/evidence.py"),args[0],str(where),*args[1:]],
                               text=True,capture_output=True)
            if why:
                check(job.returncode and why in job.stderr,(why,job.stderr[-220:]))
                counter+=1
                return
            check(not job.returncode,job.stderr[-480:])
            return job.stdout.strip()

        def challenge(k,operation,opt,mb):
            # Never "repair" a rejected run to manufacture a successful test.
            # Clone a valid synthetic history into a different throw-away directory.
            bad=shutil.copytree(folder,folder.parent/(k+"-"+operation))
            raw=bad/(k+"-initial.bin")
            with raw.open("r+b") as f:
                if operation=="preflight":
                    f.seek(-1,2)
                f.write(b"\x00")
            original=raw.read_bytes()
            cmd(operation,*opt,where=bad,why="nonblank flash")
            saved=bad/(k+"-quarantine.bin")
            info=json.loads((bad/(k+"-quarantine.json")).read_bytes())
            check(saved.read_bytes()==original==raw.read_bytes() and info["target"]==k
                  and info["mac"]==opt[2] and info["initial_sha256"]==sha256(original).hexdigest()
                  and not (bad/(k+"-"+operation+".json")).exists(),"missing original quarantine")
            raw.write_bytes(b"\xff"*(mb<<20))
            for op in ("begin","preflight","claim"):
                cmd(op,*opt,where=bad,why="quarantined acquisition")
            cmd("pack",str(bad.parent/"refused"),where=bad,why="quarantined acquisition")
            (bad/(k+"-quarantine.json")).unlink()
            cmd("claim",*opt,where=bad,why="quarantined acquisition")
            check(saved.read_bytes()==original,"preserved dump changed")
            shutil.rmtree(bad)

        cmd("draft","cold","restored")
        path=folder/"journal.json"
        journal=json.loads(path.read_bytes())
        journal.update(lot="simulation",serial="DRY",unit="02:34:56:78:AB:CD",
                       acquisition_id="1"*32,after_i04="2"*32,
                       i04_utc=stamp(now()-dt.timedelta(seconds=1)))
        def log():
            path.write_bytes(encode(journal))
        for k in ("logger","display"):
            row=journal["targets"][k]
            mac=journal["unit"] if k=="logger" else "02:99:88:77:66:55"
            label,mb,_,app,_,_=PROFILES[k]
            row.update(mac=mac,identity=label,capacity_MiB=mb,app_sha256=app,probe_id=k+"-fixture")
            row["checks"].update(dict.fromkeys(PRE,True))
            opt=(k,"--mac",mac,"--probe",row["probe_id"])
            if k=="display":
                journal["logger_power_removed_utc"]=stamp(now())
            log()
            cmd("begin",*opt[:-1],"wrong",why="live identity mismatch")
            nonce=cmd("begin",*opt)
            check(len(nonce)==64,"missing nonce")
            raw=folder/(k+"-initial.bin")
            cap=folder/(k+"-capture.json")
            row["first_read_utc"]=stamp(now())
            log()
            acquisition=dict(target=k,nonce=nonce,first_read_utc=row["first_read_utc"],rom_held=True,
                             initial_sha256=erased(k),**{f:row[f] for f in ID})
            cap.write_bytes(encode(acquisition))
            cmd("preflight",*opt,why="missing or linked")
            raw.write_bytes(b"\xff"*((mb<<20)-1))
            cmd("preflight",*opt,why="full dump length")
            raw.write_bytes(b"\xff"*(mb<<20))
            challenge(k,"preflight",opt,mb)
            cap.write_bytes(encode(dict(acquisition,nonce="b"*64)))
            cmd("preflight",*opt,why="capture identity")
            cap.write_bytes(encode(acquisition))
            cmd("claim",*opt,why="missing or linked")
            cmd("preflight",*opt)
            challenge(k,"claim",opt,mb)
            cap.write_bytes(encode(dict(acquisition,rom_held=1)))
            cmd("claim",*opt,why="acquisition changed after preflight")
            cap.write_bytes(encode(acquisition))
            cmd("claim",*opt[:-1],"other-probe",why="live identity mismatch")
            code=cmd("claim",*opt)
            cmd("claim",*opt,why="already written or claimed")
            row["claim_sha256"]=code
            row["write_utc"]=stamp(now())
            (folder/(k+"-readback.bin")).write_bytes(merged(k))
            row["readback_utc"]=stamp(now())
            row["checks"]["verified_regions"]=True
            log()
            row["verified_utc"]=stamp(now())
            log()
            row["released_utc"]=stamp(now())
            log()
            g,c=(json.loads((folder/(k+"-"+name+".json")).read_bytes()) for name in ("preflight","claim"))
            check(digest(c)==code,"claim binding")
            verify(journal,k,g,c)
            # Rehash a delayed claim so the time check, not a digest comparison, must stop it.
            stale=copy.deepcopy(g)
            age=dt.timedelta(seconds=65)
            forward=copy.deepcopy(journal)
            for field in ("i04_utc","logger_power_removed_utc"):
                if forward[field]:
                    forward[field]=stamp(dt.datetime.fromisoformat(forward[field])-age)
            a=forward["targets"][k]
            a["first_read_utc"]=stamp(dt.datetime.fromisoformat(a["first_read_utc"])-age)
            from prewrite import roster
            stale["request"]["roster"]=roster(forward,k)
            stale["request"]["opened_utc"]=stamp(dt.datetime.fromisoformat(g["request"]["opened_utc"])-age)
            stale["checked_utc"]=stamp(dt.datetime.fromisoformat(g["checked_utc"])-age)
            stale["capture"]["first_read_utc"]=a["first_read_utc"]
            late=dict(c,preflight_sha256=digest(stale))
            a["claim_sha256"]=digest(late)
            try:
                verify(forward,k,stale,late)
            except ValueError as exc:
                check("stale prewrite" in str(exc),exc)
                counter+=1
            else:
                raise AssertionError("accepted expired gate")
        journal["power_removed_utc"]=stamp(now())
        log()
        target=folder.parent/"provision"
        for k in ("logger","display"):
            check_path=folder/(k+"-capture.json")
            ok=check_path.read_bytes()
            check_path.write_text("{}")
            cmd("pack",str(target),why="acquisition changed before pack")
            check_path.write_bytes(ok)
            hard=folder/"alias"
            hard.hardlink_to(folder/(k+"-initial.bin"))
            cmd("pack",str(target),why="missing or linked")
            hard.unlink()
        cmd("pack",str(target))
        with zipfile.ZipFile(target) as z:
            check(len(z.namelist())==9 and z.testzip() is None,"reopen")
        print("PASS both actual offline CLI flows, 9 members reopened,",counter,
              "refusals. Synthetic captures only. No device I/O.")


if __name__=="__main__":
    check(__debug__,"disable optimization")
    test()

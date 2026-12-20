"""Exercise the public gap CLI with two synthetic profile-7 families and adversarial records."""
from pathlib import Path
import copy
from hashlib import sha256
import zipfile
import json
import sys
import subprocess
from tempfile import TemporaryDirectory
from reduce import E, require

D=E.with_name("E9")/"desktop"
sys.path.insert(0,str(D))
from test_replay import Writer, run, record, P


def generate(root):
    # Same epochs as the retained last feasible case in E9/desktop/test_boots.
    for session,base in enumerate((10,30),1):
        w=Writer(root,session,120+session)
        header=record("GH2",1,w.chain,1995000,P("<III",1,2,7+2**17))
        w.path.write_bytes(header+w.path.read_bytes()[32:])
        w.add("GC1",2000000,4,64,b"\0"*4,fmt="I8s")
        for i in range(112):
            t=session*4000000+i*100000
            if not i%10:
                w.add("GP1",t,1,1000000,1,t//1000000)
            if i:
                w.add("GZ1",t+110000,1,20261214,base*1000+(i-1)*100,i)
            w.add("GT2",t+110000,1,20261214,base*1000+i*100,i+1)
            w.add("GL1",t+110000,1,332000000,-1120000000,i+1,fmt="iiI")
            w.add("GV1",t+110000,1,10000,0,i+1)


def test():
    with TemporaryDirectory() as td:
        p=Path(td)
        src=p/"card"
        src.mkdir()
        generate(src)
        out=p/"decoded"
        run(src.glob("*.GR1"),out,100)
        plan=json.loads((out/"trip-template.json").read_bytes())
        goal=json.loads((E/"checks/synthetic-gap-HOLD.json").read_bytes())
        plan.update(trip=goal["trip"],unit=goal["unit"])
        a,b=plan["sessions"]
        for item in (a,b):
            item["trip"]=goal["trip"]
        base=dict(unit=goal["unit"],before=a["boot"],after=b["boot"],edge_us=100,
                  utc_start=1797206421500000,utc_end=1797206421700000)
        def probe(failure=None,source=plan,**edits):
            raw=p/"trip.json"
            raw.write_text(json.dumps(source))
            args=[sys.executable,"-B",str(E/"operator/gap.py"),str(src),str(raw)]
            for k,v in dict(base,**edits).items():
                args+=["--"+k.replace("_","-"),str(v)]
            q=subprocess.run(args,capture_output=True,text=True,timeout=20)
            if failure is None:
                require(q.returncode==0 and json.loads(q.stdout)["gap"]==goal["intervals"][0],q.stderr)
            else:
                require(q.returncode!=0 and failure in q.stderr,(failure,q.stderr))
        probe()
        scope=p/"scope.json"
        witness=dict(edge_us=100,serial="dry",clock="scope",acquisition_id="a"*32,
                     zero_utc_us=1797206406000000,alignment_error_us=50,
                     outages=[dict(before="A",after="B",utc_start=base["utc_start"],utc_end=base["utc_end"])])
        scope.write_text(json.dumps(witness))
        archive=p/"gap_proof"
        cli=[sys.executable,"-B",str(E/"operator/gap_archive.py"),str(src),str(p/"trip.json"),str(scope),str(archive)]
        packed=json.loads(subprocess.check_output(cli,timeout=20))
        require(packed["intervals"][0]["gap"]==goal["intervals"][0] and
                packed["sha256"]==sha256(archive.read_bytes()).hexdigest(),"gap seal readback")
        with zipfile.ZipFile(archive) as z:
            require(sorted(z.namelist())==["00000001.GR1","00000002.GR1","scope.json","trip.json"]
                    and z.testzip() is None and json.loads(z.read("scope.json"))==witness
                    and json.loads(z.read("trip.json"))==plan and
                    all(z.read(f.name)==f.read_bytes() for f in src.glob("*.GR1")),"gap seal sources")
        require(subprocess.run(cli,capture_output=True,timeout=20).returncode!=0 and
                sha256(archive.read_bytes()).hexdigest()==packed["sha256"],"overwritten gap proof")
        print("PASS reopened the four original A01 archive members. Overwrite refused.")
        probe("identity",before=b["boot"])
        probe("adjacent reset",before=b["boot"],after=a["boot"])
        probe("wrong unit",unit="0"*15+"6")
        probe("outside verified gap",utc_start=1797206421000000)
        probe("outside verified gap",utc_end=1797206430000000)
        probe("independent time",edge_us=0)
        fake=copy.deepcopy(plan)
        fake["sessions"][0]["sha256"][0]="0"*64
        probe("decode or clock join",fake)
        (src/"00000002.GR1").write_bytes((src/"00000002.GR1").read_bytes()[:-1])
        probe("decode or clock join")
        print("PASS fresh paired decode, UTC witness 9000000 +/- 700 us. Eight refusals. Synthetic only.")


if __name__=="__main__":
    test()

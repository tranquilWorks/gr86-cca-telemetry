"""Exercise the public gap CLI with two synthetic profile-7 families and adversarial records."""
from pathlib import Path
import copy
from hashlib import sha256
import zipfile
import json
import sys
import subprocess
from tempfile import TemporaryDirectory
E=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(E/"operator"))
from gap import require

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
        goal=json.loads((E.with_name("E916")/"checks/synthetic-gap-HOLD.json").read_bytes())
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
                result=json.loads(q.stdout)
                require(result["attribution"].startswith("UNRESOLVED") and
                        not result["automatic_release"],"invented cause or release")
                return result
            else:
                require(q.returncode==1 and q.stderr.strip()=="REJECT "+failure,(failure,q.stderr))
                print("REFUSED standalone",failure)
        result=probe()
        require(result==json.loads((E/"inspection/witness-HOLD.json").read_bytes()),
                "retained boot envelope")
        late=dict(utc_start=1797206428700000,utc_end=1797206429200000)
        probe("outage too late for restored boot",**late)
        last=result["boot_ranges"][a["boot"]]["last_bounds"][1]
        first=result["boot_ranges"][b["boot"]]["zero_bounds"][0]
        require(last==1797206421210403 and first==1797206421997650,(last,first))
        probe(utc_start=last+1,utc_end=first-1)
        probe("prior boot records overlap outage or reset",utc_start=last)
        probe("outage not guarded before restored boot",utc_end=first)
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
        require(packed["intervals"][0]["attribution"].startswith("UNRESOLVED")
                and not packed["automatic_release"],"sealed archive waived independent review")
        bad=p/"impossible"
        scope.write_text(json.dumps(dict(witness,outages=[dict(witness["outages"][0],**late)])))
        reply=subprocess.run(cli[:-1]+[str(bad)],capture_output=True,text=True,timeout=20)
        require(reply.returncode==1 and reply.stderr.strip()=="REJECT outage too late for restored boot"
                and not bad.exists(),("late outage sealed",reply))
        print("REFUSED archive outage too late for restored boot")
        print("PASS reopened the four original A01 archive members. Overwrite refused.")
        windows={}
        for key,boot,epoch,stop in (("A",a["boot"],0,15499000),("B",b["boot"],16000000,36000000)):
            windows[key]=dict(boot=boot,edge_error_us=10,reset_release_us=epoch-1000,
                              powered_through_us=stop,mapping=dict(epoch_us=epoch,ppm=0,
                                                    residual_us=2,rate_error_ppm=.5))
        scope.write_text(json.dumps(dict(witness,windows=windows)))
        live=p/"windowed"
        checked=json.loads(subprocess.check_output(cli[:-1]+[str(live)],timeout=20))
        require(checked["sha256"]==sha256(live.read_bytes()).hexdigest() and
                checked["intervals"][0]==result,"calibrated scope replay")
        with zipfile.ZipFile(live) as z:
            require(z.testzip() is None and json.loads(z.read("scope.json"))["windows"]==windows,
                    "calibrated scope readback")
        bad_case=copy.deepcopy(windows)
        bad_case["B"]["powered_through_us"]=35210000
        scope.write_text(json.dumps(dict(witness,windows=bad_case)))
        invalid=subprocess.run(cli[:-1]+[str(bad)],capture_output=True,text=True,timeout=20)
        require(invalid.returncode==1 and invalid.stderr.strip()=="REJECT session exceeds powered reset window"
                and not bad.exists(),"unguarded terminal record")
        print("PASS calibrated archive reapplied bounds, unguarded terminal record refused")
        probe("identity or unchanged boot",before=b["boot"])
        probe("expected exactly one adjacent reset",before=b["boot"],after=a["boot"])
        probe("wrong unit or manifest",unit="0"*15+"6")
        probe("outage outside verified gap",utc_start=1797206421000000)
        probe("outage outside verified gap",utc_end=1797206430000000)
        probe("independent time observations",edge_us=0)
        probe("independent time observations",utc_end=base["utc_start"])
        # Add a second family on the restored boot with no new UTC anchor.
        # Retain the decoder rejection until independent anchors return.
        restart=Writer(src,3,122)
        extra=record("GH2",1,restart.chain,20000000,P("<III",1,2,7+2**17))
        extra+=record("GB1",1,3,122,P("<QHBB",5,0,2,0))
        restart.path.write_bytes(extra)
        restart.add("GC1",21000000,4,64,b"\0"*4,fmt="I8s")
        more=copy.deepcopy(plan)
        more["sessions"].append(dict(folder="002-00000003",trip=goal["trip"],boot=b["boot"],
                                     sha256=[sha256(restart.path.read_bytes()).hexdigest()]))
        probe("fresh decode or clock join rejected",source=more)
        for i in range(12):
            t=22000000+i*100000
            if not i%10:
                restart.add("GP1",t,1,1000000,1,t//1000000)
            if i:
                restart.add("GZ1",t+110000,1,20261214,44000+(i-1)*100,i)
            restart.add("GT2",t+110000,1,20261214,44000+i*100,i+1)
            restart.add("GL1",t+110000,1,332000000,-1120000000,i+1,fmt="iiI")
            restart.add("GV1",t+110000,1,10000,0,i+1)
        more["sessions"][-1]["sha256"]=[sha256(restart.path.read_bytes()).hexdigest()]
        data=probe(source=more)
        span=data["boot_ranges"][b["boot"]]
        require(len(span["families"])==2 and span["max_us"]==23210000,"lost remount tail")
        print("PASS unanchored remount rejected, anchored restored range extends to 23210000 us")
        restart.path.unlink()
        fake=copy.deepcopy(plan)
        fake["sessions"][0]["sha256"][0]="0"*64
        probe("fresh decode or clock join rejected",fake)
        (src/"00000002.GR1").write_bytes((src/"00000002.GR1").read_bytes()[:-1])
        probe("fresh decode or clock join rejected")
        print("PASS fresh paired decode, UTC witness 9000000 +/- 700 us. Guarded edge cases and inherited refusals. Synthetic only.")


if __name__=="__main__":
    test()

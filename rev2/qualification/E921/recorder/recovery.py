"""Exercise actual worker, wired endpoint, dash and BLE payload codec without any devices."""
import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile

if not __debug__ or sys.argv[1:] not in ([],["--write"]):
    raise SystemExit("Keep assertions enabled and use --write only to record verified trials.")
import dropouts as d
sys.path.insert(0,str(d.F/"protocol"))
from rev1_codec import StorageHeartbeat

here=Path(__file__).resolve().parent
proto=d.storage.SRC/"protocol"
display=d.E/"display"/"dash"
adapter=d.adapter.split("int main(int argc")[0]


def edit(old,new):
    global adapter
    assert adapter.count(old)==1,old
    adapter=adapter.replace(old,new)


# No synthetic stale entry, no artificial producer on invalidation. The
# recorded gaps include only the events requested by the scenario.
adapter=adapter[:adapter.index(" if(session.load() && scenario")]+adapter[adapter.index(" ++fell;"):]
edit("fifo.push_back(Pending{event('P',0,1),id-1});","")
edit("bool pg(){return now()<drop || now()>=rise;}",'''bool openNow();
bool kind(const char*);
bool isDetect();
void observe();
bool pg(){return isDetect() || now()<drop || now()>=rise;}''')
edit('if(scenario=="remove-event")','if(isDetect())')
edit("if(now()>5300)throw Finished{};","observe();")
edit("return UINT64_C(200000)+","return (scenario==\"gap-extended\" ? UINT64_C(0x100000000) : 0)+UINT64_C(200000)+")
edit("return removed?HIGH:LOW;", "return openNow()?HIGH:LOW;")
edit('if(scenario=="retry-failed" || (scenario=="retry-good" && mountAttempts==1))return false;',
     'if(kind("bad") && mountAttempts<=2)return false;')
edit('if(scenario=="in-sync"', 'if(scenario=="dirty-sync"')
edit(' ++closes;', ''' if(scenario=="close-race" && !injected){injected=true;edge();}
 ++closes;''')
edit('checkAccess("write");++writeCount;', '''checkAccess("write");++writeCount;
 if(session.load() && writeCount==3){
   if(kind("io") || scenario=="close-race"){errno=EIO;return -1;}
   if(kind("full")){errno=ENOSPC;return -1;}
   if(kind("again") || kind("timeout")){errno=kind("again")?EAGAIN:ETIMEDOUT;return -1;}
 }
 if(mountAttempts==2 && session.load() && (scenario=="timeout" || scenario=="again" || scenario=="timeout-bump")){
   errno=kind("again")?EAGAIN:ETIMEDOUT;
   return -1;
 }''')
adapter+=(here/"recovery.cpp").read_text()

cases=[("pre-mount",0,0)]
cases += [("gap-"+suffix,2010,2090) for suffix in ("pg","detect","group","wrap","extended")]
cases += [("dirty-pg",1450,1470),("dirty-sync",0,0),("close-race",0,0)]
cases += [(name,low,high) for name in ("bad","io","full") for low,high in ((0,0),(1200,1220))]
cases += [("bad",800,940),("bad",955,976),("bad-bounce",1200,1220)]
cases += [(name,1200,1220) for name in ("timeout-once","again-once","timeout","again",
                                        "io-reseat","full-reseat","bad-reseat")]
cases += [(name,t,t+duration) for name,stages in
          (("bad-bump",(800,915,955)),("timeout-bump",(1100,1280,1320))) for t in stages for duration in (19,31)]
cases += [(name,1500,1540) for name in ("timeout","again")]


def build(root,source_fixture=adapter,tree=d.F,extra_wrap=()):
    for name,source in d.storage.HEADERS.items():
        path=root/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(source)
    sketch=(d.F/"cca_telemetry/cca_telemetry.ino").read_text()
    (root/"heartbeat.inc").write_text(sketch[sketch.index("static void storageHeartbeat() {"):sketch.index("void loop() {")])
    identity=json.loads((tree/"SOURCE_MANIFEST.json").read_bytes())["input_sha256"][:16]
    cmd=["g++","-std=c++17","-pthread","-Wall","-Wextra","-Werror","-fsanitize=undefined",
         "-fno-sanitize-recover=all","-DGR86_E9",f"-DGR86_SOURCE_ID=0x{identity}ULL"]
    cmd += ["-I"+str(path) for path in (root,tree/"cca_telemetry/src",proto,display)]
    cmd += ["-Wl,--wrap="+name for name in ("open","close","write","fsync","fopen",*extra_wrap)]
    cmd += [str(proto/(name+".cpp")) for name in ("frame","endpoint","live")]
    subprocess.run(cmd+["-x","c++","-","-o",root/"worker"],input=source_fixture,check=True,text=True)


def verify_payloads(rows,count):
    assert len(rows) in (5,10)
    consumer=StorageHeartbeat()
    for i in range(0,len(rows),5):
        at=i/5
        if i:
            consumer=StorageHeartbeat() # a new connection with no stale fragments
        for _,pid,payload in rows[i:i+5]:
            consumer.accept(int(pid),bytes.fromhex(payload),at)
        beat=consumer.latest(at)
        assert beat["state"]==2 and beat["restart_count"]==42
        if i:
            assert beat["dropped"]==count
        else:
            assert beat["dropped"] in (0,2**32-8)


def execute(root,name,low,high):
    folder=root/(name+str(low)+"-"+str(high))
    folder.mkdir()
    prior=folder/"AABBCCDD.GR1"
    prior.write_bytes(b"previous session")
    out=subprocess.run([root/"worker",name,str(low),str(high)],cwd=folder,timeout=8,
                       text=True,stdout=subprocess.PIPE)
    assert out.returncode==0,(name,low,high,out.stdout[-400:])
    assert prior.read_bytes()==b"previous session"
    rows=list(csv.reader(out.stdout.splitlines()))
    summary=rows[-1]
    assert summary[0]=="SUMMARY" and len(summary)==13
    mounts=[(int(r[0]),r[1]) for r in rows if r[1].startswith("mount")]
    if name.startswith("gap-") or name=="pre-mount":
        verify_payloads([r for r in rows if r[0]=="BLE"],int(summary[-2]))
        files=sorted(folder.glob("0000*.GR1"))
        starts=[11] if name=="pre-mount" else [0,61 if name=="gap-group" else 58]
        if name=="gap-wrap":
            starts=[2**32-53,5]
        for index,(path,start) in enumerate(zip(files,starts,strict=True)):
            raw=path.read_bytes()
            assert raw[58]==index+1 and len(raw)==52*32
            seq=[int.from_bytes(raw[i+4:i+8],"little") for i in range(64,len(raw),32)]
            assert seq==[(start+j)%2**32 for j in range(50)]
            subprocess.run([sys.executable,"-B",d.F/"tools/read_session.py","--family",path],
                           check=True,stdout=subprocess.DEVNULL)
    if name.endswith("-reseat"):
        assert mounts[-1][0]>=2050+30+110 and mounts[-1][1]=="mount20"
    if name.startswith(("timeout","again")):
        assert mounts[1][0]-mounts[0][0]>=500+30+110
    if name.endswith("-bump"):
        assert [r[1] for r in mounts]==["mount20","mount10"]
        assert int(summary[1])==0 and int(summary[2])==1
        assert int(summary[5])==int(name=="timeout-bump")
        assert int(summary[6])==1+int(name=="timeout-bump")
    if name in ("bad","io","full"):
        assert int(summary[1])==int(bool(low)) and int(summary[2])==0
        assert [r[1] for r in mounts]==(["mount20","mount10"] if name=="bad" else ["mount20"])
    return [name,low,high," ".join(f"{t}/{clock[-2:]}" for t,clock in mounts),*summary[1:]]


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        build(root)
        evidence=io.StringIO()
        rows=csv.writer(evidence,lineterminator="\n")
        rows.writerow("case pg_or_cd_start_ms return_ms mounts_ms_MHz pg_edges contact_edges mount_count slow_mounts seated_retries errors boot_sync_us session session_first_sync_us offline_after_start losses state".split())
        for case in cases:
            result=execute(root,*case)
            rows.writerow(result)
            print(*result)
        path=here/"recovery-HOLD.csv"
        if sys.argv[1:]:
            path.write_text(evidence.getvalue())
        assert path.read_bytes()==evidence.getvalue().encode()
        print("PASS",len(cases),"candidate recovery cases. Host only, both lots HOLD.")

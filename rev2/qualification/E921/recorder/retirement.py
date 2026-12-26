"""Challenge producer teardown and media error classification on compiled workers."""
import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import recovery as r
from prior import restore

HERE=Path(__file__).resolve().parent
HEADER=("scenario paused_at pg cd mounts_ms_MHz mount_count retries errors last_errno attempts written "
        "losses still_queued storage_state wire_available display_warning active_mount unconfirmed").split()


def harness():
    a=r.adapter.split("Dash screen;")[0]
    def edit(old,new):
        nonlocal a
        assert a.count(old)==1,old
        a=a.replace(old,new)
    edit("#include <deque>", """#include <deque>
#include <mutex>
#include <condition_variable>
#include <thread>
void onSend();
int onRead(int,int);
void timerCheck();
bool faultAt(const char*);""")
    edit("int64_t esp_timer_get_time(){return","int64_t esp_timer_get_time(){timerCheck();return")
    edit("if(pin==board::coreRailsGood)return pg()?HIGH:LOW;",
         "if(pin==board::coreRailsGood)return onRead(pin,pg()?HIGH:LOW);")
    edit("return openNow()?HIGH:LOW;","return onRead(pin,openNow()?HIGH:LOW);")
    edit("int xQueueSend(QueueHandle_t,const void* sample,unsigned ticks){",
         "int xQueueSend(QueueHandle_t,const void* sample,unsigned ticks){onSend();")
    edits=(('checkAccess("write");++writeCount;', 'session.load()?"write":"header"'),
           ('++syncCount;', 'session.load()?"sync":"metadata"'),
           ('checkAccess("open");++openAttempts;', '"open"'),
           ('const int rc=__real_close(fd);', '"close"'))
    for point,op in edits:
        edit(point,point+'\n if(faultAt('+op+'))return -1;')
    return a+(HERE/"retirement.cpp").read_text()


def scenarios():
    for point in ("write","sync","header","metadata"):
        for fault in ("io","full","timeout","again"):
            for pin in ("pg","cd"):
                yield f"after-{point}-{fault}-{pin}",0
        for pin in ("pg","cd"):
            yield f"during-{point}-io-{pin}",0
        for close in ("io","full"):
            yield f"pair-{point}-{close}",0
        yield f"after-{point}-timeout-reseat-250-cd",0
        yield f"after-{point}-timeout-reseat-480-cd",0
    for pin in ("pg","cd"):
        yield "during-open-io-"+pin,0
        for moment in ("first","sync"):
            yield f"observer-{moment}-{pin}",0
    for event,count in (("one",1),("fd",7),("fix",3),("oil",8)):
        for stop in range(count):
            for outcome in ("io","full","held-pg","held-cd","remount-pg","remount-cd"):
                yield f"send-{event}-{outcome}",stop


def execute(root,name,stop,*,trace=None):
    folder=root/(name+"-"+str(stop))
    folder.mkdir()
    old=folder/"AABBCCDD.GR1"
    old.write_bytes(b"previous session")
    result=subprocess.run([root/"worker",name,str(stop)],cwd=folder,timeout=8,
                          text=True,capture_output=True)
    assert result.returncode==0,(name,stop,result.stdout[-280:],result.stderr[-450:])
    assert old.read_bytes()==b"previous session"
    rows=list(csv.reader(result.stdout.splitlines()))
    if trace is not None:trace.extend(rows)
    raw=rows[-1]
    assert raw[0]=="FINAL" and len(raw)==16,raw
    vals=list(map(int,raw[1:]))
    mounts=[f"{row[0]}/{row[1][-2:]}" for row in rows if row[1].startswith("mount")]
    assert len(mounts)==vals[2]
    events=lambda label:[int(row[0]) for row in rows if row[1]==label]
    if "-reseat-" in name:
        duration=int(name.split("-")[-2])
        assert len(events("loss"))==1
        assert events("enable")[1]>=events("loss")[0]+duration+30
    for i,on in enumerate(events("enable")[1:]):
        assert on-events("off")[i]>=150
    if vals[3]:
        assert events("enable")[-1]-events("off")[len(mounts)-2]>=500
    assert len(events("loss"))==vals[0]+vals[1]
    records=[row for row in rows if row[0]=="BLE"]
    assert len(records)==5
    radio=r.StorageHeartbeat()
    for i,(_,pid,payload) in enumerate(reversed(records)):
        radio.accept(int(pid),bytes.fromhex(payload),i*.01)
    snap=radio.latest(.05)
    assert snap["dropped"]==vals[8] and snap["errno"]==vals[5]
    assert radio.latest(2) is None
    if name.startswith("after-"):
        assert sum(row[1]=="timer-after-error" for row in rows)==1
    return [name,stop,*vals[:2]," ".join(mounts),*vals[2:]]


def sweep(before):
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)
        tree=restore(root) if before else r.d.F
        src=json.loads((tree/"SOURCE_MANIFEST.json").read_bytes())["input_sha256"]
        r.build(root,harness(),tree)
        rows=[execute(root,*case) for case in scenarios()]
        print("PRIOR" if before else "CANDIDATE",src[:16],len(rows),"worker races",flush=True)
        return rows


def audit(old,new):
    assert len(old)==len(new)==176
    assert len(set(tuple(x[:2]) for x in new))==len(new)
    seen={}
    for before,row in zip(old,new,strict=True):
        assert before[:2]==row[:2]
        (name,stop,pg,cd,mounts,n,retries,errors,last,attempts,written,
         lost,pending,state,wire,light,generation,unconfirmed)=row
        assert pg+cd==int(name.endswith(("-pg","-cd"))) and cd==int(name.endswith("-cd"))
        # The only successful data syncs in this fixture cover exactly 50
        # records per healthy mount, counted separately from headers. A
        # fully written batch whose sync failed still belongs in loss.
        assert not pending and unconfirmed<=written
        assert lost==attempts-(written-unconfirmed)
        assert light==bool(lost) and wire==int("held-pg" not in name)
        assert mounts.startswith("754/20") and len(mounts.split())==n
        assert not retries or mounts.endswith("/10")
        if n==2:
            times=[int(q.split("/")[0]) for q in mounts.split()]
            assert times[1]-times[0]>=(500 if retries else 150)+30+110
        def count(label):
            seen[label]=seen.get(label,0)+1
        operation=name.split("-")[1]
        if name.startswith("send-"):
            size={"one":1,"fd":7,"fix":3,"oil":8}[operation]
            assert 0<=stop<size and lost==14+size and not unconfirmed
            if "remount" in name:
                assert (n,errors,generation,written)==(2,0,2,50)
                assert before[11]==lost and not before[12]
                count("remount")
            else:
                assert n==1 and not generation and not written and not retries
                assert before[12]==size-stop and before[11]+before[12]==lost
                if "held" in name:
                    assert state==(5 if cd else 3) and not errors and not last
                else:
                    assert errors==1 and (state,last)==((6,28) if "-full" in name else (7,5))
                count("stranded")
            continue
        if name.startswith("observer-"):
            assert before[5]==3 and before[16]==3 and before[2:4]==row[2:4]
            assert n==generation==2 and attempts==written==100 and not (errors or last or lost)
            count("stale")
            continue
        first={"open":0,"header":0,"metadata":0,"write":14,"sync":50}[operation]
        assert unconfirmed==(50 if operation=="sync" else 0)
        if name.startswith("during-"):
            assert (n,retries,errors,last)==(2,0,0,0) and before==row
            assert generation==(1 if operation=="open" else 2)
            assert written==50+unconfirmed and lost==first
            count("interrupted")
            continue
        if "reseat" in name:
            assert n==2 and not retries and mounts.endswith("/20")
            assert errors==1 and last==110 and generation==2
            assert written==50+unconfirmed and lost==first
            count("reinserted")
            continue
        assert not generation
        assert attempts==lost and written==unconfirmed
        if "-timeout-" in name or "-again-" in name:
            assert (n,retries,errors,last,state)==(2,1,2,110 if "-timeout-" in name else 11,7)
            assert lost==first+14 and before[5]==3 and before[7]==1
            count("retry")
        else:
            assert n==1 and not retries and errors==1 and lost==first
            assert (state,last)==((6,28) if "-full" in name else (7,5))
            assert before[5]==2 and before[16]
            if name.startswith("pair-"):
                assert before[6:9]==[1,1,110]
                count("hard-close")
            else:
                assert before[6:9]==[0,0,0]
                count("hard-return")
    assert seen=={"hard-return":16,"retry":16,"hard-close":8,"interrupted":10,"reinserted":8,
                  "stale":4,"stranded":76,"remount":38},seen
    print("PASS",len(new),"races",seen,"HOLD. No device I/O.")


if __name__=="__main__":
    old=sweep(True)
    new=sweep(False)
    audit(old,new)
    for name,rows in (("retirement-control",old),("retirement",new)):
        stream=io.StringIO()
        out=csv.writer(stream,lineterminator="\n")
        out.writerow(HEADER)
        out.writerows(rows)
        path=HERE/(name+"-HOLD.csv")
        if sys.argv[1:]:
            path.write_text(stream.getvalue())
        assert path.read_text()==stream.getvalue()

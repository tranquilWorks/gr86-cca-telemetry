"""Place deterministic producer, interrupt and worker barriers at first admission."""
import csv
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import retirement
from prior import pre_publication

HERE=Path(__file__).resolve().parent
SOURCE="6fd3628fe62e5d35f11524551aaabc1a4b5db21775faf836b55149d9287765b3"
POINTS=("before","between","latched","published","closing","retired","snapshotted","old-ticket","announced")
API=("one","eight","fd","fix","oil")
EDGES=("pg","cd","pg-cd","cd-pg")
COLUMNS=("source family point event API order pg cd attempts written offline after_start abandoned "
         "expected reports wire dashboard generation contended").split()


def splice(src,left,right):
    assert src.count(left)==1,left
    return src.replace(left,right)


def instrument(root,fw,current):
    # Only add scheduler probes. Check that taking them back out reproduces
    # the included production translation unit byte for byte.
    path=fw/"cca_telemetry/src/recording/recorder.cpp"
    original=src=path.read_text()
    edits=[]
    def at(needle,call,before=True):
        nonlocal src
        add=" ::"+call+"; "
        assert add not in src
        src=splice(src,needle,(add+needle) if before else (needle+add))
        edits.append(add)
    at("publishMark(generation,0);","workerPoint(0,generation)",False)
    at("session.store(generation);","workerPoint(1,generation)",False)
    at("admissionStarted.store(true);","workerPoint(2,generation)",False)
    at("cardState.store(REV1_SD_READY);","workerPoint(3,generation)")
    at("session.store(0);","workerPoint(4,generation)")
    at("session.store(0);","workerPoint(5,generation)",False)
    at("return {observed && media::valid()?observed:0,started};" if current else
       "return {activeSession(),started};","pauseClient(6)")
    at("submitting.store(ticket.id);","pauseClient(7)")
    at("submitting.store(ticket.id);","pauseClient(8)",False)
    check=src
    for edit in edits:check=check.replace(edit,"")
    assert check==original
    # Keep the original relative-header search base in the disposable include.
    src=re.sub(r'^#include "([^"]+)"',lambda m:'#include "'+str(path.parent/m[1])+'"',
               src,flags=re.MULTILINE)
    (root/"instrumented.inc").write_text(src)
    a=retirement.harness()
    def edit(left,right):
        nonlocal a
        a=splice(a,left,right)
    edit('#include "recording/recorder.cpp"',r'''#include <driver/gpio.h>
#undef portENTER_CRITICAL_ISR
#undef portEXIT_CRITICAL_ISR
#undef portENTER_CRITICAL
#undef portEXIT_CRITICAL
void fakeEnter(int*);
void fakeExit(int*);
#define portENTER_CRITICAL_ISR(p) fakeEnter(p)
#define portEXIT_CRITICAL_ISR(p) fakeExit(p)
#define portENTER_CRITICAL(p) fakeEnter(p)
#define portEXIT_CRITICAL(p) fakeExit(p)
void workerPoint(unsigned,unsigned);
void pauseClient(unsigned);
void priorEdge();
void checkProbe();
#include "instrumented.inc"''')
    edit("if(producing && pos++==stopAt)pauseOwner();","if(producing)++pos;")
    edit("void observe(){","void observe(){priorEdge();")
    edit("assert(!peer.joinable() && !awaitTimer);","checkProbe();assert(!peer.joinable() && !awaitTimer);")
    edit("return isDetect() || now()<drop || now()>=rise;",
         'return (scenario.find("-pg")==std::string::npos && scenario.find("-quiet")==std::string::npos) || now()<drop || now()>=rise;')
    edit("if(isDetect())cdLoss(nullptr);else pgLoss(nullptr);",r'''
 if(scenario.find("-pg-cd")!=std::string::npos){pgLoss(nullptr);eventLog("loss");cdLoss(nullptr);}
 else if(scenario.find("-cd-pg")!=std::string::npos){cdLoss(nullptr);eventLog("loss");pgLoss(nullptr);}
 else if(isDetect())cdLoss(nullptr);else pgLoss(nullptr);''')
    a+="\nconstexpr bool publicationFixed="+("true" if current else "false")+";\n"
    a+=(HERE/"publication.cpp").read_text()
    retirement.r.build(root,a,fw)


def scenarios():
    for family in (1,2):
        for point in range(9):
            for event in EDGES:
                for api in API if point==1 else ("eight",):
                    for advance in (False,True) if point==1 else (False,):
                        yield family,point,event,api,advance
            if point in (0,1,2,3,6):
                yield family,point,"quiet","eight",False


def run(root,family,point,event,api,advance):
    name="pub-"+api+("-admit" if advance else "")+"-"+event
    stop=10*family+point
    # Reuse all native status adapters, including GET_STATUS, the dash
    # decoder and a complete 5-packet BLE heartbeat in reverse PID order.
    lines=[]
    row=retirement.execute(root,name,stop,trace=lines)
    _,_,pg,cd,_,n,retries,err,last,attempts,written,lost,pending,_,wire,warning,active,tail=row
    [[_,o,late,retired,busy,mark]]=[x for x in lines if x[0]=="PROBE"]
    early,after,abandoned,busy,mark=map(int,(o,late,retired,busy,mark))
    assert attempts==written+early+abandoned and lost==after+abandoned
    assert not (retries or err or last or pending or tail) and wire and mark
    assert (n,active)==(family+(event!="quiet"),)*2,row
    assert (pg,cd)==tuple(n-1 if pin in event or (pin=="pg" and event=="quiet") else 0 for pin in ("pg","cd"))
    expected=attempts-written
    if family==1:
        # Only the first of eight producer calls starts before publication
        # when paused just after the snapshot. The other seven start later.
        if point==0:expected=0
        if point==6:expected-=min(early,1)
    return [family,POINTS[point],event,api,"admit-first" if advance else "quiet" if event=="quiet" else "loss-only",pg,cd,
            attempts,written,early,after,abandoned,expected,lost,wire,warning,active,busy]


def suite(current):
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        tree=retirement.r.d.F if current else pre_publication(root)
        ident=json.loads((tree/"SOURCE_MANIFEST.json").read_text())["input_sha256"]
        if current:assert ident==SOURCE
        subprocess.run([sys.executable,"-B",tree/"tools/update_manifest.py"],check=True,capture_output=True)
        instrument(root,tree,current)
        results=[]
        for case in scenarios():
            try: results.append([ident[:16],*run(root,*case)])
            except Exception as exc: raise AssertionError(case) from exc
        return results


def main():
    before=suite(False)
    after=suite(True)
    assert len(before)==len(after)==len(set(tuple(r[1:6]) for r in after))
    n=dark=0
    for prev,now in zip(before,after,strict=True):
        assert prev[1:6]==now[1:6]
        _,family,where,edge,api,order,pg,cd,attempts,written,offline,late,abandoned,expected,losses,wire,warning,active,busy=now
        assert losses==expected and warning==int(bool(losses)),now
        assert busy==int(family==1 and where=="between")
        if family==1 and where=="before":
            assert offline==8 and not losses,now
        elif family==1 and where=="snapshotted":
            assert offline==(1 if edge=="quiet" else 8) and losses==offline-1,now
        elif edge=="quiet":
            assert not losses or (family==2 and where in ("before","snapshotted")),now
        elif where=="old-ticket":
            assert losses==1 and abandoned==1,now
        elif api=="eight":
            assert losses==8*(1+(order=="admit-first")),now
        miss=family==1 and where=="between" and edge!="quiet"
        assert (prev[13]!=prev[14])==miss,prev
        if miss:
            n+=1
            dark+=int(prev[16]==0)
            assert prev[13]-prev[14]==dict(one=1,eight=8,fd=7,fix=3,oil=3)[api]
        assert not prev[-1]
    assert (n,dark)==(40,20)
    text=io.StringIO()
    writer=csv.writer(text,lineterminator="\n")
    writer.writerow(COLUMNS)
    writer.writerows(before+after)
    out=HERE/"publication-HOLD.csv"
    if sys.argv[1:]==["--write"]:out.write_bytes(text.getvalue().encode())
    else:assert text.getvalue().encode()==out.read_bytes()
    print("PASS",len(after),"first admission and remount orders per source. Prior",n,"misses,",dark,
          "dark. Candidate zero. Host barriers only, hardware HOLD.")


if __name__=="__main__":
    if not __debug__ or sys.argv[1:] not in ([],["--write"]):raise SystemExit("use [--write] with assertions")
    main()

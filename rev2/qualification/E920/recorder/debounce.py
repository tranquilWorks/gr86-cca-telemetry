"""Preempt a real worker after the last GPIO sample before a dwell deadline."""
import csv
import errno
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import recovery as r
from prior import pre_debounce


HERE=Path(__file__).resolve().parent
COLS=("build path width_ms pause_at_ms pause_ms dwell_ms pause_site "
      "drop_ms restore_ms resume_ms exit_ms pg cd mounts seated_retries "
      "errors last_errno card_state accepted").split()


def adapter():
    source=r.adapter.split("int main(int argc")[0]
    def replace(a,b):
        nonlocal source
        assert source.count(a)==1,a
        source=source.replace(a,b)
    replace("int64_t esp_timer_get_time(){return",
            "int samplePin(int,int);void timerEdge();int64_t esp_timer_get_time(){timerEdge();return")
    replace("return openNow()?HIGH:LOW;", "return samplePin(pin,openNow()?HIGH:LOW);")

    # An intervening closure is interrupt-silent. Reopening increments
    # the production epoch while the task is still paused.
    replace("  if(isDetect())return now()>=drop && now()<rise;", """
  if(scenario.find("-double")!=std::string::npos && now()>=rise+3 && now()<rise+31)return true;
  if(isDetect())return now()>=drop && now()<rise;""")
    replace("void observe(){", """void observe(){
  if(scenario.find("-double")!=std::string::npos && now()==rise+3)edge();""")
    replace('scenario=="timeout-bump"', 'kind("again-bump") || kind("timeout-bump") || kind("again-pg") || kind("timeout-pg")')
    return source+(HERE/"debounce.cpp").read_text()


def execute(root,case):
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        cwd=Path(tmp)
        original=cwd/"AABBCCDD.GR1"
        original.write_bytes(b"previous session")
        run=subprocess.run([root/"worker",*map(str,case)],cwd=cwd,text=True,capture_output=True,timeout=10)
        assert not run.returncode,(case,run.stdout[-250:],run.stderr[-400:])
        assert original.read_bytes()==b"previous session"
        rows=list(csv.reader(run.stdout.splitlines()))
        assert rows[-1][0]=="CHECK" and len(rows[-1])+6==len(COLS)
        state=list(map(int,rows[-1][1:]))
        events=lambda event:[int(x[0])for x in rows if x[1]==event]
        starts,ends=events("enable"),events("off")
        for i,on in enumerate(starts[1:]):
            assert on-ends[i]>=150
        return state,starts,ends


def run(prior):
    with tempfile.TemporaryDirectory() as at:
        root=Path(at)
        src=pre_debounce(root) if prior else r.d.F
        identity=json.loads((src/"SOURCE_MANIFEST.json").read_bytes())["input_sha256"][:16]
        r.build(root,adapter(),src)
        rows=[]
        def sample(*case):
            vector,on,off=execute(root,case)
            rows.append([identity,*case,*vector])
            return vector,on,off
        stale_terminal=stale_removal=stale_dwell=0
        for name in ("io","full","bad","timeout","again"):
            transient=name in ("timeout","again")
            base=2 if transient or name=="bad" else 1
            for width,pause in ((18,9),(26,0),(26,9),(29,9),(31,9),(32,0),(33,0),(40,9)):
                v,on,off=sample(name+"-bump",width,25,pause,0,0)
                start,end,resume,done,pg,cd,mounts,retries,errors,err,state,renewed=v
                assert end-start==width and not pg and cd==1
                assert retries==int(transient) and errors==1+int(transient)
                if name!="bad":
                    assert err==dict(io=errno.EIO,full=errno.ENOSPC,timeout=errno.ETIMEDOUT,
                                     again=errno.EAGAIN)[name]
                if transient:
                    assert on[1]-off[0]>=500
                if 25<width and pause:
                    assert resume==start+25+pause
                stale=25<width<32 and bool(pause)
                stale_terminal+=int(renewed and width<32)
                assert renewed==int(width>=33 or (prior and stale)),(name,width,pause,v)
                assert mounts==base+renewed and len(on)==mounts
                if renewed:
                    assert on[-1]>=end+30 and state==1
                else:
                    assert state==(2 if name=="full" else 3)
            # Even two separate high islands cannot jointly release
            # a terminal latch. The rising edge occurs during suspension.
            for point in (0,2):
                for width in (26,29):
                    v,on,off=sample(name+"-bump-double",width,25,9,0,point)
                    assert v[5]==2 and not v[4] and v[2]==v[0]+34
                    stale=bool(prior and point==2)
                    assert v[-1]==int(stale) and len(on)==base+int(stale),(name,width,point,v)
                    stale_terminal+=v[-1]
            for width in (1,30,400):
                v,on,off=sample(name+"-pg",width,0,0,0,0)
                assert v[4:6]==[1,0] and len(on)==base and not v[-1]
        # Preempt between the GPIO register read and its return, or
        # just before a timer read, on both sides of the 30 ms boundary.
        for timer in (0,1):
            for offset in (0,5,25,30,32):
                for width in (1,20,26,29,30,31,32,33,40,65):
                    v,_,_=sample("open-bump",width,offset,9,0,timer)
                    accepted=v[-1]
                    if accepted:
                        assert v[3]>=32
                        if width<=32:
                            stale_removal+=1
                            assert prior and v[2]>=32
                    if width>=65:
                        assert accepted
        # Observe the qualified contact and powered dwell directly.
        # The worker independently rechecks the lease before use.
        for timer in (0,1):
            for name in ("closed-pg","closed-bump"):
                for duration in (30,110):
                    for offset in (0,5,duration-5,duration,duration+5):
                        for width in (0,1,20):
                            v,_,_=sample(name,width,offset,9,duration,timer)
                            if not width:
                                assert v[-1] and v[3]>=duration+2
                            elif v[4]+v[5]:
                                assert v[4]+v[5]==1
                                if v[-1]:
                                    stale_dwell+=1
                                    assert prior and v[2]>=duration+2
        print("CONTROL" if prior else "CANDIDATE",identity,len(rows),"cases",
              stale_terminal,"false remounts",stale_removal,"false removals",
              stale_dwell,"stale dwell returns")
        assert stale_terminal==(25 if prior else 0)
        assert stale_removal==(7 if prior else 0) and stale_dwell==(24 if prior else 0)
        assert len(rows)==295
        return rows


if __name__=="__main__":
    data=io.StringIO()
    out=csv.writer(data,lineterminator="\n")
    out.writerow(COLS)
    for prior in (True,False):
        out.writerows(run(prior))
    target=HERE/"debounce-HOLD.csv"
    if sys.argv[1:]:
        target.write_text(data.getvalue())
    assert target.read_text()==data.getvalue()
    print("PASS terminal removal, insertion and powered dwell under worker preemption. HOLD.")

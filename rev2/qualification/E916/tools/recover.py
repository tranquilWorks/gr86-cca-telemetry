"""Expose actual E9 SD attempt timers in disposable host tests, including failed media."""
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
from reduce import E, require, hash16, csvdata, write, records

F=E.with_name("E9")/"firmware-source/firmware/rev1"
SRC=F/"tests/test_storage_worker.py"
REC=F/"cca_telemetry/src/recording/recorder.cpp"
OUTPUT=E/"checks/attempts-HOLD.csv"


EXTEND=("retry-good","retry-removed","power-bounce","detect-bounce")


def run(stay=False):
    require(hash16(SRC.read_bytes())=="5c066fe2dc0bf3b0faa6127ed8877cb592ad17fe51af20f9d0df06cc45053a83"
            and hash16(REC.read_bytes())=="66ca04526fdd2a986d2684c9a952cf64722447be152e497729c9fce705e99635","worker digest")
    spec=importlib.util.spec_from_file_location("storage16",SRC)
    fixture=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixture)
    def change(old,new):
        require(fixture.FIXTURE.count(old)==1,"fixture anchor")
        fixture.FIXTURE=fixture.FIXTURE.replace(old,new)
    # Preserve the separate stock wraparound suite. Compare the cases here at the
    # same cold-boot clock origin for an additive time budget at the F1 crossing.
    change('(scenario=="normal" ? UINT64_C(200000) : UINT64_C(0xfffe0000))','UINT64_C(200000)')
    change(' try{callback(nullptr);return 2;}catch(const Finished&){}',r'''
#ifdef GR86_E9
 assert(board::pcbProfile==7);
 recording::identify(0x123456,0xabcdef,5);
#endif
 try{callback(nullptr);return 2;}catch(const Finished&){}
 for (unsigned i=0; i<attemptCount.load() && i<maxAttempts; ++i){
   auto& a=attempts[i];
   printf("ATT,%u,%u,%u,%u,%u,%u,%u,%u\n",i+1,workerUs.load(),a.detect.load(),a.enable.load(),
          a.access.load(),a.mounted.load(),a.data.load(),a.sync.load());
 }
''')
    if stay:
        change("else if(uint32_t(clockMs-started)>1750)removed=true;",
               "else if(uint32_t(clockMs-started)>4300)removed=true;")
    unit=fixture.StorageWorker
    unit.setUpClass()
    rows=[]
    try:
        for name in ("normal","retry-good","retry-removed","retry-failed","seated-data","seated-sync","seated-persistent",
                     "power-bounce","detect-bounce","header","sync"):
            if stay and name not in EXTEND:
                continue
            with tempfile.TemporaryDirectory() as td:
                previous=Path(td)/"AABBCCDD.GR1"
                previous.write_bytes(b"previous session")
                q=subprocess.run([unit.e9,name],cwd=td,capture_output=True,text=True,timeout=10)
                require(q.returncode==0,(name,q.stderr[-380:]))
                require(previous.read_bytes()==b"previous session","session loss")
                for line in q.stdout.splitlines():
                    if line.startswith("ATT,"):
                        n,w,d,e,a,m,b,s=map(int,line.split(",")[1:])
                        rows.append(dict(scenario=name+("-stays" if stay else ""),attempt=n,worker=w,detect=d,enable=e,access=a,mount=m,
                                         first_write=b,durable_sync=s,status="SYNTHETIC HOLD"))
    finally:
        unit.tmp.cleanup()
    return rows


def verify(rows):
    timing=records((E.with_name("E912")/"checks/power/restart.csv").read_bytes())
    upper=max(float(r["ESP_reset_release_budget_ms"]) for r in timing)
    require(1200<upper<1400,upper)
    for name in sorted({r["scenario"] for r in rows}):
        matches=[r for r in rows if r["scenario"]==name]
        synced=[int(r["durable_sync"]) for r in matches if int(r["durable_sync"])]
        for i,r in enumerate(matches,1):
            require(int(r["attempt"])==i and int(r["worker"])==200000,(name,"clock"))
            if int(r["durable_sync"]):
                require(0<int(r["detect"])<int(r["enable"])<int(r["access"])<=int(r["mount"])<=
                        int(r["first_write"])<int(r["durable_sync"]),(name,r))
        broken=name in EXTEND or name in ("retry-failed","seated-persistent","header","sync")
        require(bool(synced)!=broken,(name,synced))
        if name.startswith(("retry-","seated-","power-","detect-")):
            require(len(matches)==2 and int(matches[0]["durable_sync"])==0,(name,matches))
        if synced:
            spare=5000000-upper*1000-synced[0]
            require(spare>0, "SD exceeds five-second budget")
            print(name,synced[0],"us, spare before additional delays and errors",round(spare,3),"us")
        else:
            print(name,"NO SYNC. Block.")
    require(len({r["scenario"] for r in rows})==15,"scenario coverage")


if __name__=="__main__":
    require(__debug__,"disable optimization")
    if sys.argv[1:]!=["--read"]:
        data=run()+run(stay=True)
        verify(data)
        write(OUTPUT,csvdata(data),sys.argv[1:]==["--write"])
    else:
        verify(records(OUTPUT.read_bytes()))

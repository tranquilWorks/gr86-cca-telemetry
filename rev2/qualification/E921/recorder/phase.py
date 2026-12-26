"""Two real source configurations, with a GPIO and IDF register adapter only."""
import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import recovery as r
from prior import pre_phase

here=Path(__file__).resolve().parent
prefix=r.d.storage.FIXTURE.split("int main(")[0]
a=prefix[:prefix.index("sdmmc_dev_t SDMMC={};")]
b=prefix[prefix.index("sdmmc_host_t bound{};"):]
b=b.replace(" assert(freq==(slow?10000u:20000u));"," (void)slow; assert(freq==10000 || freq==20000);")
source=a+(here/"phase.cpp").read_text()+b+(here/"phase-main.cpp").read_text()
def faults(rate):
    yield from ("bad-h","bad-d","bad-pll","before-pg","before-cd","before-active","unexpected-enable",
                "foreign-clock","before-dout","before-din","before-core","before-slot","before-xtal",
                "before-counter","before-duty","before-d","stale-disabled","stale-phase")
    for n in (1,2,3):
        for name in ("pg","cd","mask","native","missing","wait","switch","slot","arg","port","data"):
            yield f"{name}-{n}"
        if n>1:
            yield f"dout-{n}"
    if rate==20000:
        yield from ("settle-pg","settle-cd","settle-dout","settle-din","settle-unknown","settle-enable")
    if rate!=400:
        for name in ("pg","cd","mask","native","dout"):
            yield f"{name}-4"

def cases(before):
    for speed in (10000,20000):
        yield speed,"clean",speed
        if before:
            yield speed,"native-4",speed
        else:
            for rate in (400,320,speed):
                for name in faults(rate):
                    yield rate,name,speed

output=io.StringIO()
writer=csv.writer(output,lineterminator="\n")
writer.writerow("input_sha256 inject_khz injection mount_khz accepted native_starts commands phase_writes dout observed_edges failed_mount_stale_access next_four_phase_writes".split())
for prior in (True,False):
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        tree=pre_phase(root) if prior else r.d.F
        sha=json.loads((tree/"SOURCE_MANIFEST.json").read_text())["input_sha256"]
        r.build(root,source,tree)
        tasks=list(cases(prior))
        assert len(tasks)==len(set(tasks))
        for rate,name,speed in tasks:
            cmd=[root/"worker",str(rate),name,str(speed)]
            run=subprocess.run(cmd,cwd=root,capture_output=True,text=True,timeout=10)
            assert run.returncode==0, (cmd,run.stderr)
            row=list(map(int,run.stdout.strip().split(",")))
            assert len(row)==8 and row[0]==(name=="clean") and row[-1]==(0 if prior else 2)
            assert row[6]==(-1 if name=="clean" else int(prior))
            assert row[5]==int("-pg" in name or "pg-" in name or "-cd" in name or "cd-" in name)
            writer.writerow((sha,rate,name,speed,*row))
        print("Prior" if prior else "Candidate",sha[:16],len(tasks),"clock sequences")
path=here/"phase-HOLD.csv"
if sys.argv[1:]:
    path.write_text(output.getvalue())
assert path.read_text()==output.getvalue()
print("HOLD. Ordered register and callback model only. Physical launch and sampling pending.")

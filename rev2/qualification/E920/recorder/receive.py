"""S3 APB synchronizer, routing and readback challenges on the real worker."""
import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import recovery as r
from prior import pre_sync


HERE=Path(__file__).resolve().parent
prefix=r.d.storage.FIXTURE.split("int main(")[0]
a=prefix[:prefix.index("sdmmc_dev_t SDMMC={};")]
b=prefix[prefix.index("sdmmc_host_t bound{};"):]
b=b.replace(" assert(freq==(slow?10000u:20000u));"," (void)slow; assert(freq==10000 || freq==20000);")
model=(HERE/"phase.cpp").read_text()
model=model.replace(" ++starts;",' ++starts;\n if(rate==400 && gate==3)disturb("before-idle");')
model=model.replace('   ++io;', '   ++io;\n   if(io==1)disturb("after-idle");\n   if(io==4)disturb("after-data");')
source=(a+'void disturb(const char* step);\n'+model+b+
        (HERE/"phase-main.cpp").read_text().split("int main(")[0]+(HERE/"receive.cpp").read_text())


def cases(prior):
    route="filter direction iomux matrix invert wrong-pad dfs off-frequency".split()
    sync="first second bypass reversed same".split()
    for speed in (10000,20000):
        yield speed,"clean","none",0
        for pad in (0,1):
            for fault in route:
                yield speed,"setup",fault,pad
            if prior:
                continue
            for fault in sync+"extra pg remove enabled".split():
                yield speed,"write",fault,pad
            for fault in route+sync:
                for step in ("before-idle","after-idle","active","after-data"):
                    yield speed,step,fault,pad


def main():
    data=io.StringIO()
    writer=csv.writer(data,lineterminator="\n")
    writer.writerow(("input_sha256 khz point fault pad accepted native_io cmd_sync dat_sync "
                     "cmd_reprogram dat_reprogram injected").split())
    for prior in (True,False):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)
            tree=pre_sync(path) if prior else r.d.F
            sha=json.loads((tree/"SOURCE_MANIFEST.json").read_bytes())["input_sha256"]
            r.build(path,source,tree)
            tasks=list(cases(prior))
            assert len(tasks)==len(set(tasks))
            for speed,step,fault,pad in tasks:
                run=subprocess.run([path/"worker",str(speed),step,fault,str(pad)],capture_output=True,
                                   text=True,cwd=path,timeout=10)
                assert run.returncode==0,(speed,step,fault,pad,run.stderr,run.stdout[-120:])
                results=list(map(int,run.stdout.strip().split(",")))
                assert len(results)==7 and results[0]==int(prior or step=="clean")
                assert results[-1]==int(step!="clean")
                writer.writerow([sha,speed,step,fault,(38,41)[pad],*results])
            print("BYPASS" if prior else "CANDIDATE",sha[:16],len(tasks),"GPIO matrix trials")
    target=HERE/"receive-HOLD.csv"
    if sys.argv[1:]==["--write"]:
        target.write_text(data.getvalue())
    assert target.read_text()==data.getvalue()
    print("PASS opposite-edge receiver, setup, motion, withdrawal and retries. Physical aperture HOLD.")


if __name__=="__main__":
    main()

"""Run the issued peer's switching counter without changing PWR-E2 model inputs."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
E2 = HERE.parent / "ASC-R2D-power-eco"
sys.path.insert(0,str(E2))
from main_screen import TOOLS, simulate

def run(output, selected=None, dt=None):
    with (E2/"timing.csv").open() as stream:
        cases = list(csv.DictReader(stream))
    with TemporaryDirectory() as tmp:
        temp = Path(tmp)
        shutil.copyfile(TOOLS/"core_intervals.cpp",temp/"core_intervals.cpp")
        for patch in (E2/"main-model.patch",HERE/"baseline/peer-counter.patch"):
            subprocess.run(["patch","-s","-p1","-i",patch],cwd=temp,check=True)
        subprocess.run(["c++","-O3","-std=c++17","core_intervals.cpp","-o","engine"],cwd=temp,check=True)
        def one(item):
            index, case = item
            wrapper = temp/f"case-{index}"
            wrapper.write_text('#!/bin/sh\nexec "$(dirname "$0")/engine" "$@" 2>"$0.stderr"\n')
            wrapper.chmod(0o755)
            if dt is not None:
                case = case | dict(dt_ns=dt)
            row = simulate(wrapper,case)
            hz = float(Path(str(wrapper)+".stderr").read_text().strip().split("=")[1])
            return dict(timing_csv_row=index,steady_rate_Hz=hz,min_V=row["min_V"],max_V=row["max_V"],
                        whole_run_peak_A=row["whole_run_peak_A"])
        with ThreadPoolExecutor(int(os.getenv("BUILD_JOBS","4"))) as pool:
            indexed = [(n,c) for n,c in enumerate(cases,2) if selected is None or n==selected]
            if not indexed:
                raise ValueError('No such timing CSV row')
            rows = list(pool.map(one,indexed))
        if selected is None and dt is None and sum(r["steady_rate_Hz"]>1e6 for r in rows)!=128:
            raise ValueError("E2 regression did not reproduce")
        with Path(output).open("w",newline="") as stream:
            writer=csv.DictWriter(stream,rows[0].keys(),lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output')
    parser.add_argument('--row',type=int)
    parser.add_argument('--dt-ns',type=float)
    args=parser.parse_args()
    run(args.output,args.row,args.dt_ns)

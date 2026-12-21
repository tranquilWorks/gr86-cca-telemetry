"""Replay every requested step in order and check independent margins."""
from csv import DictReader
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
from experiment import margins
from report import require

def admit(row):
    return (row["rail_screen"] and
        min(row["FB_low_reserve_pct"],row["FB_high_reserve_pct"],
            row["RCB_threshold_margin_A"],row["U202_hold_mV"])>0)

def solve(exe,inputs):
    rows,lines=zip(*inputs)
    with TemporaryDirectory(dir=exe.parent) as tmp:
        work=Path(tmp)
        (work/"commands").write_text("\n".join(lines)+"\n")
        subprocess.run([exe,"commands","samples.csv","trace.csv"],cwd=work,check=True,timeout=180)
        with (work/"samples.csv").open() as f:
            outputs=list(DictReader(f))
    data=[]
    for cfg,out in zip(rows,outputs,strict=True):
        require(out.pop("id")==cfg["id"],"solver ordering")
        row=cfg|{k:float(v) for k,v in out.items()}
        row.update(margins(row))
        row["admitted"]=admit(row)
        data.append(row)
    return data

def loop_ok(row):
    return (row["screen"] and row["Ton_margin_us"]>0 and row["Toff_margin_us"]>0
            and row["ILmax_A"]<2.9 and row["ILmax_A"]-row["deltaI_A"]>-.75)

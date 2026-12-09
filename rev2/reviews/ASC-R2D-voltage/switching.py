"""Run the unmodified TI TPS63070 switching model on the R2D sensor distribution."""
import argparse
import csv
import hashlib
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[2] / "ASC-R2D"
sys.path.insert(0, str(ROOT / "tools"))
from excitation_step import bank_values
from power_screen import Circuit, excitation

MODEL_SHA256 = "251545a36d3a9d9295eb00a061f622ef492035feacaaef2a61bf33f606caddb8"
MEASURES = {
    "prelow": "MIN V(port) FROM=0.90m TO=1m",
    "prehigh": "MAX V(port) FROM=0.90m TO=1m",
    "applylow": "MIN V(port) FROM=1m TO=1.3m",
    "applyhigh": "MAX V(port) FROM=1m TO=1.3m",
    "releaselow": "MIN V(port) FROM=1.3m TO=1.65m",
    "releasehigh": "MAX V(port) FROM=1.3m TO=1.65m",
    "fullavg": "AVG V(port) FROM=1.27m TO=1.3m",
    "endavg": "AVG V(port) FROM=1.60m TO=1.65m",
    "startuphigh": "MAX V(port) FROM=0 TO=1m",
    "completed": "FIND V(port) AT=1.64999m",
}


def deck(doc, power, variant, line, scale, sign, efuse, step_ns):
    base = bank_values(doc)
    copper = power["positive_leg_copper"]
    grids = [json.loads((ROOT / "verification" / name).read_text())
             for name in ("returns-010.json", "returns-015.json")]
    port = max(copper["port_ohm_100C"][ref] +
               max(grid["ports"][ref]["ohm_at_100C"] for grid in grids)
               for ref in copper["port_ohm_100C"])
    # Match the released 100 K reference, resistor drift, and FB current budget.
    bottom_trim = 12 if variant == "fitted" else 14.3
    top = 4990 * (1 + sign * .0006) + 360 * (1 + sign * .002)
    bottom = 1000 * (1 - sign * .0012) + bottom_trim * (1 - sign * .0035)
    series = (.30 if variant == "fitted" else .020) * 1.01
    cap_reg = base["SENSOR_REG"] * scale
    cap_ef = base["OIL_EFUSE_OUT"] * scale
    cap_out = base["OIL_5V"] * scale
    extra = ""
    if variant == "compensated":
        # Independent stress values for proposed 220 uF reservoir and 220 nF lead.
        extra = "Clead reg div 176n\nRpoly rail poly .040\nCpoly poly 0 160u"
    if variant == "precharged":
        # Before 0.70 ms, unity buffers charge the two candidate capacitors to
        # their live terminal voltages without loading the regulator. Afterwards
        # the buffers disconnect and the physical branches carry the load.
        extra = """Vrun run 0 PWL(0 0 .7m 0 .70001m 1)
Vpre pre 0 PWL(0 1 .7m 1 .70001m 0)
.model connect SW(Ron=1m Roff=1e12 Vt=.5 Vh=0)
EtrackR tr 0 reg 0 1
EtrackD td 0 div 0 1
EtrackP tp 0 rail 0 1
SpreR tr a pre 0 connect
SpreD td b pre 0 connect
SpreP tp c pre 0 connect
SonR reg a run 0 connect
SonD div b run 0 connect
SonP rail c run 0 connect
Clead a b 176n
Rpoly c poly .040
Cpoly poly 0 160u"""
    l_dcr = .0158 * (1 + .00393 * 100)
    measurements = "\n".join(f".meas tran {k} {v}" for k, v in MEASURES.items())
    return f"""ASC-R2D sensor switching transient, load at worst board connector
.include vendor.lib
Vmain src 0 PWL(0 0 20u {line})
Rsource src vin .015
Cin vin 0 {30e-6*scale}
Ven en 0 PWL(0 0 30u 0 31u 2.72)
XU en fb fb2 0 la lb pg 0 0 aux vin vin reg reg 0 TPS63070_TRANS
L1 la lx 1.5u
Rdcr lx lb {l_dcr}
Caux aux 0 100n
Rtop reg div {top}
Rbottom div 0 {bottom}
Voffset fb div {-sign*.008}
Ibias div 0 {sign*100e-9}
Ruvlo reg 0 37.4k
Rovp reg 0 46.5k
Creg reg 0 {cap_reg}
Rf reg ef {copper["feed_ohm_100C"]+efuse}
Cef ef 0 {cap_ef}
Rs ef rail {series+copper["post_efuse_ohm_100C"]}
Cport rail 0 {cap_out}
{extra}
Rport rail port {port}
Iload port 0 PWL(0 0 1m 0 1.001m 75m 1.3m 75m 1.301m 0)
.save v(port)
.options abstol=1n itl1=500 itl4=100 chgtol=1p
.tran {step_ns:g}n 1.65m 0 {step_ns:g}n
{measurements}
.end
"""


def simulate(job, args, doc, power):
    variant, line, scale, sign, efuse = job
    folder = args.work / f"{variant}-{line}-{scale}-{sign}-{efuse}-{args.step_ns:g}"
    circuit = deck(doc, power, *job, args.step_ns)
    if args.collect:
        # The executable deck and the checksum-pinned vendor bytes must match.
        # Blank lines are insignificant and can differ across template revisions.
        normalized = lambda text: [line for line in text.splitlines() if line.strip()]
        if normalized((folder / "board.cir").read_text()) != normalized(circuit):
            raise ValueError(f"Stored deck does not match the requested case: {folder}")
        if hashlib.sha256((folder / "vendor.lib").read_bytes()).hexdigest() != MODEL_SHA256:
            raise ValueError(f"Unexpected stored model: {folder}")
        status = 0
    else:
        folder.mkdir()
        (folder / ".spiceinit").write_text("set ngbehavior=ps\n")
        shutil.copyfile(args.model, folder / "vendor.lib")
        (folder / "board.cir").write_text(circuit)
        status = subprocess.run([os.environ.get("NGSPICE", "ngspice"), "-b", "-o",
                                 "board.log", "board.cir"], cwd=folder,
                                stdout=subprocess.DEVNULL).returncode
    log = (folder / "board.log").read_text(errors="replace")
    values = {key: float(v) for key, v in re.findall(
        r"^([a-z]+)\s*=\s*([-+0-9.eE]+)", log, re.M) if key in MEASURES}
    row = dict(variant=variant, input_V=line, cap_fraction=scale, corner=sign,
               efuse_ohm=efuse, max_step_ns=args.step_ns)
    finished = (status == 0 and values.keys() == MEASURES.keys()
                and "aborted" not in log.lower())
    if finished:
        lo = min(values[k] for k in ("prelow", "applylow", "releaselow"))
        hi = max(values[k] for k in ("prehigh", "applyhigh", "releasehigh"))
        operating_ok = lo >= 4.90 and hi <= 5.10
        row.update(values, min_operating_V=lo, max_operating_V=hi,
                   window_ok=operating_ok)
        startup = values["startuphigh"] <= 5.10
        row["startup_bypassed_ok"] = startup if variant != "precharged" else "N/A"
        row["result"] = "PASS" if operating_ok and (variant == "precharged" or startup) else "FAIL"
    else:
        row["result"] = "INCOMPLETE"
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("netlist", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--variant", choices=("fitted", "trim", "compensated", "precharged"), default="fitted")
    parser.add_argument("--step-ns", type=float, default=5)
    parser.add_argument("--case", nargs=4, type=float, metavar=("VIN","C_SCALE","SIGN","R_EFUSE"), help="Run one selected corner.")
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--collect", action="store_true", help="Verify inputs and read completed batch logs.")
    parser.add_argument("--full-grid", action="store_true",
                        help="Cross both line voltages, capacitor fractions, and eFuse resistances.")
    args = parser.parse_args()
    if hashlib.sha256(args.model.read_bytes()).hexdigest() != MODEL_SHA256:
        raise ValueError("Unexpected vendor model revision")
    doc = ElementTree.parse(args.netlist)
    power = excitation(Circuit(doc))
    args.work.mkdir(parents=True, exist_ok=True)
    if args.case is not None:
        line, fraction, sign, resistance = args.case
        if sign not in (-1,1) or min(line, fraction, resistance, args.step_ns) <= 0:
            parser.error("The feedback corner is -1 or 1 and circuit parameters must be positive")
        cases = [(args.variant,line,fraction,int(sign),resistance)]
    elif args.full_grid:
        cases = list(itertools.product((args.variant,), (4.90,5.10), (.35,1.), (-1,1), (.001,.25)))
    else:
        cases = [(args.variant, line, .35, sign, .25)
                 for line, sign in itertools.product((4.90,5.10), (-1,1))]
    with ThreadPoolExecutor(max_workers=args.jobs) as executor:
        futures = [executor.submit(simulate, case, args, doc, power) for case in cases]
        rows = [future.result() for future in futures]
    fields = ["variant","input_V","cap_fraction","corner","efuse_ohm","max_step_ns",
              *MEASURES,"min_operating_V","max_operating_V","window_ok","startup_bypassed_ok","result"]
    with args.csv.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return int(any(row["result"] != "PASS" for row in rows))


if __name__ == "__main__":
    sys.exit(main())

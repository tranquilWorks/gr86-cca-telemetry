"""Replay an archived cold-start deck and reduce every adaptive output sample into 50 µs extrema."""
import argparse
import csv
import json
from hashlib import sha256
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
from tempfile import NamedTemporaryFile, TemporaryDirectory

MODEL_HASH = "251545a36d3a9d9295eb00a061f622ef492035feacaaef2a61bf33f606caddb8"
BIN_SECONDS = 50e-6
STOP = .008

def reduce(stream, output):
    header = bytearray()
    while not header.endswith(b"Binary:\n"):
        line = stream.readline(16384)
        if not line or len(header) + len(line) > 16384:
            raise ValueError("Missing ngspice raw-binary header")
        header.extend(line)
    if b"No. Variables: 2" not in header or b"v(reg)" not in header or b"Flags: real" not in header:
        raise ValueError("Expected a real time and regulator-voltage pair")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["time_s", "minimum_V", "maximum_V", "end_V"])
    bucket = None
    count = 0
    last = last_v = low = high = 0.
    carry = b""
    probes = iter([(.001, "atone"), (.003, "atthree"), (.005, "atfive"), (.00799999, "atend")])
    next_time, next_name = next(probes)
    measures = {}
    peak, settled_low, settled_high = -math.inf, math.inf, -math.inf
    while chunk := stream.read(16384):
        data = carry + chunk
        end = len(data) - len(data) % 16
        carry = data[end:]
        for t, v in struct.iter_unpack("dd", data[:end]):
            if not (last <= t <= STOP + 1e-12 and math.isfinite(v)):
                raise ValueError("Invalid sample or time reversal")
            peak = max(peak, v)
            if t >= .007:
                settled_low, settled_high = min(settled_low, v), max(settled_high, v)
            while t >= next_time:
                measures[next_name] = last_v + (v-last_v)*(next_time-last)/(t-last)
                next_time, next_name = next(probes, (math.inf, None))
            current = int(t / BIN_SECONDS)
            if current != bucket:
                if bucket is not None:
                    writer.writerow([last, low, high, last_v])
                bucket, low, high = current, v, v
            last, last_v = t, v
            low, high = min(low, v), max(high, v)
            count += 1
    if carry or not math.isclose(last, STOP, rel_tol=0, abs_tol=1e-12):
        raise ValueError(f"Trace stopped at {last:g} s after {count} samples")
    writer.writerow([last, low, high, last_v])
    measures.update(peak=peak, settledlo=settled_low, settledhi=settled_high, samples=count, last_s=last)
    return measures

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("cold_deck", type=Path)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--measurements", type=Path, help="Save pointwise extrema and interpolated probe voltages as JSON.")
    parser.add_argument("--max-step-ns", type=float, default=20)
    parser.add_argument("--output-step-ns", type=float, help="Requested print interval, independent of the integration step limit.")
    args = parser.parse_args()
    output_step = args.max_step_ns if args.output_step_ns is None else args.output_step_ns
    if not math.isfinite(output_step) or output_step <= 0:
        raise ValueError("Output interval must be finite and positive")
    if not 0 < args.max_step_ns <= 20 or sha256(args.model.read_bytes()).hexdigest() != MODEL_HASH:
        raise ValueError("Unexpected model or simulation time step")
    deck = re.split(r"^\.(?:meas\s+tran\b|end\s*$)", args.cold_deck.read_text(), maxsplit=1, flags=re.M | re.I)[0]
    if ".save v(reg)" not in deck or "method=gear" not in deck:
        raise ValueError("Expected a Gear cold-start deck with v(reg) saved")
    step = f"{args.max_step_ns:g}n"
    deck, count = re.subn(r"^\.tran [\d.]+n 8m 0 [\d.]+n$", f".tran {output_step:g}n 8m 0 {step}", deck, flags=re.M)
    if count != 1:
        raise ValueError("Unexpected cold-start time window")
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / ".spiceinit").write_text("set ngbehavior=ps\n")
        (work / "cold.cir").write_text(deck + ".end\n")
        shutil.copyfile(args.model, work / "vendor.lib")
        read_fd, write_fd = os.pipe()
        proc = subprocess.Popen([os.getenv("NGSPICE", "ngspice"), "-b", "-r", f"/proc/self/fd/{write_fd}",
                                 "-o", "simulator.log", "cold.cir"], cwd=work, pass_fds=(write_fd,),
                                stdout=subprocess.DEVNULL)
        os.close(write_fd)
        try:
            with os.fdopen(read_fd, "rb") as stream, (work / "trace.csv").open("w", newline="") as out:
                measures = reduce(stream, out)
            if proc.wait() != 0 or "aborted" in (work / "simulator.log").read_text().lower():
                raise RuntimeError("ngspice reported an incomplete run")
            with NamedTemporaryFile(dir=args.csv.parent, delete=False) as complete:
                target = Path(complete.name)
            try:
                shutil.copyfile(work / "trace.csv", target)
                os.replace(target, args.csv)
            finally:
                target.unlink(missing_ok=True)
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait()
    if args.measurements:
        args.measurements.write_text(json.dumps(measures, indent=2) + "\n")
    print(f"Saved {measures['samples']} samples as {BIN_SECONDS*1e6:g} µs extrema through {STOP*1000:g} ms")
    low, high, peak = measures["settledlo"], measures["settledhi"], measures["peak"]
    print(f"Settled range {low:.6f}–{high:.6f} V, whole-startup peak {peak:.6f} V")
    if not (4.90 <= low <= high <= 5.10 and peak < 5.407):
        raise SystemExit("Cold-start voltage outside acceptance limits")

if __name__ == "__main__":
    main()

"""Replay an archived cold-start deck with the ngspice shared library and KLU."""

import argparse
import ctypes
import hashlib
import os
from pathlib import Path
import re
import time


MODEL_SHA256 = "251545a36d3a9d9295eb00a061f622ef492035feacaaef2a61bf33f606caddb8"
MEASURES = {"peak", "settledlo", "settledhi", "atend", "atone", "atthree", "atfive"}
CALLBACK = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p)


def replay(deck, library, modules):
    os.chdir(deck.parent)
    if hashlib.sha256(Path("vendor.lib").read_bytes()).hexdigest() != MODEL_SHA256:
        raise ValueError("vendor.lib differs from the published TI TPS63070 model")

    engine = ctypes.CDLL(str(library))
    values = {}
    errors = []
    using_klu = False
    bucket = -1

    @CALLBACK
    def output(data, identifier, user):
        nonlocal bucket, using_klu
        line = data.decode(errors="replace").strip()
        reference = re.search(r"Reference value\s*:\s*([-+0-9.eE]+)", line)
        if reference:
            current = float(reference[1])
            if int(current * 100_000) > bucket:
                bucket = int(current * 100_000)
                print("Progress_s", current, flush=True)
            return 0
        print(line, flush=True)
        using_klu |= "Using KLU as Direct Linear Solver" in line
        if re.search(r"\baborted\b|\btimestep too small\b|\berror:", line, re.I):
            errors.append(line)
        measurement = re.match(r"stdout ([a-z]+)\s*=\s*([-+0-9.eE]+)", line)
        if measurement and measurement[1] in MEASURES:
            values[measurement[1]] = float(measurement[2])
        return 0

    @CALLBACK
    def status(data, identifier, user):
        if b"Reference value" in data:
            return output(data, identifier, user)
        return 0

    engine.ngSpice_Init.argtypes = [CALLBACK, CALLBACK, *([ctypes.c_void_p] * 5)]
    if engine.ngSpice_Init(output, status, None, None, None, None, None):
        raise RuntimeError("ngSpice_Init failed")
    engine.ngSpice_Command.argtypes = [ctypes.c_char_p]

    def command(text):
        if engine.ngSpice_Command(text.encode()):
            raise RuntimeError(text)

    os.chdir(modules)
    for name in ("analog", "spice2poly", "digital", "xtradev", "xtraevt", "table"):
        module = modules / (name + ".cm")
        if not module.is_file():
            raise FileNotFoundError(module)
        command(f"codemodel ./{module.name}")
    os.chdir(deck.parent)
    command("set ngbehavior=ps")
    command(f"source {deck.name}")
    command("option klu")
    start = time.monotonic()
    command("run")
    if errors or not using_klu or values.keys() != MEASURES:
        raise RuntimeError(f"Incomplete KLU transient. Measurements {sorted(values)}, errors {errors}")
    print("Completed shared invocation after", time.monotonic() - start, "seconds", flush=True)
    if not (4.90 <= values["settledlo"] <= values["settledhi"] <= 5.10 and values["peak"] < 5.407):
        raise ValueError(f"Cold-start voltage outside acceptance limits: {values}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("deck", type=Path, help="Archived board.cir, with the TI model alongside as vendor.lib")
    parser.add_argument("--library", type=Path, default=os.environ.get("NGSPICE_SHARED"),
                        help="libngspice shared library (or set NGSPICE_SHARED)")
    parser.add_argument("--modules", type=Path, help="Code-model directory (default: ngspice beside the library)")
    args = parser.parse_args()
    if args.library is None:
        parser.error("Supply --library or set NGSPICE_SHARED")
    library = args.library.resolve()
    modules = args.modules.resolve() if args.modules else library.parent / "ngspice"
    replay(args.deck.resolve(), library, modules)

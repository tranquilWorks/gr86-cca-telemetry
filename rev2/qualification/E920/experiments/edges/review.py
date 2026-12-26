"""Read-only A08 socket clock review. A numerical result always remains HOLD."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import sys

from envelopes import FIELDS, inspect, numbers, require

HERE = Path(__file__).resolve().parent
E = HERE.parents[1]
sys.path.insert(0, str(E/"inspection"))
import card_sag
from card_sag import gate, launch

VERSION = "GR86-A08-CLOCK/1"
HEADER = b"i,t_ps,j801_5_uv,j801_4_uv,u806_3_uv\n"
INTEGER = re.compile(rb"0|-?[1-9][0-9]{0,17}")
CHANNELS = ["J801.5-.6", "J801.4-.6", "U806.3-.5"]
VETO = "A08-U801"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def label(meta, token, phase, slot, ordinal, context, event):
    """Acyclic key. The primary scope digest and index are assigned after capture."""
    identity = gate.identify(meta, token, phase)
    return sha256(canonical([VERSION, identity, slot, ordinal, context, event])).hexdigest()


def inventory(run, sag):
    # Reuse the actual 42-case archive audit and the 216 additional U801
    # trials. This checks the sweep grids, loss times, unique owners and
    # primary raw SHA256s. No event selection or substitute summary allowed.
    root = gate.vault(run.parent)
    result = card_sag.audit(run, sag)
    require(result["index"] == sag.stem and result["cases"] == 216, "U801 index")
    document = gate.read(root, sag.name, sag.stem)
    meta = gate.read(run.parent, run.name, document["run_sha256"])
    current = launch.design()
    require(all(meta[k] == v for k, v in current.items()), "issued target")
    token = document["acquisition_id"]
    phases = document["phases"]
    identity = {k:meta[k] for k in gate.BIND}
    require(all(type(v) is str and v.strip() for v in identity.values()), "fixture identity")
    scopes = []
    groups = []

    def add(phase, slot, raw, context, events):
        ids = [label(meta, token, phase, slot, i, context, event)
               for i, event in enumerate(events)]
        scopes.append(dict(phase=phase, slot=slot, scope=raw, events=ids))
        groups.append((context["speed_khz"], events, context.get("bands")))

    for phase in gate.CUTS:
        key = phases[phase]
        standard = gate.read(root, key+".json", key)
        for slot, case in enumerate(standard["cases"]):
            env = {k:v for k, v in case.items() if k not in ("raw_sha256", "events")}
            add(phase, slot, case["raw_sha256"], env, case["events"])
    for slot, case in enumerate(document["cases"]):
        env = {k:v for k, v in case.items() if k not in ("scope", "event")}
        add(VETO, slot, case["scope"], env, [case["event"]])
    require(len(scopes) == len({s["scope"] for s in scopes}) == 258, "complete inventory")
    plan = dict(schema=VERSION, disposition="HOLD", identity=identity,
                acquisition_id=token, run_sha256=document["run_sha256"], phases=phases,
                socket_index=sag.stem, channels=CHANNELS, scopes=scopes,
                qualification_sha256=None, limits=dict.fromkeys(FIELDS))
    return root, plan, groups


def integer(value):
    require(INTEGER.fullmatch(value), "noncanonical integer")
    return int(value)


def state(info):
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "file or link count")
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def distinct(seen, key):
    require(gate.digest(key) and key not in seen, "duplicate payload")
    seen.add(key)


def stream_capture(file, desc, group, limits, seen):
    """Process exactly the bytes hashed. No archive extraction or second parser."""
    speed, events, bands = group
    require(not file.is_symlink() and file.is_file(), "scope missing or linked")
    with file.open("rb") as source:
        before = state(os.fstat(source.fileno()))
        full = sha256()

        def line():
            data = source.readline(256)
            require(data.endswith(b"\n") and len(data) < 256, "truncated or long line")
            full.update(data)
            return data

        require(line() == VERSION.encode()+b"\n", "missing original export")
        size, native_hash = line()[:-1].split(b",")
        remaining = integer(size)
        require(0 < remaining < before[2], "native capture length")
        h = sha256()
        while remaining:
            block = source.read(min(remaining, 1048576))
            require(block, "truncated native capture")
            remaining -= len(block)
            full.update(block)
            h.update(block)
        require(h.hexdigest().encode() == native_hash, "native capture digest")
        distinct(seen, h.hexdigest())
        require(line() == b"\n", "missing native delimiter")

        results = []
        for ordinal, (key, event) in enumerate(zip(desc["events"], events, strict=True)):
            try:
                fields = line()[:-1].split(b",")
                require(len(fields) == 5 and fields[0] == key.encode(), "wrong segment")
                coupled, changed, err, rows = map(integer, fields[1:])
                require(rows >= 2 and line() == HEADER, "sample count or channels")
                h = sha256()

                def sequence():
                    for i in range(rows):
                        record = line()
                        h.update(record)
                        row = record[:-1].split(b",")
                        require(len(row) == 5 and row[0] == str(i).encode(), "sample sequence")
                        yield tuple(map(integer, row[1:]))

                results.append(inspect(sequence(), event, speed, limits, (coupled, changed, err), bands))
                distinct(seen, h.hexdigest())
            except ValueError as exc:
                raise ValueError(f"event {ordinal}, {exc}") from exc
        require(source.read(1) == b"", "undeclared bytes or event")
        require(full.hexdigest() == desc["scope"], "scope changed since primary review")
        require(before == state(os.fstat(source.fileno())) == state(file.lstat()), "scope changed while reading")
        return results


def calibration(plan):
    """External qualification record must explicitly cover these channels, bounds and event set."""
    claims = {k:v for k,v in plan.items() if k!="qualification_sha256"}
    return VERSION.encode()+b","+sha256(canonical(claims)).hexdigest().encode()+b"\n"


def qualified(file, proof, doc):
    expected = calibration(doc)
    require(not file.is_symlink() and file.is_file(), "missing qualification")
    with file.open("rb") as source:
        before = state(os.fstat(source.fileno()))
        header = source.read(len(expected))
        require(header == expected and before[2] > len(header), "qualification does not cover index")
        digest = sha256(header)
        while data := source.read(1048576):
            digest.update(data)
        require(before == state(os.fstat(source.fileno())) == state(file.lstat()),
                "qualification changed")
    require(digest.hexdigest() == proof, "qualification digest")


def review(run, sag, index=None):
    root, plan, groups = inventory(run, sag)
    if index is None:
        return plan
    require(index.parent == root and index.suffix == ".json" and gate.digest(index.stem),
            "clock index path")
    doc = gate.read(root, index.name, index.stem)
    require(type(doc) is dict and "limits" in doc and "qualification_sha256" in doc, "clock index")
    proof, limits = doc["qualification_sha256"], doc["limits"]
    numbers(limits, FIELDS)
    expect = dict(plan, qualification_sha256=proof, limits=limits)
    # Prevent bool/int equality and looser parsing from accepting substitutions.
    require(canonical(expect) == canonical(doc), "wrong identity, owner or event index")
    seen = {s["scope"] for s in plan["scopes"]}
    seen.update([plan["run_sha256"], index.stem, sag.stem, *plan["phases"].values()])
    distinct(seen, proof)
    qualified(root/(proof+".qualification"), proof, doc)
    count, samples = 0, 0
    worst = {}
    for case, group in zip(plan["scopes"], groups, strict=True):
        try:
            results = stream_capture(root/(case["scope"]+".scope"), case, group, limits, seen)
        except ValueError as exc:
            raise ValueError(f'{case["phase"]} slot {case["slot"]}, {exc}') from exc
        for ordinal, row in enumerate(results):
            count += 1
            samples += row["samples"]
            for k, sign in (("selector_to_low_ps", 1), ("tail_spare_ps", -1), ("interval_ps", 1)):
                if k not in worst or sign*row[k] > sign*worst[k]["ps"]:
                    worst[k] = dict(ps=row[k], phase=case["phase"], slot=case["slot"], event=ordinal)
    return dict(disposition="HOLD", index=index.stem, qualification_sha256=proof,
                scopes=len(groups), events=count, samples=samples, worst=worst)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("sag", type=Path, help="registered supplemental U801 index")
    parser.add_argument("index", type=Path, nargs="?", help="omit to print an unfilled inventory")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run without optimization")
    try:
        print(json.dumps(review(args.run, args.sag, args.index), allow_nan=False, indent=2))
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print("HOLD", exc, file=sys.stderr)
        sys.exit(1)

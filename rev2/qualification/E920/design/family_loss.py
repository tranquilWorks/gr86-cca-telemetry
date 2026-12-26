#!/usr/bin/env python3
"""Inspect complete E9.20 GR1 families from one boot for physical sequence gaps."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct
import sys
import zlib

sys.dont_write_bytecode = True
FIRMWARE = Path(__file__).resolve().parents[1] / "firmware-source/firmware/rev1"
sys.path.insert(0, str(FIRMWARE / "tools"))
import read_session as reader

MASK = (1 << 32) - 1
NAME = re.compile(r"([0-9a-fA-F]{8})\.([gG][rR]1|[0-9a-fA-F]{3})")


def require(condition, problem):
    if not condition:
        raise ValueError(problem)


def signature(s):
    return (s.st_mode, s.st_dev, s.st_ino, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def inventory(directory):
    """Require a separate flat directory containing just this boot's evidence."""
    tree = directory.lstat()
    require(stat.S_ISDIR(tree.st_mode), "supply an ordinary directory")
    entries = {}
    for path in directory.iterdir():
        match = NAME.fullmatch(path.name)
        require(match, f"unrecognized evidence name {path.name!r}")
        stem, ext = (value.upper() for value in match.groups())
        number = 0 if ext == "GR1" else int(ext, 16)
        require(number or ext == "GR1", "invalid segment zero")
        attrs = path.lstat()
        require(stat.S_ISREG(attrs.st_mode) and attrs.st_nlink == 1, f"linked or non-file {path.name}")
        files = entries.setdefault(stem, {})
        require(number not in files, f"duplicate segment {path.name}")
        files[number] = path, signature(attrs)
    require(len(entries) >= 2, "need at least two families")
    for stem, files in entries.items():
        require(len(files) == max(files) + 1, f"missing base or continuation for {stem}")
    return signature(tree), entries


def ranges(previous, following):
    """Inclusive missing labels in sequence order, possibly crossing zero."""
    first, last = (previous + 1) & MASK, (following - 1) & MASK
    if first == following:
        return []
    return [[first, last]] if first <= last else [[first, MASK], [0, last]]


class Segment:
    """Observe physical slots as the issued decoder checks format and CRCs."""
    def __init__(self, stream, report):
        self.stream = stream
        self.report = report
        self.headers = []
        self.count = 0
        self.digest = hashlib.sha256()

    def read(self, size):
        require(size == reader.SIZE == 32, "unexpected reader framing")
        chunk = self.stream.read(size)
        if len(chunk) == size:
            self.digest.update(chunk)
            if len(self.headers) < 2:
                self.headers.append(chunk)
            else:
                # The reader also requests each grouped fragment here. Its
                # logical JSON output alone can hide a group's last slot.
                seq, stamp = struct.unpack_from("<IQ", chunk, 4)
                r = self.report
                if r["slots"]:
                    missing = (seq - r["last"] - 1) & MASK
                    if missing:
                        r["internal_gap_count"] += 1
                        r["internal_min_missing"] += missing
                else:
                    r["first"] = seq
                self.count += 1
                r["slots"] += 1
                r["last"] = seq
                r["latest_event_us"] = max(r["latest_event_us"], stamp)
        return chunk


def inspect_family(stem, files, source_id):
    report = dict(family=stem, slots=0, latest_event_us=0, internal_gap_count=0,
                  internal_min_missing=0, files=[])
    state = reader.FamilyState(filename_family=stem)
    for index, (path, expected) in sorted(files.items()):
        with path.open("rb") as stream:
            require(signature(os.fstat(stream.fileno())) == expected, f"changed {path.name}")
            segment = Segment(stream, report)
            result = reader.read(segment, None, None, family=state)
            require(not result and segment.count and state.verified_bytes == expected[4],
                    f"incomplete, empty or invalid {path.name}")
            require(signature(os.fstat(stream.fileno())) == expected, f"changed {path.name}")
        require(state.next_segment == index + 1 and state.binding and
                state.identity[:3] == (7, 2, source_id) and segment.headers[0][:3] == b"GH2" and
                segment.headers[1][:3] == b"GB1", f"wrong profile, harness, source or identity {path.name}")
        require(state.expected == ((report["last"] + 1) & MASK), "decoder endpoint mismatch")
        if index == 0:
            report["mount_us"] = state.identity[3]
            report["start"] = reader.decode(segment.headers[1])["start"]
            seed = zlib.crc32(struct.pack("<IQ", int(stem, 16), report["mount_us"]))
            require(reader.decode(segment.headers[0])["chain_seed"] == seed, f"wrong seed {path.name}")
        report["files"].append(dict(name=path.name, bytes=state.verified_bytes, sha256=segment.digest.hexdigest()))
    unit, boot, _, reset = state.binding
    return (unit, boot, reset), report


def inspect(directory):
    identity = json.loads((FIRMWARE / "SOURCE_MANIFEST.json").read_text())["input_sha256"]
    require(re.fullmatch(r"[0-9a-f]{64}", identity), "bad source manifest")
    source = identity[:16]
    before, files = inventory(directory)
    bindings, families = zip(*(inspect_family(stem, paths, source) for stem, paths in sorted(files.items())))
    require(inventory(directory) == (before, files), "directory or files changed during inspection")
    require(len(set(bindings)) == 1, "multiple units, boots or reset identities")
    unit, boot, reset = bindings[0]
    ordered = sorted(families, key=lambda row: row["mount_us"])
    boundaries = []
    for previous, current in zip(ordered, ordered[1:]):
        require(current["start"] == "remount", "unexpected second initial family")
        require(current["mount_us"] > max(previous["mount_us"], previous["latest_event_us"]),
                "ambiguous mount order or overlapping clocks")
        last, first = previous["last"], current["first"]
        boundaries.append(dict(before=previous["family"], after=current["family"], last=last, first=first,
                               missing_mod_2_32=(first-last-1) & MASK, missing_ranges=ranges(last, first)))
    minimum = sum(r["internal_min_missing"] for r in ordered) + sum(b["missing_mod_2_32"] for b in boundaries)
    return dict(status="HOLD", source_id=source, board_profile=7, harness_contract=2,
                unit=unit, boot=boot, reset=reset, families=ordered, boundaries=boundaries,
                minimum_unrepresented_slots=minimum,
                limitation="Only supplied intervals count. Entire 2^32 laps and missing ends are invisible. "
                           "Zero does not establish continuity. No recovery or live status is implied.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="read-only copies from one boot, no unrelated files")
    try:
        report = inspect(parser.parse_args().directory)
    except (OSError, KeyError, TypeError, ValueError, OverflowError, struct.error) as exc:
        print(f"HOLD. Evidence rejected. {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return int(bool(report["minimum_unrepresented_slots"]))


if __name__ == "__main__":
    raise SystemExit(main())

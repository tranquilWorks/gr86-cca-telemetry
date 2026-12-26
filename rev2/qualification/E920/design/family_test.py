#!/usr/bin/env python3
"""Offline controls for the same-boot sequence audit, including actual worker remounts."""
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from unittest.mock import patch
import zlib

if not __debug__ or sys.argv[1:]:
    raise SystemExit("Keep assertions enabled and use no options.")
sys.dont_write_bytecode = True
import family_loss as check
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "recorder"))
import rollover

FIRST, NEXT = "00001235.GR1", "00001236.GR1"
MASK = (1 << 32) - 1


def invoke(script, *args):
    return subprocess.run([sys.executable, "-B", script, *args], capture_output=True,
                          text=True, timeout=20)


def standard(path, *args):
    return invoke(check.FIRMWARE / "tools/read_session.py", path, "--family", *args)


def audit(path, expected, missing=None):
    before = check.inventory(path) if expected != 2 else None
    p = invoke(HERE / "family_loss.py", path)
    assert p.returncode == expected, (p.returncode, p.stdout, p.stderr)
    if expected == 2:
        assert not p.stdout and "Evidence rejected" in p.stderr, p
        return
    assert before == check.inventory(path)
    report = json.loads(p.stdout)
    assert report["status"] == "HOLD" and "Zero does not establish" in report["limitation"]
    assert report["minimum_unrepresented_slots"] == missing
    for row in report["families"]:
        for item in row["files"]:
            raw = (path / item["name"]).read_bytes()
            assert item["sha256"] == hashlib.sha256(raw).hexdigest() and item["bytes"] == len(raw)
    return report


def crc(body, previous=b""):
    assert len(body) == 28
    return struct.pack("<I", zlib.crc32(previous + body))


def packed(bodies, seed):
    out = bytearray()
    for body in bodies:
        seed = crc(body, seed)
        out.extend(body + seed)
    return bytes(out)


def synth(template, first, count=2, *, mount=None, stem=None, skip=0, fd=False):
    # Build short controls independently of the operator's reader.
    header, binding = bytearray(template[:28]), bytearray(template[32:60])
    if mount is not None:
        header[8:16] = struct.pack("<Q", mount)
    if stem is not None:
        binding[4:8] = struct.pack("<I", int(stem, 16))
    seed = struct.pack("<I", zlib.crc32(binding[4:8] + header[8:16]))
    header[4:8] = seed
    stamp = int.from_bytes(header[8:16], "little") + 1
    bodies = [struct.pack("<3sBIQ12x", b"GC1", 0, (first + i + (skip if i else 0)) & MASK, stamp + i)
              for i in range(count)]
    if fd:
        # CAN FD payload of 16 bytes occupies one GF1 and two GD1 slots.
        assert count == 3 and skip == 0
        bodies = [struct.pack("<3sBIQIIHBB", b"GF1", 4, first, stamp, 0x402, 100, 1, 10, 2)]
        bodies += [struct.pack("<3sBIQ12x", b"GD1", i, (first + 1 + i) & MASK, stamp) for i in range(2)]
    return bytes(header + crc(header) + binding + crc(binding)) + packed(bodies, seed)


def flip(raw, index):
    part = bytearray(raw)
    part[index] ^= 1
    return bytes(part)


def header_edit(raw, index, value):
    part = bytearray(raw)
    part[index] = value
    offset = (index // 32) * 32
    part[offset+28:offset+32] = crc(part[offset:offset+28])
    return bytes(part)


def continue_at(raw, records):
    offset = 64 + 32 * records
    header, tag = bytearray(raw[:28]), bytearray(raw[32:60])
    header[4:8] = raw[offset-4:offset]
    tag[24:27] = b"\x01\x00\x03"
    return raw[:offset], bytes(header + crc(header) + tag + crc(tag)) + raw[offset:]


def trials(tmp):
    observed = []
    rollover.listeners(tmp, observed.append)
    assert [r[5] for r in observed] == ["1", "0", "1"] and all(r[4] == "1" for r in observed)
    evidence = tmp / "evidence"
    evidence.mkdir()
    first, following = evidence / FIRST, evidence / NEXT
    segment = first.with_suffix(".001")

    def stage(left, right):
        first.write_bytes(left)
        following.write_bytes(right)

    # No edits to the two actual outputs. The preexisting collision file
    # intentionally belongs to neither family and remains in the fixture.
    for row in observed:
        source = tmp / str(row[1])
        raw, tail = (source / FIRST).read_bytes(), (source / NEXT).read_bytes()
        stage(raw, tail)
        for path in (first, following):
            p = standard(path)
            assert not p.returncode and not p.stderr
        b, = audit(evidence, 1, 8)["boundaries"]
        assert (b["last"], b["first"]) == (MASK - 3, 5)
        assert b["missing_ranges"] == [[MASK-2, MASK], [0, 4]]
        assert b["missing_mod_2_32"] == 8
        assert (source / "AABBCCDD.GR1").read_bytes() == b"untouched"

    # Numbered segments carry the prior CRC and require a valid new identity.
    one, two = continue_at(raw, 23)
    first.write_bytes(one)
    segment.write_bytes(two)
    assert audit(evidence, 1, 8)["families"][0]["slots"] == 50
    segment.write_bytes(header_edit(two, 4, two[4] ^ 1))
    audit(evidence, 2)
    segment.write_bytes(header_edit(two, 56, 2))
    audit(evidence, 2)
    segment.unlink()
    stage(raw, tail)

    # Reproduce an irrecoverable trailing record. The unverified tail cannot
    # hide the ninth absent slot or be silently accepted as a complete family.
    first.write_bytes(flip(raw, -1))
    audit(evidence, 2)
    prefixes = tmp / "prefixes"
    prefixes.mkdir()
    p = standard(first, "--recover", prefixes / FIRST)
    assert p.returncode == 1 and "CRC mismatch" in p.stderr
    assert (prefixes / FIRST).read_bytes() == raw[:-32]
    assert standard(following, "--recover", prefixes / NEXT).returncode == 0
    assert audit(prefixes, 1, 9)["boundaries"][0]["missing_ranges"] == [[MASK-3, MASK], [0, 4]]

    # All three physical slots count even if the reader emits only one row.
    grouped = synth(raw, MASK - 2, count=3, fd=True)
    contiguous = synth(tail, 0)
    stage(grouped, contiguous)
    result = audit(evidence, 0, 0)
    assert result["families"][0]["last"] == MASK and not result["boundaries"][0]["missing_ranges"]
    stage(grouped[:-32], contiguous)
    audit(evidence, 2)
    stage(grouped, synth(tail, 1))
    assert audit(evidence, 1, 1)["boundaries"][0]["missing_ranges"] == [[0, 0]]
    stage(synth(raw, MASK-2), contiguous)
    assert audit(evidence, 1, 1)["boundaries"][0]["missing_ranges"] == [[MASK, MASK]]
    stage(synth(raw, MASK-2, skip=1), contiguous)
    result = audit(evidence, 1, 1)
    assert result["boundaries"][0]["missing_mod_2_32"] == 0
    assert result["families"][0]["internal_min_missing"] == 1

    # Firmware picks random file names. Only mount clocks order these families.
    stage(grouped, synth(tail, 0, stem="0000000a"))
    reverse = evidence / "0000000a.GR1"
    following.rename(reverse)
    assert audit(evidence, 0, 0)["boundaries"][0]["before"] == first.stem
    stage(grouped, synth(tail, 7, mount=5_000_000))
    assert [r["missing_mod_2_32"] for r in audit(evidence, 1, 5)["boundaries"]] == [0, 5]
    reverse.unlink()

    # Alternate GH2 seed with individually valid event checksums. The stock
    # reader checks continuation links but cannot establish this initial seed.
    bad = header_edit(tail, 4, tail[4] ^ 1)
    bad = bad[:64] + packed([bad[i:i+28] for i in range(64, len(bad), 32)], bad[4:8])
    stage(raw, bad)
    assert standard(following).returncode == 0
    audit(evidence, 2)
    mount = int.from_bytes(raw[8:16], "little")
    for adverse in (tail[:-1], tail[:64], tail[64:], tail[:32] + tail[64:],
                    header_edit(tail, 16, tail[16] ^ 1), header_edit(tail, 24, 6),
                    header_edit(tail, 26, 1), header_edit(tail, 35, 2),
                    header_edit(tail, 36, 0), header_edit(tail, 40, 1), header_edit(tail, 48, 1),
                    header_edit(tail, 58, 1), synth(tail, 5, mount=mount),
                    synth(tail, 5, mount=mount + 1)):
        stage(raw, adverse)
        audit(evidence, 2)
    stage(raw, tail)
    for name in ("00001235.gr1", "00001235.000", "00001235.002", "00000000.001", "notes.txt"):
        extra = evidence / name
        extra.write_bytes(raw)
        audit(evidence, 2)
        extra.unlink()
    following.unlink()
    audit(evidence, 2)
    following.symlink_to(prefixes / NEXT)
    audit(evidence, 2)
    following.unlink()
    os.link(prefixes / NEXT, following)
    audit(evidence, 2)
    following.unlink()
    following.write_bytes(tail)

    original = check.inspect_family
    def changed(*args):
        result = original(*args)
        if args[0] == following.stem:
            first.write_bytes(raw)
        return result
    with patch.object(check, "inspect_family", changed):
        try:
            check.inspect(evidence)
        except ValueError as exc:
            assert "changed" in str(exc)
        else:
            raise AssertionError("evidence changed but reported as stable")
    print("HOLD. Three worker replays found eight absent slots including the zero listener case. "
          "Nine after prefix recovery. Rollover, grouping, ordering, identity and adverse controls passed.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="gr86-family-") as sandbox:
        trials(Path(sandbox))

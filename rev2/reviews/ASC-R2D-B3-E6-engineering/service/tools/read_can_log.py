#!/usr/bin/env python3
"""Read a GC1 CAN1 session, stopping at the first invalid record."""
import argparse
import contextlib
import csv
import struct
import sys
import zlib
from pathlib import Path

RECORD = struct.Struct("<3sBIQI8sI")


def record_checksum(body, previous=None):
    if previous is not None:
        body = struct.pack("<I", previous) + body
    return zlib.crc32(body)


def decode(record, previous=None):
    if len(record) != RECORD.size:
        raise ValueError(f"short record ({len(record)} of {RECORD.size} bytes)")
    magic, dlc, sequence, received_us, flags_id, payload, checksum = RECORD.unpack(record)
    if magic != b"GC1":
        raise ValueError("unknown record magic")
    if record_checksum(record[:-4], previous) != checksum:
        raise ValueError("CRC mismatch")

    extended = bool(flags_id & (1 << 31))
    remote = bool(flags_id & (1 << 30))
    can_id = flags_id & ((1 << 29) - 1)
    if flags_id & (1 << 29) or (not extended and can_id > 0x7FF):
        raise ValueError("invalid CAN identifier or reserved flag")
    if dlc > 8:
        raise ValueError(f"invalid Classical CAN DLC {dlc}")
    size = 0 if remote else dlc
    if any(payload[size:]):
        raise ValueError("nonzero unused payload bytes")
    return sequence, received_us, f"0x{can_id:X}", int(extended), int(remote), dlc, payload[:size].hex()


def read_log(source, recovered):
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(("sequence", "received_us", "can_id", "extended", "remote", "dlc", "data_hex"))
    offset = 0
    expected = None
    while True:
        record = source.read(RECORD.size)
        if not record:
            return 0
        try:
            row = decode(record)
        except ValueError as error:
            print(f"byte {offset}: {error}; valid prefix {offset} bytes", file=sys.stderr)
            return 1

        sequence = row[0]
        if expected is not None and sequence != expected:
            print(f"byte {offset}: sequence gap (expected {expected}, got {sequence})", file=sys.stderr)
        writer.writerow(row)
        if recovered is not None:
            recovered.write(record)
        offset += RECORD.size
        expected = (sequence + 1) & 0xFFFFFFFF


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="GC1 file from the logger")
    parser.add_argument("--recover", type=Path, metavar="NEW_FILE",
                        help="also copy the verified binary prefix into a new file")
    args = parser.parse_args()
    try:
        with contextlib.ExitStack() as files:
            source = files.enter_context(args.input.open("rb"))
            recovered = files.enter_context(args.recover.open("xb")) if args.recover else None
            result = read_log(source, recovered)
            sys.stdout.flush()
            return result
    except OSError as error:
        print(f"GC1 I/O: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

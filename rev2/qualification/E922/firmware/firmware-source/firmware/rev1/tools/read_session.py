#!/usr/bin/env python3
"""Stream a GR1 session or legacy GC1 CAN recording as JSON lines."""
import argparse
import contextlib
import datetime
from dataclasses import dataclass
import json
import math
from pathlib import Path
import re
import struct
import sys

from read_can_log import decode as decode_can, record_checksum

SIZE = 32
INPUTS = ("oil", "aux1", "aux2", "aux3", "reference_quarter", "supply_quarter")
MISSING = -(1 << 31)


def decode(raw, previous=None):
    if len(raw) != SIZE:
        raise ValueError(f"short record ({len(raw)} of {SIZE} bytes)")
    magic, flags, seq, stamp = struct.unpack_from("<3sBIQ", raw)
    row = {"sequence": seq, "mono_us": stamp}
    if magic == b"GC1":
        _, _, identifier, extended, rtr, dlc, data = decode_can(raw, previous)
        return dict(row, kind="can1", can_id=identifier, extended=bool(extended), rtr=bool(rtr),
                    dlc=dlc, data_hex=data)
    if record_checksum(raw[:28], previous) != struct.unpack_from("<I", raw, 28)[0]:
        raise ValueError("CRC mismatch")
    a, b, c = struct.unpack_from("<III", raw, 16)
    if magic in (b"GH1", b"GH2"):
        if flags > 1 or (magic == b"GH1" and seq) or (not flags and (a or b)):
            raise ValueError("invalid session header")
        extra = {"chain_seed": seq} if magic == b"GH2" else {}
        return dict(extra, kind="header", mono_us=stamp, source_id=f"{b:08x}{a:08x}" if flags else None,
                    board_profile=c & 0xffff, harness_contract=c >> 16)
    if magic == b"GB1":
        segment,reason,reserved=struct.unpack_from("<HBB",raw,24)
        if not stamp or not (a or b) or reserved or segment>4095 or reason not in (1,2,3) or bool(segment)!=(reason==3):
            raise ValueError("invalid recording identity")
        return dict(kind="identity",unit=f"{b:08x}{a:08x}",boot=f"{stamp:016x}",family=f"{seq:08X}",
                    reset=flags,segment=segment,start=("","initial","remount","rollover")[reason])
    if magic == b"GY1":
        counters = ("rx_missed", "fifo_overrun", "restart_discarded", "status_read_failures")
        total = (b << 32) | a
        if flags >= len(counters) or c or not total or (flags == 3 and total > 0xffffffff):
            raise ValueError("invalid CAN1 diagnostic counter")
        return dict(row, kind="can1_diagnostic", counter=counters[flags], boot_total=total)
    if magic == b"GF1":
        generation, dlc, count = struct.unpack_from("<HBB",raw,24)
        ide, remote, fd, brs, esi = (bool(flags & (1<<i)) for i in range(5))
        if flags & ~63 or dlc>15 or a>(0x1fffffff if ide else 0x7ff) or (remote and fd) or (brs and not fd):
            raise ValueError("invalid CAN2 header")
        lengths=(0,1,2,3,4,5,6,7,8,12,16,20,24,32,48,64)
        size=0 if remote else lengths[dlc] if fd else min(dlc,8)
        if count!=(size+11)//12:
            raise ValueError("invalid CAN2 fragment count")
        return dict(row, kind="can2",can_id=f"0x{a:X}",extended=ide,rtr=remote,fd=fd,brs=brs,
                    esi=esi,dlc=dlc,controller_us=b,generation=generation,discontinuity=bool(flags&32),
                    payload_size=size,fragments=count)
    if magic == b"GK1":
        signal, excitation, pressure, count = raw[24:28]
        if (flags > 3 or flags == 2 or b not in (5, 6, 7) or max(signal, excitation, pressure) > 3
                or count != 4 or (not flags and a) or (flags == 3 and
                (signal != 3 or excitation != 3 or pressure not in (0, 3)))):
            raise ValueError("invalid oil calibration header")
        return dict(row, kind="oil_calibration", model_version=b, calibration_crc32=f"{a:08x}",
                    device_bound=bool(flags & 1), ready=bool(flags & 2), signal_points=signal,
                    excitation_points=excitation, pressure_points=pressure, fragments=count)
    if magic == b"GQ1":
        raise ValueError("orphan oil calibration fragment")
    if magic == b"GD1":
        raise ValueError("orphan CAN2 data record")
    if magic == b"GA1":
        code, usable, reg0, latency, reg1 = struct.unpack_from("<hBBIB", raw, 16)
        if (flags >= len(INPUTS) or usable > 1 or reg0 != ((8 + flags) << 4 | 1)
                or reg1 != (0xd0 if flags >= 4 else 0xd2) or any(raw[25:28])):
            raise ValueError("invalid ADC input, configuration or flags")
        return dict(row, kind="adc", input=INPUTS[flags], code=code, usable=bool(usable),
                    start_to_read_us=latency)
    if magic == b"GJ1" and flags <= 1:
        if any(age != 0xffffffff and age > stamp for age in (a,b)):
            raise ValueError("impossible ADC age")
        return dict(row,kind="oil_inputs",filter_reset=bool(flags),calibration_revision=c,
                    signal_us=None if a==0xffffffff else stamp-a,
                    reference_us=None if b==0xffffffff else stamp-b)
    if magic == b"GW1" and flags <= 1:
        sig,ref,raw,alpha=struct.unpack_from("<hhiI",raw,16)
        if alpha>1000000 or bool(flags)==(raw==MISSING):
            raise ValueError("invalid filter metadata")
        return dict(row,kind="oil_filter",signal_code=sig,reference_code=ref,
                    raw_psi=None if raw==MISSING else raw/1000,alpha=alpha/1e6)
    if magic == b"GO1":
        if a > 0xffff or (flags and a != 0xffff) or (not flags and a > 1500 and a != 0xffff):
            raise ValueError("invalid pressure/fault payload")
        return dict(row, kind="oil", fault_bits=flags, psi=None if a == 0xffff else a / 10,
                    adc_age_us=None if b == 0xffffffff else b, calibration_crc32=f"{c:08x}")
    if magic == b"GG1":
        altitude, satellites, hdop, reserved = struct.unpack_from("<iBHB", raw, 20)
        if (flags > 8 or reserved or (a != 0xffffffff and a >= 86400000)
                or (satellites != 0xff and satellites > 99) or (not flags and altitude != MISSING)):
            raise ValueError("invalid GGA quality observation")
        return dict(row, kind="gga", utc_ms_of_day=None if a == 0xffffffff else a,
                    fix_quality=flags, satellites=None if satellites == 0xff else satellites,
                    hdop=None if hdop == 0xffff else hdop / 100,
                    altitude_m=None if altitude == MISSING else altitude / 1000)
    if flags > 1:
        raise ValueError("invalid flags")
    if magic == b"GX1":
        generation, reserved = struct.unpack_from("<HH", raw, 24)
        if flags or reserved or not b:
            raise ValueError("invalid stopped flex capture loss")
        return dict(row, kind="flex_gpio_stopped_loss", next_edge_ordinal=a, generation=generation,
                    trailing_queue_drops_at_least=b)
    if magic == b"GE1":
        generation, missed = struct.unpack_from("<HH", raw, 24)
        return dict(row, kind="flex_gpio_edge", gpio_level=bool(flags), edge_ordinal=a,
                    previous_edge_us=None if b==0xffffffff else b, generation=generation,
                    prior_queue_drops_at_least=missed)
    if magic == b"GI1":
        tag_byte = raw[16]
        tag = tag_byte >> 3
        fifo_words, generation = struct.unpack_from("<HH", raw, 24)
        if raw[23] or not 1 <= fifo_words <= 1023:
            raise ValueError("invalid IMU FIFO metadata")
        row.update(kind="imu_fifo", stream_generation=generation, fifo_words=fifo_words,
                   discontinuity=bool(flags), tag_byte=tag_byte, tag_counter=(tag_byte >> 1) & 3,
                   payload_hex=raw[17:23].hex())
        if tag in (1, 2):
            axes = struct.unpack_from("<hhh", raw, 17)
            row["axes_counts"] = axes
            row["sensor"] = "gyro" if tag == 1 else "accel"
            if tag == 1:
                row["axes_mdps"] = [v * 17.5 for v in axes]
            else:
                row["axes_mg"] = [v * 0.122 for v in axes]
        elif tag == 4:
            row.update(sensor="timestamp", sensor_ticks_25us=struct.unpack_from("<I", raw, 17)[0])
        else:
            row["sensor"] = "other"
        return row
    if magic == b"GP1":
        if b == 0:
            raise ValueError("empty PPS event")
        return dict(row, kind="pps", interval_us=a, edges_since_service=b, edge_count=c,
                    cadence_plausible=bool(flags))
    if magic in (b"GT1", b"GT2", b"GZ1"):
        year, month_day = divmod(a, 10000)
        month, day = divmod(month_day, 100)
        if flags>1 or not 2000 <= year <= 2099 or b >= 86400000:
            raise ValueError("invalid RMC date or time")
        date = datetime.date(year, month, day)
        if magic==b"GZ1":
            return dict(row,kind="fix_disposition",epoch_id=c,confirmed=bool(flags),
                        date=date.isoformat(),utc_ms_of_day=b)
        if magic==b"GT2": row["provisional"]=True
        return dict(row, kind="rmc_utc", epoch_id=c, fix_valid=bool(flags),
                    date=date.isoformat(), utc_ms_of_day=b)
    if magic in (b"GL1", b"GV1"):
        first, second = struct.unpack_from("<ii", raw, 16)
        if not flags and (first != MISSING or second != MISSING):
            raise ValueError("void fix carries position or velocity")
        if magic == b"GL1":
            if flags and (abs(first) > 900000000 or abs(second) > 1800000000):
                raise ValueError("coordinates out of range")
            return dict(row, kind="rmc_position", epoch_id=c, fix_valid=bool(flags),
                        latitude_deg=first / 1e7 if flags else None,
                        longitude_deg=second / 1e7 if flags else None)
        if (first != MISSING and first < 0) or (second != MISSING and not 0 <= second < 360000):
            raise ValueError("invalid speed or course")
        return dict(row, kind="rmc_velocity", epoch_id=c, fix_valid=bool(flags),
                    speed_m_s=None if first == MISSING else first / 1000,
                    course_deg=None if second == MISSING else second / 1000)
    raise ValueError(f"unknown record identity {magic!r}")


@dataclass
class FamilyState:
    expected: int | None = None
    identity: tuple | None = None
    binding: tuple | None = None
    next_segment: int = 0
    verified_bytes: int = 0
    filename_family: str | None = None
    oil_snapshot: dict | None = None
    chain: int | None = None
    rmc_format: bytes | None = None


def gjp_gen2_values(row):
    """User-selected GJP Gen2 passive OBD2 logging DBC 3.3.4, on the separate CAN2 port."""
    if (row["kind"] != "can2" or row["can_id"] != "0x70A" or row["extended"] or row["rtr"]
            or row["fd"] or row["dlc"] != 8):
        return None
    data = bytes.fromhex(row["data_hex"])
    ethanol, temperature, status = data[0], data[1] - 40, data[7]
    # Composition contamination, sensor disconnect or a reported supply problem.
    shared_fault = bool(status & 0xca)
    diagnostic = (1 if status & 0x08 else 0) | (2 if ethanol > 100 else 0) | (4 if status & 0xce else 0)
    return dict(ethanol_percent=None if shared_fault or ethanol > 100 else ethanol,
                fuel_temperature_C=None if shared_fault or status & 0x04 else temperature,
                normalized_faults=diagnostic, vendor_status_byte=status)


def read(source, prefix, output, timing=None, family=None, gjp_gen2=False):
    offset = 0
    pending = None
    continuation = bool(family and family.identity is not None)
    if family: family.verified_bytes = 0
    expected = family.expected if family else None
    rmc_format = family.rmc_format if family else None
    profile = None
    legacy = None
    chain = None
    oil_snapshot = family.oil_snapshot if family else None
    while raw := source.read(SIZE):
        try:
            header = raw[:3] in (b"GH1", b"GH2")
            binding=raw[:3]==b"GB1"
            row = decode(raw, None if header or binding else chain)
            if binding:
                if offset!=32 or legacy or profile!=7:
                    raise ValueError("misplaced recording identity")
                if family is not None:
                    tag=tuple(row[k] for k in ("unit","boot","family","reset"))
                    if row["segment"]!=family.next_segment or family.binding not in (None,tag):
                        raise ValueError("family, boot or segment mismatch")
                    if family.filename_family and row['family'] != family.filename_family:
                        raise ValueError("filename vs recording family")
                    family.next_segment+=1
                    family.binding=tag
                first,header_row=pending
                if not continuation:
                    if prefix is not None: prefix.write(first+raw)
                    if output is not None:
                        print(json.dumps(header_row),file=output)
                        print(json.dumps(row),file=output)
                    if timing is not None: timing.observe(header_row)
                offset+=SIZE
                if family: family.verified_bytes=offset
                continue
            if offset==SIZE and not legacy and profile==7:
                raise ValueError("missing E9 identity")
            if header: profile=row["board_profile"] if raw[:3]==b"GH2" else None
            if header:
                chain = row.get("chain_seed")
            elif chain is not None:
                chain = struct.unpack_from("<I", raw, 28)[0]
            if legacy is None:
                legacy = row["kind"] != "header"
            if (row["kind"] == "header" and offset != 0) or (legacy and row["kind"] != "can1"):
                raise ValueError("mixed session requires an initial GR1 header")
            if family is not None and offset == 0:
                if row["kind"] != "header":
                    raise ValueError("segment requires a GR1 header")
                identity = (row["board_profile"], row["harness_contract"], row["source_id"], row["mono_us"])
                if family.identity is not None:
                    if identity != family.identity:
                        raise ValueError("inconsistent segment identity or header clock")
                    if chain != family.chain:
                        raise ValueError("inconsistent segment checksum chain")
                    if profile==7: pending=raw,row
                    else: family.verified_bytes=SIZE
                    # One logical recovery stream has a single initial header.
                    offset += SIZE
                    continue
                family.identity = identity
            if header and profile==7:
                pending=raw,row
                if family: family.chain=chain
                offset+=SIZE
                continue
            consumed=raw
            siblings=[]
            last_sequence=row.get("sequence",0)
            # The GH2 worker reserves a complete fix on one segment. A
            # correct per-record CRC does not prove the other two writes
            # made it to media. GH1 and older GT1 streams are independent.
            if profile==7:
                if raw[:3] in (b"GT1",b"GT2"):
                    if rmc_format is not None and rmc_format!=raw[:3]:
                        raise ValueError("mixed RMC formats")
                    rmc_format=raw[:3]
                    if family is not None: family.rmc_format=rmc_format
                if raw[:3] in (b"GL1",b"GV1") and rmc_format!=b"GT1":
                    raise ValueError("orphan RMC fragment")
                if raw[:3]==b"GT2":
                    for kind in ("rmc_position","rmc_velocity"):
                        chunk=source.read(SIZE)
                        if len(chunk)!=SIZE:
                            raise ValueError("short RMC group")
                        part=decode(chunk,chain)
                        if (part["kind"]!=kind or part["sequence"]!=(last_sequence+1)&0xffffffff
                                or any(part[k]!=row[k] for k in ("mono_us","epoch_id","fix_valid"))):
                            raise ValueError("inconsistent RMC group")
                        last_sequence=part["sequence"]
                        chain=struct.unpack_from("<I",chunk,28)[0]
                        consumed+=chunk
                        part["provisional"]=True
                        siblings.append(part)
            if row["kind"]=="oil_filter":
                raise ValueError("orphan oil filter")
            if row["kind"]=="oil_inputs":
                origin=row
                group=[]
                for kind in ("oil_filter","oil"):
                    chunk=source.read(SIZE)
                    item=decode(chunk,chain)
                    if item["kind"]!=kind or item["sequence"]!=(last_sequence+1)&0xffffffff:
                        raise ValueError("incomplete oil calculation group")
                    last_sequence=item["sequence"]
                    if chain is not None: chain=struct.unpack_from("<I",chunk,28)[0]
                    consumed+=chunk
                    group.append(item)
                details,row=group
                if origin["mono_us"]!=details["mono_us"] or row["mono_us"]<origin["mono_us"]:
                    raise ValueError("invalid oil calculation ordering")
                if origin["signal_us"] is not None and row["mono_us"]-origin["signal_us"]!=row["adc_age_us"]:
                    raise ValueError("inconsistent oil sample identity")
                row.update(publication_sequence=last_sequence,sequence=origin["sequence"],
                           inputs=origin,filter=details)
            if row["kind"] in ("can2", "oil_calibration"):
                calibration = row["kind"] == "oil_calibration"
                label = "oil calibration" if calibration else "CAN2"
                expected_magic = b"GQ1" if calibration else b"GD1"
                payload = bytearray()
                for index in range(row.pop("fragments")):
                    chunk = source.read(SIZE)
                    if len(chunk) != SIZE:
                        raise ValueError(f"short {label} fragment group")
                    magic, num, seq, stamp = struct.unpack_from("<3sBIQ", chunk)
                    if (magic != expected_magic or num != index or seq != (last_sequence + 1) & 0xffffffff
                            or stamp != row["mono_us"] or record_checksum(chunk[:28], chain) != struct.unpack_from("<I", chunk, 28)[0]):
                        raise ValueError(f"{label} fragment identity, sequence, timestamp or CRC mismatch")
                    if chain is not None:
                        chain = struct.unpack_from("<I", chunk, 28)[0]
                    consumed += chunk
                    payload.extend(chunk[16:28])
                    last_sequence = seq
                if calibration:
                    fields = [v if math.isfinite(v) else None for v in struct.unpack("<12f", payload)]
                    if row["ready"] and None in fields:
                        raise ValueError("nonfinite values in a ready oil calibration")
                    for start, name in ((0, "signal"), (5, "excitation")):
                        row[name] = dict(adc_V=fields[start:start + 2], connector_V=fields[start + 2:start + 4],
                                         max_error_V=fields[start + 4])
                    row["ratio_0_psi"], row["ratio_150_psi"] = fields[10:]
                else:
                    size = row.pop("payload_size")
                    if any(payload[size:]):
                        raise ValueError("nonzero CAN2 fragment padding")
                    row["data_hex"] = payload[:size].hex()
        except ValueError as exc:
            print(f"byte {offset}: {exc}; verified prefix {offset} bytes", file=sys.stderr)
            return 1
        if row["kind"] == "oil_calibration":
            # Only complete fragment groups reach this point. A verified segment
            # can refer to a snapshot in an earlier segment of the same mount.
            oil_snapshot = {key: row[key] for key in ("calibration_crc32", "sequence", "mono_us", "ready")}
            if family is not None:
                family.oil_snapshot = oil_snapshot
        elif row["kind"] == "oil":
            row["calibration_snapshot"] = (
                oil_snapshot if oil_snapshot and oil_snapshot["calibration_crc32"] == row["calibration_crc32"]
                else None
            )
        if row["kind"] != "header":
            if expected is not None and row["sequence"] != expected:
                if timing is not None:
                    timing.sequence_gaps += 1
                print(f'byte {offset}: sequence gap (expected {expected}, got {row["sequence"]})', file=sys.stderr)
            expected = (last_sequence + 1) & 0xffffffff
            if family is not None:
                family.expected = expected
        if family is not None:
            family.chain = chain
        if prefix is not None:
            prefix.write(consumed)
        if timing is not None:
            timing.observe(row)
        if gjp_gen2 and output is not None:
            values = gjp_gen2_values(row)
            if values is not None:
                row["gjp_gen2_obd2_3_3_4"] = values
        if output is not None:
            print(json.dumps(row, separators=(",", ":"), allow_nan=False), file=output)
        for part in siblings:
            if timing is not None: timing.observe(part)
            if output is not None:
                print(json.dumps(part, separators=(",", ":"), allow_nan=False), file=output)
        offset += len(consumed)
        if family: family.verified_bytes=offset
    if offset==SIZE and not legacy and profile==7:
        print("missing E9 identity",file=sys.stderr)
        return 1
    if family is not None and offset == 0:
        print("empty segment, missing GR1 header", file=sys.stderr)
        return 1
    return 0


def read_family(first, first_source, prefix, output, timing=None, gjp_gen2=False):
    state = FamilyState(filename_family=first.stem.upper())
    paths = {0: first}
    for path in first.parent.iterdir():
        if path.stem.upper() != first.stem.upper() or not re.fullmatch(r"\.[0-9a-fA-F]{3}", path.suffix):
            continue
        index = int(path.suffix[1:], 16)
        if index in paths:
            print(f"ambiguous segment {index:03X}", file=sys.stderr)
            return 1
        paths[index] = path
    for index in range(max(paths) + 1):
        if index not in paths:
            print(f"missing segment {first.stem}.{index:03X}", file=sys.stderr)
            return 1
        with (paths[index].open("rb") if index else contextlib.nullcontext(first_source)) as source:
            if read(source, prefix, output, timing, state, gjp_gen2):
                print(f"stopped in {paths[index].name}", file=sys.stderr)
                return 1
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--recover", type=Path, help="copy verified binary prefix to a new file")
    reports = parser.add_mutually_exclusive_group()
    reports.add_argument("--gjp-gen2-334", action="store_true", help="annotate matching CAN2 frames using the GJP Gen2 OBD2 3.3.4 logging profile")
    reports.add_argument("--asc", action="store_true", help="report passive Gen2 ASC CAN1 traffic and wired decoder input coverage")
    reports.add_argument("--timing", action="store_true", help="summarize RMC, PPS and raw flex GPIO timing in the verified prefix")
    parser.add_argument("--family", action="store_true", help="read the first .GR1 and its consecutive .001–.FFF files together")
    args = parser.parse_args()
    if args.family and not re.fullmatch(r"[0-9a-fA-F]{8}\.[gG][rR]1", args.input.name):
        parser.error("--family requires the first eight-hex-digit .GR1 filename")
    if (args.family and args.recover and args.recover.parent.resolve() == args.input.parent.resolve()
            and args.recover.stem.upper() == args.input.stem.upper()
            and re.fullmatch(r"\.[0-9a-fA-F]{3}", args.recover.suffix)):
        parser.error("recovery destination belongs to the input file family")
    try:
        with contextlib.ExitStack() as stack:
            source = stack.enter_context(args.input.open("rb"))
            prefix = stack.enter_context(args.recover.open("xb")) if args.recover else None
            timing = None
            if args.timing:
                from session_timing import TimingReport
                timing = TimingReport()
            elif args.asc:
                from session_asc import AscReport
                timing = AscReport()
            output = None if timing else sys.stdout
            if args.family:
                status = read_family(args.input, source, prefix, output, timing, args.gjp_gen2_334)
            else:
                # GR1 and its numbered continuations have always carried headers.
                # Headerless CAN recordings were emitted with the GC1 extension.
                suffix = args.input.suffix.upper()
                state = FamilyState() if suffix == ".GR1" else None
                if re.fullmatch(r"\.[0-9A-F]{3}",suffix):
                    state=FamilyState(next_segment=int(suffix[1:],16))
                status = read(source, prefix, output, timing, state, args.gjp_gen2_334)
            if timing is not None:
                print(json.dumps(timing.result(status == 0), indent=2, allow_nan=False))
            return status
    except OSError as exc:
        print(f"session I/O: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

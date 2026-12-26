#!/usr/bin/env python3
"""Inspect a Rev1 logger over POSIX USB CDC. Output one JSON object per line."""
import argparse
from collections import deque
from contextlib import contextmanager
from dataclasses import asdict
import errno
import fcntl
import json
import os
from pathlib import Path
import select
import struct
import sys
import termios
import time
import tty

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "protocol"))
import rev1_codec as wire


class LinkError(Exception):
    pass


@contextmanager
def open_cdc(path):
    fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    try:
        previous = termios.tcgetattr(fd)
        try:
            tty.setraw(fd, termios.TCSANOW)
            # Baud is informational on native CDC. Explicitly release DTR on exit.
            try:
                fcntl.ioctl(fd, termios.TIOCMBIS, struct.pack("i", termios.TIOCM_DTR))
            except OSError as exc:
                if exc.errno != errno.ENOTTY:  # Pseudoterminals have no modem lines.
                    raise
            yield Link(fd)
        finally:
            try:
                fcntl.ioctl(fd, termios.TIOCMBIC, struct.pack("i", termios.TIOCM_DTR))
            except OSError:
                pass
            try:
                termios.tcsetattr(fd, termios.TCSANOW, previous)
            except termios.error:
                pass  # A removed device no longer has restorable attributes.
    finally:
        os.close(fd)


class Link:
    def __init__(self, fd):
        self.fd = fd
        self.decoder = wire.StreamDecoder()
        self.frames = deque()
        self.hello = None
        self.request_id = 0

    def receive(self, deadline):
        while not self.frames:
            seconds = deadline - time.monotonic()
            if seconds <= 0 or not select.select([self.fd], [], [], seconds)[0]:
                raise LinkError(f"logger timeout, discarded frames {dict(self.decoder.errors)}")
            try:
                data = os.read(self.fd, 2048)
            except BlockingIOError:
                continue
            if not data:
                raise LinkError("USB device disconnected")
            self.frames.extend(self.decoder.feed(data))
        frame = self.frames.popleft()
        value = wire.decode_payload(frame)
        if frame.message_type == wire.MessageType.HELLO:
            if (value.schema_id, value.schema_revision) != (wire.SCHEMA_ID, wire.SCHEMA_REVISION):
                raise LinkError(f"unsupported schema {value.schema_id:#x} revision {value.schema_revision}")
            if self.hello and self.hello.boot_id != value.boot_id:
                raise LinkError("logger rebooted during this session")
            self.hello = value
        return frame, value

    def request(self, opcode, body, response_type, deadline):
        while time.monotonic() < deadline:
            self.request_id += 1
            payload = wire.encode_command(wire.Command(self.request_id, opcode, body))
            frame = wire.Frame(wire.MessageType.COMMAND, self.request_id, 0, payload, wire.FLAG_REQUEST_REPLY)
            packet = memoryview(wire.encode_frame(frame))
            while packet:
                seconds = deadline - time.monotonic()
                if seconds <= 0 or not select.select([], [self.fd], [], seconds)[1]:
                    raise LinkError("USB write timeout")
                try:
                    sent = os.write(self.fd, packet)
                except BlockingIOError:
                    continue
                if not sent:
                    raise LinkError("USB device disconnected during write")
                packet = packet[sent:]
            while True:
                frame, value = self.receive(deadline)
                if frame.flags != wire.FLAG_RESPONSE:
                    continue
                if frame.message_type == wire.MessageType.ACK:
                    if (value.request_id, value.opcode) != (self.request_id, opcode):
                        continue
                    if value.status == wire.AckCode.BUSY:
                        time.sleep(min(0.05, max(0, deadline - time.monotonic())))
                        break
                    if value.status != wire.AckCode.OK:
                        raise LinkError(f"{opcode.name} returned {value.status.name}")
                if frame.message_type == response_type:
                    return value
        raise LinkError(f"{opcode.name} timed out")

    def catalog(self, deadline):
        channels = {}
        total = None
        while total is None or len(channels) < total:
            start = len(channels)
            body = struct.pack("<HH", start, wire.MAX_CATALOG_ENTRIES)
            page = self.request(wire.Opcode.GET_CATALOG, body, wire.MessageType.CHANNEL_CATALOG, deadline)
            if (page.schema_revision != self.hello.schema_revision or page.start_index != start
                    or total is not None and total != page.total_entries or not page.channels):
                raise LinkError("inconsistent catalog pagination")
            total = page.total_entries
            for channel in page.channels:
                if channel.channel_id in channels:
                    raise LinkError(f"duplicate catalog ID {channel.channel_id}")
                channels[channel.channel_id] = channel
        return channels


def emit(kind, **fields):
    print(json.dumps(dict(type=kind, **fields), separators=(",", ":"), allow_nan=False), flush=True)


def monitor_fields(value):
    result = asdict(value)
    if result["refresh_age_us"] == wire.AGE_UNKNOWN:
        result["refresh_age_us"] = None
    for bit, field in enumerate(("lap_number", "current_ms", "delta_ms", "previous_ms", "best_ms")):
        if not value.valid_mask & (1 << bit):
            result[field] = None
    return result


def sensor_fields(sample, catalog):
    entry = catalog.get(sample.channel_id)
    if entry is None:
        raise LinkError(f"unadvertised sample ID {sample.channel_id}")
    scale = entry.decimal_exponent
    return dict(id=entry.channel_id, name=entry.name, source=entry.source.name, unit=entry.unit.name,
                raw=sample.value, decimal_exponent=scale,
                value=sample.value * 10**scale if sample.validity == wire.Validity.VALID else None,
                validity=sample.validity.name, quality=sample.quality,
                age_us=None if sample.age_us == wire.AGE_UNKNOWN else sample.age_us)


def run(args):
    with open_cdc(args.port) as link:
        deadline = time.monotonic() + args.timeout
        while link.hello is None:
            link.receive(deadline)
        emit("hello", **asdict(link.hello))
        if args.action == "status":
            value = link.request(wire.Opcode.GET_STATUS, b"", wire.MessageType.STATUS, time.monotonic() + args.timeout)
            status = asdict(value)
            status.update(logging_state=value.logging_state.name, sd_state=value.sd_state.name)
            emit("status", **status)
            return
        catalog = link.catalog(time.monotonic() + args.timeout)
        if args.action == "catalog":
            for ch in catalog.values():
                fields = asdict(ch)
                fields.update(source=ch.source.name, unit=ch.unit.name)
                emit("channel", **fields)
            return
        lookup = {str(ch.channel_id): ch.channel_id for ch in catalog.values()}
        for channel in catalog.values():
            if channel.name in lookup:
                raise LinkError(f"ambiguous channel name {channel.name!r} in catalog")
            lookup[channel.name] = channel.channel_id
        try:
            ids = [lookup[name] for name in args.channels]
        except KeyError as exc:
            raise LinkError(f"channel {exc.args[0]!r} absent from this boot's catalog") from exc
        body = struct.pack("<" + "H"*(len(ids)+2), args.period_ms, len(ids), *ids)
        link.request(wire.Opcode.SUBSCRIBE, body, wire.MessageType.ACK, time.monotonic() + args.timeout)
        batches = 0
        interval = max(args.timeout, 3*args.period_ms/1000)
        deadline = time.monotonic() + interval
        while not args.batches or batches < args.batches:
            frame, value = link.receive(deadline)
            if frame.message_type == wire.MessageType.STORAGE:
                emit("storage",mono_us=frame.mono_us,**value)
                continue
            if frame.message_type == wire.MessageType.MONITOR_LAP:
                emit("monitor", mono_us=frame.mono_us, **monitor_fields(value))
            elif frame.message_type == wire.MessageType.SAMPLE_BATCH:
                if any(sample.channel_id not in ids for sample in value):
                    raise LinkError("received an unsubscribed channel")
                emit("samples", mono_us=frame.mono_us, sequence=frame.sequence,
                     samples=[sensor_fields(sample, catalog) for sample in value])
                batches += 1
                deadline = time.monotonic() + interval


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port", help="logger CDC device, for example /dev/ttyACM0")
    parser.add_argument("--timeout", type=float, default=5, help="transaction timeout in seconds")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("catalog")
    sub.add_parser("status")
    stream = sub.add_parser("stream")
    stream.add_argument("channels", nargs="+", help="advertised channel names or decimal IDs")
    stream.add_argument("--period-ms", type=int, default=100)
    stream.add_argument("--batches", type=int, default=0, help="stop after N sample frames (0 runs until Ctrl-C)")
    args = parser.parse_args()
    if not 0 < args.timeout <= 120:
        parser.error("timeout must be greater than 0 and at most 120 seconds")
    if args.action == "stream" and (not 20 <= args.period_ms <= 5000 or args.batches < 0
                                   or len(args.channels) > wire.MAX_SUBSCRIPTION_CHANNELS):
        parser.error("stream requires 20..5000 ms, up to 64 channels and nonnegative batches")
    try:
        run(args)
    except KeyboardInterrupt:
        return 130
    except (LinkError, OSError, termios.error, wire.ProtocolError) as exc:
        print(f"read_live: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

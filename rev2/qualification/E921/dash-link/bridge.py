"""Forward bench frames between two native USB serial ports without a transceiver."""
import argparse
from contextlib import ExitStack
import re
import time

FRAME = re.compile(rb"BUS (?:[A-Fa-f0-9]{2}){1,282}00")


def pump(source, destination, pending, label):
    pending.extend(source.read(min(8192, source.in_waiting)))
    count = 0
    while b"\n" in pending:
        line, _, tail = pending.partition(b"\n")
        pending[:] = tail
        line = line.rstrip(b"\r")
        if FRAME.fullmatch(line):
            destination.write(line + b"\n")
            count += 1
        elif line and not line.startswith(b"BUS "):
            print(label, line.decode("ascii", "replace"), flush=True)
    if len(pending) > 1024:
        pending.clear()
    return count


def bridge(sender, display, duration=None, mark_after=None):
    to_display = bytearray()
    to_sender = bytearray()
    started = next_ping = time.monotonic()
    down = up = 0
    try:
        while True:
            now = time.monotonic()
            if duration is not None and now - started >= duration:
                break
            if now >= next_ping:
                display.write(b"\nBENCH ON\n")
                sender.write(b"\nBENCH ON\n")
                next_ping = now + 1
            down += pump(sender, display, to_display, "S3")
            up += pump(display, sender, to_sender, "DASH")
            if mark_after is not None and up and now - started >= mark_after:
                display.write(b"BENCH MARK\n")
                mark_after = None
            time.sleep(0.001)
    except KeyboardInterrupt:
        pass
    finally:
        for port in (sender, display):
            try:
                port.write(b"\nBENCH OFF\n")
            except OSError:
                pass
    print(f"Relayed {down} logger frames and {up} display responses")
    if not down or not up:
        raise SystemExit("No round trip. Check native USB ports and select HYBRID or WIRED on the display.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sender", required=True)
    parser.add_argument("--display", required=True)
    parser.add_argument("--seconds", type=float)
    parser.add_argument("--mark-after", type=float, help="seconds until a WIRED bench start mark")
    args = parser.parse_args()
    if args.sender.casefold() == args.display.casefold():
        parser.error("Use two different serial ports")
    import serial
    with ExitStack() as stack:
        ports = []
        for name in (args.sender, args.display):
            port = serial.Serial(port=None, baudrate=115200, timeout=0, write_timeout=1)
            port.dtr = port.rts = False
            port.port = name
            port.open()
            stack.enter_context(port)
            ports.append(port)
        bridge(*ports, args.seconds, args.mark_after)


if __name__ == "__main__":
    main()

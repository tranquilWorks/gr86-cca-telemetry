"""Exercise the PC bridge without pyserial, USB devices or wall-clock sleeps."""
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bridge


class Port:
    def __init__(self, *chunks):
        self.chunks = list(chunks)
        self.writes = []

    @property
    def in_waiting(self):
        return len(self.chunks[0]) if self.chunks else 0

    def read(self, count):
        return self.chunks.pop(0) if count else b""

    def write(self, line):
        self.writes.append(line)


sender = Port(b"BUS 123", b"400\r\nBUS xx00\nBUS 123\nBUS 7800\n", b"X" * 1200, b"BUS ab00\n")
display = Port(b"MARK\nBUS 55", b"00\n")
with patch.object(bridge, "time") as clock:
    clock.monotonic.side_effect = [0, 0, 0.25, 0.5, 1, 1.5]
    bridge.bridge(sender, display, 1.5, 0.5)
on, off = b"\nBENCH ON\n", b"\nBENCH OFF\n"
assert sender.writes == [on, b"BUS 5500\n", on, off]
assert display.writes == [on, b"BUS 123400\n", b"BUS 7800\n", b"BENCH MARK\n", on, b"BUS ab00\n", off]

silent = Port()
with patch.object(bridge, "time") as clock:
    clock.monotonic.side_effect = [0, 0, 1]
    try:
        bridge.bridge(Port(b"BUS 5600\n"), silent, 1, 0)
    except SystemExit as exc:
        assert "No round trip" in str(exc)
    else:
        raise AssertionError("Bridge missed one-way failure")
assert silent.writes == [on, b"BUS 5600\n", off]
print("PASS PC relay: fragmented frames, malformed input, keepalive, bench-only mark, teardown, one-way failure")

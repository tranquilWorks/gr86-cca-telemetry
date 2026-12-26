"""Fingerprint this sketch, its vendored BLE sources, and its build recipe."""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def digest():
    result = hashlib.sha256()
    inputs = [Path(__file__).resolve(), ROOT / "firmware/rev1/build.sh"]
    for folder in ("firmware/rev1/cca_telemetry", "libraries/NimBLE-Arduino/src"):
        inputs.extend(p for p in (ROOT / folder).rglob("*") if p.is_file())
    for path in sorted(inputs):
        result.update(path.relative_to(ROOT).as_posix().encode() + b"\0")
        result.update(hashlib.sha256(path.read_bytes()).digest())
    return result.hexdigest()


if __name__ == "__main__":
    print(digest())

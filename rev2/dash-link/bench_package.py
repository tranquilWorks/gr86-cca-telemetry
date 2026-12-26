"""Bundle the display's four Arduino flash segments and verify them against the merged image."""
import argparse
import hashlib
from pathlib import Path
import shlex
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED


def package(output, arguments, app0):
    args = arguments.read_bytes()
    lines = args.decode("ascii").splitlines()
    if "16MB" not in shlex.split(lines[0]):
        raise ValueError("expected 16 MB display flash")
    parts = [(int(offset, 0), name) for offset, name in map(shlex.split, lines[1:])]
    expected = [(0, "dash_link.ino.bootloader.bin"), (0x8000, "dash_link.ino.partitions.bin"),
                (0xe000, "boot_app0.bin"), (0x10000, "dash_link.ino.bin")]
    if parts != expected:
        raise ValueError(f"unexpected display flash layout: {parts}")
    merged = (output / "dash_link.ino.merged.bin").read_bytes()
    if len(merged) != 16 * 1024 * 1024:
        raise ValueError("unexpected merged image capacity")
    files = {"flash_args": args}
    for offset, name in parts:
        data = (app0 if name == "boot_app0.bin" else output / name).read_bytes()
        if not data or data != merged[offset:offset+len(data)]:
            raise ValueError(f"merged image mismatch at {offset:#x} for {name}")
        files[name] = data
    image = files["dash_link.ino.bin"]
    if image[0] != 0xe9 or int.from_bytes(image[12:14], "little") != 9:
        raise ValueError("expected ESP32-S3 application header")
    files["SHA256SUMS"] = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n"
                                for name, data in files.items()).encode()
    destination = output / "dash-link-28141.zip"
    with ZipFile(destination, "w") as archive:
        for name, data in files.items():
            info = ZipInfo(name)  # Stable zip metadata.
            info.compress_type = ZIP_DEFLATED
            archive.writestr(info, data)
    print(f"Waveshare 28141 bench package: {len(image)} app bytes, app SHA256 {hashlib.sha256(image).hexdigest()}")
    print(f"Verified four segments against {len(merged)} merged bytes. {destination.name}")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for argument in ("output", "arguments", "app0"):
        cli.add_argument(argument, type=Path)
    opts = cli.parse_args()
    package(opts.output, opts.arguments, opts.app0)

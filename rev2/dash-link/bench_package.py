"""Bundle the target's four Arduino flash segments and verify them against the merged image."""
import argparse
import hashlib
from pathlib import Path
import shlex
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED


def package(output, arguments, app0, target):
    capacity, archive_name = {
        "dash_link": (16, "dash-link-28141.zip"),
        "bench_cca": (8, "bench-cca-s3.zip"),
    }[target]
    args = arguments.read_bytes()
    lines = args.decode("ascii").splitlines()
    if f"{capacity}MB" not in shlex.split(lines[0]):
        raise ValueError("unexpected target flash size")
    parts = [(int(offset, 0), name) for offset, name in map(shlex.split, lines[1:])]
    expected = [(0, f"{target}.ino.bootloader.bin"), (0x8000, f"{target}.ino.partitions.bin"),
                (0xe000, "boot_app0.bin"), (0x10000, f"{target}.ino.bin")]
    if parts != expected:
        raise ValueError(f"unexpected display flash layout: {parts}")
    merged = (output / f"{target}.ino.merged.bin").read_bytes()
    if len(merged) != capacity * 1024 * 1024:
        raise ValueError("unexpected merged image capacity")
    files = {"flash_args": args}
    for offset, name in parts:
        data = (app0 if name == "boot_app0.bin" else output / name).read_bytes()
        if not data or data != merged[offset:offset+len(data)]:
            raise ValueError(f"merged image mismatch at {offset:#x} for {name}")
        files[name] = data
    image = files[f"{target}.ino.bin"]
    if image[0] != 0xe9 or int.from_bytes(image[12:14], "little") != 9:
        raise ValueError("expected ESP32-S3 application header")
    files["SHA256SUMS"] = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n"
                                for name, data in files.items()).encode()
    destination = output / archive_name
    with ZipFile(destination, "w") as archive:
        for name, data in files.items():
            info = ZipInfo(name)  # Stable zip metadata.
            info.compress_type = ZIP_DEFLATED
            archive.writestr(info, data)
    print(f"{target} bench package: {len(image)} app bytes, app SHA256 {hashlib.sha256(image).hexdigest()}")
    print(f"Verified four segments against {len(merged)} merged bytes. {destination.name}")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for argument in ("output", "arguments", "app0"):
        cli.add_argument(argument, type=Path)
    cli.add_argument("target", choices=("dash_link", "bench_cca"))
    opts = cli.parse_args()
    package(opts.output, opts.arguments, opts.app0, opts.target)

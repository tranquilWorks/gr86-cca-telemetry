"""Guard a serial VBUS sweep. A machine check cannot approve a physical USB port."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import re

from interlock import digest, read, unique, vault

NUMBERS = """rise_lo_uv rise_hi_uv fall_lo_uv fall_hi_uv error_uv
ref_min_uv ref_max_uv ref_error_uv rise_ns fall_ns rearmed_ns removed_ns
low_ns time_error_ns""".split()
CONDITIONS = (
    "common_clock calibrated clean_edges loaded no_reset no_clip "
    "source_removed stable_low"
).split()


def require(ok, reason):
    if not ok:
        raise ValueError("USB " + reason)


def blank():
    return dict.fromkeys(NUMBERS, None) | dict(
        boot="",
        orientation="",
        scope="",
        instrument="",
        checks=dict.fromkeys(CONDITIONS, None),
    )


def limits(post):
    d = post.get("usb_screen")
    require(type(d) is dict and d.keys() == blank().keys(), "screen fields")
    require(
        type(d["boot"]) is str
        and re.fullmatch("[0-9A-F]{16}", d["boot"])
        and int(d["boot"], 16)
        and d["boot"] in post["boots"].values()
        and d["orientation"] in ("A", "B"),
        "powered boot or orientation",
    )
    require(
        type(d["instrument"]) is str
        and d["instrument"].strip().casefold()
        not in {"", "n/a", "none", "pending", "unknown"}
        and type(d["checks"]) is dict
        and set(d["checks"]) == set(CONDITIONS)
        and all(x is True for x in d["checks"].values()),
        "uncontrolled capture",
    )
    require(
        all(type(d[k]) is int and 0 < d[k] < 10**15 for k in NUMBERS),
        "integer readings",
    )
    e = d["error_uv"]
    for edge in ("rise", "fall"):
        lo, hi = d[edge + "_lo_uv"], d[edge + "_hi_uv"]
        # The uncertainty includes trigger alignment, ramp speed, loading,
        # comparator delay and meter error in addition to the sample bracket.
        require(0 <= hi - lo <= 10000 - 2 * e, "edge uncertainty")
        require(4400000 <= lo - e and hi + e <= 4700000, "trip outside fresh window")
    require(d["fall_hi_uv"] + e < d["rise_lo_uv"] - e, "overlapping thresholds")
    u = d["ref_error_uv"]
    require(
        1225000 + u <= d["ref_min_uv"] <= d["ref_max_uv"] <= 1254000 - u,
        "reference range",
    )
    t = d["time_error_ns"]
    marks = [d[k + "_ns"] for k in ("rise", "fall", "rearmed", "removed", "low")]
    require(
        marks[0] > t and all(a + 2 * t < b for a, b in zip(marks, marks[1:])),
        "event order",
    )
    require(marks[-1] - marks[-2] + 2 * t <= 3000000, "slow withdrawal")
    require(digest(d["scope"]), "scope identity")
    return marks[-1] + t


def owner(post):
    # The same raw object may only support this acquisition and readings.
    # The signed station run independently binds configuration and images.
    bound = {
        k: post[k]
        for k in ("unit", "lot", "serial", "acquisition_id", "after_i05", "usb_screen")
    }
    raw = (
        json.dumps(bound, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode()
    return dict(step="USB", index=sha256(raw).hexdigest(), slot=0)


def verify(folder, post, span_us):
    require(limits(post) <= 1000 * span_us, "outside powered span")
    root = vault(Path(folder).resolve())
    key = post["usb_screen"]["scope"]
    read(root, key + ".scope", key, True)
    tag = read(root, key + ".owner.json")
    require(
        type(tag) is dict and type(tag.get("slot")) is int and tag == owner(post),
        "scope ownership",
    )


def stage(post_file, scope, output):
    from interlock_prepare import copy_raw, dump, write

    require(
        post_file.is_file()
        and not post_file.is_symlink()
        and post_file.stat().st_nlink == 1
        and not post_file.samefile(scope),
        "source files",
    )
    require(
        output.is_absolute()
        and not output.exists()
        and not output.is_symlink()
        and output.parent.resolve() == output.parent
        and not output.is_relative_to(Path(__file__).resolve().parents[4]),
        "use new private directory outside repository",
    )
    data = post_file.read_bytes()
    post = json.loads(data, object_pairs_hook=unique)
    with tempfile.TemporaryDirectory(dir=output.parent) as name:
        root = Path(name)
        key = copy_raw(scope, root)
        require(post["usb_screen"]["scope"] in ("", key), "scope identity")
        post["usb_screen"]["scope"] = key
        limits(post)
        write(root, key + ".owner.json", dump(owner(post)))
        require(post_file.read_bytes() == data, "measurement changed")
        output.mkdir(mode=0o700)
        for path in root.iterdir():
            with path.open("rb") as src, (output / path.name).open("xb") as target:
                import shutil

                shutil.copyfileobj(src, target)
        read(output, key + ".scope", key, True)
        require(read(output, key + ".owner.json") == owner(post), "staged scope")
    return key


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("postflash", "capture", "new_folder"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    print(
        "Set usb_screen.scope to", stage(args.postflash, args.capture, args.new_folder)
    )
    print("Keep the scope and owner together in the private waveform vault. HOLD.")

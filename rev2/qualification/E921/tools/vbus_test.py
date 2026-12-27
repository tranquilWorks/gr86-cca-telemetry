"""Independent USB oracle and adversarial checks of offline evidence handling."""

import hashlib
from itertools import product
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

E = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(E / "operator"), str(E.with_name("E912") / "tools")]
from usb_window import gate
import vbus_screen as usb


def failure(f, word):
    try:
        f()
    except ValueError as exc:
        assert word in str(exc), exc
    else:
        raise AssertionError(word)


def test():
    assert __debug__
    boot = "1234567812345678"
    post = dict(
        unit="synthetic",
        lot="dry",
        serial="example",
        acquisition_id="1" * 32,
        after_i05="2" * 32,
        boots=dict(functional=boot),
    )
    raw = b"synthetic VBUS scope bytes"
    key = hashlib.sha256(raw).hexdigest()
    d = usb.blank() | dict(
        orientation="A",
        scope=key,
        instrument="offline fixture",
        boot=boot,
        rise_lo_uv=4691000,
        rise_hi_uv=4699000,
        fall_lo_uv=4401000,
        fall_hi_uv=4409000,
        error_uv=1000,
        ref_min_uv=1225200,
        ref_max_uv=1253800,
        ref_error_uv=200,
        time_error_ns=3000,
        rise_ns=1000000,
        fall_ns=2500000,
        rearmed_ns=3000000,
        removed_ns=5000000,
        low_ns=7994000,
    )
    d["checks"] = dict.fromkeys(d["checks"], True)
    post["usb_screen"] = d
    assert usb.limits(post) == 7997000
    # For the historic center/error gate use integer half-widths on both
    # edges. Compare away from binary-floating ties, then check exact
    # endpoints separately in integer units.
    count = bad = 0
    for r, f, guard, vmin, vmax, withdraw in product(
        (4550000, 4565000, 4695001),
        (4404999, 4510000, 4549010),
        (500, 2500, 5000, 5001),
        (1224999, 1230000),
        (1253999, 1254001),
        (2999999, 3000001),
    ):
        delta = guard - 250
        z = d | dict(
            rise_lo_uv=r - delta,
            rise_hi_uv=r + delta,
            fall_lo_uv=f - delta,
            fall_hi_uv=f + delta,
            error_uv=250,
            ref_min_uv=vmin + 200,
            ref_max_uv=vmax - 200,
            low_ns=d["removed_ns"] + withdraw - 2 * d["time_error_ns"],
        )
        expected = True
        try:
            gate(r / 1e6, f / 1e6, guard / 1e6, withdraw / 1e6, vmin / 1e6, vmax / 1e6)
        except ValueError:
            expected = False
        try:
            usb.limits(post | dict(usb_screen=z))
        except ValueError:
            assert not expected
            bad += 1
        else:
            assert expected
        count += 1
    assert 0 < bad < count == 288
    print(
        "PASS exact USB limits, E912 matched",
        count,
        "comparisons including",
        bad,
        "refusals",
    )
    with TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        run = root / "run"
        run.mkdir()
        capture = run / "capture"
        capture.write_bytes(raw)
        source = run / "postflash"
        draft = post | dict(usb_screen=d | dict(scope=""))
        source.write_text(json.dumps(draft))
        out = root / "objects"
        assert (
            usb.stage(source, capture, out) == key
            and json.loads(source.read_bytes()) == draft
        )
        os.environ["GR86_A08_RAW"] = str(out)
        os.environ["GR86_I05_CUSTODY"] = str(root / "station")
        usb.verify(run, post, 7997)
        failure(lambda: usb.verify(run, post, 7996), "outside powered span")
        failure(lambda: usb.verify(run, post | dict(serial="other"), 7997), "ownership")
        failure(lambda: usb.stage(source, capture, out), "private directory")
        scope = out / (key + ".scope")
        owner = out / (key + ".owner.json")
        scope.write_bytes(raw + b"x")
        failure(lambda: usb.verify(run, post, 7997), "waveform digest")
        scope.write_bytes(raw)
        alias = root / "alias"
        alias.hardlink_to(scope)
        failure(lambda: usb.verify(run, post, 7997), "linked")
        alias.unlink()
        original = owner.read_bytes()
        owner.write_text(json.dumps(json.loads(original) | dict(slot=False)))
        failure(lambda: usb.verify(run, post, 7997), "ownership")
        owner.write_text('{"slot":0,' + original.decode()[1:])
        failure(lambda: usb.verify(run, post, 7997), "duplicate")
        owner.write_bytes(original)
        usb.verify(run, post, 7997)
        print(
            "PASS scope round trip and seven raw, time and ownership refusals. Manual review only."
        )


if __name__ == "__main__":
    test()

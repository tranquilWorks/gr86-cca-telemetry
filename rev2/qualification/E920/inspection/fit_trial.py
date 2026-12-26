"""Exercise the staged installed-fit guard and the pre-guard calibration control."""
import datetime as dt
from decimal import Decimal
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import ModuleType
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
E=HERE.parent
sys.path.insert(0,str(E/'tools'))
import bench
import product


def reject(fn, reason="installed fit ratio exceeds 0.00130"):
    try:
        fn()
    except ValueError as exc:
        assert reason in str(exc), (reason, str(exc))
    else:
        raise AssertionError("accepted " + reason)


def threshold(cal):
    # Independent decimal budget on both sides of every representable
    # excitation bound. The upper signal limit decreases monotonically.
    for exc in range(1000,25001):
        margin=Decimal("0.00130")*(4900000-exc)-Decimal("0.94")*exc
        signal=max(1000,int(margin))
        calls=lambda s: cal.installed_fit(dict(SIG=s/1e6,EXC=exc/1e6))
        if margin>=1000:
            calls(signal)
            signal+=1
        reject(lambda: calls(signal))
    for x in (True,None,0,-1,.000999,.025001,float('nan'),float('inf')):
        reject(lambda: cal.installed_fit(dict(EXC=.003,SIG=x)), "channel range")
    reject(lambda: cal.installed_fit(dict(SIG=.00299999,EXC=.0025)), "channel resolution")
    print("PASS 24001 whole-microvolt excitation bounds and independent decimal comparison")


def run(root):
    p=bench.scope["stage"](root/"E920")
    station=p.parents[1]/"station"
    sys.path[:0]=[str(p),str(p.parent),str(station)]
    import calibrate as cal
    import dry_unit
    import utc_test
    dry_unit.synthetic_station()
    assert Path(cal.__file__)==station/"calibrate.py"
    assert product.load()["calibration"]["staged_sha"]==product.pin(Path(cal.__file__))
    binding=product.load()
    frozen=root/"without-fit.json"
    with patch.object(product,"BIND",frozen):
        frozen.write_bytes(product.serial({k:v for k,v in binding.items() if k!="calibration"}))
        reject(product.load,"stale calibration guard")
        for k in binding["calibration"]:
            frozen.write_bytes(product.serial(dict(binding,calibration=dict(binding["calibration"],**{k:"old"}))))
            reject(product.load,"stale calibration guard")
    threshold(cal)
    # Authentic prior algorithm, but staged against this application's hash.
    # Retain its rejected transcript only inside this transient test directory.
    legacy=ModuleType("pre_guard")
    legacy.__file__=str(station/"legacy.py")
    original=E.with_name("E9")/"station/calibrate.py"
    exec(compile(original.read_bytes(),str(original),"exec"),legacy.__dict__)
    assert legacy.IMAGE==cal.IMAGE
    old=utc_test.MIDNIGHT+dt.timedelta(minutes=90)
    with patch.object(dt,"datetime",utc_test.Clock):
        for error in (.0004,.0006,.0008,.0009,.003):
            class Meter(utc_test.PhysicalPath):
                def metadata(self):
                    return dict(super().metadata(),uncertainty_V=error)
            def sample(module):
                utc_test.Clock.at=old
                meter=Meter()
                data={}
                def acquire():
                    module.run(meter.device,meter,data,True,"EXAMPLE",nonces=(f"{i:016X}" for i in range(1,32)))
                blocked=error>.0008 and module is cal
                if blocked:
                    reject(acquire)
                else:
                    acquire()
                assert data["outputs_off"] and meter.is_off() and data["open_after_shutdown"]
                assert data["verdict"]==("abort" if blocked else "electrical sweep only")
                assert sum(s.startswith("CAL ADC") for s,_ in data["commands"])==4
                assert sum(s.startswith("CAL VERIFY") for s,_ in data["commands"])==(0 if blocked else 2)
                return json.loads(json.dumps(data))

            raw=sample(legacy)
            utc_test.Clock.at=old+dt.timedelta(seconds=1)
            legacy.audit(raw,old.date())
            current=sample(cal)
            assert raw["bounds"]==current["bounds"] and raw["ratio"]==current["ratio"]<=.006
            utc_test.Clock.at=old+dt.timedelta(seconds=1)
            if error<=.0008:
                assert raw["ratio"]<=.00130 and current==raw
                cal.audit(current,old.date())
            else:
                assert raw["ratio"]>.00130
                reject(lambda: cal.audit(raw,old.date()))
                reject(lambda: cal.audit(dict(raw,ratio=.001),old.date()))
                reject(lambda: cal.parse_final(raw["post_cycle"],raw["unit"]))
            if error==.0009:
                # Try to take inappropriate credit for the old calibration
                # in an otherwise valid partially sealed I05 before A01.
                reject(lambda: utc_test.seal(raw))
    print("PASS pre-guard replay, withheld CAL VERIFY, relay shutdown and I05 partial archive refusal")
    previous=subprocess.run([sys.executable,"-B",station/"test.py"],capture_output=True,text=True,check=True)
    assert "PASS J201 allowlist" in previous.stdout and "PASS rejected ratio" in previous.stdout
    assert "excessive pair skew fail closed" in previous.stdout
    # The public route must stage the same calibration rather than revive
    # the historical entry point or substitute a production adapter.
    report=root/"simulation"
    subprocess.run([sys.executable,"-B",E/"tools/bench.py","calibrate",report,"--confirmed"],check=True)
    doc=json.loads(report.read_bytes())
    assert doc["mode"]=="simulated" and doc["outputs_off"] and doc["ratio"]<=.00130
    assert doc["equipment"]["firmware_sha256"]==cal.IMAGE
    assert doc["verdict"]=="electrical sweep only"
    reject(lambda: cal.audit(doc,dt.date.fromisoformat(doc["date"])),"mode")
    print("PASS staged legacy adverse controls and E9.20 simulation route. Both lots HOLD.")


if __name__=="__main__":
    if not __debug__ or sys.argv[1:]:
        raise SystemExit("Run without optimization or options")
    with tempfile.TemporaryDirectory() as tmp:
        run(Path(tmp))

"""E9.20 auxiliary power analysis. Deterministic calculations, never a hardware release."""
import argparse
import csv
from hashlib import sha256
import io
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD = HERE.parent.parent / "E912" / "checks" / "power"
PRE = HERE.parent.parent / "E917" / "auxiliary"
PINS = {
    "paths.csv": "601fc7110e9499886f80e54b7c7403956601e57b63eb1cb0827975f521559e2d",
    "U151-routes.csv": "a81ba1570f1ecc63a586dc0bb55285e65e11c5d0c1b9c31d55cd122a94870a0e",
    "U151-capacitors.csv": "95e2372be4cb961a77ddb406f77b34393a32d47a60e52db237f2bc26c291ba70",
    "U153-settle.csv": "c580a8a2cd9b4caed465f4094a019d32c2353c5cb70c3c77706e10b4e220fe95",
    "switch.csv": "41759056eb25dd50f744ac2c2c58be930c77edafe7659439fba4fb278d0337c5",
    "CRM-screen.json": "62ecda9328486ac2fa51e5ebe5de99e425c5ac9b920049a31be6b8d1fc35dd2d",
    "CRM-release.csv": "9ccd29c7869a1097f1d5bfdfaa9da555a4443ce644824c08fd3511758147bf7e",
    "charge.csv": "37c2f9d050ebbb2100569c5964aa836fd1eeece6cdd63ef57e26456a08689d54",
    "L151.csv": "0316d0f9138ef3959819db518b2b22ddf83007f3135242fe2eb5814c2a86f917",
}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def rows(name):
    with (OLD / name).open() as file:
        return list(csv.DictReader(file))


def materialize(name, data, write):
    path = HERE / name
    if write:
        path.write_bytes(data.encode("utf-8"))
    require(path.read_bytes() == data.encode("utf-8"), f"{name} differs on regeneration")


def table(name, data, write):
    stream = io.StringIO()
    out = csv.DictWriter(stream, list(data[0]), lineterminator="\n")
    out.writeheader()
    for d in data:
        require(d.keys() == data[0].keys(), name)
        out.writerow({k:format(v, ".9g") if isinstance(v, float) else v for k,v in d.items()})
    materialize(name+"-HOLD.csv", stream.getvalue(), write)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="update checked calculations")
    parser.add_argument("--spice", action="store_true", help="independent NGspice simulations")
    opts = parser.parse_args()
    for name, digest in PINS.items():
        require(sha256((OLD / name).read_bytes()).hexdigest() == digest, name)

    def emit(name,data):
        table(name,data,opts.write)

    require(sha256((PRE/"load-HOLD.csv").read_bytes()).hexdigest() ==
            "f81f092c352f7cfcc569e8c34bab73c3d7ce6912a01a820bf8b902cf6991ea3b","historic trace")
    from pins import check
    from storage import backup, partial
    from reenable import warm
    from sequencing import check_gates,headroom,power
    from clock_budget import assess
    from turnoff import verify
    from charger_life import challenge
    from slot_driver import startup
    from balance import inventory
    check(emit)
    startup(emit)
    inventory(emit)
    assess(emit)
    verify(emit,opts.spice,opts.write)
    challenge(opts.write)
    check_gates(opts.spice,opts.write)
    headroom(emit)
    from recovery import restart,losses
    from run_gate import run
    run(emit,opts.spice,opts.write)
    restart(emit)
    losses(emit)
    power(emit,opts.spice,opts.write)
    backup(emit,opts.spice,opts.write)
    warm(emit)
    from charge_path import assess as path
    path(emit)
    from support import cross
    cross(emit,opts.spice,opts.write)
    import split
    split.cross(emit,opts.spice,opts.write)
    from charge_logic import logic
    logic(emit)
    partial(emit)
    print("PASS numerical reproduction and adverse controls. Unresolved electrical limits. HOLD both lots.")


if __name__ == "__main__":
    main()

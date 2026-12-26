"""Reprice two unissued candidate placements and replay electrical controls offline."""
import argparse
import csv
from hashlib import sha256
import io
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
os.environ["OPENBLAS_NUM_THREADS"] = os.environ["OMP_NUM_THREADS"] = "1"
import drive
import options
import reset

HERE = Path(__file__).resolve().parent
DRIVE = "f1a276bae832268cb6024a03373c5d2e5df9b227609a133d438f5e5a0349a7e5"


def serialize(rows):
    f = io.StringIO()
    columns = list(rows[0])
    writer = csv.DictWriter(f,columns,lineterminator="\n")
    writer.writeheader()
    for r in rows:
        assert set(r)==set(columns) and r["status"]=="HOLD"
        writer.writerow({k:format(v,".10g") if isinstance(v,float) else v for k,v in r.items()})
    return f.getvalue().encode()


def main():
    if not __debug__:
        raise RuntimeError("Run without Python optimization")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick",action="store_true",help="Replay the 1 ns winners and all non-design controls without reselecting the winners")
    args = parser.parse_args()
    options.reject_substitutions()
    tables = {"reset":reset.run(), "land":options.screen(), "lots":options.costs(),
              "bias":drive.high_gate()}
    path = HERE/"drive-HOLD.csv"
    assert sha256(path.read_bytes()).hexdigest()==DRIVE
    if args.quick:
        with path.open() as f:
            tables["drive"] = list(csv.DictReader(f))
    else:
        tables["drive"] = drive.run()
    drive.witness(tables["drive"])
    drive.issued_controls()
    for key,data in tables.items():
        assert serialize(data)==(HERE/f"{key}-HOLD.csv").read_bytes(),key
    print("R203 and R1407. Five HOLD tables agree. Both factory lots remain blocked.")


if __name__=="__main__":
    main()

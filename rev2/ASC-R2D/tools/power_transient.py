"""Run the R2D native-netlist-bound buck simulation and print the case intervals as CSV."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def main():
    here=Path(__file__).resolve().parent
    with TemporaryDirectory() as temp:
        data=Path(temp)/"core.csv"
        check=subprocess.run([sys.executable,here/"core_corners.py",here.parent/"cad/GR86_Rev1.kicad_sch",data],
                             stdout=sys.stderr)
        if data.is_file():sys.stdout.write(data.read_text())
        return check.returncode


if __name__=="__main__":raise SystemExit(main())


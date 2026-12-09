"""Trial a local series-ESR reservoir at 5V_SOURCE for the severe main-rail step."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from itertools import product
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from switching import ROOT
import core_corners


def simulate(exe, board, case):
    capacity, esr, source, reference, bank, thermal, load = case
    tolerance = .0001 + 100*5e-6
    ratio = (1-tolerance)/(1+tolerance)
    if reference > 1.2:
        ratio = 1/ratio
    cf, lf, dcr = (.35,.8,.0165*1.393) if thermal == "hot" else (1.1,1.2,.0165*.75)
    # Argument order is the released core_intervals.cpp optional-reservoir interface.
    args = [source,reference,bank,5,board["R122"]*ratio,board["R123"],board["R124"],
            board["C125"],board["C126"],(board["C127"]+board["C128"])*cf,
            board["L121"]*lf,board["R121"],board["R110"],
            sum(board[r] for r in ("C1401","C1402","C1408"))*cf,
            sum(board[r] for r in ("C121","C122","C123","C129"))*cf,board["C401"]*cf,
            load,.15,.99,capacity*1e-6,esr,0,dcr,.65,.25,0,0,1]
    values = subprocess.check_output([exe,*map(str,args)],text=True).splitlines()
    if len(values) != 3:
        raise ValueError("Severe load, settled, and release intervals required")
    rows = [list(map(float,line.split())) for line in values]
    return [*case,min(row[0] for row in rows),max(row[1] for row in rows)]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("netlist",type=Path)
    parser.add_argument("csv",type=Path)
    args=parser.parse_args()
    board=core_corners.inputs(ElementTree.parse(args.netlist))
    cases=product((0,80,264,376,752,1200),(.015,.04),(8,16),(1.181,1.218),
                  (0,.15),("hot","cold"),(0,1))
    with TemporaryDirectory() as work:
        exe=Path(work)/"core"
        subprocess.run(["c++","-std=c++17","-O3",ROOT/"tools/core_intervals.cpp","-o",exe],check=True)
        with ThreadPoolExecutor(4) as pool:
            rows=list(pool.map(lambda case: simulate(exe,board,case),cases))
    with args.csv.open("w",newline="") as stream:
        writer=csv.writer(stream,lineterminator="\n")
        writer.writerow("extra_effective_uF ESR_ohm source_V reference_V bank_ohm thermal load_model min_V max_V".split())
        writer.writerows(rows)


if __name__=="__main__":
    main()

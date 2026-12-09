"""Resolve coincident drain voltage/current and duration in the worst display limiter events."""
import argparse
import json
from math import isfinite
import os
from pathlib import Path
import subprocess


def reduce_trace(path):
    previous=None
    count=0
    power_peak=0.
    at_peak=None
    time_above=reverse_j=forward_j=0.
    max_forward_i=0.
    with path.open() as stream:
        header=next(stream).split()
        if header!=["time","v(drain,local)","v(gate,local)","i(Vpass)"]:
            raise ValueError(f"Unexpected trace columns {header}")
        for line in stream:
            time,vds,vgs,current=map(float,line.split())
            if not all(map(isfinite,(time,vds,vgs,current))) or previous and time<=previous[0]:
                raise ValueError("Bad ngspice sample")
            if time<.020:
                continue
            power=vds*current
            if power>power_peak:
                power_peak=power
                at_peak=dict(time_s=time,drain_source_V=vds,gate_source_V=vgs,drain_current_A=current)
            if vds>0:
                max_forward_i=max(max_forward_i,current)
            if previous:
                dt=time-previous[0]
                # Trapezoid by conduction quadrant; sign changes are bounded by the integration step.
                for old,w in ((previous[1:],dt*.5),((vds,current),dt*.5)):
                    voltage,amps=old
                    if voltage>=0 and amps>=0:
                        forward_j+=w*voltage*amps
                    if voltage<0 and amps<0:
                        reverse_j+=w*voltage*amps
                    if voltage>=0 and amps>=0 and voltage*amps>420:
                        time_above+=w
            previous=time,vds,current
            count+=1
    if count<100 or at_peak is None:
        raise ValueError("Incomplete transient")
    return dict(samples=count,peak_W=power_peak,simultaneous_peak=at_peak,forward_absorbed_J=forward_j,
                reverse_absorbed_J=reverse_j,forward_seconds_over_420W=time_above,max_forward_A=max_forward_i)


def run(work,summary):
    cols=summary["display_pulse_maxima"]
    selected={name for _,name in cols.values()}
    selected.add(summary["display_ratings"]["max_ds"]["case"])
    result={}
    for name in sorted(selected):
        source=work/"display"/name/"model.cir"
        out=work/("wave-"+name)
        out.mkdir(exist_ok=True)
        model=source.read_text()
        deck=model[:model.rindex(".end")]+""".control
set numdgt=17
set wr_singlescale
set wr_vecnames
run
wrdata pulse.dat v(drain,local) v(gate,local) i(Vpass)
quit
.endc
.end
"""
        (out/"model.cir").write_text(deck)
        with (out/"ngspice.log").open("w") as log:
            subprocess.run([os.getenv("NGSPICE","ngspice"),"-b","model.cir"],cwd=out,
                           stdout=log,stderr=subprocess.STDOUT,check=True)
        result[name]=reduce_trace(out/"pulse.dat")
    return dict(cases=result,comparison="Littelfuse DS100260F specifies a 420 W point at 200 V, 2.1 A, "
                "75 C case and one 5 s forward pulse. Time above that wattage is descriptive. "
                "Use the pulse-width-specific SOA curves and case temperature; a single power limit cannot certify SOA.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path,help="Completed system_sim.py scratch directory")
    parser.add_argument("system_report",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    args.output.write_text(json.dumps(run(args.work.resolve(),json.loads(args.system_report.read_text())),indent=2)+"\n")

"""Reproduce the issued PI sensitivity and compare the proposed connector reservoir."""
import argparse
import cmath
import csv
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import math
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from xml.etree import ElementTree


import json


def stability(c0, c1, c2, ru, rs, lead, bulk, esr, kp, ki, w, bottom, top, inductance):
    """Lowest phase margin at a unity crossing in the continuous-time PI model."""
    def gain(hz):
        s = 2j * math.pi * hz
        yport = s * c2 + s * bulk / (1 + s * bulk * (esr+s*inductance))
        yef = s * c1 + yport / (1 + rs * yport)
        yreg = s * c0 + yef / (1 + ru * yef)
        compensation = (1 + s * top * lead) / (1 + s * (top*bottom/(top+bottom)) * lead)
        return (kp + ki/s) * compensation / ((1 + s/(5*w)) * yreg)
    margins = []
    start = 1.
    for k in range(1, 321):
        stop = 10**(k/40)
        if (abs(gain(start)) >= 1) != (abs(gain(stop)) >= 1):
            l, h = start, stop
            for _ in range(28):
                mid = math.sqrt(l*h)
                if (abs(gain(mid)) >= 1) == (abs(gain(l)) >= 1):
                    l = mid
                else:
                    h = mid
            phase = math.degrees(cmath.phase(gain(math.sqrt(l*h))))
            margins.append(180 + (phase if phase <= 0 else phase - 360))
        start = stop
    if not margins:
        raise ValueError("No unity crossing in 1 Hz to 100 MHz")
    return min(margins)


def run(job, banks, copper, port, output=None):
    name, frac, efuse, fn, zeta, edge, cf_nf, bulk_uf, esr, loop_nh = job
    sign = -1 if edge == "load" else 1
    before, after = (0., .075) if sign == -1 else (.075, 0.)
    trim = 12 if name == "fitted" else 14.3
    top = 4990*(1+sign*.0006) + 360*(1+sign*.002)
    bottom = 1000*(1-sign*.0012) + trim*(1-sign*.0035)
    voltage = .8*(1+sign*.01)*(1+top/bottom) + sign*100e-9*top
    ru = efuse + copper["feed_ohm_100C"]
    rs = (0.30 if name == "fitted" else .020)*1.01 + copper["post_efuse_ohm_100C"]
    c0, c1, c2 = (banks[k]*frac for k in ("SENSOR_REG","OIL_EFUSE_OUT","OIL_5V"))
    w = 2*math.pi*fn
    kp, ki = 2*zeta*w*c0, w*w*c0
    sense, compensation, reservoir = "set reg", "", ""
    if cf_nf:
        sense = "err 0"
        compensation = f"""Eraw raw 0 set reg 1
Rtop raw fb {top}
Rbottom fb 0 {bottom}
Clead raw fb {cf_nf}n IC=0
Eerror err 0 fb 0 {(top+bottom)/bottom}"""
    if bulk_uf:
        reservoir = f"Rbulk rail series {esr}\nLrail series bulk {loop_nh}n IC=0\nCbulk bulk 0 {bulk_uf}u IC={voltage-before*(ru+rs)}"
    positive, negative = sense.split()
    duration = "1m" if name == "fitted" else "5m"
    circuit = f"""ASC-R2D output-referred loop, initial state at previous steady load
Vset set 0 {voltage}
{compensation}
Gintegral 0 state {sense} {ki}
Cintegral state 0 1 IC={before}
Bcmd cmd 0 V=v(state)+{kp}*v({positive},{negative})
Rdrive cmd drive 1
Cdrive drive 0 {1/(5*w)} IC={before}
Bdrive 0 reg I=v(drive)
Creg reg 0 {c0} IC={voltage}
Rf reg ef {ru}
Cef ef 0 {c1} IC={voltage-before*ru}
Rs ef rail {rs}
Cport rail 0 {c2} IC={voltage-before*(ru+rs)}
{reservoir}
Rport rail port {port}
Iload port 0 PWL(0 {before} 5u {before} 6u {after})
.tran .15u {duration} uic
.meas tran low min v(port) from=4u to={duration}
.meas tran high max v(port) from=4u to={duration}
.meas tran last find v(port) at={duration}
.end
"""
    with TemporaryDirectory() as directory:
        path = Path(directory) / "loop.cir"
        path.write_text(circuit)
        if output is not None: output.write_text(circuit)
        out = subprocess.check_output([os.environ.get("NGSPICE","ngspice"), "-b",path],
                                      text=True, stderr=subprocess.DEVNULL)
    values = {k:float(v) for k,v in re.findall(r"^(low|high|last)\s*=\s*([-+0-9.eE]+)",out,re.M)}
    settled = abs(values["last"] - (voltage-after*(ru+rs+port)))
    pm = stability(c0,c1,c2,ru,rs,cf_nf*1e-9,bulk_uf*1e-6,esr,kp,ki,w,bottom,top,loop_nh*1e-9)
    return [*job,values["low"],values["high"],settled,round(pm,3),
            values["low"]>=4.9 and values["high"]<=5.1]

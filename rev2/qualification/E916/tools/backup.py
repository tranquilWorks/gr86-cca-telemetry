"""C407 decision. Size and independently integrate the isolated charge-path proposal only."""
from itertools import product
import json
from math import exp,log
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from reduce import E,csvdata,write,require,records

D=E.with_name("E912")/"checks/power"
M=E/"manufacturing"
LOW,HIGH=.47*.9*.70,.47*1.3*1.3
# Lower bound credits no unverified internal charging. Allocate the entire
# drop at R412 to the receiver. Charging has an extra 2 s lost to startup.
def bound(rail,R,C,ESR,rtc,leak,parasitic):
    drain=(rtc+leak+parasitic)*1.e-6
    tau=(R+ESR)*C
    asym=rail-drain*(R+ESR)
    charged=asym*(1.-exp(-298./tau))
    pin=charged-1800*drain/C-drain*ESR-rtc*1e-6*103.3
    turn=2.-tau*log(1-(2.05+rtc*1e-6*103.3+drain*ESR)/asym)
    imax=(charged-.05-2.-rtc*1e-6*103.3)/(1800/C+ESR)
    return dict(rail_V=rail,R_ohm=R,C_F=C,ESR_ohm=ESR,rtc_uA=rtc,capacitor_uA=leak,
                reverse_and_board_uA=parasitic,charge_from_empty_s=300,hold_s=1800,
                initial_mA=1000*rail/R,loss_mW=1000*rail**2/R,
                pickup_s=turn,core300_V=charged,pin2100_V=pin,margin_incl_50mV=pin-2.05,
                additional_off_uA=(imax-drain)*1e6,status="EXPERIMENT HOLD")


def spice(row):
    amps=(row["rtc_uA"]+row["capacitor_uA"]+row["reverse_and_board_uA"])*1e-6
    # This is a lower-envelope model. Replace even the tiny LDO bleed by
    # a full-time current sink and model the off transition with an ideal switch.
    return f"""E916 alternate backup RC lower envelope, no internal charging
Vrail a 0 {row['rail_V']}
Ven en 0 PWL(0 0 1.999 0 2 1 300 1 300.001 0 2100 0)
Bfeed 0 n I=v(en)*(v(a)-v(n))/{row['R_ohm']}
Rcell n core {max(.000001,row['ESR_ohm'])}
Ccell core 0 {row['C_F']} IC=0
Ibackup n 0 PWL(0 0 1.999 0 2 {amps})
Eprobe x 0 n 0 1
R412 x pin 103.3
Irtc pin 0 {row['rtc_uA']*1e-6}
.options method=gear reltol=1e-7 abstol=1e-12
.tran .2 2100 0 .2 uic
.meas tran stored FIND v(core) AT=300
.meas tran trough MIN v(pin) FROM=300.002 TO=2100
.end
"""


def main():
    run="--spice" in sys.argv
    save="--write" in sys.argv
    base=records((D/"FMR-surge.csv").read_bytes())
    cycle=records((D/"FMR-cycles.csv").read_bytes())
    prior=json.loads((D/"backup-source.json").read_bytes())
    duty=[r for r in cycle if r["on_s"]=="300" and r["off_s"]=="10"]
    stop=[r for r in cycle if r["on_s"]=="300" and r["off_s"]=="1800"]
    require(len(cycle)==15360 and sum(r["charge_over_continuous"]=="True" for r in duty)==512 and
            sum(r["retained_first"]=="False" for r in stop)==1560 and
            len(base)==len(stop)==len(duty)==2560 and sum(float(r["average300_uA"])>150 for r in base)==2560 and
            prior["pit_stop_misses"]==1560,"FMR record")
    rows=[bound(*x) for x in product((3.42,3.78),(171,189),(LOW,.423,.47,.611,HIGH),
                            (0.,.30,.60),(18.,45.),(0.,13.,57.,123.,150.),(0.,10.))]
    worst=min(rows,key=lambda x:x["margin_incl_50mV"])
    require(.063<worst["margin_incl_50mV"]<.064 and worst["C_F"]==LOW,"sizing")
    write(M/"backup-HOLD.csv",csvdata(rows),save)
    probes=[]
    # Outside the proposed box, insist that the evaluator still exposes failure.
    for c,leak in [(LOW,150),(.47,150),(HIGH,150),(.25,150),(LOW,180)]:
        r=bound(3.42,189,c,.60,45.,leak,10.)
        i=len(probes)
        filename=M/("storage-%d.cir"%i)
        write(filename,spice(r).encode(),save)
        if run:
            with tempfile.TemporaryDirectory() as td:
                q=subprocess.run([os.environ.get("NGSPICE","ngspice"),"-n","-b",filename],cwd=td,
                                 capture_output=True,text=True,timeout=60,check=True)
            values=dict(re.findall(r"^(stored|trough)\s*=\s*(\S+)",q.stdout,re.M))
            require(len(values)==2,q.stdout[-480:])
        else:
            values=records((M/"spice-HOLD.csv").read_bytes())[i]
        charge=float(values["stored"]);low=float(values["trough"])
        # The circuit sinks the full current at the terminal. The sizing bound
        # charges through R+ESR for all sinks, including internal cell leakage.
        # Compare to the terminal equation separately, never trim the sizing bound.
        current=(r["rtc_uA"]+r["capacitor_uA"]+r["reverse_and_board_uA"])*1e-6
        difference=current*r["ESR_ohm"]*(1-exp(-298/((r["R_ohm"]+r["ESR_ohm"])*c)))
        predicted=r["pin2100_V"]+difference
        err=max(abs(low-predicted),abs(charge-r["core300_V"]-difference))
        require(low>=r["pin2100_V"],"lower envelope violated")
        require(err<.00005 and ((low>=2.05)==(i<3)),(i,err,low))
        probes.append(dict(deck=filename.name,stored=charge,trough=low,
                       terminal_V=predicted,sizing_floor_V=r["pin2100_V"],max_solver_error_V=err,
                       scope="within assumptions" if i<3 else "negative control",status="HOLD"))
    write(M/"spice-HOLD.csv",csvdata(probes),save and run)
    print("PASS",len(rows),"conditional corners. Worst signed V",round(worst["margin_incl_50mV"],6),
          "initial mA",round(max(r["initial_mA"] for r in rows),6),
          "latest pickup s",round(max(r["pickup_s"] for r in rows),4))
    print("5 ngspice comparisons including 2 mandatory misses. HOLD.")


if __name__=="__main__":
    main()

"""Apply defined supply disturbances to the fitted ASC core protection circuit with a steady load proxy."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path
import re
import subprocess

# Source plateaus, ramp, duration, and source resistance during the disturbance.
EVENTS={"crank":(5,.001,.030,.10), "dump35":(35,.005,.100,.5), "dump101":(101,.005,.400,.5),
        "reverse":(-16,.0001,.050,.1), "negative112":(-112,.00001,.002,10),
        "negative220":(-220,.000001,.00005,50)}
BASE=Path(__file__).with_name("keycycle.cir")


def run(work,exe):
    def one(case):
        event,corner=case
        peak,rise,hold,impedance=EVENTS[event]
        start=.070
        fall=start+rise+hold
        recovered=fall+rise+.065
        folder=work/f"input-{event}-{corner}"
        folder.mkdir()
        source=BASE.read_text().split(".tran",1)[0]
        source=source.replace("1m 0 2m 13.5)",f"1m 0 2m 13.5 {start} 13.5 {start+rise} {peak} {fall} {peak} {fall+rise} 13.5)")
        source=re.sub(r'^VIGN .*$',"VIGN IG 0 12",source,flags=re.M)
        source=source.replace("Rcable BAT cable_r {CABLE_R}",f"Rfeed BAT battery_s .001\nVread battery_s source_r 0\n"
                              f"Bsource source_r cable_r V={{i(Vread)*(time>={start} && time<={fall+rise} ? {impedance} : .1)}}")
        if corner=="nominal":
            source=source.replace("CAP_SCALE=0.5 RDS_SCALE=3.34","CAP_SCALE=1 RDS_SCALE=1").replace("11374.0","12100")
        # D103 SMCJ24AQ-13-F. Published knee 26.7..29.5 V, 38.9 V at 38.6 A.
        # D105 is a separate 110 V device at the rectified raw node.
        knee=(26.7 if corner=="nominal" else 29.5)
        source=source.replace("32.45)/0.2684",f"{knee})/{(38.9-knee)/38.6:.9f}")
        end=fall+rise
        step=.3e-6 if event=="negative220" else 2e-6
        deck=source+f"""
.tran {step} {recovered} 0 {step}
.meas tran pre FIND v(VIN5) AT=.068
.meas tran feed_min MIN v(VIN5) FROM={start} TO={end+.003}
.meas tran feed_max MAX v(VIN5) FROM={start} TO={end+.003}
.meas tran controller_max MAX v(PROTECT_CTRL_VIN)
.meas tran q_vds_max MAX par('v(REV_BLOCKED_12V,PROTECTED_12V)')
.meas tran q_vgs_min MIN par('v(INPUT_GATE,PROTECTED_12V)')
.meas tran q_vgs_max MAX par('v(INPUT_GATE,PROTECTED_12V)')
.meas tran fuse_i2t INTEG par('i(Vread)*i(Vread)') FROM={start} TO={end}
.meas tran restored FIND v(VIN5) AT={recovered-.001}
.end
"""
        (folder/"model.cir").write_text(deck)
        proc=subprocess.run([exe,"-b","model.cir"],cwd=folder,capture_output=True,text=True,check=True)
        log=proc.stdout+proc.stderr
        (folder/"spice.log").write_text(log)
        keys=re.findall(r"^\.meas tran (\w+)",deck,re.M)
        values={key:float(v) for key,v in re.findall(r"^(\w+)\s*=\s*([-+\d.eE]+)",log,re.M) if key in keys}
        if set(values)!=set(keys) or "aborted" in log.lower():
            raise ValueError(f"Missing core supply measurements in {folder}")
        values["recovers_to_within_0p25V"]=abs(values["restored"]-values["pre"])<.25
        return folder.name,values
    with ThreadPoolExecutor(max_workers=4) as pool:
        return dict(pool.map(one, product(EVENTS,("nominal","stress"))))

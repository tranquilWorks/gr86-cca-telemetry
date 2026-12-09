"""Replay the ASC display series limiter, including its reverse body-diode path."""
from concurrent.futures import ThreadPoolExecutor
import json
import math
from pathlib import Path
import re
import subprocess

from accessory_feed import NEW_COPPER_R, PASS_R_25, PASS_R_HOT, current
# Diodes SMCJ24CAQ-13-F, 25 C breakdown range, 10/1000 us clamping point.
from types import SimpleNamespace
FITTED = SimpleNamespace(mpn="SMCJ24CAQ-13-F", breakdown=(26.7,29.5), clamp=38.9, rated_current=38.6)
FUSE_R = .078

def line(part, knee):
    return (part.clamp - knee) / part.rated_current


# RDS multiplier and VGS(off) are sensitivities; the transfer curve is not a vendor model.
CORNERS = {"low_pinch": (PASS_R_25, -2.0, 17.1), "high_pinch": (PASS_R_25, -4.5, 19.3),
           "hot_screen": (PASS_R_HOT, -4.5, 19.3)}
# peak, rise seconds, hold seconds, Thevenin ohms during pulse
EVENTS = {"low_line": (9.5, .005, .040, .001), "dump35": (35, .005, .400, .5),
          "dump101": (101, .005, .400, .5), "reverse_battery": (-16, .0001, .100, .10),
          "negative112": (-112, .00001, .002, 10), "negative220": (-220, .000001, .00005, 50)}


def check_native(netlist):
    """Reject substituting a shunt, reversed clamp, wrong pass device or return."""
    parts = {
        "F1101": ("0885001.DR", {"1": "RAW_12V", "2": "DISPLAY_FUSED_RAW"}),
        "C1107": ("C3216X7R2E104KT0L0U", {"1": "DISPLAY_FUSED_RAW", "2": "GND"}),
        "C1108": ("C3216X7R2E104KT0L0U", {"1": "DISPLAY_FUSED_RAW", "2": "GND"}),
        "Q1102": ("IXTT16N20D2", {"1": "DISPLAY_LIMIT_GATE", "2": "DISPLAY_FUSED_RAW", "3": "DISPLAY_LIMITED"}),
        "R1112": ("CRCW060310K0FKEA", {"1": "DISPLAY_LIMITED", "2": "DISPLAY_LIMIT_GATE"}),
        "D1103": ("BAS116,215", {"1": "DISPLAY_LIMIT_GATE", "3": "DISPLAY_ZENER_K"}),
        "D1104": ("BZT52H-B18,115", {"1": "DISPLAY_ZENER_K", "2": "GND"}),
        "D1105": ("BZT52H-B15-QX", {"1": "DISPLAY_LIMITED", "2": "DISPLAY_LIMIT_GATE"}),
        "D1101": (FITTED.mpn, {"1": "DISPLAY_LIMITED", "2": "GND"}),
        "C1102": ("1u /100V X7R", {"1": "DISPLAY_LIMITED", "2": "GND"}),
        "C1103": ("100n /100V X7R", {"1": "DISPLAY_LIMITED", "2": "GND"}),
        "U1101": ("TPS26600PWPR", {"1": "DISPLAY_LIMITED", "2": "DISPLAY_LIMITED",
            "8": "DISPLAY_EFUSE_RTN", "17": "DISPLAY_EFUSE_RTN", "9": "GND",
            "15": "DISPLAY_VIN_PROTECTED", "16": "DISPLAY_VIN_PROTECTED"}),
    }
    wires = {(n.get("ref"), n.get("pin")): net.get("name")
             for net in netlist.findall("nets/net") for n in net.findall("node")}
    for ref, (identity, pins) in parts.items():
        field = "value" if ref in ("C1102", "C1103") else "fields/field[@name='MPN']"
        if (netlist.findtext(f"components/comp[@ref='{ref}']/{field}") != identity or
                any(wires.get((ref, pin)) != name for pin, name in pins.items())):
            raise ValueError(f"Limiter model disagrees with {ref}")
    raw_pins = {pin for pin, name in wires.items() if name == "DISPLAY_FUSED_RAW"}
    if raw_pins != {("F1101", "2"), ("Q1102", "2"), ("C1107", "1"), ("C1108", "1")}:
        raise ValueError("Review the pass drain input bank and fuse")


def simulate(job):
    out, exe, name, corner, load, power, cable_uh, input_nf = job
    sub = out / f"{name}_{corner}_{load}_{cable_uh}uH_{input_nf}nF"
    sub.mkdir()
    peak, rise, hold, ri = EVENTS[name]
    ron, pinch, vz = CORNERS[corner]
    pre = 9.5 if name == "low_line" else 13.5
    start = .020
    finish = start + rise + hold
    stop = finish + rise + .020
    cap = 0.55e-6  # effective local input bank at the 50% capacitance sensitivity
    watts = power["display_max_regulated_W"] / power["display_conversion_efficiency_assumption"]
    downstream = power["display_branch"]["path_series_resistance_model_ohm"] - FUSE_R
    # Level-1 model adjusted to the selected low-VDS R at VGS=0. Split a
    # fraction into series resistance. Pinch is extrapolated from the 4 mA test.
    kp = 1 / (.60 * ron * abs(pinch))
    tvs = FITTED.breakdown[0]
    load_scale = {"off": "0", "enabled": "max(0,min(1,(18.4-v(local))/.1))",
                  "held_on": "1", "held_output": "0"}[load]
    external = "Vheld remote 0 16" if load == "held_output" else ""
    deck = f"""ASC display branch, {name}, {corner}, {load}
Vbat bat 0 PWL(0 0 1m 0 2m {pre} {start} {pre} {start+rise} {peak} {finish} {peak} {finish+rise} {pre})
Vstate state 0 PWL(0 0 {start-1e-7} 0 {start} 1 {finish+rise} 1 {finish+rise+1e-7} 0)
Vread bat sr 0
Bsource sr inductor V={{i(Vread)*(.001+({ri}-.001)*v(state))}}
Lcable inductor main {cable_uh}u
Rfuse main fused {FUSE_R}
* Combined C1107/C1108 effective capacitance with layout ESL and ESR sensitivity.
Lraw fused raw_esr 4n
Rraw raw_esr raw_c .050
Craw raw_c 0 {input_nf}n
Vpass fused drain 0
Mpass drain gate intrinsic intrinsic dep
.model dep nmos(level=1 vto={pinch} kp={kp} lambda=0)
Rchannel intrinsic local {ron*.40 + NEW_COPPER_R}
Dbody local drain body
.model body D(is=1n n=1.35 rs=.03)
Cgs gate local 4.893n
Cgd gate drain 607p
Cds drain local 753p
Rgs local gate 10k
Dgs gate local zg
.model zg D(is=1n n=1.3 rs=1 bv=15 ibv=5m)
Dsteer gate zener signal
.model signal D(is=1n n=1.5 rs=2 cjo=2p)
Dgate 0 zener z18
.model z18 D(is=1n n=1.5 rs=5 bv={vz} ibv=5m cjo=100p)
Cbyp local 0 {cap}
Vtvs local t 0
Btvs t 0 I={{max((v(t)-{tvs})/{line(FITTED,tvs)},0)-max((-v(t)-{tvs})/{line(FITTED,tvs)},0)}}
Csnub t 0 1n
Rdivider local 0 154.7k
* Functional eFuse proxy: forward direction, nominal 1 A limit, 220 uF remote input.
* No inferred silicon RTN, reverse recovery, SHDN delay or hardware SOA.
Bswitch local remote I={{({load_scale})*v(ready)*min(1.0,max(0,v(local,remote)/{downstream}))}}
{external}
Cremote remote 0 220u
Rbleed remote 0 100k
Vready ready 0 PWL(0 0 8m 0 10m 1)
Bload remote 0 I={{{watts}*v(ready)*min(1,max(0,(v(remote)-5)/2))/max(6,v(remote))}}
.options method=gear maxord=2 reltol=0.0002
.tran {min(5e-6,rise/12)} {stop} 0 {min(5e-6,rise/12)}
.meas tran pre_v AVG v(local) FROM=.017 TO=.019
.meas tran pre_a AVG i(Vread) FROM=.017 TO=.019
.meas tran max_local MAX v(local) FROM={start} TO={stop}
.meas tran min_local MIN v(local) FROM={start} TO={stop}
.meas tran max_gs MAX par('v(gate)-v(local)')
.meas tran min_gs MIN par('v(gate)-v(local)')
.meas tran min_in_out MIN par('v(local)-v(remote)') FROM={start} TO={stop}
.meas tran max_raw_cap MAX v(raw_c)
.meas tran min_raw_cap MIN v(raw_c)
.meas tran max_ds MAX par('v(drain)-v(local)')
.meas tran pass_w MAX par('v(drain,local)*i(Vpass)') FROM={start} TO={stop}
.meas tran pass_j INTEG par('v(drain,local)*i(Vpass)') FROM={start} TO={stop}
.meas tran fuse_i2t INTEG par('i(Vread)*i(Vread)') FROM={start} TO={stop}
.meas tran clamp_j INTEG par('v(t)*i(Vtvs)') FROM={start} TO={stop}
.meas tran recovery FIND v(local) AT={stop-.001}
.end
"""
    (sub / "model.cir").write_text(deck)
    with (sub / "spice.log").open("w") as f:
        subprocess.run([exe, "-n", "-b", "model.cir"], cwd=sub, stdout=f, stderr=subprocess.STDOUT, check=True)
    log = (sub / "spice.log").read_text()
    fields = re.findall(r"^\.meas tran (\w+)", deck, re.M)
    data = {k: float(v) for k, v in re.findall(r"^(\w+)\s*=\s*([-+0-9.eE]+)", log, re.M) if k in fields}
    if set(data) != set(fields) or not all(math.isfinite(v) for v in data.values()) or data["recovery"] < pre-2:
        raise ValueError(f"Incomplete or unrecovered operating point in {sub}")
    return sub.name, data


def run(out, exe, power):
    out.mkdir(parents=True, exist_ok=False)
    jobs = [(out, exe, name, corner, load, power, cable, capacitance) for name in EVENTS for corner in CORNERS
            for load in ("off", "enabled", "held_on", "held_output")
            for cable, capacitance in ((10, 30), (10, 200), (2, 30), (30, 30), (30, 200))
            if (name.startswith("negative") or (cable, capacitance) == (10, 30))
            if (load != "held_on" or name in ("dump35", "dump101"))
            and (load != "held_output" or EVENTS[name][0] < 0)]
    with ThreadPoolExecutor(max_workers=5) as pool:
        result = dict(pool.map(simulate, jobs))
    watts = power["display_max_regulated_W"] / power["display_conversion_efficiency_assumption"]
    path = power["display_branch"]["path_series_resistance_model_ohm"] + NEW_COPPER_R
    normal = power["normal_vehicle_input_V"][0]
    # These limits are comparisons to component ratings. Private RTN behavior,
    # transient SOA at measured case temperature, and fuse clearing require hardware.
    limits = {"max_ds": (0, 200), "min_gs": (-20, 0), "max_gs": (0, 20),
              "max_local": (0, 62), "min_local": (-60, 62), "min_in_out": (-60, 62),
              "max_raw_cap": (0, 250), "min_raw_cap": (-250, 250)}
    ratings = {}
    for field, (low, high) in limits.items():
        rank = min if field.startswith("min_") else max
        case = rank(result, key=lambda name: result[name][field])
        value = result[case][field]
        ratings[field] = {"case": case, "volts": value, "lower_V": low, "upper_V": high,
                          "within_comparison": low <= value <= high}
    result["rating_screen"] = ratings
    result["low_line"] = {"hot_fuse_allocation_A": .75*.93,
        "allowable_added_R_at_hot_fuse_allocation_ohm": (normal-watts/(.75*.93))/(.75*.93)-path,
        "load_A_by_pass_ohm": {f"{r:g}": current(watts, normal, path+r) for r in (PASS_R_25, PASS_R_HOT, .55, 1.1, 1.375)}}
    (out / "results.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    if not all(row["within_comparison"] for row in ratings.values()):
        raise ValueError(f"Component rating exceeded; inspect {out / 'results.json'}")
    return result

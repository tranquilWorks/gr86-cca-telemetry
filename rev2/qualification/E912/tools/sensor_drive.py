"""Trace the wired pressure-sensor load into the post-trim error budget.

Source: Honeywell MIP AA, Tables 2, 4 and 5. The resistance below is
*additional* source loss relative to the calibrated or specified loaded
output. Never subtract the sensor total error band from a measured error.
See REVISION.md for assumptions and the required loaded-channel check.
"""
import csv
import gzip
from itertools import product
from results import BASE, HOME, read, fitted, require, table, output

OUT = HOME/"checks/sensors"
limit = .006*.76/.8
require(abs(limit-.0057)<1e-12, "span limit")
p,n=fitted()
for k,v in {"R511":"RNCF0805TKY12K7", "R512":"RNCF0603TKW1K00",
            "D501":"ESD752DBZR","J701":"0430450402","U502":"OPA2333AIDR"}.items():
    require(p[k]["MPN"]==v,k)
for raw,taps in {"OIL_SIG":"J701.3 R511.1 D501.1","OIL_FILTERED":"R511.2 R512.1 C511.1 U502.3",
                 "OIL_5V":"J701.1 R521.1 D501.2","GND":"J701.2 R512.2 D501.3 C511.2"}.items():
    for tap in taps.split():
        ref,pad=tap.split(".")
        require(n[ref][pad]==raw,tap)
header=(BASE/"firmware-source/firmware/rev1/cca_telemetry/src/oil_model.h").read_text()
require(all(v in header for v in ("MIPAN2XX150PSAAX","kSealedReferencePsia = 14.7f",
        "kRemoteExcitationDrop = 0.095f","kCalibrationZeroMax = 0.12f","kCalibrationFullMin = 0.88f")),
        "pressure transfer contract")

# 0.2% each here deliberately exceeds initial and modeled drift at 60 K.
# C511 is on the far side of R511. Leakage at that node already appears
# in the electronics budget. D501 and external signal leakage are separate.
rin=(12700+1000)*.998
rapid=12700*.998
require(rapid>2000 and 5.1/rin < .00038, "AA load")
thermal={int(t["delta_K"]):float(t["allocated_ratio"]) for t in read(OUT/"thermal-ratio.csv")
         if t["network"]=="E912" and t["case"]=="drift" and t["endurance_stress"]=="False"}
with gzip.open(OUT/"oil-wiring.csv.gz","rt",newline="") as f:
    wiring=list(csv.DictReader(f,strict=True))

def worst(row,ohms,leak):
    # Use the actual signal loss in place of the earlier 380 uA wire-only
    # term. Include both signs of external leakage. Excitation/return drops
    # and the thermal term remain. Error is affine in r and in 1/V.
    leg=1.1*float(row["leg_ohm"])
    ds,dg=float(row["plus_V"]),float(row["ground_V"])
    rtotal=ohms+leg
    result=[]
    for v,r,s in product((4.9,5.1),(.06,.94),(-1.,1.)):
        source=r*(v-ds-dg)+dg
        sig=(source-s*leak*1e-6*rtotal)*rin/(rin+rtotal)
        current=sig/rin+s*leak*1e-6
        require(abs(sig+rtotal*current-source)<1e-12,"port equation")
        result.append((abs(sig/v-r),v,r,s,sig,abs(source-sig)*1e3))
    return max(result)

def independent_limit(row,leak):
    # An analytical upper bound on the error for *all* signals in the
    # window, without relying on cancellation. Check the 380 uA allowance
    # against the settled resistive branch including the external leak.
    net=limit-thermal[int(row["delta_K"])]-float(row["loom_only_ratio"])
    require(5.1/rin+leak*1e-6<.000380,"signal budget")
    return net*4.9/.000380

def main():
    # 10 mA includes the 7.5 mA sensor, line loading and reserve. Keep
    # simultaneous total accessory current at or below the 75 mA limit.
    focus=[r for r in wiring if int(r["delta_K"])==60 and float(r["oil_A"])==.010]
    require(len(focus)==576,"harness coverage")
    data=[]
    for row,rs in product(focus,(0.,5.,10.,15.,22.,47.,100.)):
        wire=1.1*float(row["leg_ohm"])
        leak=1.
        margin=independent_limit(row,leak)
        err,v,ratio,sign,sig,drop=worst(row,rs,leak)
        total=err+thermal[60]
        upper=float(row["combined_bound"])+rs*.000380/4.9
        require(total<=upper+1e-12 and (upper<=limit)==(rs<=margin),"envelope")
        require(row["meets_supply"]=="True","installed supply")
        data.append(dict(area_mm2=row["area_mm2"],temp_C=row["wire_C"],plus_V=row["plus_V"],
             ground_V=row["ground_V"],wire_ohm=wire,loading_A=row["other_A"],source_ohm=rs,
             leak_uA=leak*sign,exc_V=v,ratio=ratio,loaded_signal_V=sig,signal_loss_mV=drop,
             source_max_ohm_guard=margin,ratio_installed=total,conservative=upper,
             guard_ok=upper<=limit,within_span076=total<=limit,external_sensor_error="additional"))
    table(OUT/"drive.csv",data)
    groups=[]
    for area,rs in product(sorted({t["area_mm2"]for t in data}),sorted({t["source_ohm"]for t in data})):
        g=[t for t in data if t["area_mm2"]==area and t["source_ohm"]==rs]
        require(len(g)==144,"wire sample group")
        groups.append(dict(area_mm2=area,source_ohm=rs,cases=len(g),
            min_Rspare_ohm=min(t["source_max_ohm_guard"]for t in g)-rs,
            max_installed=max(t["ratio_installed"] for t in g),
            max_upper=max(t["conservative"]for t in g),
            fails_upper=sum(not t["guard_ok"]for t in g),fails_exact=sum(not t["within_span076"]for t in g)))
    table(OUT/"drive-summary.csv",groups)
    chosen=[t for t in data if float(t["area_mm2"])>=.518 and t["source_ohm"]<=10]
    stress=[t for t in data if t["source_ohm"]==100]
    require(len(chosen)==1296 and all(t["guard_ok"]and t["within_span076"]for t in chosen)
            and any(not t["within_span076"] for t in stress), "source loading witnesses")
    peak=max(t["conservative"] for t in chosen)
    output(OUT/"drive.json",dict(conditions="15 ft each way, 10 mA sensor branch, at most 75 mA shared, 60 K from trim",
           steady_input_min_ohm=rin,series_min_ohm=rapid,minimum_divider_load_ohm=2000,
           sensor_AA_max_mA=7.5,additional_output_resistance_ohm=10,external_leakage_uA=1,
           selected=len(chosen),total=len(data),worst_guard=peak,reserve=limit-peak,
           psi_equivalent=peak*150/.76,TEB_psi=1.5,
           status="HOLD. Characterize effective source resistance, actual loaded signal, hot leakage, transducer error and uncertainty independently."))
    print("PASS wired AA sensor",len(data),len(chosen),peak,limit-peak)


if __name__=="__main__":
    main()

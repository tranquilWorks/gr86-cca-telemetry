"""Focused U121 operating-mode check. Requires replay_u121.py and its inputs.
No sweep. The stock solver remains unmodified. Compile an instrumented scratch
copy and prove identical results on the issued cases before using new stimuli.
"""
import json
from pathlib import Path
import subprocess
import sys

from results import HOME, read, output, require, table, sha
from power import prepare, retrofit
from heat121 import temp_loss

work, board = (Path(p).resolve() for p in sys.argv[1:])
repo = HOME.parents[2]
require(not work.exists() and not work.is_relative_to(repo) and not work.is_relative_to(board), "new external scratch")
base = HOME/"checks/power"
evidence = json.loads((base/"u121.json").read_text())
for key, digest in evidence["inputs"].items():
    src = board/key[6:] if key.startswith("board/") else HOME/key
    require(sha(src)==digest, key)
require(sha(board/"cad/GR86_Rev1.kicad_pcb")==evidence["inputs"]["cad/GR86_Rev1.kicad_pcb"], "board")
prepare(work)
import split_pair as model

# Record the fixed step values used by the existing solver. Do not infer
# clipping from the peak threshold alone, or from an LS backup latch.
probe = work/"power/meter.cpp"
probe.write_bytes(model.cpp.read_bytes())
retrofit(probe, "    double rise=-1,", r"""
    const bool adjust=knob("LOCAL_ONCE",0)>0;
    double peak_run=-1.,trough_run=99.,average=0.,squares=0.,ticks=0.;
    double sums[6]={},pair_dc=0.,peak_over_ns=0.;
    long hits=0,latch_on=0,blocked=0,starts=0,cuts=0;
    double rise=-1,""")
retrofit(probe, "        if(limit_latched && il<=ivalley)", r"""
        const bool measure=t>=.007 && t<.008;
        if(limit_latched && il<=ivalley)""")
retrofit(probe, "if(t>=on_until && il>=knob_ls_peak)limit_latched=true;", r"""
        if(t>=on_until && il>=knob_ls_peak){
            if(measure && !limit_latched)++latch_on;
            limit_latched=true;
        }""")
retrofit(probe, "if(detected<0)detected=t;", r"""
            if(detected<0){
                if(measure){++hits; peak_over_ns=std::max(peak_over_ns,(on_until-t)*1e9);}
                detected=t;
            }""")
retrofit(probe, "if(t>=detected+propagation) {", "if(t>=detected+propagation) { if(measure)++cuts;")
retrofit(probe, "        if (!limit_latched && start>=0", r"""
        if(measure && limit_latched && start>=0 && (!sag || vin>=6.) &&
           fb<ref && t>=std::max(on_until,off_until))++blocked;
        if (!limit_latched && start>=0""")
retrofit(probe, "double ton=ron*ron_scale/(2.5e9*vin);", r"""double ton=ron*ron_scale/(2.5e9*vin);
            if(measure)++starts;""")
retrofit(probe, "if(t>=.007 && t<.008){fb_lo=", r"""if(measure){
            peak_run=std::max(peak_run,il);trough_run=std::min(trough_run,il);
            average+=il;squares+=il*il;ticks++;
        }
        if(t>=.007 && t<.008){fb_lo=""")
# Do not delete the explicit shunt/FB current or add an 8 mA current
# source. Reallocate the phantom downstream allowance to the digital input.
retrofit(probe, "demand[1]=.035*x", "demand[1]=(adjust?.027:.035)*x")
retrofit(probe, "demand[3]=(initial-.090)*x", "demand[3]=(initial-(adjust?.082:.090))*x")
retrofit(probe, "        out=tap[6];", r"""
        if(measure){
            for(int a=0;a<6;a++)sums[a]+=demand[a];
            pair_dc+=q-extra_current;
        }
        out=tap[6];""")
retrofit(probe, "    std::cerr<<fb_lo", r"""
    std::ofstream measure_out(std::getenv("MEASURE_FILE"));
    measure_out<<std::setprecision(16)<<peak_run<<' '<<trough_run<<' '<<average/ticks
        <<' '<<std::sqrt(squares/ticks)<<' '<<ticks<<' '<<starts<<' '<<hits<<' '<<cuts
        <<' '<<latch_on<<' '<<blocked*dt*1e9<<' '<<peak_over_ns<<' '<<coil*1e6
        <<' '<<ipeak<<' '<<ivalley<<' '<<switch_r<<' '<<ls_r<<' '<<ron<<' '<<propagation*1e9
        <<' '<<blank*1e9<<' '<<pair_dc/ticks;
    for(double value:sums)measure_out<<' '<<value/ticks;
    measure_out<<'\n';
    std::cerr<<fb_lo""")
model.iso.exe = probe.with_suffix("")
subprocess.run(["g++","-std=c++17","-ffp-contract=off","-O3",probe,"-o",model.iso.exe],check=True)
columns = ("loaded_peak_A loaded_min_A loaded_mean_A meter_rms_A ticks starts hs_crossings cuts "
           "ls_latch_entries blocked_ns longest_threshold_to_commanded_end_ns L_uH peak_limit_A "
           "valley_A high_R_ohm low_R_ohm RON_ohm propagation_ns blank_ns pair_leak_A "
           "polymer_plus_leak_A fixed_A excitation_A digital_A GNSS_A shunt_feedback_A").split()
meter = work/"measure.txt"
stock = model.run
source = model.sets["main"]
require(source[0]==evidence["seed"] and len(evidence["cases"])==4, "issued seed")
control = HOME.parent/"E912"
loads = control/"checks/power/load.csv"
prior = dict(line.split("  ",1)[::-1] for line in (control/"SHA256SUMS").read_text().splitlines())
for p in (loads,control/"tools/distribution.py"):
    require(sha(p)==prior[str(p.relative_to(control))],p)
eligible = [x for x in read(loads) if x["stack"]=="E912" and x["permitted_sequence"]=="True"
            and x["in_stress_profile"]=="True"]
write = max(eligible,key=lambda x:float(x["U121_mA"]))
gross = float(write["U121_mA"])/1000
require(abs(gross-.8291421481744062)<1.e-10 and float(write["charging_uF"])==0,"issued writing budget")
fields = ("cut_load periods loaded_Hz loaded_period_min_ns loaded_rms_A whole_peak_A max_pp_A "
          "short_ns regulated_ton_min_ns regulated_ton_max_ns sw_min_ns sw_max_ns "
          "ripple_mV all_mV current_limit_cutoffs loP hiP loA hiA loS hiS loT hiT "
          "regulated_off_slack_ns residual").split()
rows,results = [],[]
for kind in ("issued","once","write-hot","write-room-min","write-room-typ"):
    service = kind.startswith("write")
    for case in evidence["cases"]:
        scale = case["summary"]["ton_scale"]
        if service and scale!=1:  # writing at nominal on-time only
            continue
        args = list(case["stimulus"])
        args[0] = dict(args[0])
        step = args[2]
        require(args[0]["line"]==len(source)+2 and args[0]["corner"]=="hot" and
                args[9]==.8 and args[7]==1-.115/.65 and args[1]=="typ", "stimulus")
        if service:
            # Existing permitted write budget includes 8 mA local reserve.
            # The dynamically simulated current replaces this reserve.
            args[9] = gross-.008
            args[7] = 1-(.085*5.10/(.8*4.65))/(args[9]-.15)
            if kind.startswith("write-room"):
                args[0]["corner"]="room"
        knobs = dict(MEASURE_FILE=str(meter),LOCAL_ONCE=str(int(kind!="issued")))
        if kind=="write-room-min":
            knobs.update(I_PEAK="1.25",I_VALLEY=".95")
        model.run = lambda trial,paths: stock(trial,{**paths,**knobs})
        source.append(dict(source[0],source_V="14",ton_scale=str(scale)))
        meter.unlink(missing_ok=True)
        try:
            r = model.one(tuple(args))
        finally:
            source.pop()
            model.run = stock
        if kind=="issued":
            require(r==case["result"],"instrumentation changed the control")
        m = dict(zip(columns,map(float,meter.read_text().split()),strict=True))
        flags = model.judge(r)
        require(m["ticks"]*step==1.e6 and m["cuts"]==r["cut_load"] and m["starts"]==r["periods"]+1
                and abs(m["meter_rms_A"]-r["loaded_rms_A"])<1.e-8 and abs(m["L_uH"]-4.8)<1.e-7
                and abs(m["pair_leak_A"]-.00096)<1.e-8, "meter check")
        fixed = .035 if kind=="issued" else .027
        ex = .085*5.10/(.8*4.65) if service else .115
        target = [fixed,ex,args[9]-fixed-ex-.055,.055]
        require(all(abs(m[k]-t)<1.e-6 for k,t in zip(columns[-5:-1],target,strict=True)), ("allocation",target,m))
        require(0<m["shunt_feedback_A"]<.008,"local allocation")
        thermal_current = (gross if service else .8+.008)+.010
        loss,upper_pp,overhead = temp_loss(14,thermal_current,False)
        rail = [r[key+p] for p in "PAST" for key in ("lo","hi")]
        row = dict(case=kind,scale=scale,step_ns=step,**m,
                   **{k:r[k] for k in fields},external_A=sum(target),
                   dc_including_local_A=sum(target)+m["shunt_feedback_A"]+m["pair_leak_A"],
                   thermal_A=thermal_current,U121_W=loss,thermal_pp_A=upper_pp,overhead_W=overhead,
                   margin_43K4_C=125-60-43.4*loss,margin_70_C=125-60-70*loss,
                   min_V=min(rail),max_V=max(rail),old_judge=" ".join(flags) or "PASS",
                   mode=("HS truncation" if m["cuts"] else "valley inhibit" if m["blocked_ns"] else
                         "threshold reached" if m["hs_crossings"] or m["ls_latch_entries"] else "below threshold"))
        print(kind,scale,step,r["cut_load"],r["periods"],round(m["loaded_peak_A"],6),
              m["hs_crossings"],m["ls_latch_entries"],row["mode"],flags,flush=True)
        rows.append(row)
        results.append(dict(case=kind,stimulus=args,scale=scale,result=r,flags=flags,measurements=m))
table("checks/power/operating-mode.csv",rows)
# Ramp upper bound with no losses. This is a screening calculation for
# a future trial, not a replacement part or an operating derating.
bounds = []
for vin,scale,tol in ((14,1.,1.),(14,1.15,1.0092),(16,1.15,1.0092)):
    ns = 23700*tol*scale/(2.5e9*vin)*1.e9
    dv_us = (vin-4.90)*ns/1000
    bounds.append(dict(V=vin,on_scale=scale,R_factor=tol,command_ns=ns,pp_4u8_A=dv_us/4.8,
                       min_L_for_write_uH=dv_us/(2*(1.25-gross-.010)),
                       min_L_for_930mA_uH=dv_us/(2*(1.25-.930)),
                       peak_15uH_minus20_at_930_A=.930+dv_us/24,
                       peak_18uH_minus20_at_930_A=.930+dv_us/(2*18*.8)))
output("checks/power/diagnosis.json",dict(
    control_sha256=sha(base/"u121.json"),solver_sha256=sha(model.cpp),meter_sha256=sha(probe),
    budget_sha256=sha(loads),budget_source_sha256=sha(control/"tools/distribution.py"),
    write_basis=write,window_ms=[7,8],bounds=bounds,results=results,
    verdict="HOLD. Check mode independently of rail limits. No timing guarantee or bench qualification."))
require(len(rows)==14 and all(r["old_judge"]=="PASS" and r["all_mV"]>=13 and
        4.9005<=r["min_V"]<=r["max_V"]<=5.0995 and r["margin_43K4_C"]>0 for r in rows),
        "electrical guard failure, retain as blocker")
require([(int(r["cuts"]),int(r["periods"])) for r in rows[:4]]==
        [(0,594),(0,594),(558,556),(559,558)],"issued failure control changed")
require(all(r["cuts"]==0 for r in rows[4:6]) and all(r["cuts"]>=.95*r["periods"] for r in rows[6:8]),
        "compare the changed mode with issued control")
print("HOLD — diagnostic controls reproduced. Inspect operating-mode.csv for current limiting.")

"""Publish limiting raw records and separate adverse controls. No measured values."""
from decimal import Decimal as D
from pathlib import Path
import csv
import gzip
from results import HOME,require,table

CHECK=HOME/"checks"
metrics=[]
outside=[]


def number(value):
    x=D(value)
    require(x.is_finite(),"nonfinite margin")
    return x


class Cases:
    def __init__(self,name,condition,keep=lambda x:True,n=None):
        self.path=name+(".csv.gz" if name.endswith(("fullIssued","fullHalf","fullCap","/split")) or name.startswith("power/shed-") else ".csv")
        self.condition=condition
        self.data=[]
        opener=gzip.open if self.path.endswith(".gz") else open
        with opener(CHECK/self.path,"rt",newline="") as stream:
            r=csv.DictReader(stream,strict=True)
            require(len(set(r.fieldnames))==len(r.fieldnames),self.path)
            for i,row in enumerate(r,2):
                require(None not in row and None not in row.values(),self.path)
                if keep(row):self.data.append((i,row))
        require(self.data and (n is None or len(self.data)==n),(self.path,n,len(self.data)))

    def limit(self,keys,label,unit,floor=None,ceiling=None):
        # Use the least margin to either face. Retain both endpoints and
        # identify the specific raw row and column that set the margin.
        require(floor is not None or ceiling is not None,label)
        trials=[(number(row[key]),i,key) for i,row in self.data for key in keys.split()]
        lo=min(trials)
        hi=max(trials)
        margins=[]
        if floor is not None:margins.append((lo[0]-D(str(floor)),lo))
        if ceiling is not None:margins.append((D(str(ceiling))-hi[0],hi))
        margin,(value,row,key)=min(margins)
        require(margin>=0,(self.path,label,margin,row))
        metrics.append(dict(quantity=label,units=unit,condition=self.condition,source=self.path,
                            samples=len(self.data),columns=keys,min_observed=lo[0],max_observed=hi[0],
                            floor="" if floor is None else floor,ceiling="" if ceiling is None else ceiling,
                            reserve=margin,worst=value,record=row,column=key,authorization="HOLD"))

    def adverse(self,item,reject,next_step):
        bad=[i for i,r in self.data if reject(r)]
        require(bad,(self.path,item,"missing challenge"))
        outside.append(dict(test=item,condition=self.condition,source=self.path,samples=len(self.data),
                         flagged=len(bad),first_record=bad[0],resolution=next_step,authorization="HOLD"))


def ramp():
    for label,name in (("Issued timestep","fullIssued"),("Half timestep","fullHalf"),
                       ("Wider ceramic range","fullCap")):
        p="regulator/"+name
        grid=Cases(p,label,lambda r:r["expected"]=="True",13632)
        grid.limit("min_V pre_min_V max_V pre_max_V","U121 regulation","V",4.9005,5.0995)
        grid.limit("ripple_mV","U121 FB ripple","mV",13)
        grid.limit("regulated_off_slack_ns","U121 numerical off-time residual","ns",0)
        grid.limit("settled_max_Hz","U121 settled frequency","Hz",None,1000000)
        grid.limit("short_ns","U121 minimum period","ns",1000)
        grid.limit("min_shunt_mA max_shunt_mA","U122 operating current","mA",.130,30)
        grid.limit("whole_peak_A","L121 peak, saturation screen","A",None,14)
        grid.limit("loaded_rms_A","L121 loaded RMS, winding rating","A",None,12)
        Cases(p,label+" with hard start",lambda r:r["expected"]=="False",32).adverse(
              "Hard connection",lambda r:r["pass"]=="False","Exclude uncontrolled bank connection. Confirm precharge and timing.")
    s=Cases("regulator/split","Coupled, installed",lambda r:r["group"]=="coupled challenge",9213)
    s.limit("loP loA loS loT hiP hiA hiS hiT","L121, C127, sense and junction","V",4.9005,5.0995)
    s.limit("cold_P cold_C127 cold_T cold_peak_V","U121 start peak","V",None,5.0995)
    s.limit("ripple_mV","U121 FB ripple with load interaction","mV",13)
    Cases("regulator/split","Prior L121 tap",lambda r:r["series"]=="prior tap",224).adverse(
         "L121.2 versus sense tap",lambda r:"P" in r["flags"].split(),
         "Use the new branch and record every terminal simultaneously. A reading at TP122 alone can miss this fault.")
    s.limit("loG","GNSS feed before return allowance","V",4.83)
    s.limit("loO","Excitation feed before return allowance","V",4.68)
    s.limit("dcXmin dcXmax","U151 local DC window","V",4.58,5.07)
    s.limit("loZ hiZ loW hiW","Supervisor and switch input","V",4.53,5.67)
    for label,desc in (("fast precharge control","Bank handoff"),("fast step control","Branch slew")):
        Cases("regulator/split",label,lambda r:r["group"]==label).adverse(desc,
              lambda r:bool(r["flags"]),"Capture actual edges and terminal extrema. Faster operation needs a new analysis.")


def board():
    s=Cases("power/TDK-corners","Combined pair, including tolerances and aging",n=390)
    s.limit("uF","C127 and C128 effective pair","µF",13.2,102.96)
    t=Cases("power/TDK-dynamic","Q(V) pair, shared and opposing curves",n=336)
    t.limit("loP loA loS loT hiP hiA hiS hiT","U121 with voltage-dependent ceramics","V",4.9005,5.0995)
    t.limit("ripple_mV","U121 FB ripple with voltage-dependent ceramics","mV",13)
    Cases("power/TDK-charge","Individual curve pairs and voltage sweeps",n=70).limit(
          "pair_uF","Differential pair capacitance","µF",13.2,102.96)
    Cases("power/TDK-life-stress","Age-rate hypotheses through ten years",n=20).adverse(
          "Below additional 13.2 µF challenge",lambda r:r["clears_13u2"]=="False",
          "Measure capacitance and loss versus use and reflow history. Retire or requalify out-of-envelope lots.")
    Cases("power/TDK-fit","Minima on all four pads",n=4).limit("terminal_on_paste_mm2",
          "C127 and C128 terminal contact","mm²",.39)
    Cases("power/TDK-options","Selected return",lambda r:r["test"]=="selected",1).limit(
          "ground_to_positive_mm","C128 to C127 return","mm",.20)
    for label,keys,a,b in [("PA","gap",2,2.4),("PB","L1 L2",1,1.2),("PC","W1 W2",1.9,2.5)]:
        Cases("power/TDK-etch","Selected lands, ±40 µm at each edge",
              lambda r:r["art"]=="selected" and r["edge_mm"]=="0.04",256).limit(
              keys,"C127 and C128 "+label,"mm",a,b)
    Cases("power/TDK-etch","Selected lands, ±50 µm at each edge",
          lambda r:r["art"]=="selected" and r["edge_mm"]=="0.05",256).adverse("TDK finished dimensions",
          lambda r:r["inside"]=="False","Require finished land dimensions within the drawing, including measurement error.")
    Cases("power/TDK-aging","1 h to ten years, log-law sensitivity",n=30).adverse("Aging factor below 0.80",
          lambda r:r["age_guard"]=="False","Verify actual aging and reflow history. Recheck the envelope for unmapped service life.")
    Cases("fixture","60 µm tip diameter, 20 µm registration allowance").limit(
          "reserve_mask_mm paste_space_mm shaft_mm tip_after_fillet_mm","Trim probe","mm",0)
    Cases("FMR-fit","Plated slot grid",lambda r:r["option"]=="E912",264).limit(
          "reserve_mm","C407 insertion on grid","mm",.030)
    Cases("FMR-fit","E9.11 round holes",lambda r:r["option"]=="E911",264).adverse("C407 fit",
          lambda r:number(r["reserve_mm"])<0,"Use the new slots and inspect leads and finished gaps. Check the continuous fit bound too.")
    for section,label,variant,n in [("design","L4 design","request",192),("7628B","L4 alternative","request",192),
                                   ("bottom","L6","request",192),("top","L1","precision",144)]:
        Cases("lines/process",label+" "+variant,
              lambda r:r["section"]==section and r["variant"]==variant,n).limit("Zdiff","USB differential","Ω",81,99)
        Cases("lines/mesh",label+" critical sections on finer mesh",
              lambda r:r["section"]==section and r["variant"]==variant,4).limit("mesh3","USB differential","Ω",81,99)
    for section,variant,n,layer in [("203um-unchanged","precision",192,"L4"),("top","request",144,"L1")]:
        Cases("lines/process",section+" at ordinary tolerance",lambda r:r["section"]==section and
              r["variant"]=="request",n).adverse("USB on "+layer,lambda r:r["within_81_99"]=="False",
              "Keep stack on hold pending process and TDR. Do not use uncontrolled geometry.")
        Cases("lines/mesh",section+" at "+variant+" on finer mesh",lambda r:r["section"]==section and
              r["variant"]==variant,4).adverse("USB on "+layer,lambda r:not 81<=number(r["mesh3"])<=99,
              "Require signed stack, finished dimensions, coupon and launch evidence.")
    Cases("display/differential","Matched harness with both terminations",
          lambda r:r["termination"]=="both" and r["driver"]!="rejected_fast_reference",160).limit(
          "eye_min_V","Display differential sample","V",.300)
    Cases("inputs/service","Characterized USB detector",lambda r:r["qualified_box"]=="True").limit(
          "low_V high_V","USB through life","V",4.35,4.75)
    Cases("inputs/service","Wider reference, temperature and leakage",n=96).adverse("USB thresholds",
          lambda r:number(r["spare_mV"])<0,"Bound USB_REF and leakage. Test both trip edges and removal on each unit.")
    f=Cases("inputs/flex-DC","169 kΩ, high at least 3 V, leakage up to 100 nA",
          lambda r:r["E6_bound"]=="False" and r["R1214"]=="169000" and number(r["high"])>=3 and number(r["nA"])<=100,120)
    f.limit("rise_mV fall_mV","Flex level headroom","mV",0)

def supply():
    t=Cases("protection/inlet-main","Pickup with 0.75 V diode stress",lambda r:r["rated"]=="True",8)
    t.limit("cold_source_V","F1 required at startup","V",None,12)
    t.limit("local_floor_V","Local floor before shutdown","V",8)
    u=Cases("protection/inlet-display","Loaded cable and local offsets",n=12)
    u.limit("uv_on_reserve_V","UV sequencing","V",0)
    u.limit("ov_priority_V","OV sequencing","V",0)
    Cases("protection/D101-phases","Worst at each stage including error and legacy stress").limit(
           "total_A","F101 peak","A",None,.8)
    Cases("protection/D101-supply","10–16 V local, 250 mV intervals",
          lambda r:r["continuous_study"]=="True",24).limit("F101_A","F101 sustained proxy","A",None,.60)
    Cases("protection/D101-supply","8–10 V local",lambda r:r["continuous_study"]=="False",8).adverse(
          "Hot F101 sustained limit",lambda r:number(r["F101_A"])>D(".600"),
          "Transient screen only. Verify actual RMS, temperature and pulse life.")
    for path,text,count in (("power/startup","3V3 rise ≥1 ms, C multiplier ≤1.56",1080),
                            ("power/oil-start","Sensor reference ramp ≥400 µs",180)):
        t=Cases(path,text,lambda r:r["in_profile"]=="True",count)
        t.limit("U121_incl_error_A","U121 load with allowance","A",None,.930)
    Cases("power/oil-start","Faster reference ramps",lambda r:r["in_profile"]=="False",180).adverse(
          "Activation sequence",lambda r:r["passes"]!="True","Measure the real U1401 turn-on, sequencing and peak input.")
    t=Cases("power/load","Permitted sequence, 60 °C maximum",lambda r:r["permitted_sequence"]=="True",168)
    t.limit("reserve_incl_10_mA","U121 load headroom","mA",0)
    t.limit("Tj_C","U121 junction estimate","°C",None,125)
    t.limit("card_V","SD supply","V",3)
    t.limit("esp_V","Module supply","V",3)
    t.limit("U151_V","Downstream buck input","V",4.55)
    t.limit("U1401_V","Excitation input","V",4.65)
    Cases("power/load","Forced recharge while writing, prohibited in service",
          lambda r:r["in_stress_profile"]=="True" and r["permitted_sequence"]=="False",120).limit(
          "reserve_incl_10_mA","U121 load headroom in fault test","mA",0)
    Cases("power/load","360 mA processor, 80% efficiency, writing, settled",
          lambda r:r["CPU_mA"]=="360" and r["eta"]=="0.8" and r["card_mA"]=="180"
          and not number(r["charging_uF"]) and r["theta"]=="43.4",12).adverse(
          "Unrestricted RF load",lambda r:number(r["U121_mA"])>930,
          "Hold the actual module to 240 mA with card and radio active. Verify the radio configuration and workload.")
    t=Cases("power/feedback","4.70 kΩ and 2.00 kΩ, DC",lambda r:r["applicable"]=="conditional",2)
    t.limit("source_DC_V","3V3_SOURCE steady","V",3.28)
    t.condition="4.70 kΩ and 2.00 kΩ, ±30 mV"
    t.limit("source_with_ripple_V","3V3_SOURCE with ripple","V",3.25,3.46)
    Cases("power/feedback","Higher drift, both legs",lambda r:r["case"]=="RNCF pair high drift",2).adverse(
          "Source DC low",lambda r:number(r["source_DC_V"])<D("3.28"),
          "Verify individual grade, lot drift, bias current and temperature of both legs.")
    for group,n in (("50m",57864),("50m-line",12096)):
        Cases("power/shed-"+group,"First release at R153, "+group+", input through 5.10 V",
              lambda r:number(r["trace_nH"])<=100 and number(r["vin"])<=D("5.1"),n).limit(
              "source_peak_V remote_peak_V","3V3 at release","V",None,3.46)
    Cases("power/shed-50m-line","R153, high supply stress through 5.50 V",
          lambda r:number(r["vin"])>D("5.1"),24192).limit(
          "source_peak_V remote_peak_V","3V3 at release","V",None,3.46)
    Cases("power/shed-high-input","40 mΩ pilot at 5.50 V",lambda r:number(r["vin"])==D("5.5"),2880).adverse(
          "Release overshoot",lambda r:number(r["margin_mV"])<0,
          "Use 50 mΩ. Bound effective capacitance, current, delay and interconnect before release testing.")
    Cases("power/sense","Both trips in the operating and stress states",lambda r:r["state"]!="review",104).limit(
          "feedback_margin_mV","U202 release and reset margin","mV",0)
    Cases("power/sense","Measured DC floor 3.28 V, non-historical states",lambda r:r["state"]!="review",104).limit(
          "margin3280_mV","U202 release and reset margin at threshold","mV",0)
    Cases("power/CRM-release","Isolated, 5.10 V upper stimulus",
          lambda r:r["backfeed_uF"]=="0.0" and r["Vin_upper_V"]=="5.1",24).limit(
          "energy_only_ms","R165 energy-only discharge bound","ms",None,4.2)
    Cases("power/CRM-release","Isolated, extended 5.10–5.50 V",lambda r:r["backfeed_uF"]=="0.0",96).adverse(
          "Discharge without freewheel bound",lambda r:r["energy_only_ok"]=="False",
          "Require scope proof of current decay, no backfeed or retrigger, resistor pulse duty and case temperature.")
    Cases("power/PWM-floor","At R160, normal loading",lambda t:t["condition"]=="operating",168).limit(
          "SNS_feed_floor_V","R160.1 during switching","V",4.60)
    Cases("power/PWM-floor","At R160, forced recharge and write",
          lambda t:t["condition"]=="recharge overlap",120).limit(
          "SNS_feed_floor_V","R160.1 during switching stress","V",4.60)
    Cases("power/PWM-pickup","Operating and conditional edges",
          lambda r:not r["stage"].startswith("extra stress"),4).limit(
          "reserve_mV","SNS detection","mV",0)
    Cases("power/PWM-pickup","Attempt pickup at 4.55 V while switching",
          lambda r:r["stage"].startswith("extra stress"),1).adverse("Restart before isolation",
          lambda r:number(r["reserve_mV"])<0,"Require startup before switching and the 4.60 V loaded floor at R160.")
    for tag,lo,hi in [("U403.3",.9,6.5),("U151.12",3.5,36),("U151.13",3.5,36),("U152.10",0,5.7)]:
        Cases("power/PWM-ports","AC excursions with 36 mV allowance",
              lambda r:r["contact"]==tag,1).limit("low_V high_V",tag+" limits","V",lo,hi)
    Cases("power/GNSS-dc","Receiver and charge with onboard antenna",
          lambda r:r["screen"]=="True",384).limit("VIN_min_V","U403 input","V",4.80)
    Cases("retention-summary","Charged crank, envelope of 128 cases",
          lambda r:r["scenario"]=="extended" and r["profile"]=="precharged_crank",1).limit(
          "minimum_V","GNSS precharged retention","V",2)
    Cases("retention","Pit, all parameter variations",lambda r:r["profile"]=="pit").adverse(
          "30 minute retention",lambda r:r["retained"]=="False",
          "No guaranteed pit retention. Verify 2 V at the pin over the full timed outage on the installed unit.")
    t=Cases("power/FMR-cycles","Recurring 300 s ON and 10 s OFF",
            lambda r:r["on_s"]=="300" and r["off_s"]=="10",2560)
    t.limit("periodic_pin_min_V","C407 periodic pin voltage","V",2,4.3)
    t.adverse("Mean charge above 150 µA",lambda r:r["charge_over_continuous"]=="True",
              "Bound charge and duty independently of retention. Require written pulse approval.")
    Cases("power/FMR-cycles","2 s ON and 10 s OFF, sustained",
          lambda r:r["on_s"]=="2" and r["off_s"]=="10",2560).adverse(
          "Long crank train",lambda r:r["retained_periodic"]=="False",
          "Do not extend a finite precharged test to unlimited restarts.")
    Cases("power/FMR-surge","Repeated empty starts on a 300 s cycle",n=2560).adverse(
          "C407 duty against continuous rating",lambda r:number(r["average300_uA"])>150,
          "Require supplier pulse approval and actual duty evidence. Moving installation cannot waive this limit.")


def sensing():
    Cases("sensors/port","U1401 steps with fitted, dense and mismatched load cases",
          lambda r:r["design"] in ("E912","dense","mismatch"),17648).limit("low_V high_V","Excitation rail","V",4.905,5.095)
    Cases("sensors/port","Earlier bank, leakage and controller trials",lambda r:r["design"] in
          ("earlier","ceramic","leaky"),3680).adverse("5 mV excitation guard",
          lambda r:r["with_5mV_reserve"]=="False","Reject earlier banks. Verify full load step and unloading on both sides of U501.")
    Cases("sensors/loop","Hypothetical controller, 2.1 MHz minimum switching frequency",n=19584).adverse(
          "Loop guard including crossover",lambda r:r["meets_45deg_6dB"]=="False",
          "Measure return ratio on the real assembly at load corners. Delay and internal gain are unverified.")
    Cases("sensors/endurance","Bounded bank and 0–100 µF accessory",
          lambda r:r["bounded"]=="True" and r["design"]=="E912").limit(
          "combined_uF","Sensor reservoir","µF",None,470)
    Cases("sensors/oil-trips","Startup edges",lambda r:r["edge"]=="rising",96).limit(
          "margin_to_reg_V","Oil UV and OV margin","V",0)
    Cases("sensors/oil-trips","Falling edges after a fault",lambda r:r["edge"]=="falling",96).adverse(
          "Trip recovery overlap",lambda r:number(r["margin_to_reg_V"])<0,
          "Test fault latch and restart. Never promise automatic recovery from a protected fault.")
    Cases("sensors/drive","15 ft 20 AWG, 10 mA oil branch, through 10 Ω added source resistance",
          lambda r:r["area_mm2"]=="0.518" and number(r["source_ohm"])<=10,432).limit(
          "conservative","Wired electronics pressure error","V/V",None,.0057)
    Cases("sensors/drive","15 ft 20 AWG, 10 mA oil branch, 22 Ω added source resistance",
          lambda r:r["area_mm2"]=="0.518" and number(r["source_ohm"])==22,144).adverse(
          "Installed pressure ratio",lambda r:r["within_span076"]=="False",
          "Confirm the loaded output, temperature, harness drops and leakage. Check sensor accuracy separately.")
    Cases("sensors/station","Calibrated station and embedded trim path",n=340).limit(
          "ratio max_pair","Pressure ratio","V/V",None,.006)
    Cases("sensors/thermal-ratio","E9.12, matched or drift, ≤60 K from calibration",
          lambda r:r["network"]=="E912" and r["endurance_stress"]=="False" and
          r["case"]!="step" and number(r["delta_K"])<=60,14).limit(
          "allocated_ratio","Pressure ratio allocation at 0.76 span","V/V",None,.0057)
    Cases("sensors/thermal-ratio","E9.12, full endurance and step stresses",
          lambda r:r["network"]=="E912",66).adverse("Pressure ratio and span",
          lambda r:r["meets_tight_span"]=="False",
          "Verify drift, harness, installed gain and after-soak recalibration. Reject unbounded terms.")

def publish():
    for tag,items in (("margins",metrics),("adverse",outside)):
        table(CHECK/(tag+".csv"),items)
    body=["# E9.12 • Limiting cases","",
          "**Engineering HOLD.** These are model outputs. Hardware, supplier and human review remain open. "
          "Use the [operating conditions](../REVISION.md), [assumptions](../VERIFICATION.md) and "
          "[first article plan](../bench/first-article/ITP.md) with these tables.",
          "",
          "The worst value is the one nearest a listed limit. Reserve uses the same units. "
          "Counts refer to rows in the selected source, including summaries where indicated. "
          "Several tests reuse the same samples. Use [the exact values](margins.csv) for decisions. "
          "Read record numbers with the header as record 1, after decompressing where necessary.",
          "","## Within the stated model conditions","",
          "| Quantity | Scope | Rows | Screen | Worst | Reserve | Source and record |",
          "|---|---|---:|---:|---:|---:|---|"]
    def link(d,key):
        p=d["source"]
        require((CHECK/p).is_file(),p)
        return f'[{Path(p).stem.split(".")[0]} · {d[key]}]({p})'
    for t in metrics:
        low,high=t["floor"],t["ceiling"]
        bound=f"{low}–{high}" if low!="" and high!="" else f"≤{high}" if low=="" else f"≥{low}"
        body.append(f'| {t["quantity"]} ({t["units"]}) | {t["condition"]} | {t["samples"]:,} | {bound} | '
                    f'{t["worst"]:.7g} | {t["reserve"]:.5g} | {link(t,"record")} |')
    body+=["","## Conditions that can fail","",
           "Keep these [counterexamples](adverse.csv) in the review. The counts include prior hardware, "
           "fault injections and deliberate stress cases. Each failed prediction about a supplier, controller, "
           "environment or load remains a test requirement. None of the fractions estimates a field failure rate.",
           "","| Test | Scope | Flagged / rows | First example | Disposition |","|---|---|---:|---|---|"]
    for t in outside:
        body.append(f'| {t["test"]} | {t["condition"]} | {t["flagged"]:,} / {t["samples"]:,} | '
                    f'{link(t,"first_record")} | {t["resolution"]} |')
    (CHECK/"limits.md").write_text("\n".join(body)+"\n")
    print("Conditional screens",len(metrics),"and adverse groups",len(outside))


if __name__=="__main__":
    board()
    supply()
    ramp()
    sensing()
    publish()

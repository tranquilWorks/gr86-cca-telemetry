"""Adapt the inherited traveler text and channel definitions to the chosen native hardware."""
import re
from rails import TRACE

HEADER=("**HOLD** • [E9.19 offline traveler](../../operator/TRAVELER.md). The [native inspection identity]"
        "(../../inspection/binding-HOLD.json) has no release authority. All physical approvals are blocked. "
        "Order files, a production stencil, fixture qualification and supplier acceptance remain pending.")

CUTS=("| power_cuts | phase,t_us,source_max_V,bus_max_V,error_V,reset_n,sd_active,en_over_vin_upper_V,restore_next,sd_max_V,sd_io_backfeed,en_lower_V,vin_upper_V "
      "| A08. Six ordered cut captures, each on its own loss-relative clock. See the discharge procedure below. |")

ENABLE=("Probe EN at U121.18 and 5V_VIN simultaneously relative to local AGND. Record guarded "
        "en_lower_V, vin_upper_V and the direct differential en_over_vin_upper_V including offset, noise, skew and probe errors. "
        "Remain at or above −0.30 V and at or below VIN + 0.30 V continuously. While operating or when VIN may be ≥3.5 V, "
        "require 0 ≤ EN ≤ VIN. Split bins at the threshold. Target ≤3 mV total uncertainty on powered edges. "
        "Preserve the full turnoff waveform, including both polarities, at 16 V to zero in 50 and 100 µs. "
        "Keep faster or unqualified collapses on hold even if every other test passes.")

SOCKET=("Use 9.4 nF total CT ±6% including drift. On each attempt require SD_3V3 ≤0.30 V before enable and at least "
        "90 ms of continuous power before access, mount, first write or any bus traffic, with both edge errors deducted. "
        "Archive the full SHOW STATS reply with SD invalidations pg and contact counts. No successful boot may show "
        "a PG loss. Compare contact invalidations against withdrawal edges after worker start and segregate ambiguous cards. "
        "A routine boot requires zero of each. Reject missing counters, even with a valid closing receipt. "
        "Verify actual final voltage and settling at the socket. The compiled 95 ms host example cannot establish physical settling. "
        "Require at least 150 ms off before requalification. Keep the 20 ms rail dwell and five-second F1 limits independent.")

OUTAGE=("Measure GPS_3V3 at TP404 as vin, 3V3_VIN at U405.1 independently, EN at U405.3, output at U405.5, "
        "C407 at R412.1 and backup at R412.2, all relative to TP405. Record simultaneous signed R413 current "
        "positive into C407 in µA and Kelvin R412 drop toward U401 in mV with separate positive worst-case errors. "
        "Preserve load, offset, clock and temperature calibration. The two ranges must agree with both resistor-end voltages "
        "and actual calibrated resistance. Use 171–189 Ω for R413 and 319.11–340.89 Ω for R412 as outer bounds. "
        "After turnoff require a nonnegative R412 drop including error and a maximum of 15.34005 mV for 45 µA. "
        "Resolve both empty windows at ≤0.10 V before charging. For retention sustain the 300 s charge with U405 input ≥4.60 V, "
        "EN ≥2 V and output 3.42–3.78 V for the final 298 s. Split exactly at loss of GPS_3V3. "
        "By +10 ms require EN ≤0.30 V. By +25 ms require R413 signed upper current ≤0 µA after uncertainty, "
        "reverse current ≤10 µA and uncertainty ≤1 µA continuously. Treat unresolved zero as a failure. "
        "Require monotonic decay of residual U405 input at C162 to ≤0.30 V by +25 s. Never power it externally. "
        "Extend retention to +1800.025 s for 1800 full seconds after turnoff. Keep pin 4 within 2.05–4.25 V including "
        "error from t=0. Do not count the first 25 ms as reserve. Reject any recharge, missing bin or impossible "
        "store trajectory. Characterize the separate 2 s partial charge and 10 s outage without retention credit. "
        "Check hot and aged C407 ≤150 µA, all board drain including reverse paths ≤10 µA and U401 ≤45 µA separately. "
        "Require a positive residual budget after instrument loading and uncertainty. Do not allocate the modeled 8.38 µA "
        "spare again. Keep actual acquisition, retention and stored charge unapproved until independently measured.")

RAIL=("Capture both sides of the 100 mΩ R153, use its calibrated four-wire value and account for temperature, "
      "fixture offsets, solder and measurement uncertainty. Capture the actual U202.5-to-U202.2 minimum, the signed return and source ripple. "
      "Use continuous interval extrema including transients and a positive worst-case voltage error in mV. "
      "At SENSE qualification require 3V3_SOURCE DC ≥3.28 V, peak ≤3.46 V, downward ripple ≤30 mV, "
      "U202 minimum strictly above 3.11605 V and absolute return ≤5 mV, all after error. "
      "Maintain a continuous ≥20 ms dwell before reset release and every SD access. Complete it before 180 ms "
      "and before the measured release with both edge errors. No subsequent loss through retries, sync or BLE. "
      "Retain raw traces. Record every edge and level change. Bin width is at most 1 ms, with full-bandwidth "
      "extrema and a measured uncertainty covering resolution, calibration, noise, timing and offsets.")

DISCHARGE=("At A08 run mount, write, sync, rollover, ble and loss in that order. For each phase timestamp the last "
           "powered reference at 0 µs. Acquire the falling edge, actual inhibit and all voltage extrema until "
           "immediately before measured restoration. Include retained feeds, Q152/Q153 operation and rapid cycles. "
           "Use positive error_V in volts, gaps ≤100 µs through 5.5 ms and ≤1 ms thereafter. Cover each entire interval ending at the timestamp. "
           "Keep reset asserted, SD inactive and EN minus VIN ≤0.30 V through discharge. Require 3V3_SOURCE and +3V3 ≤0.30 V "
           "by 4.2 ms including both edge errors, with no rebound. Each proof needs coverage beyond the deadline, "
           "including uncertainty. Require SD_3V3 plus error ≤0.30 V by 140 ms including both edge errors and before restoration, with no rebound or I/O "
           "backfeed. Record sd_io_backfeed=0 only when verified across the complete interval. Mark only the last interval restore_next=1. Use separate records for shorter "
           "partial returns, prebias, missing pulses and actual media recovery. Preserve every failing case. "+ENABLE)

IDENTITY=("Keep the [full inspection population](../../inspection/population-HOLD.csv), "
          "[reference and image identities](../../inspection/binding-HOLD.json) and "
          "[stencil inputs](../../inspection/stencil-input-HOLD.json) together. The stencil digest pins planning "
          "inputs for offline tests. A supplier-approved physical stencil, exact factory BOM, PCB stack and finished "
          "package must be independently reviewed and rebound before a physical lot. The native U401 lands include paste layers. Suppress every U401 aperture and independently check the actual factory film. Never substitute old artwork.")


def section(s,begin,end,insert):
    i=s.index(begin)
    j=s.index(end,i)
    return s[:i]+insert+s[j:]


def alter(rows,qty):
    for r in rows:
        test=r["test_id"]
        a=r["acceptance"]
        if test=="I01":
            a=(f"Hold both lots until human schematic, layout, DFM and CAM review. Require {qty} factory placements, "
               f"one owner U401 PA1616D and {int(qty)+1} total per board. C407 requires factory assembly. Reject "
               "all substitutions, consignment or additional owner work. Require signed JLCPCB intake, suffix, loss, "
               "allocation, costs and service acceptance for each lot. Check USB 81–99 Ω, TDR coupons, stack, mask, "
               "paste, registration, finished holes, lid clearance, orientation, marks, thermal spreader and fixture access. "
               "Record signed films, board, BOM, stencil, authority, reviewer, date, scope and restrictions. "+IDENTITY)
        if test=="I02":
            a=a.replace("against the [planar screen](../../../E913/checks/fit.csv)",
                        "against the actual native revision and approved dimensioned drawings")
            a+=" Require the specified C407 pair of 1.50 mm round plated holes on 11.8 mm pitch with 2.60 mm lands and 0.255 mm local clearance, measured finished bounds, annulus, insertion at maximum pitch and yaw, support, tooling and vent access. Require written Eaton-compatible factory post-SMT solder and shipping approval. Reject IR or convection reflow."
        if test=="I03":
            a=a.replace("R122 22 kΩ and R123 261 kΩ","R122 2.49 kΩ and R123 10 kΩ")
            a=section(a,"L121 is","At R153","L121 is 18 µH and U121 is LM76002QRNPRQ1. Verify the exact trim and feedback devices, "
                      "Q121 drain at 5V_VIN, source at 5V_EN and gate at 5V_UV_RELEASE. Check U123, R125 18 kΩ, "
                      "R126 2.2 kΩ, D122, C132 1.5 nF, C134 1 nF, R140 680 kΩ across 5V_VIN and 5V_EN, C141 1 nF from 5V_UV_RELEASE to GND, C140 22 µF and R138 15.8 Ω. ")
            a=a.replace("WSLP0603R0500FEA and measure 46–54 mΩ","WSLP0603R1000FEA and measure 99–101 mΩ at 25 °C directly at Kelvin terminals including instrument error")
            a=a.replace("both 68 nF CT capacitors","U152 slew network and the retained C162 input capacitor")
            a=a.replace("Use the E913 native contact landmarks","Revalidate the native contact landmarks")
            a=a.replace("the [interface map](../../../E913/checks/interfaces-HOLD.csv)",
                        "an approved interface map reconciled to the [native netlist](../../checks/native.xml)")
            a+=" Confirm U801 TPS22917DBVR with pin 5 unused, C802 and C805 GRM1885C1H472JA01D 4.7 nF each in parallel from U801.4 to +3V3. Both Murata 50 V C0G ±5%, 0603. Verify 9.4 nF ±6% with assembly and drift, and R809 1 kΩ permanently across SD_3V3 and ground. Confirm U405 pin 3 on CORE_RAILS_GOOD."
            a+=" Verify R155 and R156 W grade, 2 ppm/K, C170 330 pF across R155, R174 1 MΩ across R156 to ground and C139 68 pF across R123. Verify C0G 1% on C170 and C0G 5% on C139. Verify 22 µF each at C156 and C204. Verify factory C407, U405, R413 180 Ω and R412 330 Ω against the exact population."
        if test=="I04":
            a=section(a,"Verify separate C206","Record the unpowered",
                      "Check U202 rising and falling reserves without card, BOX or application firmware. Verify U151 case ≤105 °C. ")
            a=a.replace("R159 to 3V3_ENABLE and U153 PG tied to ground","R159 to 3V3_ENABLE and independent discharge")
            a+=" Verify U121 EN at pin 18 against VIN at the pins through ramps and collapse, ≤VIN + 0.30 V. Verify U405 input, enable, output, retained reverse current and empty charging independently of GPS_3V3. Check 470 µF at C162 upstream of the logic regulator. Check SD power defaults low at U801.3, isolate all signal pins and verify no card-side backfeed. "+ENABLE
        if test=="I05":
            a=a.replace("GR86 R2D E9.13 marking and E9.17 inspection identity","E9.19 native board identity and matching approved marking")
            a+=" Reject any reused I04 or I05 token anywhere in retained custody, including failed and interrupted acquisitions. Bind every request to the E9.19 design digest. Independently sign each permitted reacquisition. Permit only an isolated missing or short erased logger read before any claim. Hold any display evidence, nonblank bytes, altered identity, advanced state or missing history even after approval. Recheck every ancestor before both claims and packaging."
        if test=="A01":
            a=a.replace("Scope U153 isolation and R165 decay","Scope isolation and Q152/R165 decay")
            a=a.replace("C206 settled before release","valid local rails before release")
            a=a.replace("calibrated R158","both R153 nodes").replace("Reject renewed charging.","Reject loss of guarded rail validity.")
            a=a.replace("Limit residual charging to 0.5 mA during traffic.",RAIL)
            a=a.replace("at least 25 µF effective on each side of R153","at least 40 µF effective source and 38 µF effective bus at R153 including tolerance, aging, bias and temperature. Retain 25 µF per side as an adverse control")
            a=a.replace("Check FB ripple ≥12 mV plus at least 1 mV measurement reserve with low probe loading,",
                "Obtain independent disposition of the former constant-on-time ≥13 mV FB criterion. Measure noise, CFF, loop phase and gain on the peak-current regulator without injecting artificial ripple. Check")
            a=a.replace("4.90–5.10 V at all four","4.9005–5.0995 V at all four")
            a=a.replace("Record both edge rates and active-bank connection.","Record both edge rates and local decoupling.")
            a=a.replace("Reject bulk transfer under 15 ns or full branch load edges under 10 ns.","Reject full branch load edges under 10 ns. Exercise 0.1 and 5 µs edges for 180 and 630 mA steps and releases.")
            a=a.replace("Verify 360–440 kHz and PWM terminal margins", "Verify U121.10 open and U121 PWM within 440–560 kHz. Verify U151 at 360–440 kHz and PWM terminal margins")
            a+=" Require loop phase ≥45° and gain margin ≥6 dB on both rails at all required corners including noise, load, temperature, bias, saturation, ageing, compensation and distribution uncertainty. Retain failed 25/25 and intermediate 40/30 µF controls. Test 16 V ramp and release, a loaded 10 → 5 → 10 V path, 8 V dip, 14 V recording eligibility and zero recurrent limiting, overloads and chatter."
            a+=" Capture simultaneous socket capacitance charging and worst-case media draw at every enable and retry, including cold and hot limits and fastest slew. Retain failed 1, 2.2, 2.4 and 2.50 nF controls. No credit for assumed separation. Require SD_3V3 ≤0.30 V including error before every enable and retry. Verify no I/O backfeed or restart from partial discharge."
            a+=" Verify U121 and U123 operating and absolute limits through ramp, loaded dip, chatter and 100 µs collapse. Require EN−VIN ≤0.30 V. Include local decoupling, GNSS charge, replenishment and all other loads within 930 mA including uncertainty. "+SOCKET+" "+ENABLE
        if test=="A02":
            a=section(a,"Use a controlled iron","Support the case",
                      "Require factory secondary solder by the qualified Eaton process. Prohibit IR and convection reflow. ")
            a=a.replace("both plated slots","both round plated holes")
        if test=="A03":
            r["step"]=section(r["step"],"Repeat the precharged","Repeat cold","Repeat the precharged crank sequence. ").replace("interrupt for 1,800 s","interrupt for 1,800.025 s")
            a=a.replace("≥2.0 V","≥2.05 V").replace("≤4.3 V","≤4.25 V")
            a=section(a,"Compare the [cycle cases]","Test multiple",
                      "Check U405 input ≥4.60 V and regulated output 3.42–3.78 V throughout the final 298 s under actual charge and temperature. ")
            a=a.replace("exact FMR","exact Eaton PHV-5R4V474-R")
            a+=" Measure actual store and pin leakage, reverse current, RTC state and retained startup separately. Confirm intermediate backup voltages cannot damage or latch the module. "+OUTAGE
        if test=="A07":
            a=a.replace("Board rail 4.90–5.10 V","Check P, A, S and T at 4.9005–5.0995 V in regulation. At the pressure interface require board excitation 4.90–5.10 V")
        if test=="A08":
            a+=" "+DISCHARGE
        r["acceptance"]=a


def manuals(p,rows,update,bus):
    by_id={r["test_id"]:r for r in rows}
    for path in p.glob("*.md"):
        if path.stem not in {"ITP","ATP","README","CAPTURES","ROUTINE"}:
            continue
        lines=path.read_text().splitlines()
        for i,line in enumerate(lines):
            if line.startswith("**HOLD**"):
                line=HEADER
            if path.stem in ("ITP","ATP") and line.startswith("| ") and line[2:5] in by_id:
                r=by_id[line[2:5]]
                line="| {test_id} | {step} | {acceptance} |".format(**r)
            if path.stem=="CAPTURES":
                if line.startswith("| first and retained"):
                    line=line.replace("backup_max_V |",",".join(TRACE[5:])+" |")
                    line=line.replace("outage minimum.","outage minimum. A03 requires guarded 2.05 to 4.25 V and the full 298 s charge proof. Capture GPS_3V3 at TP404 separately from U405 input and output, store at R412.1 and pin 4 at R412.2.")
                if line.startswith("| reset_and_bulk"):
                    line=line.replace("bleed_mA,leak_mA,residual_mA,error_mA,total_mA",
                                      "source_dc_V,source_peak_V,u202_min_V,return_mV,ripple_mV,rail_u_mV")
                    line=line.replace(",gate,io_seen |",",gate,io_seen,sd_pre_enable_upper_V,sd_io_backfeed,switch_media_upper_mA,switch_total_upper_mA |")
                    line=line.rstrip(" |")+" For each enabled edge, enter the measured upper bound immediately before enable including error. Require ≤0.30 V on every attempt and sd_io_backfeed=0 throughout. At each enable record positive switch_media_upper_mA at J801 (≤180 mA) and switch_total_upper_mA at U121 (≤930 mA). Include the entire turn-on transient to first access or abort, media current from enable, board capacitor charging and every simultaneous load. Include all errors. Use the higher of these and power_peaks for the two summary maxima. Enter 0 elsewhere if no associated enable. |"
                if line.startswith("| power_peaks"):
                    line=line.replace("c206_C,c206_u","u151_C,u151_u").replace("bulk_upper_mA","u202_lower_V")
                    line=line.replace("charge_upper_mA","return_upper_mV,"+bus).replace("rail and bulk bound","rail and EN bound")
                    line+="\n"+CUTS
                if line.startswith("Map UART"):
                    line=line.split("Enter c206_settle_ms")[0]+"Enter rail_settle_ms as the worst stable start relative to SENSE plus dwell and two timing errors. Also require rail_settle_ms plus one edge error strictly below 180 ms and below reset_delay_min_ms minus one edge error. Enter the five guarded extrema and maximum error as defined in [rails.py](../../operator/rails.py). Limit U151 case temperature including error to 105 °C and display peak to 0.90 A. "+RAIL+" "+SOCKET
                if line.startswith("Archive common-clock peak"):
                    line=line.replace("charging above the allowed residual during traffic","any loss of rail validity")
                    line=section(line,"Enter charge_upper_mA","During isolated boot",
                      "Require guarded 4.9005–5.0995 V at P, A, S and T through regulation and both EN limits below. Measure sd_mA at J801. Preserve separate U801 charging and full U121 traces. Include named uncertainties in the submitted lower and upper bounds. ")
                if line.startswith("Use observed 0/1"):
                    line=line.replace("including the charging ramp","including the supply ramp")
                    line=line.replace(", [power](../../../E9/checks/f45/synthetic-power_peaks.csv)","")
                if line.startswith("At first write allocate"):
                    line=DISCHARGE+"\n\n### A03 independent reserve\n\n"+OUTAGE
                if line.startswith("Set owner_refs"):
                    line+=" "+IDENTITY
            if path.stem=="ROUTINE" and line.startswith("In the full run, configuration"):
                line=section(line,"JSON object with exactly","Use nonempty",
                    "JSON object with exactly the following keys. "
                    "`lot logger_board backup_part design_sha256 reference_sha factory_qty board_sha owner_refs stack stencil parts date_codes logger_sha display_sha decoder inspection enclosure harness media fixture instruments method load calibration_due`. ")
                line=section(line,"Use SHA-256 of E913","Preserve both",
                    "Copy the native identity strings from [the template](run-template.json), including factory_qty as a decimal string. "+IDENTITY+" ")
            if path.stem=="README":
                line=line.replace("Apply the [E9.12 limits](../../../E912/REVISION.md) to the measured unit.", "Keep the [E9.12 controls](../../../E912/REVISION.md). Apply all stricter requirements in the [E9.19 ATP](ATP.md) to the actual candidate.")
                line=line.replace("Use E9.13 hardware with C407 fitted.","Use only approved E9.19 hardware with factory C407.")
                line=line.replace("E9.13 has no dedicated series footprint here.","Require a separately reviewed land and route.")
                line=line.replace("backup_max_V.", ",".join(TRACE[5:])+".").replace("1800 s respectively","1800.025 s respectively")
                line=line.replace("at or above 2 V.","within 2.05–4.25 V including uncertainty.")
                line=line.replace("time-aligned U202 and U153 captures","time-aligned rail, reset and U202 captures")
                line=line.replace("3V3, R158 differential, C206","both R153 nodes, U202 sense and return")
                if line.startswith("* Measure U202.5"):
                    line=line.split("Establish a continuous")[0]+RAIL+" See [capture fields](CAPTURES.md)."
            line=line.replace("Physical tests start when hardware exists. They do not block completion of the design task.",
                              "Physical tests require separate authorization and a qualified fixture.")
            line=line.replace("20 ms enabled before write","90 ms enabled before any access or write")
            line=line.replace("../../../E9/firmware-source/","../../firmware-source/")
            if path.stem=="ROUTINE" and line.startswith("## Functional SD capture"):
                line+="\n\n"+SOCKET
            lines[i]=update(line).replace("E917/","E919/").replace("The held E9.13 build","The E9.19 engineering candidate")
        path.write_text("\n".join(lines)+"\n")

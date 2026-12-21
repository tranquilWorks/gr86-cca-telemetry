"""Adapt the inherited traveler text and channel definitions to the chosen native hardware."""
import re
from rails import TRACE
from sensor import DROP, LOW, STOP
from sd_forms import SD_TIMING, SENSOR_TIMING

HEADER=("**HOLD** • [E9.20 offline traveler](../../operator/TRAVELER.md). The [native inspection identity]"
        "(../../inspection/binding-HOLD.json) has no release authority. All physical approvals are blocked. "
        "Order files, a production stencil, fixture qualification and supplier acceptance remain pending.")

CUTS=("| power_cuts | phase,t_us,source_max_V,bus_max_V,error_V,reset_n,sd_active,en_over_vin_upper_V,restore_next,sd_max_V,sd_io_backfeed,en_lower_V,vin_upper_V,en_prebias_max_V,en_prebias_error_V,"
      +",".join(DROP+LOW+STOP)+",interlock_index | A08. Six ordered cut captures, each on its own loss-relative clock. See the discharge procedure below. |")

ENABLE=("Probe EN at U121.18 and 5V_VIN simultaneously relative to local AGND. Record guarded "
        "en_lower_V, vin_upper_V and the direct differential en_over_vin_upper_V including offset, noise, skew and probe errors. "
        "Remain at or above −0.30 V and at or below VIN + 0.30 V continuously. While operating or when VIN may be ≥3.5 V, "
        "require 0 ≤ EN ≤ VIN. Split bins at the threshold. Target ≤3 mV total uncertainty on powered edges. "
        "Preserve the full turnoff waveform, including both polarities, at 16 V to zero in 50 and 100 µs. "
        "Keep faster or unqualified collapses on hold even if every other test passes.")

SOCKET=("Use 9.4 nF total CT ±2% including drift. Retain ±6% as an adverse test only. On each attempt require SD_3V3 ≤0.30 V before enable and at least "
        "110 ms of continuous power before access, mount, first write or any bus traffic, with both edge errors deducted. "
        "Archive the full SHOW STATS reply with SD invalidations pg and contact counts. No successful boot may show "
        "a PG loss. Compare contact invalidations against withdrawal edges after worker start and segregate ambiguous cards. "
        "A routine boot requires zero of each. Reject missing counters, even with a valid closing receipt. "
        "Verify actual final voltage and settling at the socket. The compiled 114 ms first-clock example cannot establish physical settling. "
        "Require at least 150 ms off before requalification. Keep the 20 ms rail dwell and five-second F1 limits independent.")

SOCKET+=" "+" ".join(SD_TIMING.split())
SOCKET+=(" Prove socket absence for at least 32 ms excluding both timestamp errors before resetting an exhausted budget. "
         "A PG pulse cannot restore a terminal fault. A qualified reinsertion must follow discharge and a fresh contact dwell. "
         "Verify both the boot sync stamp and each new session generation against the received files and independent timing.")
INTERLOCK=("Record 5V_VIN, +3V3, both U804 outputs, CORE_RAILS_GOOD, GPIO42, U805 outputs, U803 Q, "
           "U802 VDD, bus select, both sides of CLK, CMD and DAT0, U801 ON and SD_3V3 on a common clock. "
           "Use both 10 and 20 MHz. Exercise an active transfer, pending busy, simultaneous power request release, "
           "slow ramps, a seated card, chatter and every initial and retry edge. Include the last check-to-command race, "
           "interrupt masking, clock phase, scope error and card behavior. Preserve the 3 µs challenge. Require isolation "
           "within 1.30 µs with the request held and 2.20 µs during the complete release sweep from the "
           "R812.1 local 6.780109980 V falling threshold or independent PG injection, strictly before loss of rail validity. Observe J801.5 and the host clock through full discharge and re-arm. Include at least 10 µs after the last path opens including uncertainty, with high-clock opening under continued host drive at both rates and in both request modes. Reject any extra or unresolved socket rising edge through re-arm. Verify VDD and injection limits throughout partial "
           "power and both signal directions. Reject renewed enable after PG returns without a fresh request. "
           "Never credit a truncated operation as durable. Verify prior files, calibration and timestamped global gaps.")
OUTAGE=("Measure GPS_3V3 at TP404 as vin, 3V3_VIN at U405.1 independently, EN at U405.3, output at U405.5, "
        "C407 at R412.1 and backup at R412.2, all relative to TP405. Record simultaneous signed R413 current "
        "positive into C407 in µA and Kelvin R412 drop toward U401 in mV with separate positive worst-case errors. "
        "Preserve load, offset, clock and temperature calibration. The two ranges must agree with both resistor-end voltages "
        "and actual calibrated resistance. Use 171–189 Ω for R413 and 319.11–340.89 Ω for R412 as outer bounds. "
        "After turnoff require nonnegative guarded R412 drop. Supply r412_ohm and positive r412_error_ohm including calibration, aging and temperature over the run. The untightened interval is 330 ±10.89 Ω. Divide the guarded maximum drop by the lower resistance, at most 14.35995 mV at 319.11 Ω before local discharge. For a given current use the upper resistance to bound voltage loss. Include C406 with c406_upper_nF (at least the 156 nF positive corner, including all positive tolerances) and c406_fall_upper_V_s (nonnegative upper bound on instantaneous falling slew at pin 4 including measurement error, never bin-average). Require R412 current plus this local contribution ≤45 µA. On every contiguous interval compare the guarded VBACKUP decline with integrated falling-slew limits, allowing only the two endpoint errors. Zero or insufficient slew cannot substantiate a measured decline. Split bins at +25 ms. Over each contiguous isolated window require C407 decay between the integrated minimum draw divided by 0.7943 F and 205 µA times elapsed seconds divided by 0.2961 F, allowing two endpoint errors and 0.164 mV ESR once. "
        "Resolve both empty windows at ≤0.10 V before charging. For retention sustain the 300 s charge with U405 input ≥4.60 V, "
        "EN ≥2 V and output 3.42–3.78 V for the final 298 s. Split exactly at loss of GPS_3V3. "
        "For both captures keep the first PG and EN falling times in µs at TP124 and U405.3, signed relative to loss of GPS_3V3. "
        "Use the earliest of zero and those times minus positive edge_error_us, including trigger skew, for the 10 ms and 25 ms deadlines. "
        "Never restart the timer with chatter. Require both latest edge times within 10 ms of the earliest, preserving the original charge and retention windows. "
        "Split crossing bins at the guarded limits or require compliance throughout. Record c409_min_uF, c409_max_uF and c409_error_uF over voltage, temperature and life. "
        "Including positive uncertainties bound installed C409 differential capacitance to 1.5–7.332 µF and ESR to 0.20 Ω, C407 ESR to 0.80 Ω, C406 measured maximum to 156 nF, "
        "R413 to 171–189 Ω and R414 to 967–1033 kΩ. Repeat the same characterization and time bounds for every row. Keep the independent C406 calculation at least 156 nF. "
        "Enter zero in the final four leakage columns before outage. From t=0 record nonnegative source and sink maxima with separate positive errors in µA. "
        "By +10 ms and continuously thereafter require U405 forward source into GPS_CHARGE_3V6 ≤0.25 µA and combined disabled sinks ≤4 µA, each with error. "
        "Measure U405, fixture and surface leakage independently of R414, PA1616D and C407 self-discharge. Never cancel or double-count currents. "
        "By +10 ms require EN ≤0.30 V. By +25 ms require R413 signed upper current ≤0 µA after uncertainty, "
        "reverse current ≤10 µA and uncertainty ≤1 µA continuously. Treat unresolved zero as a failure. "
        "Require monotonic decay of residual U405 input at C162 to ≤0.30 V by +25 s. Never power it externally. "
        "Extend retention to +1800.025 s for 1800 full seconds after turnoff. Keep pin 4 within 2.05–4.25 V including "
        "error from t=0. Do not count the first 25 ms as reserve. Reject any recharge, missing bin or impossible "
        "store trajectory. Characterize the separate 2 s partial charge and 10 s outage without retention credit. "
        "Check hot and aged C407 ≤150 µA, all board drain including reverse paths ≤10 µA and U401 ≤45 µA separately. "
        "Require a positive residual budget after instrument loading and uncertainty. Verify R414 at 1 MΩ, residual charger sourcing ≤0.25 µA after shutoff and other board drain ≤4 µA. Do not reuse any "
        "unused allowance. Keep actual acquisition, retention and stored charge unapproved until independently measured.")

RAIL=("Probe 3V3_SOURCE at R153.1, 3V3_SERIES at R153.2 and +3V3 at R177.2. Capture both sides of the 100 mΩ R153 and the 33 mΩ R177. Use their separate four-wire calibrations and account for temperature, "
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
           "backfeed. Record sd_io_backfeed=0 only when verified across the complete interval. Mark only the last interval restore_next=1. In that row only, record the maximum R153.1 voltage immediately before the new U151.15 enable after restoration as en_prebias_max_V and its positive en_prebias_error_V spanning the uncertain crossing. Require the sum ≤0.10 V. Leave both fields blank in earlier rows. Use separate records for shorter "
           "partial returns, prebias, missing pulses and actual media recovery. Preserve every failing case. "
           "Use interlock_index in the first row of each phase and leave it empty in every later row. Supply six "
           "independent SHA-256 indices and the full [A08 waveform inventory](../../operator/INTERLOCK.md). "
           "Require both 10 and 20 MHz, held and release, at least 24 characterization records plus both actual "
           "cases for each of six cuts with positive guarded slack. "+ENABLE)

DISCHARGE+=" "+" ".join(SENSOR_TIMING.split())

IDENTITY=("Keep the [full inspection population](../../inspection/population-HOLD.csv), "
          "[reference and image identities](../../inspection/binding-HOLD.json) and "
          "[stencil inputs](../../inspection/stencil-input-HOLD.json) together. The stencil digest pins planning "
          "inputs for offline tests. A supplier-approved physical stencil, exact factory BOM, PCB stack and finished "
          "package must be independently reviewed and rebound before a physical lot. The native U401 lands include paste layers. Suppress the 31 dry apertures at U401 and the five DNP sites, plus four rear J1201 S1 stake apertures. Verify the actual factory film and secondary solder. Never substitute old artwork.")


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
               "allocation, costs and service acceptance for each lot. Check seven Micro-Fit headers with 42 contacts, USB 81–99 Ω, TDR coupons, stack, mask, "
               "paste, registration, finished holes, lid clearance, orientation, marks, thermal spreader and fixture access. "
               "Record signed films, board, BOM, stencil, authority, reviewer, date, scope and restrictions. "+IDENTITY)
        if test=="I02":
            a=a.replace("against the [planar screen](../../../E913/checks/fit.csv)",
                        "against the actual native revision and approved dimensioned drawings")
            a=a.replace("WSL1206R0200FEA","WSL1206R0390FEA").replace(
                "Require 18 to 23 mΩ at R128","Require 38.61–39.39 mΩ at the R128 Kelvin terminals at 25 °C including instrument error")
            a+=" Measure R128 mounting and path parasitics independently against the hot and cold model limits."
            a+=" Require the specified C407 pair of 1.50 mm round plated holes on 11.8 mm pitch with 2.60 mm lands and 0.255 mm local clearance, measured finished bounds, annulus, insertion at maximum pitch and yaw, support, tooling and vent access. Require written Eaton-compatible factory post-SMT solder and shipping approval. Reject IR or convection reflow."
            a+=(" Obtain batch travelers showing rear SMT first, then one front reflow for U201. Check its MSL 3 dry-pack, exposure log, approved bake if needed, thermocoupled reflow record and total cycle count. "
                "Check J401 against the approved 100–120 µm foil, ≤250 °C peak and two-cycle maximum. Record C407 secondary installation only after both reflows. "
                "Reject exposure outside the approved profile of any component. For C162, check the solder process separately from its 105 °C maximum service temperature or any lower confirmed limit.")
            a+=(" Check the 42 J701–J706 and F1 header contacts against the seven-header drawing, 1.85 mm lands and 1.02 mm finished holes. "
                "Check J202 and J203 on 2.00 mm lands and 1.20 mm finished holes. Require J1201 S1 front-only solder access, "
                "1.32 mm copper width and qualified full-width tab fit, registration and minimum finished annuli. Preserve all hole and gauge controls. Verify all 57 required fills and planar copper caps and the 13 other tent-or-cap decisions against the via schedule. Include the 83.6 and 80 µm front mask exceptions. Require at least 90 µm separation from each uncapped annulus to any mask opening on both faces."
                " Verify U151 TPS57112CQRTERQ1 and 7112Q marking, RTE0016F orientation and ground at EP17. Require MSL 3 records and X-ray proof for four filled capped vias. "
                "Check 16 separate 0.24 × 0.60 mm paste apertures and one 1.51 mm square R0.05. Verify U1301 individual 0.35 × 0.575 mm mask openings. Check U1401 non-mask-defined 1–6 and 14–15, mask-defined 7–13, deliberate common openings only at 7–8 and 12–13. Reject unintended joins. "
                "Check 71 revised passive lands against the approved manufacturer drawings. Use the dedicated TNPW pattern on R811 and R816, the 51 Murata 1608 sites and the TDK, GRM32 and KEMET patterns. Check C152, C161 and C205 individually against the revised pattern. Verify actual solder coverage, terminal wetting, reflow spread, tombstone risk, flex, cracks and local registration. Verify R1007–R1010 CRCW040256R0FKED, C482209, 56 Ω ±1%, 0402. Confirm balanced solder wetting at both ends of each part, inspect for lift, bridges, tombstones and cracks. Confirm SPI source continuity through each resistor and absence of bypass. "
                "Verify R159 1.30 kΩ, R166 680 Ω, R167 2.70 kΩ, R164 4.70 kΩ, C153 10 nF, C154 100 nF, C179 22 µF, R183 19.1 kΩ C861184 0603, separate from R125 19.1 kΩ C4167487 1206, C177 1.8 nF 1% and C178 75 pF 1%. "
                "Check U1402 TPS3808EG33DBVRQ1 with pin 4 open, R1405 and R1406 each 180 kΩ, C1410 100 nF and R808 22 kΩ.")
        if test=="I03":
            a+=" Check each cathode against pad 1 in the native unmirrored board view. D1111 band faces −X toward DISPLAY_RECTIFIED, D105 faces decreasing PCB Y toward REV_BLOCKED_12V, and rear D122 faces −X toward 5V_SUP_BIAS. Verify polarity independently of tape and feeder rotation."
            a=a.replace("R122 22 kΩ and R123 261 kΩ","R122 2.49 kΩ and R123 10 kΩ")
            a=section(a,"Confirm R131 and R136 are separate","At R153","L121 is 22 µH and U121 is LM76002QRNPRQ1. Verify the exact trim and feedback devices, "
                      "Q121 drain at 5V_VIN, source at 5V_EN and gate at 5V_UV_RELEASE. Check U123, R125 19.1 kΩ 5 ppm/K, R133 33.2 kΩ RN73H1JTTD3322A05 plus R185 10 kΩ W in series, R132 10 kΩ W, R134 2.87 kΩ 5 ppm/K, "
                      "R126 2.00 kΩ, L121 7443551221 C1331247, D122 BZT52H-A24-QX C7507867 marking GJ, C132 1.5 nF, C134 5.1 nF 80 V 1% Murata GCM2195C1K512FA16J C17345338 on the dedicated 0805 pattern, C135 150 pF 1% and R135 20 MΩ RTT032005FTP (R115 and R116 retain HVCB), R140 680 kΩ across 5V_VIN and 5V_EN, C141 2.2 nF from 5V_UV_RELEASE to GND, C140 22 µF and R138 15.8 Ω. ")
            a=a.replace("WSLP0603R0500FEA and measure 46–54 mΩ","WSLP0603R1000FEA and measure 99–101 mΩ at 25 °C directly at Kelvin terminals including instrument error")
            a=a.replace("At R155 and R156 check 4.70 and 2.00 kΩ in the correct positions.",
                        "Inspect both pairs of parallel branches on 3V3_FB_ADJ. Use independent reel checks and verify effective values with loading accounted for.")
            a=a.replace("both 68 nF CT capacitors","U152 slew network and the retained C162 input capacitor")
            a=a.replace("Use the E913 native contact landmarks","Revalidate the native contact landmarks")
            a=a.replace("the [interface map](../../../E913/checks/interfaces-HOLD.csv)",
                        "an approved interface map reconciled to the [native netlist](../../checks/native.xml)")
            a+=" Confirm U801 TPS22917DBVR with pin 5 unused, C802 and C805 C0603X472F5GACAUTO C2404500 4.7 nF each in parallel from U801.4 to +3V3. Both KEMET 50 V C0G ±1%, 0603. Verify 9.4 nF ±2% (9.212–9.588 nF) with assembly and drift, and R809 1 kΩ permanently across SD_3V3 and ground. Confirm U405 pin 3 on CORE_RAILS_GOOD."
            a+=" Verify parallel R155 and R157 12.7 kΩ Y grade, 5 ppm/K, R156 2 kΩ W grade, 2 ppm/K, C170 220 pF across R155, R174 400 kΩ across R156 to ground and C139 39 pF across R123. Verify C0G 1% on C170 and C0G 5% on C139. Verify 22 µF each at C156 and C204. Verify factory C407, U405, R413 180 Ω and R412 330 Ω against the exact population."
            a+=" Verify R165 and R184 each CRM2512-FX-4R70ELF 4.7 Ω in parallel from 3V3_SOURCE to 3V3_DISCHARGE_DRAIN, nominal 2.35 Ω together. Require separate reel, paste, joint and path continuity checks with power off. Verify R128 39 mΩ, R131 and R136 47 mΩ each, C175 22 µF returned through R176 33 mΩ and R175 232 kΩ at U151 pin 8. Verify D802, R808 22 kΩ, R810 7.50 kΩ Panasonic ERA-3VEB7501V 0.1% on its dedicated reflow land, R811 4.53 kΩ TNPW06034K53BEEA C2075111 0.1% 25 ppm/K, R812 100 kΩ PLTU0805U1003LST5 plus R819 10 kΩ W, R813 10 kΩ W returned through R821 14.3 Ω, R817 10 kΩ W, R814 33.2 kΩ RN73H1JTTD3322A05 plus R820 10 kΩ W, R815 10 kΩ W, R816 40.2 kΩ Vishay, R818 22 kΩ, C806 through C809, C811 16 pF C0G 1% GCM1885C1H160FA16J C20042082 from INPUT_MON to GND, C810 470 pF C0G 1% GCM1885C1H471FA16D C3907937 from SD_REF to GND and U802 through U805 against the exact schematic. Verify C810 effective 446.5–493.5 pF at operating bias and SD_REF time constant 3.60–4.25 µs including loading. Check the R414 bleed across C409. Check R177 33 mΩ WSLP0603R0330FEA on 3V3_SERIES. Verify 32.67–33.33 mΩ at 25 °C at the package terminals including error. The only connections are R153.2 to R177.1, with +3V3 starting at R177.2. Reject any bypass or alternate ground tie."
        if test=="I04":
            a=section(a,"Verify separate C206","Record the unpowered",
                      "Check U202 rising and falling reserves without card, BOX or application firmware. Verify U151 case ≤105 °C. ")
            a=a.replace("R159 to 3V3_ENABLE and U153 PG tied to ground","R159 to 3V3_ENABLE and independent discharge")
            a+=" Verify U121 EN at pin 18 against VIN at the pins through ramps and collapse, ≤VIN + 0.30 V. Verify U405 input, enable, output, retained reverse current and empty charging independently of GPS_3V3. Check 470 µF at C162 upstream of the logic regulator. Check SD power defaults low at U801.3, isolate all signal pins and verify no card-side backfeed. "+ENABLE
        if test=="I05":
            a=a.replace("GR86 R2D E9.13 marking and E9.17 inspection identity","E9.20 native board identity and matching approved marking")
            a+=" Reject any reused I04 or I05 token anywhere in retained custody, including failed and interrupted acquisitions. Bind every request to the E9.20 design digest. Independently sign each permitted reacquisition. Permit only an isolated missing or short erased logger read before any claim. Hold any display evidence, nonblank bytes, altered identity, advanced state or missing history even after approval. Recheck every ancestor before both claims and packaging."
        if test=="A01":
            a=a.replace("Scope U153 isolation and R165 decay","Scope isolation and Q152 and parallel R165/R184 decay")
            a=a.replace("C206 settled before release","valid local rails before release")
            a=a.replace("calibrated R158","both R153 nodes and R177.2").replace("Reject renewed charging.","Reject loss of guarded rail validity.")
            a=a.replace("Limit residual charging to 0.5 mA during traffic.",RAIL)
            a=a.replace("at least 25 µF effective on each side of R153","at least 40 µF effective source and 38 µF effective bus beyond R177 including tolerance, aging, bias and temperature. Retain 25 µF per side as an adverse control")
            a=a.replace("Check FB ripple ≥12 mV plus at least 1 mV measurement reserve with low probe loading,",
                "Obtain independent disposition of the former constant-on-time ≥13 mV FB criterion. Measure noise, CFF, loop phase and gain on the peak-current regulator without injecting artificial ripple. Check")
            a=a.replace("4.90–5.10 V at all four","4.9005–5.0995 V at all four")
            a=a.replace("Record both edge rates and active-bank connection.","Record both edge rates and local decoupling.")
            a=a.replace("Reject bulk transfer under 15 ns or full branch load edges under 10 ns.","Reject full branch load edges under 10 ns. Exercise 0.1 and 5 µs edges for 180 and 630 mA steps and releases.")
            a=a.replace("Verify 360–440 kHz and PWM terminal margins", "Verify U121.10 open and U121 PWM within 440–560 kHz. Fit 232 kΩ R175 from RT to ground and verify U151 at 580–1075 kHz in steady operation and PWM terminal margins")
            a=a.replace("both U151 inputs", "all three U151 inputs at pins 1, 2 and 16")
            a+=" Check U804A/B differential error within 5 mV including offset and noise, R814.1 >3.11605 V to ≤3.46 V and SD_REF 3.60–4.25 µs including uncertainty. Require loop phase ≥45° and gain margin ≥6 dB on both rails at all required corners including noise, load, temperature, bias, saturation, ageing, compensation and distribution uncertainty. Retain failed 25/25 and intermediate 40/30 µF controls. Test 16 V ramp and release, a loaded 10 → 5 → 10 V path, 8 V dip, 14 V recording eligibility and zero recurrent limiting, overloads and chatter."
            a+=" Capture simultaneous socket capacitance charging and worst-case media draw at every enable and retry, including cold and hot limits and fastest slew. Retain failed 1, 2.2, 2.4 and 2.50 nF controls. No credit for assumed separation. Require SD_3V3 ≤0.30 V including error before every enable and retry. Verify no I/O backfeed or restart from partial discharge."
            a+=" Verify U121 and U123 operating and absolute limits through ramp, loaded dip, chatter and 100 µs collapse. Require EN−VIN ≤0.30 V. Include local decoupling, GNSS charge, replenishment and all other loads within 930 mA including uncertainty. "+SOCKET+" "+ENABLE
            a+=" Record peak, individual cycle averages and write intervals separately at the actual R128 Kelvin terminals with the signed displacement current. Apply the 10 mA instrument allowance once and require ≤930 mA at every instant after error. Require ≤1.25 A in L121. Preserve the additional 5 mV transient reserve on U151."
            a+=(" Acquire U151.15 EN, U151.14 PG, U151.9 SS, U151.6 VSENSE, PH, BOOT, +3V3, 3V3_SOURCE and U1401.14 together. "
                "Require 580–1075 kHz steady mean, ±1% measured modulation around it and 570–1090 kHz instantaneous limits after applying the measured startup divisor. Permit quarter and half frequency only during ramp and before their VSENSE thresholds. From first switching verify L151 current ≥−0.75 A and <2.90 A with measurement error. "
                "Require ≤0.10 V prebias including uncertainty at R153.1 across each U151.15 EN rise. Separately challenge prebias through 0.30 V without granting operational credit. Test EN leakage ±10 µA, positive hysteresis, rising 1.10–1.40 V and falling 1.00–1.35 V. Test PG with sink ≤0.30 V at 3 mA, ≤0.50 V at 100 µA from 1.50 V VIN and leakage ≤0.30 µA when released. "
                "Verify the SS crossover including 0.90–1.30 V, current 1–3 µA and C153 9.4–10.6 nF with leakage. Confirm the 91/93% and 109/107% nominal fault/recovery transitions separately. "
                "At U151.9 require SS below 40 mV after shutdown before every restart. Check the 60 mV overload behavior separately. "
                "At U154.4 monitor 3V3_ISO_IN against U154.1 and record the 4.25–4.50 V falling trip. With MR high, require U154.2 RUN low within 50 µs after 4.125 V falling. "
                "For U152.7 power-good loss at U154.4 ≥2.5 V require U154.3 MR ≤0.80 V for ≥10 µs. Require MR ≥2.30 V in the valid high state above 4.5 V supply. "
                "Require RUN low ≤0.30 V, including leakage up to 50 µA below 1 V supply with 3V3_VIN retained. Check RUN high ≥3.001 V, only after ≥140 ms stable supply and MR. "
                "At RUN fall require U151.15 EN <0.90 V in <30 µs, target 15 µs. Check source and bus ≤0.30 V by 4.2 ms and no re-excursion. Confirm SD_3V3 ≤0.30 V within 140 ms of socket disable. "
                "Check PH −0.60 to 7 V except transients ≤10 ns within −2 to 10 V. Include ground movement, overshoot, chatter, partial discharge and every restart. "
                "Check U1402 from SENSE and MR qualification through EN release in 12–28 ms, accounting separately for the EN filter. "
                "Keep sensor startup after verified full-rate operation and preserve the original F1 start and full load tests.")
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
        if test=="A04":
            r["step"]=("Interface lab. Test full-speed USB in both orientations at both ends, direct and through "
                       "hubs. Include VBUS removal, host-only operation, all coupons and actual transitions. "
                       "Exercise the fitted MCP2518FD under simultaneous SD, CAN, display, BLE and USB activity.")
            a=a.replace("The 33 Ω option is limited to an engineering sample pending a new ECO.",
                        "Fit only the approved 56 Ω sources R1007–R1010. The historical 33 Ω sample and any "
                        "substitution require a separate engineering change.")
            a=a.replace("for L4 and L6","for L1, L4 and L6").replace("both plated coupon","all plated coupon")
            a=a.replace("Include the USB_DM tee","Include both DP and DM connector forks and protection branches")
            a+=(" Require the [A04 waveform matrix](CAPTURES.md#a04-interface-qualification) with instrument "
                "uncertainty and signed human review. Check both sides of INT, SCK, MOSI, CS and MISO, "
                "3.60 V screen, actual receiver setup, hold and single crossings. No false INT, bus contention "
                "or automatic acceptance. A missing case, negative margin or unresolved limit keeps both lots blocked.")
        if test=="A07":
            a=a.replace("Board rail 4.90–5.10 V","Check P, A, S and T at 4.9005–5.0995 V in regulation. At the pressure interface require board excitation 4.90–5.10 V")
        if test=="A08":
            a+=" "+DISCHARGE+" "+INTERLOCK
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
                    line=DISCHARGE+" "+INTERLOCK+"\n\n### A03 independent reserve\n\n"+OUTAGE
                if line.startswith("Set owner_refs"):
                    line+=" "+IDENTITY
            if path.stem=="ROUTINE" and line.startswith("In the full run, configuration"):
                line=section(line,"JSON object with exactly","Use nonempty",
                    "JSON object with exactly the following keys. "
                    "`lot logger_board backup_part design_sha256 reference_sha factory_qty board_sha owner_refs stack stencil parts date_codes logger_sha display_sha decoder inspection enclosure harness media fixture instruments method load calibration_due`. ")
                line=section(line,"Use SHA-256 of E913","Preserve both",
                    "Copy the native identity strings from [the template](run-template.json), including factory_qty as a decimal string. "+IDENTITY+" ")
            if path.stem=="README":
                line=line.replace("Apply the [E9.12 limits](../../../E912/REVISION.md) to the measured unit.", "Keep the [E9.12 controls](../../../E912/REVISION.md). Apply all stricter requirements in the [E9.20 ATP](ATP.md) to the actual candidate.")
                line=line.replace("Use E9.13 hardware with C407 fitted.","Use only approved E9.20 hardware with factory C407.")
                line=line.replace("E9.13 has no dedicated series footprint here.","Require a separately reviewed land and route.")
                line=line.replace("backup_max_V.", ",".join(TRACE[5:])+".").replace("1800 s respectively","1800.025 s respectively")
                line=line.replace("at or above 2 V.","within 2.05–4.25 V including uncertainty.")
                line=line.replace("time-aligned U202 and U153 captures","time-aligned rail, reset and U202 captures")
                line=line.replace("3V3, R158 differential, C206","both R153 nodes, R177.2, U202 sense and return")
                if line.startswith("* Measure U202.5"):
                    line=line.split("Establish a continuous")[0]+RAIL+" See [capture fields](CAPTURES.md)."
            line=line.replace("Physical tests start when hardware exists. They do not block completion of the design task.",
                              "Physical tests require separate authorization and a qualified fixture.")
            line=line.replace("20 ms enabled before write","110 ms enabled before any access or write")
            line=line.replace("../../../E9/firmware-source/","../../firmware-source/")
            if path.stem=="ROUTINE" and line.startswith("## Functional SD capture"):
                line+="\n\n"+SOCKET
            lines[i]=update(line).replace("E917/","E920/").replace("The held E9.13 build","The E9.20 engineering candidate")
        if path.stem=="CAPTURES":
            lines.extend(("",INTERFACES))
        path.write_text("\n".join(lines)+"\n")

INTERFACES="""## A04 interface qualification

**HOLD.** Supply the original common-clock acquisitions, calibration, instrument configuration, loading correction, uncertainty and trace hashes with `tdr_both_usb` and `scope_spi`. Bind each capture to the unit, candidate and date. List all planned and observed combinations in `interface_review`, including failures and retries. Enter limits, guarded worst values, margins, reviewer and disposition. Any missing corner, absent source, inconclusive bound, false edge, unexplained reset or data corruption blocks review. Firmware and synthetic evidence cannot approve this matrix.

### USB full speed

* At both temperatures and supply extremes, cover both A and B plug orientations and both traffic directions for every supported cable and direct host or hub combination. Include shortest and longest service cables, low-impedance drivers and hot-plug. Repeat with simultaneous CAN, display, SD and BLE. Observe the cable and device ends using a qualified fixture. Keep USB-only (F1 off) as a no-backfeed and no-boot test. F1 must be present for service.
* For each combination retain connector-side and U201-side D− and D+ waveforms across R1203 and R1204, local supplies, grounds, both CC terminations, VBUS, USB_REF and U201.38. Include both connector arms, D1201 stubs, returns, stakes and launches. Preserve the adverse 15 Ω host source case in the line model and challenge the lowest supported source impedance physically. A nominal TDR or enumeration result alone gives no credit for this case.
* Check TX and RX full-speed 12 Mbit/s signaling with the applicable USB-IF full-speed fixture, masks and limits. Record the test specification revision, eye, differential and common-mode levels, crossing count, edge rates, skew, jitter, overshoot, undershoot and minimum margin at each end. Require single crossings without ringing-induced recrossing. At U201 require the entire waveform within local GND−0.30 V to min(3.60 V, VDD+0.30 V) including error. Enforce any tighter endpoint rating. Prove reliable enumerate, read, download, detach and reconnect with no silent corruption. Verify host-only isolation and VBUS thresholds in A04.
* Retain actual plated L1, L4 and L6 cross sections and calibrated TDR traces for all coupons and launches. Guard the 81–99 Ω window with measurement uncertainty. Resolve all transition discontinuities and failed low-impedance controls before qualification.

### MCP2518FD

Capture both ends of every path and both resistor pads with deskewed low-capacitance probes. Refer voltages to the corresponding local grounds and simultaneous VDD. Measure the effect of the fixture. Preserve bit-level records at min/max supply, temperature and traffic, on power and reset edges, during boot, standby, CAN faults, recovery, flash, detach, brownout and repeated transfers. Keep unpowered-side loading and clamp current within actual component limits.

| Path | Source | Series path in signal direction | Receiver |
|---|---|---|---|
| SCK | U201.20 | R1008.1 → .2 | U1001.10 |
| MOSI / SDI | U201.19 | R1007.1 → .2 | U1001.11 |
| CS active low | U201.33 | R1010.1 → .2 | U1001.13 |
| MISO / SDO | U1001.12 | R1009.2 → .1 | U201.21 |
| INT active low | U1001.4 | R1002.1 → .2 | U201.22 |

* Require 56 Ω at R1007–R1010 and the separate 1 kΩ at R1002. Include R1001 and R1003 pull-ups. Capture worst edge polarity and phase, adjacent SCK aggressor activity, alternating and constant patterns, minimum-length transactions and back-to-back full bursts. Require single transitions at both actual input thresholds, no extra clocks, no false or missing INT, no overshoot or undershoot outside GND−0.30 V to min(3.60 V, VDD+0.30 V) and all specified VIH/VIL margins.
* Measure oscillator ≥19.9 MHz and SCK 3.98–4.02 MHz. Require SCK ≤17 MHz and ≤0.85 × oscillator / 2, period ≥59 ns, high and low each ≥20 ns and 10–90% rise and fall each ≤100 ns. At the receiver require SDI setup and hold each ≥5 ns. Measure SDO valid ≤20 ns from launch and positive setup and hold at the actual U201 sampling aperture including flight time, phase, jitter and skew.
* For actual period T, require CS lead ≥0.5T, hold ≥T and high ≥T. Check driver release and no contention through 2T before reselect. Separately verify each programmed lead, trailing and idle wait ≥990 ns. Use worst measured periods and edge errors for every bound. Preserve raw faults and minimum margins, including interleaved reads following writes. A protocol decode cannot replace the pin measurements.
"""

# GR86 E9.19 engineering closure • HOLD

**Do not order either lot.** The [editable board](../../../qualification/E919/cad/GR86_Rev1.kicad_pcb) has 87 opens across 34 nets. R126/EN tolerance, R128 peak demand, installed capacitance and power-loss timing remain engineering issues. The board needs another design decision before final routing.

[Candidate](../../../qualification/E919/README.md) · [Schematic PDF](../../../qualification/E919/checks/E919-HOLD.pdf) · [Changes](../../../qualification/E919/checks/component-delta.csv) · [Evidence](../../../qualification/E919/VERIFICATION.md) · [Independent review](INDEPENDENT.md)

## 1. Actual recorder and startup

The new [logger](../../../qualification/E919/recorder/README.md) latches PG loss and detect opening, invalidates pending generations, gates SDMMC transactions including teardown, and checks completion before crediting sync. Contact qualification covers fresh rail dwell, with independent 150 ms off and 90 ms powered waits. The [13 host cases](../../../qualification/E919/recorder/worker-cases-HOLD.csv) pass. At 630–700 ms the first enable moves to 739 ms. At 640–655 ms the first access moves to 926 ms. At 800–940 ms the next mount starts at 1,071 ms. At 1,600–1,800 ms a fresh session earns sync at boot time 3.148 s. Interrupts through sync and command, a short pulse, chatter, rollover, detect, exhausted retries and a second process over existing files were exercised.

Two [logger builds](../../../qualification/E919/images/README.md) matched. Source ID 82605d1414cad94f, application 870,784 bytes. Both blank targets, expected readbacks and inspection identities are bound. Display bytes are unchanged. **Open for firmware and hardware** — GPIO48 can warn late. Measure warning to last command, masked pulses, in-flight completion, early PG, pin injection, power edges, recovery, data loss, calibration and old files. Test BLE and durable sync independently within five seconds from each applicable F1 event, including uncertainty and retries. Prove timestamped gaps or report unknown intervals if anchors are missing. If notice is insufficient, implement an upstream warning and hardware inhibit before routing.

## 2. Socket current

The old 16 V upper-reference case reached 1.254324 A. No credit was taken for an unproven radio load reduction. Two 4.7 nF C0G capacitors give 9.4 nF nominal. Slow t90 leaves 14.274 ms to first allowed access. All [488 fitted](../../../qualification/E919/buck/recorder-HOLD.csv) and [192 extra cases](../../../qualification/E919/buck/crossed-HOLD.csv) passed the original screens, up to 1.227954 A winding and 923.400 mA transfer. The 14 V write qualified 500 clocks at 500 kHz without limiting.

The [additional R128 probe](../../../qualification/E919/buck/README.md#independent-r128-probe) includes bypass charging. Thirteen of 32 forced service trials exceeded 930 mA, up to 951.994 mA. The tighter X/Y and ≥28 µF P conditions passed 98 checks, up to 924.173 mA. **Power engineering must resolve the discrepancy** with installed impedance and simultaneous current, X, Y and P waveforms. Preserve the forced controls. Verify card ramp, no rebound or injection, ≤0.30 V by 140 ms at the socket and by 4.2 ms on logic.

## 3. Rails and enable

- [3.3 V](../../../qualification/E919/auxiliary/README.md) uses W grade R156, 100 mΩ R153 and 330 pF 1% C170. The 920 selected trials passed. At 40/38/12 µF and 1,000 ppm additional opposing drift per leg, all 108 fitted cases pass with +1.355/+1.358 mV. Selected loop minima are 68.217° and 6.073 dB. The 25/25 µF challenge still fails 6/12 with 3.558 dB gain margin. Cumulative additional humid aging fails 23/36. Require measured minimum differential capacitance, maximum startup charge, 1,350 ppm installed main-leg budget, effective C170 tolerance, controlled demand sequencing and coupon correlation.
- [5 V](../../../qualification/E919/buck/README.md) retains U121, forced PWM and 18 µH L121. All 32 inherited service cases meet the four-node window. P ≥28 µF through 68.64 µF with 32.01–98 mΩ total per arm shows 45.282° and 6.108 dB. Low P plus high ESR reaches 4.436 dB. Verify ≥45° and ≥6 dB on both converters under correlated load, bias, temperature and aging. Preserve fault, fuse duty, saturation, startup, chatter, crank, SW, reverse conduction and 60 °C thermal gates.
- EN uses 1.5 nF C132, 1 nF C141 and 680 kΩ R140. The doubled-capacitance negative challenge improved to about −0.1535 V. **Four of 105 imposed collapse cases exceed VIN + 0.3 V**, reaching +0.305152 V. The fitted R126 remains 2.2 kΩ. The 2 kΩ trial passed 58 targeted cases only. Next run the full EN, startup, inlet, thermal and tolerance set on that alternative and bound actual slew and Q121 charge. Require both absolute limits and recommended operation. No substitution is approved.

## 4. Inspection

All [13 station checks](../../../qualification/E919/inspection/README.md) and 37 negative image cases passed offline. A03 now rejects a continuously powered U405 and a depleted C407 behind a live backup pin. Current, drop, charge and outage continuity are checked. I05 refuses mixed or nonblank display evidence even with a fresh signed reacquisition. Isolated erased logger failures, A → B → C, signed reuse rejection, races, restarts and history checks remain covered.

The 1,600 modeled GNSS corners leave +52.55 mV and only 8.38 µA additional leakage. C409 can still supply +0.187 µA at 25 ms, contrary to the no-positive-current screen. Measure actual decay, consider controlled discharge if required, and verify 300 s charge, uninterrupted 1,800 s retention, hot leakage and reacquisition. Keep the gate. Validate the programmer, independent signing and metrology before attempting any of the [16 blocked physical rows](../../../qualification/E919/bench/first-article/record.csv).

## 5. Fabrication and sourcing

The [native reports](../../../qualification/E919/design/README.md) show zero ERC findings, exclusions, parity errors or other configured DRC violations. Three additional connections, one each at 5V_VIN, 5V_EN and 5V_UV_RELEASE, explain the increase from 84 to 87. Header growth to 1.64 or 1.70 mm creates 32 or 48 clearance pairs. The largest OD affects 40 tracks at 20 pins and seven mask bridges. No temporary growth was retained.

The [unsent feasibility request](../../../qualification/E919/factory/RFQ.md) identifies the six-layer stack, bore and annulus limits, via process, both USB orientations, TDR, fixtures, post-SMT C407, J1201 stakes and dry lands. Obtain signed process limits before finishing routing. Re-extract power, returns, USB and SI, mechanics and thermal performance. Require zero opens and fresh CAM, DFM, stencil and independent review.

The [two-lot ledger](../../../qualification/E919/factory/README.md) assigns 357 SMT and ten through-hole parts per board to JLCPCB. Only U401 PA1616D is owner-installed. Resolve L121 and D122 mapping or accepted Global intake, 41 unmatched balances including those two, 11 additional historical single-lot shortages, F101 and R165 pooled deficits and orderable quantity issues. Refresh all 163 lines for both dates, packaging, losses, MOQ, shelf life, assembly acceptance and landed cost. No commercial signoff.

## 6. Handoff

[Verification commands and logs](../../../qualification/E919/VERIFICATION.md) distinguish historical failures, conditional model screens, current firmware tests and external evidence. The [progress record](PROGRESS.md) preserves the original deadline and publication follow-up. Resume at the R126 and shunt decision, then resolve PG timing and installed limits in parallel with supplier feasibility. Rebind all affected evidence after any change. Human approval, purchasing authority and physical qualification remain separate gates. No supplier contact, transfer of design files to a factory, purchase, flash, bench power, manufacture or merge to main occurred.

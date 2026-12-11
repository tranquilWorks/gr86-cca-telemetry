# E4.24 electrical tests

Both 25-board lots are on hold. The editable E4.24 board uses the direct gate connection. The passive gate and bootstrap changes below are separate engineering trials.

| E4.24 test | Result |
| --- | --- |
| Receiver load, 34–64 mA | All 72 cases passed using every accepted solver step. The lower TP122 reading across both copper constructions was 4.904169 V. [Standard copper](standard-receiver-e424/loads.csv) · [Thinner copper](wider-receiver-e424/loads.csv) |
| Brownout and restart | All 132 cases met the voltage, enable and current-limit duration checks. Four finer repeats passed. All 16 protection cases completed without a hiccup trip. [132 cases](local-e424/averaged.csv) · [Finer repeats](local-e424/fine.csv) · [Protection](hiccup-e424/hiccup.csv) · [32 upstream supply cases](main-e424/main.csv) |
| Regulator stability | There were zero failures across 204,472,320 small-signal profiles. Refining the limiting frequencies gave 45.657° phase margin and 8.971 dB gain margin. These calculations use the stated controller and parasitic model. [Low gain](loop-e424-.87/summary.json) · [Nominal](loop-e424-1/summary.json) · [High gain](loop-e424-1.13/summary.json) · [Refined crossings](loop-fine-e424/refined.json) |

## Switching trials

With the fitted 47 Ω, 1 nF and PMEG4010CEJ-Q, the modeled simultaneous channel current peaked at 1.519 A over 19 locked cycles at 16 V. In the 7.8 V clock-loss trial, TP122 stayed above 4.9766 V and the shortest off-time was 259.6 ns. BST–SW fell to 6.405 V. TI specifies the pulse timing at 7 V. The fitted component replay also reported a gate-pad excursion up to 166 V and 49.73 V reverse across the 40 V diode. The solver, driver model, package parasitics and device clamps must be checked before these waveforms can qualify a layout. [Locked cycles](locked-47-22/cycles.csv) · [Simultaneous channel current](locked-47-22/common.csv) · [Clock loss](clock-loss-calibrated22/waveforms.csv) · [Gate pad and diode stress](thermal-47-22/gate-components.csv) · [Gate lead sweep](gate-leads24/leads.csv) · [TI timing conditions](https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf#page=9)

Modeled Q121/Q122 dissipation including body-diode and internal gate losses was 0.160/0.040 W at 16 V and 0.233/0.122 W at 8 V in the locked runs. The temperature model varies board mesh size and assumed convection. Actual component and enclosure temperatures remain open. [Power](thermal-47-22/device-power.csv) · [Thermal mesh results](thermal-47-22/temperature-rise.csv)

## Bootstrap and auxiliary supply

At 8 V input the 12 nH cold-start model reached −2.057 V and +22.013 V at the controller bootstrap pins. Replaying its terminal current against the original network reproduced the voltage to within 0.000001 V. In that test a 0.6 nH connection gave 1.60–9.93 V. A separate 1 Ω and 22 nF local branch gave 4.44–8.40 V. Each also cleared the original 1.618 ms spike when run in the feedback-connected startup simulation through 1.680 ms. Actual loop inductance, the full startup trajectory and the corrected PCB layout remain open. [Held-current tests](bootstrap-impedance24/options.csv) · [Startup inputs, solver settings and accepted-step samples](bootstrap-replay.zip)

Feeding the auxiliary gate supply from the regulated 5 V rail failed all three low-line clock-loss trials. TP122 fell as low as 4.839 V. A protected-input behavioral supply plus an external bootstrap diode gave 4.950–4.963 V at TP122 and at least 7.691 V across BST–SW over 19 settled cycles at each of three target voltages. The model assumes 75% efficiency and a 65 mA current limit. The internal-diode 8.3 V trial terminated early. The proposed protected-input converter still needs its startup, line range, power-stage sizing and native layout checked. [Regulated-rail source](boost-load24/bias.csv) · [Protected-input source](bias-corner24-internal/bias.csv) · [External bootstrap diode](bias-corner24-schottky/bias.csv) · [Gate and bias simulation inputs](gate-replay.zip) · [TI protected-input candidate](https://www.ti.com/lit/ds/symlink/tps55160-q1.pdf)

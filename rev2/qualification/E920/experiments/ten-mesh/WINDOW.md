# U801 loop resistance and capacitor damping

**Engineering hold.** A practical measured resistance window exists in the 8 µF model. It is too narrow to guarantee across the switch range without knowing the real closed resistance. At higher capacitance a resistor in each storage leg can curb the charging pulse that follows host unloading. Too much resistance makes the socket collapse before the mechanical interruption logic can respond. No tested passive value clears the combined cases. Keep [the previous host comparison](TRANSFER.md), [the issued limits](../../inspection/CARD_SAG.md), the mounted capacitor floors and all physical captures.

## Where the current goes

The [256](window8-HOLD.csv) and [mixed](window17-HOLD.csv) panels preserve the two regulator models and hold times of the [independent test](TRANSFER.md). Endpoint pressure is 101% of the 457.93 mA release in 90 ns with the card still drawing 185.5067 mA. Test the host load rise, 1.25 ms plateau, host-only release and ensuing recovery. Peak feed includes charging. The 27 instantaneous pre-cut samples are separate diagnostics. The 8.00 and 8.16 µF effective-capacitance boundaries, 1.01 amplitude and 90 ns edge are outer controls. Actual instruments must fit uncertainty *inside* the specified bands.

The combined loop includes U801 and the differential path from C801 to the socket including returns. On the mixed board the wiring component is the quadratic form of the extracted resistance matrix against a unit differential C801–J801 excitation with U801 channel resistance set to zero. It reaches 5.196827 mΩ in the hot-pressure profile. The legacy eight-port model lumps the full selected loop resistance into the switch path. A physical four-wire slope measurement must include the package, mounting, feed and return. Use actual transients at C801 and J801 for voltage acceptance.

[The limits table](window-limits-HOLD.csv) groups independent extrema. `full` includes preparations that miss capacitance floors. `floor` requires the direct banks and `rated` also omits the 4.55 V control. `fine` combines [256 refinements](edge8-HOLD.csv) and [mixed refinements](edge17-HOLD.csv) by plate at 8.16 µF with V11920, V11960 and V11965. These cover both reference signs and phase choices for the selected slow regulator corners. The table gives **tested points** only. The end points below summarize the sampled range, with the same end points after excluding 4.55 V.

| Model | Below 244 mA and 50 mV | Also below 50 mV at peak × 206.5 mΩ | Direct with 1 mA and 2 mV spare | All, charging 1 mA against both current checks |
|---|---:|---:|---:|---:|
| 256 | 170–206.5 mΩ | 196–206.5 mΩ | 185–198 mΩ | none |
| Mixed | 130–210 mΩ | 150–210 mΩ | 130–202 mΩ | 150–202 mΩ |

* At 198 mΩ the 256 direct voltage spare is 2.0923 mV. The historic check leaves 36.2 µV or only 0.1751 mA of current error. At 170 mΩ the mixed spares are 4.8075 mA and 9.7064 mV, or 2.9383 mA after also enforcing the historic calculation. At 110 mΩ even the mixed direct check exceeds 244 mA by 1.0632 mA. At 210 mΩ it has just 0.583 mV left.
* Holding an assembly near 170 mΩ may help this one fixture. To cover 90 and 160 mΩ channels by adding the *same* series resistor at fixed wiring would require at least 70 mΩ of supported width. The mixed 150–202 mΩ window has only 52 mΩ before drift or spread. The [part table](https://www.ti.com/lit/ds/symlink/tps22917.pdf#page=6) gives discrete typical and maximum points. Neither 90 mΩ nor any tested lower edge is a guaranteed minimum. Keep 200 mΩ as a separate channel challenge. No permission to bin or to add series resistance is implied.
* At 4.70 V on the floor profiles, the smallest 12 / 34.788 µF peaks in the 110–210 mΩ sweep are 255.860 / 305.511 mA on 256 and 251.254 / 299.916 mA on the mixed board. The required 8.00–8.16 µF fixture does not establish these service conditions. Retain the 50 mV comparisons here as engineering controls and the original [larger-bank simultaneous steps](../../interlock/native_tracking.py) separately.

## Keep the resistors off the load path

First change just the ESR of all switched storage in [eight ports](damp8-HOLD.csv) and [seventeen ports](damp17-HOLD.csv). Increasing C801 alone from 2.751 to 15.6 µF effective at a 170 mΩ loop reduces the mixed 12.625 µF peak from 256.774 to 246.423 mA. At 34.788 µF it still reaches 294.738 mA. Resistance on all switched storage is an optimistic topology test.

[The expanded solver](aperture.py) keeps the earlier 17×17 submatrices and adds a directly loaded port at J801.4/J801.6 with positive-definite energy matrices. Only C803 and C817 acquire added series resistance. They share the storage remainder equally. The undamped fraction stays at the socket, with 2 mΩ / 0.25 nH residual and a 120 mΩ / 5 nH sensitivity. These are hypotheses for the partition, especially for distributed bypasses. 0.312 µF represents two upper 0.156 µF bypasses, 3.432 µF adds 3.12 µF and 3.588 µF additionally treats the remaining 0.156 µF as direct for pressure. C806 is normally diode-fed. The total includes all of the charge in each test. Each resistor is **twice** the equivalent resistance shown here.

[Initial ladder](bypass18-HOLD.csv) and [upper refinement](window-higher-HOLD.csv) use V11960 at 4.70 V, 570 kHz, 8.16 µH and the 53.61784 / 42.74028 µF direct bank. The channel values exclude wiring. The 90 mΩ current and 200 mΩ voltage are independent cases. The endpoint numbers bound the displayed discrete hypotheses only.

| Total / direct µF | Equivalent Ω | Peak at 90 mΩ, mA | Maximum absolute difference at 200 mΩ, mV |
|---|---:|---:|---:|
| 8.16 / 0.312 | 0.33 | 228.962 | 46.069 |
| 15.745 / 3.155 | 0.64 | 240.753 | 48.316 |
| 34.788 / 3.588 | 0.82 | 247.223 | 49.501 |
| 34.788 / 3.588 | 0.91 | 243.992 | 48.944 |
| 34.788 / 3.588 | 1.00 | 241.155 | 48.446 |
| 34.788 / 3.588 | 1.20 | 235.874 | 47.513 |

The 0.91 Ω equivalent has almost no current-error allowance and misses the old 206.5 mΩ calculation by 0.384 mV. The 1.00 Ω value leaves only 0.2015 mV in that control at 90 mΩ. The separate 2.5 ns versus 5 ns replay at 1.00 Ω checks numerical step sensitivity. Simultaneously maximizing the direct banks lowers this case to 222.755 mA at 90 mΩ. Different temperatures and histories may be needed for maximum switched and minimum direct storage to coexist.

[Linked temperature tests](window-linked-HOLD.csv) reuse the −40, 25 and 125 °C nominal or high-tolerance 100 kHz manufacturer profiles, 80% C801 control and switch assumptions in [the earlier study](TRANSFER.md). Each includes the actual two-part estimate, then an extra 3.12 µF assigned to the direct port. Test the slow 4.70 V profile, two channel values per temperature and full 101% release. Of twelve cases at each equivalent resistance, 0 / 7 / 12 / 12 / 12 meet the two direct checks and prior current calculation at 0 / 0.33 / 0.47 / 0.68 / 1.00 Ω. The worst 0.47 Ω case reaches 241.727 mA. This is a possible line of investigation only if measured joint limits narrow the much larger independent extremes.

## What breaks at opening

[Original opening ladder](window-veto-HOLD.csv), [midpoint and upper cases](window-extra-HOLD.csv), [opposing cases](window-opposed-HOLD.csv) and [timing comparisons](window-timing-HOLD.csv) retain the 40.7 kΩ R816, signed comparator threshold and return alternatives of the [routed opening model](README.md). The same controller trace drives the host and reference. Each prehistory has 29 signed offsets, 3 taper widths, 5 arm histories, 2 filter poles, 3 return assumptions and 5 isolated demands. Switch current goes to zero before changing the sink over 100 ns to 88, 183.67, 244, 245.7 or 248 mA. The interior 245.7 mA case exercises the 244 mA ±1% load at high C. The last two are post-opening values only.

Measure timing from the first falling −5 mV comparator crossing. The 300 mV mismatch is independent of the delay requirement. `latest_298_ns` is time until the 298 mV guard with 1 mV per rail opposed. `allow500_ns`, `allow1000_ns` and `allow2000_ns` give the interval continuously past the specified additional differential overdrive in µV before 298 mV, **less 20 ns** for timing. A negative interval leaves no supported response at that error. Isolation must still include comparator, veto, contact and actual transfer times in ≤800 ns with uncertainty. The local slope is the socket secant over ±100 ns at trigger. The first 200 ns following the sink ramp is a separate diagnostic. A local secant does not prove a minimum continuous slope or the measured timing origin.

| 8.08 µF total, 248 mA after opening | Direct µF | Channel mΩ | Local mV/µs | Time to 298 mV, ns | Time with extra 1 mV and 20 ns debit, ns | 300 mV spare at 800 ns, mV |
|---|---:|---:|---:|---:|---:|---:|
| 0.33 Ω | 0.312 | 160 | 30.69–30.70 | 918.27 | 765.07 | +6.663 |
| 0.33 Ω | 3.432 | 200 | 30.71–30.79 | 904.88 | 752.49 | +6.039 |
| 0.47 Ω | 0.312 | 160 | 30.69–30.70 | 932.51 | 779.28 | +7.436 |
| 0.47 Ω | 3.432 | 200 | 30.92–31.55 | 898.04 | 747.35 | +5.757 |
| 0.68 Ω | 0.312 | 160 | 31.11–42.40 | 919.89 | 799.73 | +7.336 |
| 0.68 Ω | 3.432 | 200 | 32.29–34.48 | 851.05 | 707.80 | +4.040 |
| 1.00 Ω | 0.312 | 90 | 84.16–132.04 | 129.42 | 83.14 | −43.392 |
| 1.00 Ω | 0.312 | 200 | 110.85–168.44 | 4.46 | −20.00 | −61.787 |
| 1.00 Ω | 3.432 | 200 | 36.45–40.51 | 751.54 | 623.39 | −0.142 |

At 0.47 Ω the linked service sweeps above are encouraging, but the 3.432 µF direct case here already has a 31.55 mV/µs envelope and just 7.86 µF minimum inferred at the 248 mA trigger. Even the 244 mA target at 3.432 µF direct gives a minimum 7.873 µF. The corresponding smaller direct bypass holds all five inferred amounts between 8.078 and 8.082 µF. This dependence on where the storage sits rules out choosing by nominal total alone.

At 0.33 Ω with 0.312 µF direct and 160 mΩ channel, the 88 / 244 / 248 mA slopes give 8.079–8.081 µF inferred from current divided by the local slope. The slow case has 27.816 mV mismatch headroom. Even so the fast case starts at 134–198 mV/µs. At 1.00 Ω and 200 mΩ the same smaller direct bypass supports the 88 mA case at about 10.89 mV/µs, while the 244 mA case already misses by 57.857 mV. The 248 mA case implies just 1.47–2.24 µF at the marker. Even perfect timing cannot restore the specified 30–31 mV/µs in those examples. Faster veto only treats the delay part and has no effect on the earlier feed peak.

[Frequency sensitivity](window-bypass-HOLD.csv) also keeps displacement current separate from total charge. Ignoring ESL and intrinsic ESR, quadrature current gives an apparent parallel capacitance of `Cdirect + Cbulk / (1 + (2π f R Cbulk)²)`. At 12.625 µF total with only 0.03468 µF direct, 0.33 Ω equivalent gives 1.646 µF at 100 kHz. If 12 µF were required by that measurement, the added resistance could be at most 28.88 mΩ even before intrinsic losses in this RC comparison. Verify fitted impedance versus frequency and the real transient response. This diagnostic does not redefine the 12 µF storage criterion.

## Discharge with resistance limited to two legs

The [distributed upper bounds](window-release-HOLD.csv) retain the [discharge hypotheses](BLEED.md), one possible opening, 295 µs handoff, 1.4905 mA leakage, C812 at 200 mΩ branch allowance, and the higher 54.632 µF case. Let `t` be the previous trace bound in µs, `r` the equivalent added resistance in Ω and `a` the maximum card driving-point resistance before adding the two resistors. In the weighted energy matrix each added diagonal term is at most `D = 2r × 15.6`. The simple spectral sum gives `t + D`. A tighter check retains the location of those terms.

For the original positive-definite matrix with diagonal bounds `wᵢ`, each entry has magnitude at most `√(wᵢwⱼ)`. Bound its quadratic form using the absolute state and the rank-one matrix from `√w`. Add `D` only on the two storage diagonals. The two assigned weights sum to at most `s = 31.2a`, leaving `t − s` for the remainder under the full capacitor limits. The resulting eigenvalue bound is

    (t + D + √((t − D)² + 4sD)) / 2

This is the larger eigenvalue of the two-group reduction. The same bound holds after orthogonal projection at opening. Retain the signed leakage term independently. `common` puts leakage outside the added resistors and `all` charges it at the worst possible terminal even if that means going through an entire resistor.

At 34.788 µF with 1.00 Ω equivalent and all leakage opposed, the original additive pressure gives 107.036 mV by 4.2 ms. The localized bound gives 99.602 mV, rising to 101.504 mV with 20 mΩ additional common loss. Using the extracted foil values plus 10%, retaining C812 separately and adding the same 20 mΩ gives 95.526 mV. A blank resistance ceiling means the undamped comparison already exceeded the 100 mV target. These upper bounds do not establish physical turn-off, dielectric recovery, changing capacitance, post-cut replenishment or the isolated card voltage.

Keep any added parts out of the issued design. A hardware study would need to verify mounting parasitics, both tolerance signs, asymmetric or missing legs, package pulse capability, actual turn-on current, outlet voltage and impedance, ADC and connector grounds, loop stability, opposite-direction opening and the entire fault charge. Preserve the direct-current, pre-opening, isolation, socket and shunt guards with instrument uncertainty. No resistor or threshold change is authorized here.

## Readback

From E920 run `python3 -B experiments/ten-mesh/window.py`. The [receipt](window-record-HOLD.csv) binds the preceding copper, transfer and discharge records. Use `"$CAM" -B experiments/ten-mesh/window.py --full --jobs 2` for fresh numerical traces, with the same interpreter and compiler as [the main replay](README.md). The raw model runs are reconstructed on demand. No fixture or hardware operation is performed.


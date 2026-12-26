# Engineering trials · E9.20

**Hold both lots.** Open the [issued design](../README.md) for the matched schematic, board, software, factory and inspection records. Trials in this directory test possible changes and challenge the fitted design. A replay succeeds when it reproduces the data, including failed electrical cases. Never treat the trial circuits, catalogue candidates or dummy captures as release inputs.

## Which decision each trial informs

| Decision | Evidence and next action |
|---|---|
| Stop the SD clock | [Clock cutoff](CLOCK.md), [passive split](split/README.md), [physical edge evidence](edges/README.md) and [overlap inspection](OVERLAP.md). Retain the loaded cutoff and partial-power tests. Prove the last receiver transition and subsequent file recovery on actual media. |
| Supply the card, logic and GNSS | Compare [installed bias](BIAS.md), [bank options](banks/README.md), [upper and lower charge limits](TEN.md) and [mixed and paired CAD](TRIALS.md), [17-terminal study](ten-mesh/README.md), [discharge](ten-mesh/BLEED.md), [resistance and damping](ten-mesh/WINDOW.md) and [independent host release](ten-mesh/TRANSFER.md). The reduced cold storage in a nominal vendor model and the opposing startup charge are both material. |
| Block reverse transfer | The [active switch study](reverse/README.md) includes the interval before shutdown as well as reverse lockout. Measure X, Y, SNS, EN, current at both switches and the card at the same time. Prove the behavior on rejoin and with a partially charged output. |
| Restart during a write | [PG overlap](rebound/README.md), [bulk storage](reservoir/README.md), [joint input and charge alternatives](rearm/README.md), [R415 life and load](feed/README.md) and [paired charger](PAIRED.md) and [actual alternate path replay](paired-rearm/README.md). Measure the actual dose at U405, starting C409 voltage and sudden load at R128. Do not delay the veto. |
| Recover the sensor supply | [Independent controller replay](sensor/README.md), [local passives](soft/README.md), [current at the five-volt shunt](pulse/README.md), [separate buck](direct/README.md), [other supply choices](HYBRID.md). The 480 mA internal limit and 930 mA physical shunt limit both apply. |
| Inspect calibration | [Instrument and switch budget](CALIBRATION.md), [applied network](../oil_study/README.md), [meter alternatives](meter-HOLD.csv) and [thermal errors](temperature-HOLD.csv). Require simultaneous measurements, uncertainty through channel changes and independent readback after reboot. |
| Preserve supply and cost | [Inductor](coil/README.md), [1 kΩ](cost/README.md), [10 kΩ](cost/TEN.md), [added automotive 1210](ten-source/README.md) and [D101 packing and two-lot cost](cost/practical/README.md), [exact fitted intake](../factory/INTAKE.md). Obtain dated JLCPCB allocations, confirmed manufacturing scope and a landed total for each lot. |

## Issue 257 decisions

The fitted project, controller code and accepted limits are unchanged from engineering issue 256. The following alternatives have no on-board or order status.

* [U152 early disconnect](uv/README.md) includes two native KiCad layouts, two rejected copper joins and a reverse-blocking switch evaluation. [Restart](rejoin/README.md) and [short release commands](advance/README.md) explain why an apparently clean restart still allows backfeed.
* [Four capacitor distributions](KEMET.md) separate storage before shutdown from recharge after a load transition. The [mounted socket test](d-window/README.md) and [transient shunt](ballast/README.md) retain all adverse controls.
* [Sensor regulator and precision stage](cascade/README.md) compares three independent power paths, their inlet current, sequencing and additional factory burden. No option clears all assumed corners.

## Four earlier comparisons

The [authoring harness](overlay.py) restores a pinned issue 254 geometry from the [native control](../design/controls/254.json.xz) and archived deltas. It creates a separate disposable project for each change. The label `issued` in these particular step tables refers to that control. The label `candidate` is the actual issue 256 comparator. [Audit the geometry](audit.py) before comparing the circuit responses. No generation writes over a parent drawing.

* [Oil](oil.py) and [film](film.py) test the precision divider and packaging alternatives. Compare [the first return mesh](oil-return-HOLD.csv) with [the second](film-return-HOLD.csv) at four pitches. Read the [issue 256 station study](../checks/oil-station-HOLD.json) for the equipment decision on the actual board.
* [Launch](launch.py) and [bank](bank.py) use lifted discharge and a 400 nF feedforward trial, with two and four capacitors respectively. Compare the [step summary](response-HOLD.csv) and the [outlet return study](outlet-HOLD.csv). All 64 outlet steps for each design clear the voltage screen within the assumed control law. Minimum spare is +0.342 mV on 254, +1.213 and +1.178 mV on the two trials and +1.247 mV on 256. The additional opposing-return pressure on 256 leaves only +0.043 mV. Seven offset, four bandwidth and two damping cases fail on 256. Half of the first 64 require negative drive. Measure the actual sink behavior. These reduced-order steps cannot qualify the first switching pulse.
* [Native replay](verify.py) repeats ERC, DRC, parity, connectivity on 324 oil nets and 325 launch nets, aperture and extraction checks and solves 37 conductor grids across the control, trials and 256. The [three later alternatives](TRIALS.md) start directly from issue 256 and use separate names and digests.

## Repeat from E920

Use the [toolchain and full test procedure](../VERIFICATION.md) with assertions, pinned libraries, single-threaded numerical backends and external temporary storage. Supply the [TI transient](sensor/README.md), [RF data](CLOCK.md) and [Taiyo Yuden models](TEN.md) for the full path. Quick mode checks retained controls without fetching any model.

```sh
python3 -B experiments/verify.py
for part in static native steps sensor mixed recharge socket clamp launch window reverse rejoin kemet interlock ballast cascade
do
    python3 -B experiments/verify.py --full --part "$part" --jobs 3 || exit 1
done
```

Use an empty **parent** directory and pass a different, absent path to `--scratch` for the native, mixed, kemet and interlock invocations to retain the generated CAD. The default temporary directories are removed on exit. Commissioning requires separate authorization. All [16 dispositions](../bench/first-article/record.csv) remain blocked.

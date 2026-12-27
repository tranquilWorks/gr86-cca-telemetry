# E9.22 shutdown

U122 qualifies the feed before U121 starts. It now also forces U152's manual reset low through D151 and R158. This cuts the processor and SD permit while charge remains in the intermediate capacitors. The second supervisor still checks the intermediate supply independently. A PG-only dip with valid logic and enable need not reset the processor. U202 adds its own reset delay. Verify that a single dip never produces multiple boots.

## Why change it

Waiting for intermediate capacitance to discharge through a light load left 3.46 V at 4.2 ms in the modeled cut. Even with early shutdown, the old 1 kΩ bleed let simulated pull-ups lift the disabled logic above 100 mV during a possible early restart. R154 now shares the 330 Ω stock item used at R809. R165 uses [RESI MFCR2512F3R30Q9R](https://datasheet.lcsc.com/datasheet/pdf/3e99c49a53daf7c2680277f73ace144b.pdf?productCode=C42415571), 3.30 Ω, 1%, 50 ppm/K, standard 2 W. The 4.90 mm gap, 8.10 mm span and 3.40 mm width follow the manufacturer's land table. A 3.46 V dump into the −8% stress value starts below 3.95 W. Stored energy on 217 µF is ≤1.30 mJ. The 5× rated, 5 s overload test supports a short pulse. Verify temperature and repetition. A stalled discharge FET during operation is a fault.

- [TPS37](https://www.ti.com/lit/ds/symlink/tps37.pdf) open drain ≤300 mV at 5 mA. At a 38.9 V local clamp and 5.25 V on MR the pull-up and R158 together add ≤4.31 mA including the initial C159 dump. The [BAV170](https://assets.nexperia.com/documents/data-sheet/BAV170.pdf) has common cathode pin 3. Pins 1 and 2 share MR. Use 950 mV total forward drop at light current as a cold sensitivity, against 900 mV at 1 mA, 25 °C. The [TPS3808E-Q1](https://www.ti.com/lit/ds/symlink/tps3808e-q1.pdf) uses a typical 90 kΩ internal pull-up. At half that value, 145 pF including parasitics and +3.5% R158, the 4.90 V case reaches 1.426 V against a 1.470 V low guarantee. Calculated assertion including the MR path takes ≤1.88 µs. Confirm actual low and deassertion through partial bias and switching. Neither the cold forward characteristic nor pull-up range is guaranteed by this calculation.
- [Coupled loss](loss.cpp) varies logic, GPS and sensor loads, initial voltage, installed charge and discharge. `early=0` models the earlier power path without D151, `1` the pilot, `2` an internal U121 interruption with its input still powered. `clamp=0` includes the 20 Ω active discharge above 2.2 V. Cases 1 and 2 take no such credit and include a conducting socket or early isolation. Includes a 295 µs gate allowance, 4.02 Ω upper dump path, 22 µs input detector and 7 µs MR path. Time from F1 loss assumes zero subsequent harness energy. The 168 pilot cases reach 300 mV in ≤3.817 ms with ≤192 mV remaining at 4.2 ms. Modeled gate supply is ≥4.361 V while logic exceeds 300 mV. The 20 mA idle challenge is below normal recording load. Input charge, conversion loss and minimum demand matter. No timing guarantee at zero load. A local regulator interruption with valid input can still run from stored charge for several ms before inhibition. Check the two time origins separately.
- [Independent ngspice cuts](coast.py) keep the shunt active only from 295 µs to 4.2 ms after veto. The [first 18 rows](coast29.csv) include 68–178 µF logic, 39 µF socket, 13/10 µA injection and branch coupling up to a stuck channel. Maxima through 560 ms are 88.56 mV on logic after 4.2 ms, 13.08 mV after 150 ms and 3.63 mV at the socket after 140 ms. Abnormal controls include a driven line, 59 µF socket bank, sustained 500 µA backfeed, missing bleeder and 1 ms shunt. The last three violate at least one voltage or restart test. Monitor for these conditions. Measure isolation, residual voltage through re-entry, card busy behavior and recovery with real parts.

Reproduce outside the source tree. Set `NGSPICE` to the simulator path and `src` to this directory.

```sh
python3 "$src/start.py"
g++ -O3 -fopenmp -std=c++17 "$src/loss.cpp" -o loss
./loss > loss.csv
./loss .02 > refined.csv
python3 "$src/coast.py" > coast.csv
```

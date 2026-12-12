# BASE-2 reproduction and BASE-3 design iterations

| Circuit tested | Observation | Engineering decision |
| --- | --- | --- |
| Released BASE-2 | 27 of 55 marginal dips restarted repeatedly, 21 regulated, and seven shut down. The crossed load release reached 5.100075 V. At 115,200 baud an 8 MiB read requires at least 728.18 seconds, exceeding the 300-second station deadline. | Withdraw the ordering recommendation and reproduce each result. |
| Separate undervoltage detector with 100 µF at C128, earlier 10 µH converter | The cutoff trials improved. The wider operating replay found 305 failures among 13,632 expected-pass cases. | Reject this population and retain its evidence. |
| Detector without revised upstream protection | Load removal allowed the input path to recover and turn on again during a held source dip. | Coordinate the LTC4367 thresholds with the downstream detector, increase C103 to 10 µF, and add controlled capacitive feedback at U123. |
| 15 µH / 30.1 kΩ regulator, 47 µF C128 and 390 µF C131 | The 55 independent cutoff stimuli passed at three comparator corners and all 132 crossed unloads passed. The wider branch screen reached 5.102118 V and 4.899771 V. Some low-input plateaus had less than the required 12 mV CCM feedback ripple. | Keep the full pulse, ripple and rail screens. Evaluate how to divide energy storage between the ceramic output bank and the damped polymer branch. |
| Two 100 µF output ceramics with the original 390 µF polymer and a higher falling threshold | A cold 8 V case with slow startup and the maximum capacitor corner reached only 4.695 V in the acceptance interval. The source model also showed extra transitions with the shorter sense filter. | Reject that combination. Check the startup interval and protected-feed dwell in every subsequent candidate. |

Archive hashes identify each population. The physical traveler records the PCB hash and the exact material used on the serialized article. Direct J201 timing, current while recording to SD, and lot allocations require that article or a supplier commitment. [Independent feedback](https://github.com/tranquilWorks/gr86-cca-telemetry/tree/7c9f632395ac3f46636656c110ebf322f51f4055) · [Original BASE-2 evidence](../base-2/README.md)


The subsequent 330 µF polymer trial used 10 µF at C121 and C122, 2.2 µF at C129, and 5.23 kΩ at R124. The nominal source cases settled, but 11 of the 119 local battery-boundary cases switched more than once during the dip. The 7.15 V, 0.99 A ripple screen also missed its 12 mV requirement.

The present PCB uses 10 µF at C121, C122 and C129, and 5.36 kΩ at R124. The 118 local source-boundary cases, 48 source-tolerance cases, and all 86 tests in the low-line sweep passed. Earlier capacitor and hysteresis combinations remain engineering history. The main README and its verification index give the full results for this PCB. [Current evidence](README.md)

The original and exploratory spreadsheets below are retained for comparison. Each reports the circuit named in its row or engineering entry. Use the current verification ZIP and its PCB identity for sign-off. [Original 55 cases](original-cutoff.csv) · [Early supervisor trial](supervisor-trial.zip) · [Trial cutoff results](proposed-cutoff.csv) · [Output capacitor exploration](unload-exploration.csv)

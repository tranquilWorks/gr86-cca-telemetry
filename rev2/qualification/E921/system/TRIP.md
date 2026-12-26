# E9.21 service and trip recovery · HOLD

Use the [E9.21 tools](../firmware-source/firmware/rev1/tools) with [this decoder](../desktop/reconstruct.py). Preserve the original card image read-only, including incomplete files. Keep each card separate. Start each export in a new directory. Raw JSON contains provisional observations. Use the reviewed `timeline.jsonl`, its accompanying manifest and the [timestamp procedure](../operator/SEQUENCE.md#timestamped-recovery) for interpretation. Never treat a reconstructed prefix as evidence of the length of the lost tail.

~~~sh
# From E921, offline with a read-only copy of a card. Choose an actual family.
fw=firmware-source/firmware/rev1
python3 -B "$fw/tools/read_session.py" --family "$CARD/$FAMILY.GR1" --timing --recover "$NEW_PREFIX"
python3 -B desktop/reconstruct.py "$CARD" "$NEW_EXPORT"
~~~

The first command checks a family in order and writes the verified prefix. Correct the path if a capture has lowercase names. Exit 1 indicates a short or invalid stream. A sequence jump remains visible in stderr and the timing report even when every stored byte checks. The second command flags disputed fixes, missing segments and clock ambiguity. Preserve its output even on exit 1. Never supply a guessed PPS edge bound. A pending last fix supplies neither coordinates nor a UTC anchor. Trip linkage needs the recorded unit, boot and verified family order, the original captures, independent timing and approval.

## Findings corrected

- The E920 stream reader credited a complete 32-byte GT2 even if power failed before either of its two companion writes. A real worker stream cut at byte 448 used to return success. The E921 reader stops at 416 and returns failure. Group membership requires contiguous sequence including wrap, timestamp, epoch, validity, kind and chained CRC. No provisional row is delivered until all three records validate. The raw standalone decoder keeps its record-by-record role. Historical GH1 and GT1 have separate semantics.
- The earlier cadence report could show one valid fix after a matching void at 150 ms. The report now removes late voids and matched no-fix GGA observations within the receiver history, withholds the count on conflicting disposition evidence and makes withdrawals visible. The desktop export re-evaluates the entire observation set and blanks disputed positions and velocities. The cadence count alone cannot establish position, alignment or UTC quality.
- A USB retrieval previously allowed a correct GR1 under the wrong family or segment name until the final join. Check both before promotion and keep any suspect bytes in `.partial`. Verify the chain across files too. Never rename a partial into the family. Retry to an empty directory and compare hashes and bytes against the original.
- The earlier synthetic stop test rolls at record 52, in the middle of a GT2 group. This cannot be a clean segment boundary with the current writer. [Candidate replay](desktop.py) retains the exact split as a rejection on both boots, with and without qualified PPS timing. It runs the full original positive controls one record later. Legacy data should retain its original decoder and provenance.

## Independent tests

Run with assertions, private scratch and the pinned host compiler from [verification](../../E920/VERIFICATION.md).

~~~sh
bash firmware-source/firmware/rev1/check.sh
python3 -B system/trip.py
python3 -B system/desktop.py
python3 -B auxiliary/hold.py
python3 -B tools/gap_test.py
~~~

[Trip stimulus](trip.cpp) drives the production TWAI lifecycle, CAN capture before filtering, decoder, recorder worker, telemetry codec, service file request, wired endpoint and BOX heartbeat. [Independent checks](trip.py) parse actual file bytes, sequence, source, mount reason, identifier flags, injected source counters, motion of the RPM field, pulses, CRC and navigation record groups separately from the recovery tool. [Recovery challenge](recovery_test.py) covers 115 adverse cases including 95 cuts, stale USB replies, wrong file identities, CRC-valid substitutions, confirmation and later withdrawal, GGA at 500 ms versus 500.001 ms, and real CLI export. [Results](trip-HOLD.csv) include the SHA-256 of the host files in ascending family order.

- The same 20 s standalone and phone stimuli produced identical 143,360-byte sessions while forwarding 0 versus 2,000 RPM frames. The 4,400 s run crossed 32-bit microseconds with 1,025,886 raw records including 615,883 CAN1 frames, 219,957 flex edges and 43,992 provisional fixes. It deliberately switches subscriptions and increments loss diagnostics. A pre-existing file survived and remained retrievable.
- The joined fault drops PG at 5,993 ms for 114 ms, raises bus-off and later fails a driver status read. CAN acquisition is invalidated while down. Four queued frames are discarded across two stops. The files contain 34 fewer records between adjacent session sequences. The logger separately identifies 30 offline, four abandoned and 48 written without a confirmed sync. All 82 reach the BOX warning. This particular filesystem retained the 48. That behavior is **not guaranteed** on a card. The warning includes all at-risk records. Time in the unobserved interval remains unknown.
- First CAN occurs 10 ms from the harness origin, 510 ms on a failed initial install or start. Boot time there is fixed at 200 ms. First telemetry sync occurs at 1.96 s boot time, remount at 7.50 s after restoration at 6.307 s on that same clock. A sync of headers alone receives no credit. The producer stops abruptly with records still in flight.
- No hardware or service timing claim. This test emulates RTOS scheduling, media, sampled bus input, phone filtering, clocks and peripheral behavior. It does not exercise the entire sketch loop, actual RF, simultaneous CPU load, display pixels, SD power, vehicle passivity or persistent flash behavior. Require the calibrated oil, SD, phone and optical tests separately and the combined [first-article captures](../bench/first-article/CAPTURES.md). Prove CAN1 ≤2 s, oil ≤3 s, BLE and first durable telemetry **separately** ≤5 s from each applicable F1 edge.

## Backup circuit

[Independent recomputation](../auxiliary/hold.py) checks native connections, the 1,620 historical charge cases and [18 new ngspice cases](../auxiliary/retention-HOLD.csv) with R414, C406, C409 and separate EDLC, board and receiver burdens. The lower bound charges through 189 Ω plus 0.80 Ω ESR and pessimistically debits every current through both. In reciprocal capacitance the result is concave, so the minimum falls at one of the two endpoints. Use constant effective C of 0.2961–0.7943 F, 150 µA pack, 10 µA other and 45 µA receiver, 340.89 Ω pin path and at least 3.42 V for the final 298 of 300 s. The 3.78 V source ceiling leaves 470 mV below the pin guard during this passive model.

At 1,800.025 s the lower pin bound is 2.102534 V. The 52.534 mV spare could absorb **either** 8.380 µA more leakage **or** receiver draw rising to 52.948 µA. These sensitivities grant no increase to either allowance. Minimum effective C is 0.283343 F and minimum enabled duration is 218.421 s with all other parameters held. Keep the full 300 s requirement. A 60 s recharge between consecutive long outages fails. Record reacquisition and restore uncertainty after repeated cranking.

The [Eaton PHV table](https://www.eaton.com/content/dam/eaton/products/electronic-components/resources/data-sheet/eaton-phv-supercapacitors-cylindrical-pack-data-sheet.pdf#page=2) gives nominal 13 µA after 100 hours at 5 V and 20 °C. The [PA1616D table](https://cdn-shop.adafruit.com/product-files/5186/5186_PA1616D_Datasheet.pdf#page=13) gives typical 18 µA at 3 V. Neither establishes a maximum at short charge, hot service or end of life. Retain the [isolation and charger limitations](../../E920/auxiliary/README.md#gnss-isolation-and-retention) and all A03 charge, reverse, off-time, temperature and current guards. Confirm pin voltage, cold and hot fixes, 10 Hz solution cadence and measured PPS association physically. Factory C407 and sole owner U401 remain required.

# E922 · Two OV clamps and a fused H2 harness

Implement this small change on `design/asc-r2d-e922-pilot`. Start from the current tip containing this brief. Compare to [58abc56](https://github.com/tranquilWorks/gr86-cca-telemetry/tree/58abc56948a541841cee0039339cccfb83fbb3a3/rev2/qualification/E922). Edit `rev2/qualification/E922` in place. Keep that commit as the immutable control. This replaces the overnight design and quote queues. Follow AGENTS.md.

**Finish with routed KiCad, verified outputs and a short result.** Preserve the existing instrument, cost priorities, interfaces and firmware. Keep the PA1616D as the sole owner fit. No new architecture, feature changes, sourcing campaign or full audit. No hardware operation, supplier upload, purchase or release. Old quote inputs no longer apply after the change.

## Implement

- Add one factory-fitted low-leakage Zener per [LTC4367](https://www.analog.com/media/en/technical-documentation/data-sheets/ltc4367.pdf#page=7) OV input. Cathode to U101.3 `INPUT_OV` or U1103.3 `DISPLAY_CTRL_OV`, anode to the respective local pin 4 GND. Route close to each IC. Use Input_Protection and Display_Cutoff, verify physical pad numbers and polarity. Leave D104/D1114 gate clamps and D105 intact.
- Prefer one stocked JLC MPN for both. Check the actual V–I curve at divider current, hot leakage at ~0.5 V, capacitance, tolerance and temperature. Keep the OV pins below 5 V with margin. A nominal Zener voltage measured at milliamps is insufficient. Reject a part that delays cutoff or moves the normal operating window out of bounds. Use bounded sensitivities if vendor data is incomplete and flag the exact measurement needed. Never force a questionable part just to add two sites.
- Confirm and finalize the [H2 fuse schedule](../../../qualification/E922/H2.md). FH1 is upstream of D105 on the battery lead. Confirm or revise the proposed 3 A choice using the harness budget and clearing curves. Update BENCH.md. Report the harness price separately.

## Spend test time here

1. Use the fitted dividers and nonideal clamps in the local ngspice decks. In `power/pulse.py` the nodes are `input_ov` and `dov`. Inspect the generated deck once. The cable substitutions can bypass an added fuse and `key.py` uses a fixed display threshold. Include the holder, fuse, connectors and return drop exactly once, ahead of RAW_12V. Use the actual divider for startup and cutoff sensitivity.
2. Replay the two existing 117-case pulse matrices with the new paths. Preserve the columns and case keys. Baseline worst U101/U1103 = 4.8454/5.3138 V, three adverse display excursions. Keep the original failing cases as controls. Capture both pin limits, clamp currents, pulse energy, cutoff timing, downstream stress and recovery. Check an open and shorted clamp on each branch and an open harness fuse or shorted D105 by simulation or bounded calculation. Avoid claims of fuse clearing without source limits.
3. Separately check a representative suppressed 12 V load dump and a bounded unsuppressed case with realistic source impedance, rise and duration from [TI, ch. 11](https://www.ti.com/lit/eb/slyy168/slyy168.pdf#page=59). Use a reduced envelope for long pulses if needed. The 177 V / 20 µs test is a stress control. Report survival limits and gaps honestly. No automotive qualification claim.
4. Run the existing key/recovery cases once. Include weak supply, normal 12–16 V, hot loaded loom, key-off draw and simultaneous recording plus display startup at realistic and stress loads. Check no chatter or new mid-drive dropout. One reset during crank and loss of unsynced trailing samples are acceptable. Require automatic recovery on healthy media, earlier logs intact and visible gaps. Keep hardware confirmation separate.

## One quick regression, then stop

- Reopen the saved design, refill zones and run KiCad ERC, DRC and schematic parity. Check changed paths, clearance and polarity. Regenerate CAM/drills, BOM, placement, affected drawings and hashes from the same candidate. Reconcile the two new placements and update counts, pricing delta and handoff. Check existing CAM connectivity once. No stale quote files presented as current.
- Run the comparison below. Confirm firmware is unchanged and run one existing fast host smoke pass for recovery, passive CAN, telemetry and display if available. Reuse unchanged evidence for the rest. Investigate only a new regression or a credible damage risk. Preserve prior exceptions separately.
- Use local CPU parallelism within RAM, one CAD writer and cached tools. Keep raw logs local, summarize only deltas. No new infrastructure. Rerun only changed checks. If a path cannot be justified, retain a safe baseline and give the specific blocker. Push coherent work to the same branch, verify the remote SHA and stop. No merge or force push.

## Local comparison

From repo root in Bash. Run after regenerating `power/surge.csv` and `power/surge-high.csv` using the baseline TV settings documented in [power](../../../qualification/E922/power/README.md). Keep long-pulse cases separate.

```bash
set -euo pipefail
base=58abc56948a541841cee0039339cccfb83fbb3a3
pilot=rev2/qualification/E922
work=$(mktemp -d)
git archive "$base" "$pilot/cad" "$pilot/order/BOM.csv" "$pilot/order/CPL.csv" \
  "$pilot/power/surge.csv" "$pilot/power/surge-high.csv" | tar -x -C "$work"
python3 -B rev2/reviews/B3-E9/58abc56/check.py "$work/$pilot" "$pilot"
git diff --exit-code "$base" -- "$pilot/firmware"
```

[check.py](check.py) uses KiCad CLI and Python's standard library. It compares original pins and parts, checks symbol polarity, BOM and placement membership and both OV peak columns. It does not simulate, inspect pad geometry, qualify the harness or certify the board. With only the first directory it reports the original baseline.

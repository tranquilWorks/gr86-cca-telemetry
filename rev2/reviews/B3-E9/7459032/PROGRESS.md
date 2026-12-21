# GR86 B3-E9.20 engineering log

**Both 25-unit lots remain on HOLD.** [Scope](PERSISTENT.md) · [Independent findings](INDEPENDENT.md) · [Incoming replay](../../../qualification/E920/provenance/incoming.txt)

## Entry • 2026-12-21 06:20:40 UTC

GitHub identified design/asc-r2d-e920-power-recovery at bccfd6d42f0589786d39de29fa98440afcbbd344, one commit ahead and zero behind 74590327284b6c1cb43ce57abe78d63b55b50256, with that exact merge base. Shell DNS was unavailable. The GitHub connector supplied all 24 changed files, AGENTS.md and the execution skill. The clean, scoped local worktree maps the parent to caef0212ebb74a2d310724b1f5e1a13449fa8fee and handoff to 07beef1b64041b6ce315378b9d6b6a7b22460318. The translated ancestor check passed. Publication must use the actual authenticated upstream parent.

The local trees matched all three replay pins. Applying them to the parent yielded the previously verified GitHub root f7dfe0464aabc09fef20484db77aed2e78abaac3. Applying them to the handoff yielded 7918bbe83fbf770b519f80661269678a4e7604e0. Applying the authenticated, locally hash-checked blobs to the parent tree yielded the same handoff root. No other changes came in.

| Input | Git tree |
|---|---|
| E919 | 24ba8b90e13b5f88a58c4e3de988a619a30927ac |
| E9 | a576d0bf82674cf92384fe4c27f157e2b2beba29 |
| E912 | 9a0c5783ab2cbd8fff2ad932e291db378d6af21d |

## 06:23 UTC • Control

The replay manifest, E9.19 inventory, all 13 worker injections, eight independent groups and separate factory reconciliation passed their historical expectations. The expected outcomes include unreported loss, retry reentry, an incomplete archive, invalid charge histories, EN and current overshoot, instability screens, guarded overshoot and 87 opens. The original 3,072-row study is retained.

## 06:35 UTC • Parallel repairs

The staged A03 and I05 controls rejected the two original charge traces, the distributed five-bin step, missing owners, orphaned packs and orphaned disposition. The signed history, routine and setup controls passed on a development overlay. The sequence traveler recorded 181 refusals. Regenerate against the integrated candidate. The new timing and logger, SD disconnection, R126 and R128, U151 clock, GNSS bleed and factory review are under evaluation. The board, receipts, firmwares and evidence must agree before review. No serial or physical disposition has been granted.

## 07:00 UTC • First verified checkpoint

The [isolated index replay](../../../qualification/E920/provenance/first-native-HOLD.txt) regenerated the project from E9.19, compared all extracted item multisets, matched 1,232 pin keys to 1,250 copper landings, and found zero field mismatches. KiCad 9 and 10 report the same 89 opens on 45 nets with zero additional findings. The starting placement of the revised circuit had 136 open items before fanout and the first 146 added copper objects. E9.19 has 87 opens. The [per-net ledger](../../../qualification/E920/checks/open-delta-HOLD.csv) keeps the topology changes visible.

The original 2,010–2,090 ms interruption now reports eight lost samples by both status paths on each independent edge. No PG-only terminal rearm occurred. Both pinned logger builds matched. A late discovery in the IDF command sequence led to another build pair after adding an explicit initial CMD0 and 80-clock preamble. The current display build reproduced its earlier identity. Files, source identity and negative controls agreed on a clean checkout.

The new U121 R126 passes the bounded collapse study. Test U121 loop damping over independent loads, guard U151 high-side release and quantify the partial-power window with D802. Continue routing and qualify each change against factory constraints. Repeat the whole dry inspection with final bindings. Retain the old adverse controls and both production holds.

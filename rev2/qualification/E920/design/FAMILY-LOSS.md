# Check missing slots across remounts

Keep both lots on HOLD. This read-only check compares surviving recording slots on the same logger and boot. It can expose a remount gap even when a newly attached v1 display or BLE receiver sees zero at the exact 32-bit loss counter rollover.

From `rev2/qualification/E920`, run the following against a separate flat directory of **copies** from one unit and one boot. Include every available family and continuation. Preserve the complete original media and its hashes separately. Record the report outside the input directory.

```sh
python3 -B design/family_loss.py /path/to/one-boot-copies > /path/to/report.json
```

* Exit **1** means at least one sequence discontinuity. Inspect `boundaries`, `internal_min_missing` and the decoder warnings on standard error.
* Exit **0** means all visible adjacent labels agree modulo 2³². It grants no approval. Complete laps, absent starts or ends, missing files, lost acquisition before slot allocation, rejected storage requests and events never written to media can escape this check.
* Exit **2** means the inputs could not be compared. Resolve the evidence problem before interpreting gaps. A single family, mixed boots, ambiguous mounts, stale source, changed files, links, extra files, malformed groups, missing numbered segments and checksum failures prevent a report.

The directory must contain two or more eight-hex-digit `.GR1` families with any consecutive `.001` through `.FFF` segments. The logger chooses names independently of acquisition order. The script uses the GH2 monotonic mount clock, rejects overlapping prior event clocks, checks the initial CRC seed against the family name and mount time, and runs the issued GR1 reader over every physical segment. GB1 binds unit, boot, reset, family and segment. The source must match the candidate's 64-bit source identifier, profile 7 and harness 2. The earliest surviving family may itself be a remount. Neither the boot token nor CRC authenticates provenance. Establish physical custody and completeness independently.

For a torn tail, retain the full failure and its offset, then use the issued reader on **each** base family to write verified prefixes in a new empty directory. For example, given two families and existing separate `raw` and `prefixes` directories, use the following commands one at a time and review each exit.

```sh
python3 -B firmware-source/firmware/rev1/tools/read_session.py raw/00001235.GR1 --family --recover prefixes/00001235.GR1
python3 -B firmware-source/firmware/rev1/tools/read_session.py raw/00001236.GR1 --family --recover prefixes/00001236.GR1
python3 -B design/family_loss.py prefixes
```

A reader exit of 1 can leave a complete prefix before a bad record. Preserve the failure as a separate open item. Investigate I/O, identity and missing-file errors directly. Never mix collapsed prefixes and original continuations. The report hashes the bytes actually checked, so keep the raw-to-prefix relationship with the reports. No missing or damaged data are reconstructed.

Each physical record slot, including every grouped payload fragment, advances the 32-bit allocation sequence. For adjacent families the visible difference is `(first_after - last_before - 1) mod 2^32`. The sum is a lower bound on unrepresented slot allocations conditional on trustworthy recording order and intact evidence. It does not identify a number of sensor events, a duration, an exact historical drop count or a cause. Do not compare across resets. The recorder, storage protocol and live receiver remain unchanged.

Run `python3 -B design/family_test.py` to generate temporary recordings with the actual host worker and listeners. At the zero rollover, the existing listener stays latched and the new one sees zero. The two separately valid families end at 4294967292 and resume at 5. The report finds eight absent labels, 4294967293 through 4294967295 followed by 0 through 4. Corrupting the last record and retaining the valid prefix raises the visible count to nine. Synthetic controls also cover grouping, continuation chains, random family order, uninterrupted rollover, internal gaps, identity refusals and concurrent evidence changes.

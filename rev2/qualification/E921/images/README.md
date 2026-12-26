# E9.21 blank image verification · HOLD

Use these files only for offline comparison until a reviewed fixture, commissioning, authorization and the [inspection sequence](../operator/SEQUENCE.md) permit work. No device has been programmed. U401 remains the only owner-installed part. Never put the independent `bench_cca` sender on a product.

| Target | Application | Expected capacity | Initial profile |
|---|---|---:|---|
| ESP32-S3-N8R2 logger | [c915bbacd32b38d8](logger-blank-HOLD.zip) | 8 MiB | 7 / H2 |
| Optional 28141 BOX | [5acf9449717c2747](display-blank-HOLD.zip) | 16 MiB | OPI, default_8MB partition map |

These are hash prefixes. The [build check](build-check-HOLD.txt) and [readback receipt](provisioning-HOLD.json) give full hashes. Compare the complete memory, gaps and tail before the first boot. The BOX application is now `dash_link.ino.bin` and supports three modes. The E9.20 display package and app are negative controls. Its loader and partition map must still match.

[Logger manifest](../firmware-source/firmware/rev1/SOURCE_MANIFEST.json) and [BOX input list](display-source-HOLD.json) pin the actual build inputs. Check the [two rebuilds per product](rebuild-parity-HOLD.csv), the SHA-256 of the ELF embedded at application offset 176, the four programming segments, merged image, flash arguments and both deterministic packages.

```bash
python3 -B images/verify.py
python3 -B images/flash_check.py logger --assembly ESP32-S3-N8R2/profile7/H2 --mib 8
python3 -B images/flash_check.py display --assembly 28141/ESP32-S3/OPI --mib 16
bash images/replay.sh
```

The commands check files offline. The last command requires external scratch and the [pinned toolchain](../../E920/VERIFICATION.md). The [inherited slot auditor](../../E920/auxiliary/slot_driver.py) takes the E9.21 ELF with an explicit E9.21 application path. The [matrix trace](matrix-HOLD.csv) checks routing setup before CLK. The [publication trace](worker-lock-HOLD.csv) checks the linked producer sequence and both stack loads, critical sections, barriers and storage of generation and admission. A real clock capture at J801 remains mandatory. The mock [worker trace](worker.csv) exercises chronology in the station and carries no physical timing credit.

The same replay builds the [GR86RX10 receiver observer](../characterize/README.md) separately and checks the pinned application and ELF identity. Use the issued BOX for the [three-mode capture](../display/EXPIRY.md). The spare sender and observer are different instruments.

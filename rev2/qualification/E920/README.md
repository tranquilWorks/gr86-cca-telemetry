# GR86 Rev 2 · E9.20 development checkpoint

**Both 25-board lots are on HOLD.** Do not build, order or flash from this snapshot. The early layout has 89 missing connections on 45 nets. All 16 physical dispositions are blocked.

[Results](../../reviews/B3-E9/7459032/RESULTS.md) · [Engineering log](../../reviews/B3-E9/7459032/PROGRESS.md) · [Assignment](../../reviews/B3-E9/7459032/PERSISTENT.md) · [Original replay](provenance/incoming.txt)

Open the [KiCad project](cad/GR86_Rev1.kicad_pro) or review the [22-sheet schematic](checks/E920-HOLD.pdf). [Part changes](checks/component-delta.csv), [pin changes](checks/pin-delta.csv) and [open counts by net](checks/open-delta-HOLD.csv) compare against the preserved E9.19 design. The hardware inhibit is under challenge. Population and layout may change.

## Verified subset

The [recorder](recorder/README.md) and [images](images/README.md) include the repeated logger builds, rebuilt display, recovery regressions on the real worker and file-only readback targets. The [enable evidence](buck/ENABLE.md) isolates R126. Run the commands below from this directory using Python with assertions enabled. K9 and K10 identify KiCad CLI 9.0.9 and 10.0.6. PY identifies the 9.0.9 pcbnew Python. Use a scratch TMPDIR outside this checkout.

~~~sh
bash design/native.sh
python3 -B images/verify.py
python3 -B recorder/dropouts.py
python3 -B recorder/recovery.py
bash firmware-source/firmware/rev1/check.sh
bash ../E9/display/test.sh
(cd buck && python3 -B -c 'import verify as v; v.analog(v.HERE)')
~~~

[Native and image checks](provenance/first-native-HOLD.txt) · [Fault traces and blank reconstruction](provenance/first-firmware-HOLD.txt) · [Logger and display tests](provenance/first-host-HOLD.txt)

The native replay regenerates the project and compares the exact reported open inventory. Successful reproduction still means an unconnected board. The full power studies, physical isolation bounds, production fit, inspection station, factory reconciliations and final checks are in progress. The early clock and socket modules are integration inputs. No factory or programming package has been released.

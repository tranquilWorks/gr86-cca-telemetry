# E9.17 evidence and reproduction

## Provenance

Remote Git transport could not resolve GitHub in this environment. The authenticated GitHub API supplied head, parents, comparisons and review objects. This was a translated scoped mirror using the [E9.16 procedure](../E916/VERIFICATION.md). A local mirror commit ID is not an upstream revision. The [literal Git-object preflight](provenance/literal.txt) stopped at unavailable upstream commit names. Its failure was retained. For the equivalent check, compare each common-parent delta, verify the incoming blobs by Git object ID and reconstruct the upstream trees with the verified local scoped subtrees overlaid. The reconstructed roots must be identical to the original GitHub tree objects. No historical hash or file changed.

| Verified upstream input | Tree or relation |
|---|---|
| Common parent 8d9e71d3f9ec0dd80cb07ec29c7d01dd901caef9 | Direct parent of both c741fca and e6a6e9c |
| Original assignment c741fca2bb015a334017f6bfa97537aedb3ef293 | ca99687db40206e985f2f8baeec8cba31a9b3a2e |
| Newer separate evidence e6a6e9c6355325e79b450f044093fbc212917817 | e174d64bc97b38b9805b5d911af191f3b0e98a03 |
| E9.17 handoff 1b364fa7f97cd8fa0cc339321da8eb25008f4547 | d9e17f03589395db470c3ccefc7f8b186fa16976 |

The original handoff added three paths. The expansion added or changed five. The sibling changed 59 paths. Its detached clean mirror was checked separately and removed after use. The candidate depends on no detached checkout. The sealed E913 tree is c86669ae021b219a9b6e173f3a81fd9aea3e728e. E916 is 934c942140c2ececceabed84948ad58d01eee080 here and ad009727fb0bfd46efc80de2678464ca8cef4569 on the sibling. Corresponding inventory hashes are c24523502730227b81c38f51100d1deea57cd5f4c1aa14c4378ba57f20452e74 and 35c976a89193c2bfa940cba89f293a118b67603ceba8f896de7bf05f7756588d. Both inventories passed. The two f4c8288 review trees are ad431376cd4d80d29939f8f623d0ee01a04db22c and 92357d6b61cf6527bc06c3abeb21f62fea7f3557. The original assignment tree is f25ca3584c271114bc5aee528ab1c38acc60afe5.

The [baseline preflight](provenance/baseline.txt) exited 0 once. The [early checker](provenance/old.txt) exited 1 for impossible late attribution. Its logged HEAD is the translated local ID. The [sibling reproducer](provenance/sibling.txt) exited 1 with the three exact current-limit, outside-window CAN and partial first-read findings. No traceback was accepted. Only the corrected E9.17 checks are part of normal replay. See the [two-input procedure](../../reviews/B3-E9/e6a6e9c/PERSISTENT.md) and [immutable object check](../../reviews/B3-E9/e6a6e9c/check_inputs.sh) to audit a full GitHub clone with both histories.

## Run from the E9.17 branch

Use a clean checkout. The fast entry checks all archived bytes, local links, frozen identities, adverse witnesses, native comparisons, the ledger, electronics calculations, inspection forms and two CLI commands. The full entry additionally solves the switched and SPICE models, compares all 14 numerical tables, runs all eight offline inspection commands and independently reopens and refills the actual PCB. The inspections use disposable identities, local keys and synthetic captures. No device, vehicle or supplier is contacted.

~~~bash
cd rev2/qualification/E917
unset PYTHONOPTIMIZE GR86_I05_CUSTODY
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
sha256sum --quiet -c SHA256SUMS
python3 -B verify.py
# With the native tools configured as below
python3 -B verify.py --full
~~~

Use Python 3.11, GNU C++17, OpenSSL with Ed25519 and the existing host fixture dependencies. For full replay set NGSPICE to the absolute ngspice 39 executable or use PATH. K9 and K10 select KiCad CLI 9.0.9 and 10.0.6. PY selects the 9.0.9 pcbnew Python. CAM selects Python 3.13 with Gerbonara 1.6.3, Shapely 2.1 and NumPy 2.2 as in the [prior toolchain](../E913/README.md). Provide sufficient private scratch for the multi-megabyte recording fixtures. Individual jobs are capped at ten minutes. The [converter replay](provenance/converter.txt), [auxiliary replay](auxiliary/verification-HOLD.txt), [inspection transcript](inspection/replay-HOLD.txt), [native reports](checks/) and [supply review](factory/README.md) retain failed controls. Successful reproduction gives no release permission.

### Native regeneration

The delivered PCB and schematic hierarchy are the editable authority. The [native replay](design/replay.sh) copies them into scratch, checks KiCad 10 refill and native parity, checks every KiCad 9 component, path, pad and pin, refills again, exports temporary mask and filtered paste, then compares the saved geometry and placement views. Zone order or the endpoints chosen to represent a minimum spanning tree can vary. The open counts must match by net, the complete reports remain visible and no other violation may appear. Location and export time metadata are normalized in XML comparisons.

For a separate regeneration from the frozen baseline, use the same working directory and environment. Never overwrite the edited project. New UUID allocation, order, PDF metadata and refill triangulation may vary across KiCad runs. Compare semantic content and native checks.

~~~bash
work=$(mktemp -d)
python3 -B design/sheets.py "$work/cad"
p="$work/cad/GR86_Rev1"
"$K9" sch export netlist --format kicadxml -o "$work/native.xml" "$p.kicad_sch"
"$PY" design/layout.py "$work"
cmp parts.json "$work/parts.json"
cmp placement.json "$work/placement.json"
"$K9" sch erc --exit-code-violations -o "$work/erc.txt" "$p.kicad_sch"
"$K9" sch export pdf --exclude-pdf-property-popups --exclude-pdf-metadata -o "$work/HOLD.pdf" "$p.kicad_sch"
"$K10" pcb drc --severity-all --schematic-parity --all-track-errors --refill-zones --format json -o "$work/drc.json" "$p.kicad_pcb"
~~~

Run [compare.py](design/compare.py) for the saved report agreement. The 96 unconnected entries are errors. A process exit code alone cannot qualify this board. The audit used the saved projects with isolated scratch, then repeated in an archive without the evidence worktree. No E9.17 order archive was generated.

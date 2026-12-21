# E9.18 evidence and reproduction

## Inputs and custody

The authenticated GitHub connection returned the named branch at 047d1e28bd177adb2d3622a332bed5e43f0bd8ca, a direct child of [the E9.17 design commit](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/54cac7d0291095b82b5039dad1e5ee04d0370cc3). The four changed blobs are the three incoming [review files](../../reviews/B3-E9/54cac7d/) and the review index. The shell transport could not resolve GitHub. The [literal ancestor check](provenance/literal.txt) returned 128 in the scoped mirror. The local mirror commit names 79cb5f7 and d088ed7 are translations. Preserve the distinction.

The authenticated parent comparison, byte verification of the four handoff objects and reconstruction of both GitHub trees provided the equivalent preflight. These were the verified input objects before editing.

| Object | Git tree |
|---|---|
| E9.17 upstream root | 921e0758c2ad3394bfae9c38e586acfc57abd494 |
| E9.18 handoff root | dad86e1239429b85376fad14ab837536b4289a6f |
| rev2/qualification/E917 | fb71ea19dfed5e7b4e50a9693d5caa1132e65089 |
| rev2/reviews/B3-E9/e6a6e9c | 60d5956a3f33c109df767fa6ef732d33ed1a0910 |

The [one-time preflight](provenance/preflight.txt) passed the old inventory and fast verifier. The [independent reproducer with custody](provenance/reproduction.txt) reproduced the old engineering defects. That zero exit denotes successful reproduction of failures only. E9.18 uses separate assertions. No previous evidence, acceptance limit or firmware was overwritten.

## Clean replay

Use a clean checkout on Linux. Set K9 and K10 to KiCad CLI 9.0.9 and 10.0.6, PY to the KiCad 9.0.9 pcbnew Python, CAM to Python 3.13 with Gerbonara 1.6.3, Shapely 2.1 and NumPy 2.2, and NGSPICE to ngspice 39. Use host CPython 3.11, GNU C++17, OpenSSL with Ed25519 and the existing host fixture dependencies. Provide several GB of private writable scratch. Keep TMPDIR outside the repository.

~~~bash
cd rev2/qualification/E918
unset PYTHONOPTIMIZE GR86_I05_CUSTODY
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
sha256sum --quiet -c SHA256SUMS
python3 -B verify.py
python3 -B verify.py --full
~~~

The fast verifier compares the inventory, immutable inputs, local links, exact CAD identities, archived numerical results, adverse controls, ledger and inspection bindings. Full mode also runs the following independent commands. They can run in separate fresh trees of the same candidate. The published evidence was verified in separate jobs. The CAD transcript abbreviates the temporary Gerber path.

| From E918 | Reproduced evidence |
|---|---|
| bash design/replay.sh | [Native regeneration and readback](provenance/native.txt). Regenerates from E9.17 into scratch, compares project, library, parts and extracted geometry, then reopens the issued board. New footprint UUIDs and serialization order can differ. Never substitute a rerendered board for the bound identity. |
| python3 -B buck/verify.py --replay | [25-table comparison](provenance/converter.txt). A separate worker rebuild also supports the --compare option. The [solver study](buck/REPLAY.md) gives versions, shared libraries, decks, strict differences and refinement instructions. |
| python3 -B auxiliary/report.py --spice | [Auxiliary extraction and simulated extremes](provenance/auxiliary.txt), including retained misses and legacy controls. |
| python3 -B inspection/verify.py | [12-command verification](provenance/inspection.txt), [complete synthetic transcript](inspection/replay-HOLD.txt) and [checksum inventory](inspection/inspection-HOLD.sha256). No online credential or physical equipment is used. |

All 21 A2 pages were rendered and the PDF was reopened. Review focused on the index, 04, 05, 06, 09 and 13, including the regulator annotations, trim and compensation, staged charger and SD timing. The [paired placement views](checks/placement-HOLD.svg) were rendered separately. The mechanical model is an envelope. No filled production copper, impedance acceptance, supplier DFM or physical acceptance follows from any green replay.

The [board inventory](checks/unrouted-HOLD.csv) explicitly expects 84 unconnected items. The count guards against unexplained changes to this study. A release layout needs zero and fresh validation. Never use the verifier as a release gate by itself.

## Independent reruns and exceptions

A second converter rebuild was interrupted with exit 143 while regenerating the legacy inlet. Its partial output was never accepted. The missing ngspice 39 inlet and ceiling studies were rerun in fresh scratch. The original 24 inlet rows matched the frozen table byte for byte. Both complete 25-table comparisons then matched each other and the submitted tables. The full auxiliary numerical replay and 12-command station run were repeated from separate archives. The inspection replay normalizes only the two synthetic history IDs described in the [inspection procedure](inspection/README.md).

The archived source, netlist, board and placement files agree. The native CAD readback checks all 1,159 component pin assignments. Fabrication, powered fixtures, physical qualification, contact with a supplier and placement of orders are outside this run.

# E9.21 verification · offline only

Start at the engineering commit named in the [review results](../../reviews/B3-E9/1eaaa67/RESULTS.md). Use a clean dedicated worktree. The later publication of conclusions does not change the candidate. Never use this procedure for live stations. No tool in the audit submits a design, queries an account or operates a board.

## Inputs

For the USB alternative check, set TI_REF35125_MODEL to the original [SNAM285 ZIP](https://www.ti.com/lit/zip/snam285). Keep it outside the worktree. See [controls and limitations](interfaces/REFERENCE.md).

Use the [E920 environment](../E920/VERIFICATION.md#independent-regeneration), including both KiCad generations, Python with pcbnew, the CAM environment, GNU tools, ngspice 39, the TI 63070 and Taiyo Yuden model inputs and the pinned Arduino and ESP32-S3 toolchains. Retain all E920 data verbatim. Supply licensed models separately and keep caches, raw responses and temporary output out of the repository. Use a local disk with ample scratch for simulation, not a space-constrained root filesystem. Set the absolute executable paths in the environment. Use one CUDA queue for the PyTorch comparison.

- Set `GR86_CUDA_PYTHON` to the Python with CUDA-enabled PyTorch and a usable device. Set `GR86_PDF` to the module directory containing PyMuPDF if it is outside the default Python installation.
- For full public provenance set `JLC_PAGES` and `JLC_REFRESH` to the original and second captures respectively, each containing `short-C<number>.html`. Set `JLC_ORDER_PAGES` to the December 27 04:10 UTC captures to verify the [pilot comparison](order/README.md). Without the private folders the replay checks sanitized public tables only. Keep both original `coverage.csv` and `public.csv` with the last 217 HTML pages. The audit replays the dated parser and compares the factory parser field by field. Neither form authenticates a quote. [Refresh](../../reviews/B3-E9/1eaaa67/PROCUREMENT.md) separately before any purchasing decision. Never date-shift old demand.
- Set `KICAD10_REAL` to the original KiCad 10 CLI. [The wrapper](audit/kicad.sh) copies the complete project when the kit points KiCad directly at the editable CAD. It compares the copied input and forwards the original options. This keeps KiCad's local project preferences outside Git. Other tools already execute in scratch.
- Use Linux, an unoptimized Python interpreter with assertions enabled, and a private, empty directory outside the checkout. Run at the repository root. Keep device ports disconnected.

~~~bash
umask 077
unset PYTHONOPTIMIZE GR86_I05_CUSTODY GR86_A08_RAW
export PYTHONDONTWRITEBYTECODE=1
kit="$PWD/rev2/reviews/B3-E9/1eaaa67"
candidate="$PWD/rev2/qualification/E921"
export KICAD10_REAL="$K10" K10="$candidate/audit/kicad.sh"
work=$(mktemp -d "$TMPDIR/rev21.XXXXXXXX")
git merge-base --is-ancestor b2633a5916a40fb2b08bd6416b335858881088fe HEAD
git status --porcelain
python3 -B -m unittest discover -s "$kit/tools" -p 'test_*.py'
python3 -B "$kit/tools/cycle.py" audit --jobs 4 --out "$work/first"
~~~

A full run with open gates exits 2. Inspect `NEXT.md`, `summary.json` and the actual logs. No `ERROR`, missing receipt, stale output or failed independent control is acceptable. Repair execution failures and repeat on the committed candidate. When first scope **passes**, repeat with `--previous "$work/first"` as required by [AUDIT.md](../../reviews/B3-E9/1eaaa67/AUDIT.md). The kit explicitly refuses that argument on a failed first result. With substantive failures use a second independent output directory without that option.

~~~bash
python3 -B "$kit/tools/cycle.py" audit --jobs 4 --out "$work/second"
python3 -B "$candidate/audit/repeat.py" "$work/first" "$work/second"
git status --porcelain
~~~

The [read-only comparison](audit/repeat.py) requires all 20 topics and checks identical full results, including the adverse counts, evidence, signed margins, statuses, findings and actions. It checks every receipt, both independent internal packets and the current Git revision. A matching pair on HOLD does not set the kit's complete or repeat flags. A later document-only commit is a different Git identity. Compare runs on their original engineering revision.

## What is computed

[The dispatcher](audit.py) reruns real checks in fresh scratch. A scripted success means the resulting evidence, including expected counterexamples, agrees with the issue. A negative electrical margin remains a failed engineering screen. Counts are local to each topic and are not probabilities or summed test totals.

- The kit's native check and [CAD regeneration](design/replay.sh) independently re-extract editable sources, refill and read back plots. Layout executes the [delivered film reader](quote/examine.py) once for the two related manufacturing topics. Factory also verifies the compiled package, drill roles, secondary access and a separate native readback. Check both results. [Printed numbers](audit/sheets-HOLD.csv) come from the PDFs, associated with all component references through XML.
- Power checks recompute [selected witnesses](power/README.md) and the changed mechanisms. E920 primary PWM, stability, thermal and rearm histories remain identified inputs. These are independent reductions and targeted fresh solver runs, not a complete repetition of every ancestral simulation. The sensor and interface results use both the circuit proof and fresh mesh work. The power challenge compares a CPU reduction to a CUDA reduction of the same 84,448 records, including overloads.
- The seven [historical probes](../../reviews/B3-E9/1eaaa67/AUDIT.md) are expected failures on E920 or the older standalone control. Run them once per changed baseline, toolchain or probe. Production entry points, compiled host tests, the independent file reader and the isolated inspection CLIs exercise their **corrected** expectations on E921. Both firmware targets rebuild twice. The separate bench sender and observer never supply a deployable logger identity. The simulator additionally pins the extracted host and device code after the startup and USB changes.
- For review-only packaging run `python3 -B "$candidate/quote/package.py" --out "$work/review"`. Compare the resulting `HOLD.sha256` with the [internal manifest](quote/internal-HOLD.sha256) and run `sha256sum -c HOLD.sha256` in that directory. The printed manufacturing files have their own [archive manifest](quote/HOLD.sha256). Keep the full source tree with the packet for references and code.

New price, source, board, process, image, model or calibration data invalidate affected conclusions. Repeat those checks on new evidence before a fresh full comparison. Never carry a synthetic or previous-unit receipt into the physical traveler.

### Public stack comparison

Use `GR86_THREADS=12 python3 -B design/stock/review.py --full` from E921 for the [separate engineering trial](design/STACK.md). This rebuilds both plots, field, clock, SPI, USB, rail, socket, thermal and pressure results, each in a private process. The normal audit reconstructs the alternate native board, verifies DRC and extraction identity and independently reads the comparison limits. All regular gates continue to use control 258. The trial has no production authority.

For the [public standard-board comparison](order/README.md#how-much-cash-would-the-first-start-tie-up), run `python3 -B order/budget.py`. Verify 1,877 stock entries in 11 tables including rejected designs, six public calculator totals and the two cash calls for all 126 cases. A later count invalidates every dependent row even when tier prices are unchanged. Recheck `interfaces/reference.py`, `power/bank.py` and `sourcing/ten_fit.py` in their normal replay environments after a refresh.

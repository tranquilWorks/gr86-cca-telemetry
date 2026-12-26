# E9.20 verification from a clean checkout

Use a full checkout of the published design branch. Preserve Git objects, executable bits and binary files. This is an offline engineering review. Do not connect a target, supply power, use customer data, submit a design, order parts or release either lot.

[Assignment](../../reviews/B3-E9/7459032/PERSISTENT.md) · [Independent review](../../reviews/B3-E9/7459032/INDEPENDENT.md) · [Reproduction kit](../../reviews/B3-E9/7459032/replay/README.md) · [Failure witnesses](provenance/incoming.txt) · [Run history](../../reviews/B3-E9/7459032/PROGRESS.md) · [Decision record](../../reviews/B3-E9/7459032/RESULTS.md)

## Readback

From the repository root, run the following with assertions enabled. Keep the source checkout clean and set `TMPDIR` to a separate writable scratch directory with space for temporary filled boards, films, independent builds and numerical results.

```sh
cd rev2/qualification/E920
unset PYTHONOPTIMIZE GR86_I05_CUSTODY GR86_A08_RAW
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
sha256sum --quiet -c SHA256SUMS
python3 -B verify.py --jobs 4
git status --short
```

[The verifier](verify.py) compares the complete candidate inventory before and after execution, pinned design and station identities, immutable upstream Git trees and the historical checksums. It looks for the original failure values, compares the E9.19 and E9.20 opens by net, checks plated connectivity and the factory split, and follows repository links. A missing assertion, edited number or changed binding is a verification failure. `--list` only enumerates the current inventory. Never use it to approve a mismatch.

Success means the design, tests and evidence agree, **including adverse results**. Read the actual pass, conditional, reject and HOLD fields. Expected failure of a negative control does not clear a physical or design failure.

## Independent regeneration

Use the pinned toolchains and dependencies in the linked subsystem instructions. Set the executable variables to absolute paths for reproducibility. The ordinary interpreter runs the orchestration. The KiCad interpreter must import its own pcbnew bindings.

| Input | Used here |
|---|---|
| `K9`, `K10`, `PY` | KiCad CLI 9.0.9 and 10.0.6, Python 3.11 with KiCad 9 pcbnew |
| `CAM` | Python 3.13, NumPy 2.2.4, Shapely 2.1, Gerbonara 1.6, Cairo, Pillow and ReportLab 4.3.1. Use the same environment for geometry-sensitive work. |
| `NGSPICE`, `RSVG` | ngspice 39 in batch mode and rsvg-convert. Keep the shared data/code-model libraries available. |
| Native build | Bash, Git, GNU C++ compiler, OpenSSL, patch and the numerical Python dependencies in [power replay](buck/REPLAY.md) and [thermal replay](thermal/README.md) |
| `ARDUINO_CLI`, `ARDUINO_CLI_CONFIG`, `ESP32_CORE`, `ESP32_TOOLS` | CLI 1.3.1, its configuration, esp32 3.3.6 core directory and Arduino esp32 tools. Keep the vendored NimBLE-Arduino 2.3.6 and the [specified image recipes](images/README.md). |
| `TI_63070_MODEL`, `TS3USB221A_MODEL` | External TI model archives [SLVMBP8A](experiments/sensor/README.md) and [SCDM218](experiments/CLOCK.md). The latter supplies evidence for a different RF switch, with limits on transfer. |
| `TY_MLCC_MODELS` | External directory of 259 public models with pinned responses, including the [133 baseline](experiments/BIAS.md) and [two sets of 63](experiments/TEN.md). |
| `KEMET_YSIM` | Local Y-SIM responses for [eleven KEMET part numbers](experiments/KEMET.md#repeat-and-inspect). Required only for full capacitor model regeneration. |

The following groups may be run separately against the **same clean tree**. Do not run the regeneration or recording variants that overwrite issued files as a check.

```sh
python3 -B verify.py --full --group design --jobs 4
python3 -B verify.py --full --group station --jobs 4
python3 -B verify.py --full --group main --jobs 4
python3 -B verify.py --full --group auxiliary --jobs 4
python3 -B verify.py --full --group case --jobs 4
python3 -B verify.py --full --group experiments --jobs 4
git status --short
```

* **Design** reconstructs the hierarchy, local libraries and editable board, compares native data, tests fresh refills and both process widths, exports temporary fabrication layers and verifies their plated topology. It runs the [terminal and fit review](design/MOUNTING.md), [field and interconnect checks](design/SIGNALS.md), placement drawings and [source alternatives](design/INPUT_ALTERNATIVES.md). Source geometry comes from the issued, unmodified board. Regenerated pours are compared separately. Neither an alternate nor a disposable refill can replace it.
* **Station** verifies the [recorder and display](recorder/README.md), actual binary identities, blank packages, independent expected readbacks, [offline inspection](inspection/README.md), dry acquisition controls, [factory export](factory/README.md) and [access](access/README.md). The rebuild includes two logger compiles and a display compile. An empty custody directory cannot stand in for local test controls. No harness replay is hardware evidence.
* **Main** replays the [5 V path](buck/REPLAY.md), physical shunt and winding, startup and interruption, the input network and [heat transfer](thermal/README.md). Keep the signed margins for each width and the hot, low-efficiency and off-envelope cases.
* **Auxiliary** reruns the [logic rail, GNSS and discharge](auxiliary/README.md) and [hardware inhibit](interlock/README.md) including the displaced controller as an adverse control. For interrupted long jobs use the subsystem's independent generation and comparison steps. A partial cache or unexamined successful process exit cannot attest an entire sweep.
* **Case** checks [mechanical and thermal assumptions](case/README.md) and the independent [live source](case/SOURCE.md). Compare insulation, contact load, sink and enclosure limits with the exact proposed construction.
* **Experiments** compares the issued design with [isolated circuit and layout trials](experiments/README.md), including 37 conductor meshes, four original native variants and three mixed-bank projects. It also runs the socket, startup, recharge, thermal, supplier and calibration controls. Full reproduction needs the pinned external data in the table above. Use the [separate commands](experiments/README.md#repeat-from-e920) to split the run. Preserve every group including any retained adverse case. A successful comparison means that the trials reproduced. The alternatives have no issued factory configuration.

## Reproduce the issue 257 decisions

Run only the affected parts for a scoped replay. The [experiment index](experiments/README.md) gives the full sequence. The base readback checks the saved reductions, identity and negative controls. All commands below start in E920.

| Check | Command and dependencies |
|---|---|
| X monitor and early release | `python3 -B experiments/verify.py --full --part interlock --jobs 3` regenerates both [supervisor layouts](experiments/uv/README.md) and performs the 429 switched trials, 72 gate decks and the event cross-check. The preceding X-only switched cases are in `--part rejoin`. |
| Cross-check with a GPU | `python3 -B experiments/overlap_draw.py --cuda` uses PyTorch with CUDA for the independent double-precision event calculation. The standard replay runs the same criteria under NumPy with `"$CAM" -B experiments/overlap_draw.py`. The A100 result must agree on all 182 individual profile counts, both current debits and all aggregate counts. |
| Capacitors and card | `python3 -B experiments/verify.py --full --part kemet --jobs 2` needs the [matched local Y-SIM files](experiments/KEMET.md#repeat-and-inspect) under `KEMET_YSIM`. It includes all four temporary layouts and the 734 D-window trajectories. The [host shunt](experiments/ballast/README.md) comparison is `--part ballast`. |
| Sensor stage | `python3 -B experiments/verify.py --full --part cascade` checks [the input feed, voltage reference, power loss and dynamic results](experiments/cascade/README.md). |

The trials require no target connection. Treat successful reproduction of an overcurrent waveform as an open electrical failure. Do not use an alternative board, revised capacitor ledger or test stencil as an order file.

## Controls and provenance

[The immutable incoming replay](provenance/incoming.txt) already contains the eight supplied groups and factory reconciliation. The baseline is supposed to expose escaped failures. Follow its kit only on the preserved E9.19 data if another control run is required. No historical result is regenerated into a previous release. The obsolete external-clock path and its limits are retained among the [control materials](controls/117/auxiliary/CONTROL.md).

The [first checkpoint schematic replay](provenance/first-native-HOLD.txt), [host trial](provenance/first-host-HOLD.txt) and [initial firmware comparison](provenance/first-firmware-HOLD.txt) are earlier records. They do not establish current geometry, firmware or inspection identity. The [current manifest](SHA256SUMS), [issued netlist](checks/native.xml), [plated readback](checks/plated-HOLD.json), [image comparisons](images/rebuild-parity-HOLD.csv) and [station checksums](inspection/inspection-HOLD.sha256) bind the actual candidate.

All physical entries in the [traveler](bench/first-article/record.csv) remain blocked. A qualified lab must independently identify the fitted parts and assembly, measure the specified timing and waveform bounds, execute the approved procedures and preserve original captures and custody before any physical signoff.

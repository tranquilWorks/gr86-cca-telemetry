# E9.19 evidence and replay

**Scope** — reproduce the held candidate, including rejected controls. A successful replay confirms evidence integrity. Physical acceptance and both orders remain blocked.

## Provenance

GitHub returned design/asc-r2d-e919-power-integration at a41d596cba994cb016dcf4b0c652a13e62773403. The authenticated comparison was one ahead and zero behind 46335289198b70774fc418dd278a1ee20d9ddbed, with four changed review blobs. Applying those blobs to the upstream E9.18 tree and to either authenticated GitHub commit produced fa778cbe8f7396e5fff960f06cbc952be73c87fd. The scoped local mirror translates those commits to d4498fd7375f1e7126983c6da6b3c59d0709914a and 8f5b6fde7f7d8f1b4491a9ce530732283f25c959 respectively. See the [literal ancestor result](provenance/literal.txt). Local translation is confined to the verification mirror. Publication uses the authenticated upstream parent.

| Immutable input | Git tree |
|---|---|
| E9.18 | bf6eb7ee88afca31bd975e3e44716900ba6991bd |
| E9 firmware-source | 9bf970e7fa18a0eea42b33212136529eceb22982 |
| E9.18 review 54cac7d | 08f6577c1450208bfb833171bd1624c328818ece |

All 596 previous inventory entries and the fast [input checks](provenance/preflight.txt) passed. [All six historical groups](provenance/reproduction.txt) reproduced the old failures. The independent command was run once from the checkout root with external scratch and the unmodified [handoff script](../../reviews/B3-E9/4633528/GR86_E918_Checks_4633528.py) followed by pg inspect sd rails en cad. This command expects the previous failures. Do not use its exit code to qualify a candidate.

## From a clean checkout

Use Linux, CPython 3.11, GNU C++17, OpenSSL with Ed25519 and host test dependencies. Set K9 and K10 to KiCad CLI 9.0.9 and 10.0.6, PY to the 9.0.9 pcbnew Python, CAM to Python 3.13 with Gerbonara 1.6.3, Shapely 2.1 and NumPy 2.2, and NGSPICE to ngspice 39. Use external private TMPDIR. Follow [solver pinning](buck/REPLAY.md) and [image instructions](images/README.md).

~~~bash
cd rev2/qualification/E919
unset PYTHONOPTIMIZE GR86_I05_CUSTODY
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
sha256sum --quiet -c SHA256SUMS
python3 -B verify.py
# To replay all affected numerical, host, station and CAD checks
python3 -B verify.py --full
~~~

The fast mode checks the inventory, historical pins, engineering links, CAD identities, compiled worker injection suite, image validation, stored simulation evidence, ledger and five station commands. It excludes the upstream firmware documentation from relative link checks while sealing the complete firmware tree. Full mode adds the native regeneration, ngspice and switched-model replays, full station and firmware host suite. The actual target build is a separate command with an external output directory.

## Executed verification

The following checks ran as separate jobs on the corresponding inputs. The logs preserve failed engineering cases. There was no rerun of unrelated historical qualification.

| Command under E919 | Evidence |
|---|---|
| bash design/replay.sh | [Native re-export and readback](provenance/native.txt), 21 sheets, fresh refills, full project rules at all three header diameters, filtered stencil geometry and 87 open connections. Temporary film directory abbreviated. |
| python3 -B buck/verify.py --compare DIRECTORY | [36 regenerated tables](provenance/converter.txt) compared byte for byte to independent build outputs. Use --replay to regenerate in fresh scratch. |
| python3 -B auxiliary/report.py --spice | [Logic, shutdown and backup](provenance/auxiliary.txt) with all misses retained. |
| python3 -B factory/ledger.py | [Population, routes and procurement](provenance/ledger.txt). No current stock claim. |
| python3 -B recorder/dropouts.py | [Thirteen compiled E9 injections and controls](recorder/worker-cases-HOLD.csv), including exhausted retries and simulated reboot. |
| bash firmware-source/firmware/rev1/check.sh | [Host suite](provenance/logger.txt) and [standalone storage tests](provenance/worker.txt). The legacy fixture reports a different first-write stamp from the E9 profile. Use the [E9 worker data](images/worker.csv) for station timing. |
| bash firmware-source/firmware/rev1/build.sh | [Two pinned logger builds](images/rebuild-parity-HOLD.csv) with matching binary, loader, arguments, partitions and merged image. Use FIRMWARE_BUILD_DIR outside the checkout. The first build attempts exposed non-lock-free target atomics and an IRAM relocation. A protected edge counter and inlined critical section resolved both. |
| python3 -B inspection/verify.py | [Thirteen-command run](provenance/inspection.txt), [synthetic transcript](inspection/replay-HOLD.txt) and [final quick replay](provenance/inspection-quick.txt) on the same published board, portable XML and image identities. No live keys or equipment. |

Numerical case selection, time resolution and benchmarks are documented in the individual studies. No regulator guarantee, working route, supplier approval, vehicle result, early warning bound, true durability or actual first-article performance follows from these checks.

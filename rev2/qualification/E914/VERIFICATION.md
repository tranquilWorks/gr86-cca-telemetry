# E9.14 verification • HOLD

This is a focused review of the E9.13 product tree `c86669ae021b219a9b6e173f3a81fd9aea3e728e`. The assignment did not permit restarting the prior integrated campaign. [Recorded jobs](../../reviews/B3-E9/66abbcd/jobs.csv) use one clock. [Results](../../reviews/B3-E9/66abbcd/RESULTS.md) identify the release gaps.

### Read back a clean checkout

From this folder run `python3 -B tools/verify.py` with Python 3.11+, Git, OpenSSL and the [E9.12 host dependencies](../E912/VERIFICATION.md#reproduce-in-two-clean-worktrees). Enable assertions. This checks the E9, E912 and E913 trees, five assignment inputs, [product inventory](SHA256SUMS), trial arithmetic and windows, both populations, pasted sites, connectivity, physical and software identities, links, negative cases, unsigned supply reproduction in scratch and both ZIP levels. No device access. The E913 parent verifier ran once at intake. The two previous independent [receipts](../../reviews/B3-E9/3e4f6ba/E912/verification/) cover E912 only.

### Scope of all 27 prior jobs

Names follow [the historical driver](../E912/tools/verify.py). Unchanged references are controls. No E9.14 qualification receipt is implied. See [measured prior times per job](../../reviews/B3-E9/3e4f6ba/E912/verification/integrated.json).

| Jobs | Current disposition |
|---|---|
| E911, offers, wide | E9 tree a576d0bf82674cf92384fe4c27f157e2b2beba29 and dated supplier inputs unchanged. Both issued applications rebuilt. Historical wide alternates and host suites were not repeated. Offers rejoined to all current groups. |
| native, plot, crossplot, lands | Fresh generator, ERC, DRC including PTH courtyard, parity, full refill with controlled chord preservation, KiCad 9/10 plots, NC and placement tests. E913 outputs matched exactly. |
| visual | New schematic export, all 21 sheet rasters matched native, 24 current visual pages, both faces, paste and two searchable overlays inspected. 377 solids checked. |
| base, geometry, network | Reused netlist and assignment comparisons only where unchanged. Fresh CAM, mechanical, landing, return and TDK registration checks. E913 artwork proves identical TDK window, 0.3 mm ground via added remotely. No new full mesh or network campaign. |
| paths, startup, sensors | Existing limits retained. Changed D501 path and C532 placement need new transient and sensor validation. Input, capacitor and command startup sensitivities checked. Full protection, path, sensing and startup sweeps remain open. |
| changes | E913 versus E912 [film XOR](../E913/checks/film-delta.csv) and placement readback verified. No copper change in the preferred E9.14 package. No independent whole-project change campaign. |
| split, ripple, TDK-dynamic, taps | Guarded control, metered split, PWM and effective-capacitance spot checks only. Reuse [two TDK data inputs](../E913/checks/power/reuse.json). Full transient envelope, asymmetry, hot tap and ripple qualification still required on a winner. |
| buck-distributed, buck-grid, buck-coupled, buck-startup | No blanket transfer. Trial-specific DC arithmetic, thermal and 111 timed cases test selected limits. No full winding grid, coupled loop or startup certification. |
| rectifier, evidence | Use sealed D101 calculations as prior bounds. Actual lot VF, reverse pulse and thermal data missing. New ledgers, independent geometry and decision readbacks replace inherited summaries for this scope. |
| traveler, challenge | Rebound physical identity and 16 rows, exercised CLI setup, both splits, signed synthetic routine and invalidations. No commissioned station or complete independent challenge run. |

### Reproduce the focused jobs only

Use separate disposable, writable worktrees from the same HEAD and external empty scratch. Use [pinned tools](../E912/VERIFICATION.md), including KiCad 9.0.9, 10.0.6, matching Python API, Gerbonara 1.6.3, Shapely 2.1.0, NumPy 2.2.4, Poppler, GCC 12.2 and rsvg-convert. Each job has a 600 s maximum. In one disposable checkout set `root=$(git rev-parse --show-toplevel)` and run below. Do not write into the frozen products in the primary checkout.

~~~bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
unset PYTHONOPTIMIZE
root=$(git rev-parse --show-toplevel)
E="$root/rev2/qualification/E914"
B="$root/rev2/qualification/E913"
R="$root/rev2/reviews/B3-E9/66abbcd"
w=$(mktemp -d)
git -C "$root" worktree add --detach "$w/fresh" HEAD
X="$w/fresh/rev2/qualification/E913"
board="$w/board"
bounded_job() { timeout -k 5 600 "$@"; }
cd "$X"
mkdir "$w/gen"
bounded_job "$PY" tools/build.py "$w/gen/cad"
diff -rq "$w/gen/cad" cad
cmp parts.json "$w/gen/parts.json"
cmp delta.json "$w/gen/delta.json"
for t in native cam crossplot; do bounded_job bash "tools/$t.sh" "$board"; done
cmp checks/pins.json ../E912/checks/pins.json
bounded_job "$CAM" tools/lands.py "$board"
bounded_job "$PY" tools/drills.py "$board"
for t in fmr connectors process tdk_fit; do bounded_job "$CAM" "tools/$t.py" "$board"; done
bounded_job python3 -B tools/ports.py
bounded_job "$K9" pcb export glb --no-dnp --force -o "$w/layout.glb" "$board/cad/GR86_Rev1.kicad_pcb"
bounded_job "$CAM" tools/solids.py "$w/layout.glb" "$board/evidence/board.json"
bounded_job "$CAM" -B tools/artwork.py "$board"
for t in sourcing market test_sourcing; do bounded_job python3 -B "tools/$t.py"; done
bounded_job python3 -B tools/supply_readback.py "$board"
sha256sum --quiet -c SHA256SUMS
cd "$B"
bounded_job "$CAM" -B "$R/replay_write.py" "$w/replay" "$board"
j="$w/replay/write-review.json"
cmp "$j" "$R/controlled-replay-HOLD.json"
bounded_job "$CAM" -B "$E/tools/compare.py" "$w/meter" "$board" "$j"
for t in frontier step; do bounded_job "$CAM" -B "$E/tools/compare.py" "$w/$t" "$board" "$j" "$t"; done
cd "$E"
bounded_job python3 -B tools/trial_cad.py "$w/cad15" 7443551151
bounded_job python3 -B tools/trial_cad.py "$w/cad18" 7443551181
bounded_job python3 -B tools/decision.py "$board" "$w/cad15/board" "$w/cad18/board"
bounded_job python3 -B tools/render.py "$X" "$board"
for t in assembly returns overlay; do bounded_job "$CAM" -B "tools/$t.py" "$board"; done
bounded_job python3 -B tools/supply.py
bounded_job python3 -B tools/bench.py --write
bounded_job python3 -B tools/bench.py routine-check
bounded_job python3 -B tools/package.py --write
~~~

**Blank builds.** In the same shells use the pinned [software installation](../E9/SOFTWARE.md). Set ARDUINO_CLI and ARDUINO_CLI_CONFIG to the installed 1.3.1 executable and configuration. Set ESP_CORE to the 3.3.6 platform directory. Use a short external temporary path for toolchains with path-length restrictions. Never execute flash commands during reproduction.

~~~bash
export DISPLAY_CLI="$E/tools/capture-cli.sh" DISPLAY_CONFIG="$ARDUINO_CLI_CONFIG"
export DISPLAY_FLASH_ARGS="$w/display-args" FIRMWARE_BUILD_DIR="$w/logger" BUILD_JOBS=2
cd "$X/../E9"
bounded_job bash firmware-source/firmware/rev1/build.sh
bounded_job bash display/build.sh "$w/dash"
cd "$E"
bounded_job python3 -B tools/blank.py "$w" "$ESP_CORE/tools/partitions/boot_app0.bin"
bounded_job python3 -B tools/verify.py
git -C "$root" diff --exit-code -- rev2/qualification/E914
~~~

The [operator entry](operator/TRAVELER.md) covers both dry commands and optional pre-boot readback. [Espressif image assembly](https://docs.espressif.com/projects/esptool/en/latest/esp32s3/esptool/advanced-commands.html) and the actual emitted flash arguments govern the blank layout. No port or real flash has been accessed.

### Independent work outstanding

[Assurance f452162](https://github.com/tranquilWorks/pcb-design-assurance/tree/f4521622005db5e236938035d44877eaf09a3184) was current at review. The five local recipe blobs matched GitHub. The [map](pcb-review.toml) selects one board. Selection only produced zero packets. With that checkout in ASSURANCE, from the project root, use a separate destination and authorized Linux amd64 Docker engine with the pinned image. Allow 10–30 minutes excluding download. Docker daemon access was denied here.

~~~bash
w=$(mktemp -d)
python3 -B "$ASSURANCE/tools/kicad-review/product.py" --repo "$PWD" \
  --config rev2/qualification/E914/pcb-review.toml --rev HEAD \
  --base c114051db653799d5f1d98dd63c1cb57b1a47ae0 --out "$w/packet" --all
~~~

For selection only add `--plan-only` with a new destination. For a second independent scoped readback use `git worktree add --detach "$w/second" HEAD` and `(cd "$w/second/rev2/qualification/E914" && python3 -B tools/verify.py)`, about 15 s locally. A second independent regeneration needs the full pinned environment and the focused sequence above, about 12–20 min.

**Full qualification is blocked.** There is no selected new winding, signed stack or E913-specific full campaign driver. The [exact prior two-worktree commands](../E912/VERIFICATION.md#reproduce-in-two-clean-worktrees) would qualify E912 only. Do not run the old commands and rename their receipts. First port the [driver](../E912/tools/verify.py), frozen input checks, operating-mode rejection, solver and independent adverse controls to the chosen hardware. After that port, the required entry points from the new qualified product are `python3 -B tools/verify.py integrated "$w/pass1"` and `python3 -B tools/verify.py challenge "$w/pass2"` on separate clean worktrees at one commit, then `python3 -B tools/verify.py compare "$w/pass1" "$w/pass2"`. Those commands are a future interface, unavailable here. Budget engineering time plus hours for the pair using prior job times. No integrated run was launched.

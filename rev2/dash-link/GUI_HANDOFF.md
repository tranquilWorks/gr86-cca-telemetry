# CCA Pace — owner-approved GUI handoff

**Status:** Visual direction approved 2026-12-27; implementation and physical qualification pending.  
**Target:** Waveshare ESP32-S3-Touch-LCD-4.3B-BOX (SKU 28141), 800 × 480 landscape.  
**Integration baseline:** `feature/e920-standalone-dash-link` at `ea14c508dd44d042ea2622d2eb12616e29f0beec`.  
**Approved image:** [GR86_Pace_TranquilWorks.png](GR86_Pace_TranquilWorks.png) (800 × 480; SHA-256 `c1c80e06faf3c6c5c718ef22c939ffaf5298ccdc90ee566aeeefaa32309cdff5`).

![Approved CCA Pace dashboard](GR86_Pace_TranquilWorks.png)

## Owner intent

Implement this exact visual direction as the primary dash GUI, not another design exercise. Kian selected the lap-first B concept with one distinctly colored box and fill bar per vital, using the actual TranquilWorks website palette. The OEM GR86 cluster remains the primary speed/gear/RPM instrumentation. Do not devote the auxiliary screen to another large speedometer or gear indicator. Keep the compact RPM strip for an at-a-glance reference, lap timing dominant in the center, four engine readings below, and fuel at right. Preserve the existing three operating modes; this is the presentation pass, not a redesign of the logger or PCB.

Use the PNG as a visual golden reference, not a background bitmap with burned-in sample numbers. All values and source labels must be actual widgets. The demo values illustrate the layout; they are not measured readings, approved thresholds, operating limits, or an assertion of source availability.

## Layout at native 800 × 480

Coordinates are approximate pixel bounds from the approved render (origin top-left); preserve relative typography, spacing, hierarchy and legibility rather than reproducing raster antialiasing exactly.

| Region | Bounds | Contents |
|---|---|---|
| Header | x22–778, y10–46 | Three ascending slanted TranquilWorks bars, `CCA / PACE`, actual GNSS/timing status and selected transport |
| RPM | x22–778, y52–88 | RPM label, numeric value (e.g. 6,240), 24-segment compact horizontal bar with higher-range color accents |
| Lap timing | x22–778, y100–293 | Left: lap number, current/last times; center: large signed delta, comparison basis, ahead/behind text; right: best time and fuel percentage + bar |
| Vital cards | x22/214/406/598, y303–424 | Four 180×121 rounded cards (7 px radius), padding 12 px, each label in its own accent, white numerical value, muted unit, 156×9 horizontal fill bar near y405 |
| Footer | x22–778, y435–480 | Actual CAN/transport status, page indicator if real pages exist; demo/USB SIM label only when actually simulating |

Typography: reference uses Inter regular/bold labels approx 15–19 px, Space Grotesk bold compact numeric RPM (24 px), Barlow Condensed bold for gauge values (~53 px), lap times (~40 px), delta (~111 px). Prefer equivalent legible bundled fonts if flash/renderer constraints prevent these exact faces; include OFL notices if embedding them. Keep tabular/stable-width numbers/boxes and reserve space for negative delta, 3–4 digit values and unavailable states. No clipped units or jitter as values change. Use the actual display resolution, not a scaled desktop UI.

### Brand tokens

Derived from [TranquilWorks website CSS](https://github.com/tranquilWorks/tranquilworks-dev/blob/main/app/globals.css): ink `#081114`, paper `#edf3ef`, muted `#a8b5b0`, signal `#e6ad4b`, signal-soft `#ffd486`, oxide `#e17555`, blueprint `#91bdb7`, moss `#79bea9`. Dividers `#29393b`. The mark has 3 slanted bars, first two paper, last signal.

| Card | Accent (label and fill) | Background | Border | Empty bar |
|---|---|---|---|---|
| Oil pressure | `#e6ad4b` | `#252219` | `#594729` | `#463b26` |
| Oil temperature | `#e17555` | `#281e1b` | `#623d32` | `#49332c` |
| Coolant | `#91bdb7` | `#14292c` | `#3b5d60` | `#304548` |
| Intake temperature | `#79bea9` | `#152a22` | `#38604d` | `#30463b` |
| Fuel | `#79bea9` | shared ink | none | `#29393b` |

The card accents identify measurements, **not** warning severity. For a real warning use explicit text/icon and a visually distinct treatment (e.g. full high-contrast warning border/banner), not color alone. Use existing qualified pressure validity/advisory and fault flags; do not invent oil/RPM/temperature thresholds from the mockup. Agree configurable gauge extents/shift thresholds and alarm levels separately; normalized fills = clamp((measurement - display_min)/(display_max - display_min), 0, 1). Gauge ranges are for presentation only, not an engine protection policy. Fuel range 0–100%; distinguish true zero from missing. A critical alert must be visible regardless of page, but the add-on is not a replacement for factory warning instrumentation.

## Actual data contract: preserve mode semantics

Read [bench and mode guide](README.md), [wire integration](../qualification/E920/firmware-source/firmware/rev1/protocol/INTEGRATION.md), [live catalog](../qualification/E920/firmware-source/firmware/rev1/cca_telemetry/src/protocol/live.cpp) before implementing. Work in `rev2/dash-link/dash_link/`, reusing existing receiver, routes, timer, touch and diagnostic paths. Start at [dash_link.ino](dash_link/dash_link.ino), [routes.cpp](dash_link/routes.cpp), [monitor_text.cpp](dash_link/monitor_text.cpp) and the panel/route I/O interfaces; build a typed view model from those same states and retain the diagnostic text formatter for serial/readback and regressions. The issued E9/E9.20 source is the baseline, not a file to modify for visual polish.

| Field | Current supported source and behavior |
|---|---|
| RPM | E9.20 wired catalog ID 1 (rpm); existing BLE Monitor ID 8. Reuse validated decoder, not a guessed older CAN map. |
| Oil pressure | E9.20 wired ID 2 (Pa); existing BLE Monitor ID 7 in tenths kPa; reuse calibration/fault/status logic and true zero distinction. Display psi. |
| Oil temp / coolant | E9.20 wired IDs 3/4, Celsius exponent −2; use live catalog and decoder. The branch subscribes to these channels already; the current `Route::format` text view does not expose them. Bind to fresh, valid typed samples (not parsed text). Display °F. Current full BLE negotiation only includes 8 fields: lap 1–5, speed 6, pressure 7, RPM 8. Do not present temperatures as live on Monitor until channels have been implemented and validated. |
| Intake temp / fuel level | **Requested UI slots, not currently present in the E9.20 wired live catalog or Monitor negotiation.** Render unavailable until a verified broadcast mapping and supported publisher/receiver exist. Do not use an obsolete Rev1 mapping, approximate fuel from flex/ethanol, poll the vehicle or fabricate data. If extending these fields, document provenance, units, state/age, register them with the relevant protocol, get owner review of any producer changes, and exercise all applicable transports. |
| Lap fields | Existing per-field validity/age from phone Monitor or local wired lap timer. Show mm:ss.ss, signed delta in seconds with 2 decimals. Retain underlying millisecond timing (do not suggest this precision implies actual track accuracy). |
| GPS/source indicators | Derive from real fix/status/route where exposed; no permanent green GPS FIX label or simulated status on real hardware. Phone connection is not proof of a fix or active lap. |
| Additional debug values | Preserve text diagnostics. Optional later page: verified steering angle, accelerations/grip, other catalogue values, ethanol only with valid hardware/profile. Raw brake counts are not pressure; throttle and G-G vehicle-relative orientation need actual mappings/verification. No need to add pages in this visual pass unless real navigation is defined. |

All three modes use one GUI view model with explicit source, validity, quality/advisory and sample age per field.

- `MONITOR` (full BLE): label BLE/MONITOR; RaceChrono owns both supplied vehicle fields and lap timing. Preserve negotiation, liveness, 2.5 s field expiry, disconnect clearing, and equation rejection. Do not silently use values from another route.
- `HYBRID`: label HYBRID; sensors exclusively wired and RaceChrono lap fields exclusively BLE. Independent loss of the phone clears laps, loss of wire clears sensor readings. No cross-source fallback.
- `WIRED`: label RS485 (existing WIRED selection/serial command); sensors plus local GNSS lap timer on the display. **Current standalone timer only provides completed-lap `LAST-BEST`, not live predictive delta.** Use center label `LAST VS PRIOR BEST` and completed-lap delta (show unavailable before sufficient laps), or show a neutral `—` for live delta until a verified standalone predictor exists. Never present a last-lap result as live pace, and do not reinterpret “delta to best” if RaceChrono is comparing a different reference lap. Use `DELTA TO REF` when comparison basis is unknown; preserve current, last, session best and lap number. Live pace layout remains the desired end-state, not permission to invent interpolation.
- Retain earlier PHONE/DASH compatibility and diagnostics, including startup/reconnect behavior. Preserve two-finger mode cycle, single tap line-set only when appropriate, and existing clear/mark gestures/serial commands. If exposing page switching, use a distinguishable gesture/control that cannot accidentally change mode, mark or clear a track. Do not introduce touch-dependent actions during driving.

## Implementation requirements

1. Bind widgets to existing normalized data; keep per-field age and validity gates independent of render cadence. Use established CCA freshness limits and existing pressure advisory rules without weakening them. In wired/hybrid specifically, use the existing `joined && wire.pressureVisible(t)` gate in [routes.cpp](dash_link/routes.cpp) for the pressure number **and bar**, and preserve the issued LOW/advisory/fault handling. No easing, hold-last-value, or independently cached bar can survive a withdrawal. Preserve the issued E9 pressure optical-expiry and fresh-change physical acceptance tests; do not treat the new render as qualifying them. Invalid/unavailable/stale data = visible `—` and empty/muted track, with warning/status text as appropriate; valid zero remains numeric 0. No fabricated or retained stale number; no silent source fallback.
2. Unit conversions in one presentation layer, after validity checks (Pa → psi ÷ 6894.757; tenth kPa → psi with documented scaling; Celsius → Fahrenheit); prevent double conversion. Retain internal accuracy, round only display. Clamp fill geometry without clamping the displayed numerical value. Unit labels must agree with all values, including faults.
3. Fixed-size labels and bounded rendering; updating gauges must not block BLE/UART or timing, interfere with RS-485 poll windows, cause WDT resets or exhaust memory. Reuse existing display stack and scheduler; profile before changing library/transport; don't import an expensive UI framework solely for the mockup. Draw static elements once, update changed regions, ensure bounded queues and avoid repeated allocation per frame. Choose measured refresh cadence suited to display and actual sample rates.
4. Ensure actual status labels distinguish SIM and hardware, route link loss, GPS unavailable, no line, armed, active session, and comparison availability. In production no fake demo or time values. No mode changes, ECU writes, active diagnostic requests, hardware changes, PCB manufacture or E9.20 production release are authorized by this handoff.

## Definition of done for the GUI implementer

- Reproduce the supplied design at native resolution. Provide screenshots for the representative demo state (same fields/colors/relative sizes), a negative and positive delta, neutral/unavailable comparison, missing/stale oil/temp/fuel/intake, real-zero pressure, warning/advisory, no GNSS, and each active mode. Add render/format tests for extreme values, units, long lap times, no overlaps, clamped bars and stable layout. Capture the actual render, not a regenerated concept PNG.
- Exercise all existing regression tests first and after changes: `bash rev2/dash-link/check.sh /tmp/cca-notifications.txt /tmp/three-node.txt` and `python3 rev2/dash-link/sim/run.py --replay /tmp/cca-notifications.txt`; preserve the three-node replay, wire timing, GPS, disconnect/reconnect, local lap timing and NVS gesture cases.
- Build both targets with the documented pinned toolchain and existing entry point: `bash rev2/dash-link/build.sh /tmp/gr86-display-build dash_link`, `bash rev2/dash-link/build.sh /tmp/gr86-sender-build bench_cca`. Preserve actual flash package and bench path. Exercise the spare S3's synthetic changing signals, including faults and link loss. Clearly label demo data and do not weaken validations to fill cards.
- Record observed flash/PSRAM/heap, CPU/render latency/refresh, dropped packets, and diagnostics under each route; distinguish host simulation from physical performance. On the purchased display, verify touch/mode behavior and readability with controlled brightness (including sunlight/night), actual RaceChrono negotiation, wired/USB and differential link bring-up. Closed-course timing accuracy and physical instrument function remain unqualified until measured.
- Commit GUI changes to the dash integration branch only, with screenshots and test evidence. Preserve existing production PCB/firmware hold and no merge/release without review. Report which requested fields actually resolve per route, explicit gaps/remediation, and what remains hardware-only.

**Next action:** implement the approved Pace GUI as the primary display on the existing three-route candidate. Treat the PNG as the appearance contract; preserve the proven link behavior and show unsupported values honestly. The bench may use representative synthetic samples for visual development, but must not confuse those with validated vehicle signals.

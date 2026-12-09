// Conditional clock and shutdown screen. Run with Node; see clock-review.md.
"use strict";

const {dividerCases, fallingTrip, timing} = require("./screen.cjs");

const frequencyNominal = 1e6 * 50 / 58.3;
const sourceError = 0.022;
const resistanceError = 0.005;
const cycleAllowance = 0.0075; // Period sensitivity; no guaranteed peak jitter was found.
const rcAverage = [
  frequencyNominal * (1 - sourceError) / (1 + resistanceError),
  frequencyNominal * (1 + sourceError) / (1 - resistanceError)
];
const rcCycle = [rcAverage[0] / (1 + cycleAllowance), rcAverage[1] / (1 - cycleAllowance)];
const dividedHz = 13.56e6 / 16;
const oscillatorError = 0.00012; // 20 ppm part plus 100 ppm reserve.
const clockAverage = [dividedHz * (1 - oscillatorError), dividedHz * (1 + oscillatorError)];
const endpointSpreadNs = 23 - 1; // CK to QD, 3.3 V +/-0.3 V, 15 pF, -40..125 C.
const otherPeriodErrorNs = 2; // Assumed per divided cycle at the SYNC pin.
const clockCycle = [
  1e9 / (1e9 / clockAverage[0] + endpointSpreadNs + otherPeriodErrorNs),
  1e9 / (1e9 / clockAverage[1] - endpointSpreadNs - otherPeriodErrorNs)
];
const clocks = {previous: [891000, 909000], resistor_set: rcCycle, divided: clockCycle};
const floors = [0, 6, 6.5, 7, 7.5, 7.9, 8, 9.5];
const capacitors = {trial_100p: 120e-12, control_10n: 10.22e-9};
const delaysNs = [0, 200, 1000]; // EN crossing to last possible gate drive, assumed.
const windingChoices = [[10, 0.0165], [22, 0.037], [33, 0.058]];
function hotWindingDrop(dcr) {
  return 1.10 * dcr * (1 + 0.00393 * 125);
}
const trialWindingDrop = hotWindingDrop(windingChoices[1][1]);
const maxOn = 1000;
const minOff = 200;

function assert(test, description) {
  if (!test) throw new Error(description);
}

function extreme(values) {
  return [Math.min(...values), Math.max(...values)];
}

function numbers(values) {
  return values.map(value => typeof value === "number" ? value.toFixed(6) : value).join(",");
}

// At the low-line boundary both 0.20 V switch drops maximize duty.
function minimumVin(freqs, windingDrop = 0.035) {
  const maxDuty = Math.min(maxOn * freqs[0] / 1e9, 1 - minOff * freqs[1] / 1e9);
  return (5.1 + windingDrop + 0.20) / maxDuty;
}

function timeToVoltage(floor, rampMs, level) {
  return rampMs * 1e6 * (16 - level) / (16 - floor);
}

function cutoffNs(divider, floor, rampMs, capacitance) {
  const trip = fallingTrip(divider, floor, rampMs, capacitance);
  if (!trip) return null;
  return timeToVoltage(floor, rampMs, divider.falling) + trip.delayUs * 1000;
}

function clockReport() {
  const rows = ["clock,condition,metric,min,max,unit"];
  const row = (clock, at, metric, values, unit) =>
    rows.push(numbers([clock, at, metric, ...extreme(values), unit]));
  row("resistor_set", "locked", "mean_frequency", rcAverage, "Hz");
  row("divided", "locked", "mean_frequency", clockAverage, "Hz");
  for (const [name, freqs] of Object.entries(clocks)) {
    row(name, "locked", "single_cycle_effective_frequency", freqs, "Hz");
    row(name, "low_line", "conditional_min_VIN", [minimumVin(freqs)], "V");
    for (const vin of [6, 6.5, 7, 7.5, 7.9382, 8.275235, 16, 20.39521, 100]) {
      const {onNs, offNs} = timing(vin, freqs);
      row(name, vin + "V", "requested_on", onNs, "ns");
      row(name, vin + "V", "requested_off", offNs, "ns");
    }
  }
  row("divided_22u", "low_line", "conditional_min_VIN", [minimumVin(clockCycle, trialWindingDrop)], "V");
  for (const vin of [6, 6.5, 7.5, 7.9382, 8.275235, 16, 20.39521]) {
    const t = timing(vin, clockCycle, trialWindingDrop);
    row("divided_22u", vin + "V", "requested_on", t.onNs, "ns");
    row("divided_22u", vin + "V", "requested_off", t.offNs, "ns");
  }
  const peakDuty = Math.max(...timing(6.5, [1e9]).onNs); // A 1 ns period returns the duty numerically.
  row("any", "6.5V", "permitted_effective_frequency", [peakDuty * 1e9 / maxOn,
    (1 - peakDuty) * 1e9 / minOff], "Hz");
  const trial = timing(6.5, clockCycle);
  assert(Math.min(...timing(6.5, clocks.previous).offNs) < minOff, "Lost original failing 6.5 V case");
  assert(Math.max(...trial.onNs) <= maxOn && Math.min(...trial.offNs) >= minOff, "Proposed 6.5 V timing fails");
  assert(clockCycle[1] <= 1e6 && Math.min(...timing(20.39521, clockCycle).onNs) > 60, "Protected high-line failure");
  assert(Math.max(...timing(6, [1e9]).onNs) > maxOn / (maxOn + minOff), "Lost infeasible 6 V control");
  return rows.join("\n") + "\n";
}

// Counts across ALL phases of a periodic clock during [start, stop).
// Counts phase opportunities, including an edge at start and excluding one at inhibit.
function exposureReport() {
  const rows = ["capacitor,ramp_ms,floor_V,disable_delay_ns,EN_trips_of_16,min_EN_time_ns,max_EN_time_ns,min_edges_below_timing_floor,max_edges_below_timing_floor,min_edges_after_step,max_edges_after_step"];
  const boundary = minimumVin(clockCycle, trialWindingDrop);
  for (const [name, cap] of Object.entries(capacitors)) {
    for (const ramp of [0, 1, 10]) {
      for (const floor of floors) {
        const trips = dividerCases().map(d => cutoffNs(d, floor, ramp, cap)).filter(t => t !== null);
        for (const delay of delaysNs) {
          const below = [];
          const afterStep = [];
          for (const trip of trips) {
            const end = trip + delay;
            const atRisk = floor < boundary ? Math.max(0, end - timeToVoltage(floor, ramp, boundary)) : 0;
            below.push(Math.floor(atRisk * clockCycle[0] / 1e9), Math.ceil(atRisk * clockCycle[1] / 1e9));
            if (ramp === 0) afterStep.push(Math.floor(end * clockCycle[0] / 1e9), Math.ceil(end * clockCycle[1] / 1e9));
          }
          assert(floor >= boundary || trips.length === 16, "Unbounded dwell below timing floor");
          const span = values => values.length ? extreme(values) : ["", ""];
          rows.push(numbers([name, ramp, floor, delay, trips.length, ...span(trips), ...span(below), ...span(afterStep)]));
        }
      }
    }
  }
  return rows.join("\n") + "\n";
}

// Illustrative high-duty response after an ideal step. Consider both holding the
// old 16 V command and immediately demanding the new equilibrium duty.
// A real compensator can transiently demand a value outside either trajectory.
function phaseReport() {
  const rows = ["phase_id,first_edge_ns,rising_edge_ns,command,requested_on_ns,gate_start_ns,gate_end_ns,high_during_sag_ns,cutoff_ns"];
  const floor = 6.5;
  const f = clockCycle[1];
  const period = 1e9 / f;
  const cutoff = Math.max(...dividerCases().map(d => cutoffNs(d, floor, 0, capacitors.trial_100p))) + Math.max(...delaysNs);
  const widthAt = vin => Math.max(...timing(vin, [f], trialWindingDrop).onNs);
  const oldWidth = widthAt(16);
  const postWidth = widthAt(floor);
  const offsets = Array.from({length: 64}, (_, index) => ["p" + index, index * period / 64]);
  const lastPhase = cutoff % period;
  for (const delta of [-0.001, 0, 0.001]) offsets.push(["last_" + delta, lastPhase + delta]);
  for (const d of dividerCases()) {
    const tauNs = 1e9 * capacitors.trial_100p * d.top * d.bottom / (d.top + d.bottom);
    const exactStepNs = tauNs * Math.log((16 - floor) / (d.falling - floor));
    assert(Math.abs(cutoffNs(d, floor, 0, capacitors.trial_100p) - exactStepNs) < 1e-6,
      "Step crossing disagrees with the closed-form RC solution");
  }
  const counts = [];
  for (const [id, phase] of offsets) {
    let admitted = 0;
    for (let i = -1; i <= Math.ceil(cutoff / period); i++) {
      const start = phase + i * period;
      // Pin exact alignment to the event to avoid a floating-point equality changing the decision.
      const edge = Math.abs(start - cutoff) < 1e-8 ? cutoff : start;
      if (edge >= 0 && edge < cutoff) admitted++;
      for (const mode of ["held_16V", "immediate_CCM"]) {
        const requested = edge < 0 || mode === "held_16V" ? oldWidth : postWidth;
        const accepted = edge < cutoff;
        const end = Math.min(edge + requested, cutoff);
        if (edge + requested < 0 || edge >= cutoff + period) continue;
        rows.push(numbers([id, phase, edge, mode, requested, accepted ? edge : "",
          accepted ? end : "", accepted ? Math.max(0, end - Math.max(edge, 0)) : 0, cutoff]));
      }
    }
    if (id === "last_-0.001") assert(admitted === Math.ceil(cutoff / period), "Lost edge just before cutoff");
    if (id === "last_0" || id === "last_0.001") assert(admitted === Math.floor(cutoff / period), "Edge at/after cutoff counted");
    counts.push(admitted);
  }
  assert(Math.min(...counts) === Math.floor(cutoff / period) &&
         Math.max(...counts) === Math.ceil(cutoff / period), "Phase trace misses an edge-count extremum");
  const fineCounts = [];
  for (let i = 0; i < 1024; i++) fineCounts.push(Math.ceil((cutoff - i * period / 1024) / period));
  assert(Math.min(...fineCounts) === Math.min(...counts) && Math.max(...fineCounts) === Math.max(...counts),
    "Refining clock phase from 64 to 1024 samples changed the count extrema");
  assert(cutoffNs(dividerCases()[0], floor, 0, capacitors.control_10n) >
    50 * cutoffNs(dividerCases()[0], floor, 0, capacitors.trial_100p), "Lost slow-enable control");
  return rows.join("\n") + "\n";
}


// Fault-current feasibility for the locked clock. VOUT >= 0 and nonnegative
// turn-on current are assumed. Use a full longest cycle plus 20 ns for the
// high-side interval, which also covers startup before the rail is in band.
function stageReport() {
  const rows = ["L_uH,RILIM_ohm,valley_min_A,valley_max_A,L_eff_min_uH,one_pulse_peak_bound_A,winding_drop_V,max_6p5V_on_ns,min_6p5V_off_ns,peak_and_timing_fit"];
  for (const [inductance, maxDcr] of windingChoices) {
    for (const rset of [360, 510, 620, 750, 1000]) {
      const rTolerance = 0.01 + 100e-6 * 125;
      const senseTolerance = 0.01 + 75e-6 * 125;
      const sense = 0.033;
      // Include 1 mV extra error on the Kelvin measurement each way.
      const valleyMin = (90e-6 * rset * (1 - rTolerance) - 0.0035 - 0.001) / (sense * (1 + senseTolerance));
      const valleyMax = (110e-6 * rset * (1 + rTolerance) + 0.008 + 0.001) / (sense * (1 - senseTolerance));
      const effectiveL = inductance * 0.80 * 0.90; // -20% tolerance, additional -10% bias/thermal sensitivity.
      const pulseUs = 1e6 / clockCycle[0] + 0.020;
      const peak = valleyMax + 20.39521 * pulseUs / effectiveL;
      // Settled CCM winding loss at 1.10 A mean and a 125 C rise from 25 C.
      const windingDrop = hotWindingDrop(maxDcr);
      const {onNs, offNs} = timing(6.5, clockCycle, windingDrop);
      const longestOn = Math.max(...onNs);
      const shortestOff = Math.min(...offNs);
      const fits = valleyMin > 1.10 && peak < 3.7 && longestOn <= maxOn && shortestOff >= minOff;
      rows.push(numbers([inductance, rset, valleyMin, valleyMax, effectiveL, peak, windingDrop,
        longestOn, shortestOff, fits ? "yes" : "no"]));
      if (inductance === 22 && rset === 510) assert(fits, "22 uH/510 ohm no longer meets the screen");
      if (inductance === 10 && rset === 510) assert(peak >= 3.7, "Missing original winding stress control");
      if (inductance === 33 && rset === 510) assert(shortestOff < minOff, "Missing winding loss control");
      if (rset === 360) assert(valleyMin < 0.99, "Missing early current-limit control");
    }
  }
  return rows.join("\n") + "\n";
}

const reports = {clock: clockReport, exposure: exposureReport, phase: phaseReport, stage: stageReport};
if (require.main === module) {
  const name = process.argv[2];
  if (!Object.prototype.hasOwnProperty.call(reports, name)) throw new Error("Choose clock, exposure, phase or stage");
  process.stdout.write(reports[name]());
}
module.exports = reports;

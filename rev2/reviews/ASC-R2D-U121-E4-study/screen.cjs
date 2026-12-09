// Run with Node from the review directory. The CSV is written to stdout.
// Conditional design screen. Timing comparisons apply to settled CCM only.
"use strict";

const corners = [-1, 1];
const clockHz = [891000, 909000];
const voltLimit = {low: 4.9, high: 5.1};
const feedbackLimits = [0.792, 0.808];
const minOnNs = 60;
const minOffNs = 200;
const maxOnNs = 1000;
const maxSwitchDrop = 0.20;
const maxWindingDrop = 0.035;

function tolerance(nominal, fraction) {
  return corners.map(sign => nominal * (1 + sign * fraction));
}

function parallel(a, b) {
  return a * b / (a + b);
}

function dividerCases() {
  const cases = [];
  for (const top of tolerance(30100, 0.005)) {
    for (const bottom of tolerance(5760, 0.005)) {
      for (const threshold of [1.164, 1.236]) {
        for (const hysteresis of [9e-6, 11e-6]) {
          const rising = threshold * (1 + top / bottom);
          cases.push({top, bottom, rising, falling: rising - top * hysteresis});
        }
      }
    }
  }
  return cases;
}

function feedback(bottomNominal) {
  const volts = [];
  const shunt = [];
  for (const ref of feedbackLimits) {
    for (const vz of [2.490, 2.510]) {
      for (const upper of tolerance(2490, 0.0006)) {
        for (const lower of tolerance(bottomNominal, 0.0006)) {
          for (const bypass of tolerance(22000, 0.02)) {
            for (const bias of [-0.2e-6, 0.2e-6]) {
              // Vz is the assumed shunt intercept. Include its 0.275-ohm slope.
              const upperCurrent = ref / lower + bias;
              const shuntCurrent = (upperCurrent - vz / bypass) / (1 + 0.275 / bypass);
              shunt.push(1000 * shuntCurrent);
              volts.push(ref + upperCurrent * upper + vz + 0.275 * shuntCurrent);
            }
          }
        }
      }
    }
  }
  return {volts, shunt};
}

function timing(vin, clocks = clockHz, windingLimit = maxWindingDrop) {
  const onNs = [];
  const offNs = [];
  for (const f of clocks) {
    for (const rail of [voltLimit.low, voltLimit.high]) {
      for (const highDrop of [0, maxSwitchDrop]) {
        for (const lowDrop of [0, maxSwitchDrop]) {
          for (const windingDrop of [0, windingLimit]) {
            const duty = (rail + windingDrop + lowDrop) / (vin - highDrop + lowDrop);
            onNs.push(1e9 * duty / f);
            offNs.push(1e9 * (1 - duty) / f);
          }
        }
      }
    }
  }
  return {onNs, offNs};
}

// Track the falling input in equivalent local VIN units before the first EN trip.
// During the ramp, this solves dx/dt = (VIN - x) / tau analytically.
function fallingTrip(divider, floor, rampMs, capacitance) {
  const start = 16;
  if (floor >= divider.falling) return null;
  const tau = parallel(divider.top, divider.bottom) * capacitance;
  const ramp = rampMs / 1000;
  const state = t => {
    if (!ramp) return floor + (start - floor) * Math.exp(-t / tau);
    const rampTime = Math.min(t, ramp);
    const slope = (start - floor) / ramp;
    const driven = start - slope * rampTime;
    const lag = slope * tau * -Math.expm1(-rampTime / tau);
    return t <= ramp ? driven + lag : floor + lag * Math.exp(-(t - ramp) / tau);
  };
  let low = 0;
  let high = ramp + 40 * tau;
  if (state(high) >= divider.falling) throw new Error("Trip outside search interval");
  for (let i = 0; i < 60; i++) {
    const mid = (low + high) / 2;
    if (state(mid) > divider.falling) low = mid;
    else high = mid;
  }
  const idealTrip = ramp * (start - divider.falling) / (start - floor);
  const vin = ramp ? start - (start - floor) * Math.min(high / ramp, 1) : floor;
  return {delayUs: 1e6 * (high - idealTrip), vin};
}

function run() {
  const rows = ["group,condition,metric,min,max,unit"];
  function row(group, condition, metric, values, unit) {
    rows.push([group, condition, metric, Math.min(...values).toFixed(6),
      Math.max(...values).toFixed(6), unit].join(","));
  }
  const dividers = dividerCases();
  const rising = dividers.map(c => c.rising);
  const falling = dividers.map(c => c.falling);
  row("enable", "all", "rising", rising, "V");
  row("enable", "all", "falling", falling, "V");

  const target = feedback(parallel(2340, 2340));
  const old = feedback(2340);
  row("feedback", "two_R2340_parallel", "TP122_DC", target.volts, "V");
  row("feedback", "two_R2340_parallel", "shunt_DC", target.shunt, "mA");
  row("feedback", "single_R2340_control", "TP122_DC", old.volts, "V");

  const worstAllowedDuty = Math.min(clockHz[0] * maxOnNs / 1e9,
    1 - clockHz[1] * minOffNs / 1e9);
  // Equal maximum drops at both switches maximize duty for the evaluated VIN range.
  const timingFloor = (voltLimit.high + maxWindingDrop + maxSwitchDrop) / worstAllowedDuty;
  row("timing", "conditional", "min_local_VIN", [timingFloor], "V");
  for (const vin of [6, 6.25, 6.5, Math.min(...falling), 7.121658, 7.5, 7.9382, 8.275235, 16, 20.39521, 100]) {
    const t = timing(vin);
    row("timing", vin.toFixed(6), "on", t.onNs, "ns");
    row("timing", vin.toFixed(6), "off", t.offNs, "ns");
  }
  for (const [capName, cap] of [["100p_plus_stray", 120e-12], ["10n_plus_stray", 10.22e-9]]) {
    for (const rampMs of [0, 1, 10]) {
      for (const floor of [0, 6, 6.5, 7, 7.5, 7.9, 8, 9.5]) {
        const trips = dividers.map(d => fallingTrip(d, floor, rampMs, cap)).filter(Boolean);
        const label = [capName, rampMs + "ms", floor + "V"].join("_");
        row("sag", label, "dividers_tripping", [trips.length], "of16");
        if (!trips.length) continue;
        row("sag", label, "EN_delay_after_static_crossing", trips.map(x => x.delayUs), "us");
        row("sag", label, "local_VIN_at_EN_trip", trips.map(x => x.vin), "V");
      }
    }
  }

  function check(ok, message) {
    if (!ok) throw new Error(message);
  }
  const minTiming = timing(Math.min(...falling));
  check(Math.min(...falling) > timingFloor, "No slow-sag timing margin");
  check(Math.max(...rising) < 7.9382, "EN exceeds the issued stage operating minimum");
  check(Math.min(...minTiming.onNs) > minOnNs && Math.max(...minTiming.onNs) < maxOnNs &&
    Math.min(...minTiming.offNs) >= minOffNs, "Falling threshold misses CCM timing");
  check(Math.min(...target.volts) >= voltLimit.low && Math.max(...target.volts) <= voltLimit.high &&
    Math.min(...target.shunt) >= 0.120, "Feedback candidate misses DC limits");
  check(Math.max(...old.volts) < voltLimit.low, "Unmodified divider should fail");
  check(Math.min(...timing(6.25).offNs) < minOffNs, "Deep-brownout control should fail");
  check(Math.min(...timing(100).onNs) < minOnNs, "Unprotected high-line control should fail");
  const minTripVin = cap => Math.min(...dividers.map(d => fallingTrip(d, 0, 1, cap).vin));
  check(minTripVin(120e-12) > timingFloor && minTripVin(10.22e-9) < timingFloor,
    "One-millisecond ramp should reject the original enable capacitor");
  return rows.join("\n") + "\n";
}

module.exports = {dividerCases, fallingTrip, timing, run};
if (require.main === module) process.stdout.write(run());

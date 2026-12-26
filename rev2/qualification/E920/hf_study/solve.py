"""Reproduce the U1401 switching and R128 HF HOLD tables into an empty folder."""
from functools import lru_cache
from itertools import product
import os
from pathlib import Path
import sys

for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"

from transfer import feedthrough, source, combine, crosscheck, bypasses, local, np, BUCK
from inlet import require, write
import sensor_rectifier
from sensor_edge import moving

BRANCHES = (
    ("fine", (4.7, 3.5), (.012, .8), "split", None),
    ("fine", (4.7, 3.5), (.030, 2.), "penalty", None),
    ("cold", (3.5, 3.5), (.001, .2), "structural", None),
    ("fine", (4.7, 3.5), (.012, .8), "split", (.1, .020, 1.)),
)
N = 192
SAMPLES = 8192
CARRIERS = (2.1, 2.4, 2.5, 2.7)
PATHS = ("direct", "structural", "split", "penalty")


@lru_cache(None)
def operating_point(duration, residual, diode):
    # Analyze the last passive-rectification point. The 350 mV warm case
    # exercises the last SS point immediately before the slope changes.
    c, ff = sensor_rectifier.UC
    q = sensor_rectifier.exposure((c, ff, residual, duration, diode, 0., False))
    model = sensor_rectifier.envelope(c, ff, residual, duration, diode, 0.)
    time = duration if residual else q["time_us"]
    vo, io, body, duty = model(time)[:4]
    require(body != bool(residual), "wrong switching regime")
    return vo, io, duty, time


def pulse(duration=400., residual=0., diode=.70, energy=20., edge=10., frequency=None):
    vo, io, duty, time = operating_point(duration, residual, diode)
    active = bool(residual)
    through = .070 * io if active else diode
    up = 4.65 - vo - through - io * (.080 + .030)
    f = frequency or 2. + duty
    period = 1. / f
    w = edge * .001
    on = period * duty - w
    idle = period * (1. - duty) - w
    half = up * duty / (2. * f * 1.20)
    require(min(on, idle, io - half) > 0., "edge overlap or discontinuous current")
    # Equal triangular energy packets over finite shoulders. Each carries
    # half the imposed additional charge. The linear load ramp has unchanged
    # charge relative to the ideal triangular CCM pulse.
    h = energy * .001 / (4.65 * w)
    lo, hi = io - half + .005, io + half + .005
    first, last = .5 * (.005 + lo) + h, .5 * (.005 + hi) + h
    seq = ((.5*w, .005, first), (.5*w, first, lo), (on, lo, hi),
           (.5*w, hi, last), (.5*w, last, .005), (idle, .005, .005))
    mean, sliding = moving(seq)
    require(abs(mean - (.005 + duty * io + .001 * f * energy / 4.65)) < 1e-10,
            "lost switching charge")
    return dict(ramp_us=duration, residual_V=residual, diode_V=0. if active else diode,
                edge_ns=edge, packet_nJ=energy, MHz=f, time_us=time, output_V=vo,
                output_A=io, duty=duty, cycle_A=mean, sliding_A=sliding), seq


def harmonics(seq, count=N):
    # Integrate the constant derivative of each continuous affine piece,
    # then divide by jω. The equal endpoints remove the boundary term.
    f0 = 1. / sum(t for t, _, _ in seq)
    f = f0 * np.arange(1, count + 1, dtype=float)
    z = 2j * np.pi * f
    t0 = 0.
    amp = np.zeros_like(z)
    prev = seq[-1][2]
    for t, lo, hi in seq:
        require(prev == lo and t > 0., "discontinuous or negative pulse")
        amp += f0 * ((hi-lo)/t) * np.exp(-z*t0) * (-np.expm1(-z*t)) / (z*z)
        t0 += t
        prev = hi
    return f, amp


def maximum(coeff):
    return np.fft.irfft(np.r_[0., coeff], n=SAMPLES, norm="forward").max()


def wave_checks():
    # Independent direct time integration of charge, sliding current and
    # the first 192 harmonics for representative diode and synchronous cases.
    for edge, residual, loss in product((5., 20.), (0., .35), (0., 20.)):
        row, seq = pulse(edge=edge, residual=residual, energy=loss)
        _, coef = harmonics(seq)
        n = 131072
        ends = np.cumsum([x[0] for x in seq])
        t = np.arange(n) * ends[-1] / n
        y = np.interp(t, np.r_[0., ends], [seq[0][1]] + [x[2] for x in seq])
        require(abs(np.mean(y) - row["cycle_A"]) < 1e-8, "averaging discrepancy")
        require(max(abs(np.fft.rfft(y)[1:N+1] / n - coef)) < 1e-8,
                "harmonic phase or amplitude")
        m = int(round(n * row["MHz"]))
        q = np.cumsum(np.r_[0., np.tile(y, 4)]) / (n * row["MHz"])
        observed = (q[m:] - q[:-m]).max()
        require(abs(observed - row["sliding_A"]) < 1e-5, "aperture integration")


def survey():
    f = np.array((2.10, 2.25, 2.40, 2.50, 2.55, 2.70, 5., 7.5, 10., 12.5))
    local_models = [bypasses(f, *b) for b in BRANCHES]
    for width, label, index, link in product((90, 80), ("hot", "cold"),
                                              range(1728, 2752), (.1, 1., 3.)):
        z, h = source(width, label, index, f, link)
        for i, terms in enumerate(local_models):
            g, t, _ = combine(z, h, terms)
            k = np.argmax(abs(g[:6]))
            yield dict(width=width, copper=label, index=index, common_nH=link, case=i,
                       carrier_ratio=abs(g[k]), at_MHz=f[k], at_2p5=abs(g[3]),
                       sampled_peak=max(abs(g)), drive_ohm=abs(t[k]))


def feed(row):
    return row["width"], row["copper"], row["index"], row["common_nH"]


def representatives(gains):
    for i, branch in enumerate(BRANCHES):
        selected = sorted((q for q in gains if q["case"] == i), key=lambda q:q["at_2p5"])
        if i in (0, 2):
            yield i, "median", feed(selected[len(selected)//2]), branch
        yield i, "peak", feed(selected[-1]), branch


@lru_cache(maxsize=256)
def time_grid(seq):
    ends = np.cumsum([point[0] for point in seq])
    mean = sum(t*(x+y)/2 for t, x, y in seq) / ends[-1]
    grid = np.arange(SAMPLES) * ends[-1] / SAMPLES
    slope = np.array([(y-x)/t for t, x, y in seq])
    values = np.array([y for t, x, y in seq]) - mean
    signal = np.interp(grid, np.r_[0., ends], np.r_[values[-1], values])
    frequency = np.arange(1, N+1) / ends[-1]
    phase = 2. * np.exp(2j*np.pi*ends[:, None]*frequency[None, :])
    return phase, values, signal, slope, slope[np.searchsorted(ends, grid)]


def joined(seq, f, amp, g, v, ratio, ell, n):
    # Treat the jump of L * di/dt on *both* sides of each knot exactly.
    # Restore the direct shunt fraction on each linear edge. Only the
    # residuals undergo Fourier reconstruction. This avoids interpreting
    # the Gibbs overshoot of the unadjusted voltage as a pin excursion.
    phase, values, signal, slope, derivative = time_grid(seq)
    coeff = np.vstack((amp * (g - ratio), amp * (v - 2j*np.pi*f*ell)))[:, :n]
    sample = np.fft.irfft(np.pad(coeff, ((0, 0), (1, 0))), n=SAMPLES, norm="forward")
    knots = np.real(phase[:, :n] @ coeff.T)
    ir = max(max(knots[:, 0] + values * ratio), np.max(sample[0] + signal * ratio))
    left = knots[:, 1] + slope * ell
    right = knots[:, 1] + np.roll(slope, -1) * ell
    vr = sample[1] + derivative * ell
    sag = max(np.max(vr), max(left), max(right))
    rise = -min(np.min(vr), min(left), min(right))
    # Linear interpolation on every remaining smooth interval. |f"|
    # bounds the unsampled extrema of this finite residual series only.
    errors = (2 * (2*np.pi)**2 / (8*SAMPLES**2)) * (
        np.abs(coeff) @ (np.arange(1, n+1, dtype=float)**2))
    return ir, sag, rise, errors


def metric(data, amp, z, h, f, args, seq, terminal):
    transfer, v, _ = combine(z, h, bypasses(f, *args))
    ratio, ell = feedthrough(*terminal, args)
    ir96, sag96, _, _ = joined(seq, f, amp, transfer, v, ratio, ell, 96)
    ripple, sag, rise, err = joined(seq, f, amp, transfer, v, ratio, ell, N)
    peak = data["cycle_A"] + ripple
    # 4.84 and 5.10 are R128.2 source levels with mean draw already applied.
    # Include only the local DC path here. At AC include the full upstream.
    low = 4.84 - data["cycle_A"] * local(*args).R[0, 0] - sag
    high = 5.10 + rise  # Ignore beneficial DC drop on the high side.
    require(np.isfinite([ripple, low, high]).all(), "non-finite result")
    return dict(ripple_A=ripple, contribution_A=peak, excess_A=peak-data["sliding_A"],
                low_V=low, high_V=high, sag_V=sag, direct_ratio=0. if abs(ratio)<1e-10 else ratio, effective_nH=ell*1e3,
                peak96_A=ir96, sag96_V=sag96, grid_A=err[0], grid_V=err[1],
                raw_peak48_A=maximum(transfer[:48]*amp[:48]), raw_peak192_A=maximum(transfer*amp),
                raw_sag48_V=maximum(v[:48]*amp[:48]), raw_sag192_V=maximum(v*amp),
                cycle_ok=data["cycle_A"] <= .480, sliding_ok=data["sliding_A"] <= .480,
                screen_4p68=low >= 4.68, contribution_gt_sliding=peak > data["sliding_A"])


def isolated():
    # Independent integration of the local, stiff-source branch using
    # sensor_line's state transition over each exact waveform segment.
    for i, branch in enumerate(BRANCHES):
        m = local(*branch)
        ic = np.linalg.solve(m.L[1:, 1:], m.L[1:, 0])
        ell = m.L[0, 0] - m.L[0, 1:] @ ic
        ratio = 1 - sum(ic)
        for edge, residual, energy in product((5., 10., 20.), (0., .35), (0., 20.)):
            row, seq = pulse(edge=edge, residual=residual, energy=energy)
            f, amp = harmonics(seq)
            _, g, v = bypasses(f, *branch)
            ir, sag, rise, err = joined(seq, f, amp, g, v, ratio, ell, N)
            domain = m.step(seq, cycle=True, fine=2)
            current = ir + row['cycle_A']
            low = 4.84 - row['cycle_A'] * m.R[0, 0] - sag
            high = 5.10 - row['cycle_A'] * m.R[0, 0] + rise
            yield dict(case=i, edge_ns=edge, residual_V=residual, packet_nJ=energy,
                       field_peak_A=current, exact_segment_peak_A=domain['lead_A'],
                       field_low_V=low, exact_segment_low_V=domain['low'],
                       field_high_V=high, exact_segment_high_V=domain['high'],
                       grid_A=err[0], grid_V=err[1])


def examples(gains):
    operating = ((400., 0., .6), (400., 0., .7), (400., 0., .8), (400., 0., 1.),
                 (400., .35, .7), (600., 0., 1.))
    for i, tag, (width, label, index, link), branch in representatives(gains):
        for p, w, loss, fs in product(operating, (5., 10., 20.), (0., 20.), (None, *CARRIERS)):
            data, seq = pulse(*p, loss, w, fs)
            f, a = harmonics(seq)
            z, h = source(width, label, index, f, link)
            q = metric(data, a, z, h, f, branch, seq, (width, label, index, link, "base"))
            yield dict(case=i, path=tag, width=width, copper=label, index=index,
                       common_nH=link, **data, **q)


def paths(gains):
    # Repeat the diode test at the highest carrier transfer of the first
    # split case. Challenge path, package and termination independently.
    picked = max((q for q in gains if q["case"] == 0), key=lambda q:q["carrier_ratio"])
    width, label, index, _ = feed(picked)
    carriers = np.linspace(2.1, 2.7, 121)
    for link, model in product((.1, 1., 3.), ("base", "shared_only", "L121", "open_Y_load")):
        z0, h0 = source(width, label, index, carriers, link, model)
        fixed = []
        for f in CARRIERS:
            row, seq = pulse(frequency=f)
            fk, amp = harmonics(seq)
            z, h = source(width, label, index, fk, link, model)
            fixed.append((row, amp, z, h, fk, seq))
        for case, rc, path, caps in product(("cold", "fine"),
                ((.001, .2), (.003, .1), (.012, .8), (.030, 2.)), PATHS,
                ((3.5, 3.5), (4.7, 3.5), (7., 3.5), (10., 10.))):
            args = case, caps, rc, path, None
            g = abs(combine(z0, h0, bypasses(carriers, *args))[0])
            k = np.argmax(g)
            for wave in fixed:
                q = metric(*wave[:5], args, wave[5], (width, label, index, link, model))
                row = wave[0]
                yield dict(common_nH=link, model=model, width=width, copper=label, index=index,
                           local=case, path=path, near_uF=caps[0], far_uF=caps[1], ESR=rc[0],
                           ESL_nH=rc[1], max_ratio=g[k], at_MHz=carriers[k],
                           MHz=row["MHz"], cycle_A=row["cycle_A"], sliding_A=row["sliding_A"], **q)


def checks():
    require(sys.version_info[:3] == (3, 13, 5) and np.__version__ == "2.2.4", "pinned CAM interpreter")
    f = np.geomspace(.2, 100., 700)
    for width, label, branch in product((90, 80), ("hot", "cold"), BRANCHES):
        crosscheck(width, label, 1755, f, .5, branch)
        spectral = local(*branch).spectral(f)
        _, g, t = bypasses(f, *branch)
        require(max(abs(spectral[0] - abs(t))) < 1e-8 and max(abs(spectral[1] - abs(g))) < 1e-8,
                "branch impedance")
    wave_checks()


def main(folder):
    require(folder.is_dir() and not any(folder.iterdir()) and not folder.is_relative_to(BUCK.parent),
            "use an empty output directory outside E920")
    checks()
    gains = list(survey())
    for name, rows in (("gain", gains), ("wave", examples(gains)), ("path", paths(gains)), ("cross", isolated())):
        rows = list(rows)
        write(folder / (name + "-HOLD.csv"), rows)
        print(name, len(rows), "HF combinations", flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())

"""HF current transfer of the issued excitation input into the main shunt.

Use the connected U121 terminal matrices and the U1401 three-port line.
Positive excitation current is a load. Frequencies passed to these functions
are in MHz. Only the passive network plus the prescribed U151 admittance
is retained at switching harmonics.
"""
from functools import lru_cache
import inspect
from pathlib import Path
import sys

import numpy as np

BUCK = Path(__file__).resolve().parents[1] / "buck"
sys.path.insert(0, str(BUCK))
import input_network as upstream
import sensor_line
from inlet import require


class Width80:
    """Select the issued second mesh without copying or renaming it."""

    def __truediv__(self, key):
        require(key in ("pwm-native-HOLD.csv", "pwm-terminals-HOLD.csv",
                        "pwm-returns-HOLD.csv"), "unexpected upstream table")
        return BUCK / key.replace("pwm-", "pwm80-", 1)


THIN = Width80()
MATRIX = sensor_line.read("matrix")


@lru_cache(maxsize=4096)
def network(width, label, index, unloaded=False):
    require(width in (80, 90) and label in ("hot", "cold"), "copper case")
    p = upstream.ports(BUCK if width == 90 else THIN, label)
    tag, ff, b, esr, g, fs, tau, gain, delay = upstream.grid()[index]
    require(tag == "connected", "Y disconnected")
    # Exact base C151/C152 and R415/C408/C411 assignments of ac_case.
    b = list(b)
    if label == "cold":
        b[6] = 1.
    require(b[5] in (8.127, 36.2232), "ceramic bank")
    low = b[5] == 8.127
    b[5] = 7.777 if low else 34.6632
    b = tuple(b) + (7.7 if low else 34.32, 3.564 if b[7] else 3.036,
                    .120 if low else .002)
    plant = p.plant(ff, b, esr, 0. if unloaded else g, fs, tau, gain, delay)
    # The original controller takes a Laplace frequency and returns total
    # admittance. Copy its un-reduced arrays, without executing new code or
    # changing the source function, so we can drive a named load port.
    terms = inspect.getclosurevars(plant).nonlocals
    R, L, inv = (terms[k].copy() for k in ("R", "L", "inv"))
    require(terms["ff"] == ff and len(R) in (15, 16), "changed AC model")
    # Drop only the previous single U1401 bypass. Keep the full transfer
    # resistances to adjacent loads and the shared shunt path.
    R[7, 7] -= p.d("U1401.12") * b[6] + .003
    L[7, 7] = inv[7] = 0.
    shared = p.d("R128.1") * b[6] + (.04324 if b[7] else .03666)
    require(abs(R[7, 7] - shared) < 1e-11, "unknown shunt path")
    return R, L, inv, ff, shared


def source(width, label, index, f, link, variant="base"):
    """Driving impedance and total shunt current from a unit port load."""
    require(variant in ("base", "open_Y_load", "shared_only", "L121"), "source")
    R, L, inv, ff, shared = network(width, label, index, variant == "open_Y_load")
    n = len(R)
    s = 2j * np.pi * f[:, None, None] * 1e6
    z = R + s * L
    if variant == "shared_only":
        z[:, 7, 8:] = shared
        z[:, 8:, 7] = shared
    z[:, 7:, 7:] += link * s * 1e-9
    ix = np.arange(n)
    z[:, ix, ix] += inv / s[:, :, 0]
    z[:, 6, 6] += 1 / (1e-4 + s[:, 0, 0] * ff * 1e-12)
    A = np.zeros((len(f), n + 1, n + 1), complex)
    A[:, :n, :n] = z
    A[:, :n, n] = -1.
    A[:, n, :n] = 1.
    # The base current-source approximation is open at AC, with L121
    # explicitly shorted at its far end in a separate test.
    if variant == "L121":
        A[:, n, n] = 1 / (22e-6 * s[:, 0, 0])
    row = A[:, 7, :].copy()
    A[:, 7, :] = 0.
    A[:, 7, 7] = 1.
    rhs = np.zeros((len(f), n + 1, 1))
    rhs[:, 7, 0] = 1.
    vals = np.linalg.solve(A, rhs)[..., 0]
    require(np.max(np.abs(vals[:, 7] - 1.)) < 1e-8, "port current")
    kcl = vals[:, :n].sum(axis=1) + vals[:, n] * A[:, n, n]
    require(np.max(np.abs(kcl)) < 1e-8, "upstream current balance")
    return np.sum(row * vals, axis=1), vals[:, 7:n].sum(axis=1)


@lru_cache(maxsize=256)
def local(case, caps, rc, mode, extra):
    return sensor_line.Network(sensor_line.coefficients(MATRIX, case), caps, rc, mode, extra)


def bypasses(f, *args):
    """Source-terminal admittance, reverse current ratio, local impedance."""
    m = local(*args)
    s = 2j * np.pi * f[:, None, None]
    z = m.R + m.L * s
    q = z[:, 1:, 1:] + np.diag(1 / m.c) / s
    inv = np.linalg.inv(q)
    ic = (inv @ z[:, 1:, 0:1])[:, :, 0]
    t = z[:, 0, 0] - np.sum(z[:, 0, 1:] * ic, axis=1)
    require(np.min(t.real) > -1e-8, "negative local driving resistance")
    return inv.sum(axis=(1, 2)), 1. - ic.sum(axis=1), t


def combine(Z, H, local_terms):
    """Connect the passive reciprocal three-port by Schur reduction."""
    y, g, t = local_terms
    rel = g / (1. + y * Z)
    return H * rel, t + g * Z * rel, rel


def crosscheck(width, label, index, f, link, args):
    """Also solve directly with the capacitor terminals in the original MNA."""
    a, b, _ = combine(*source(width, label, index, f, link), bypasses(f, *args))
    R, L, inv, ff, _ = network(width, label, index)
    m = local(*args)
    n = len(R)
    order = list(range(n)) + [7] * m.n
    ix = [7] + list(range(n, n + m.n))
    v = 2j * np.pi * f[:, None, None]
    z = R + v * 1e6 * L
    z[:, 7:, 7:] += link * v * 1e-3
    j = np.arange(n)
    z[:, j, j] += inv / (v[:, :, 0] * 1e6)
    z[:, 6, 6] += 1 / (1e-4 + v[:, 0, 0] * ff * 1e-6)
    z = z[:, order, :][:, :, order]
    for i, ri in enumerate(ix):
        for j, rj in enumerate(ix):
            z[:, ri, rj] += m.R[i, j] + v[:, 0, 0] * m.L[i, j]
        if i:
            z[:, ri, ri] += 1 / (v[:, 0, 0] * m.c[i - 1])
    left = z[:, 7, :].copy()
    h = n + m.n
    X = np.zeros((len(f), h + 1, h + 1), complex)
    X[:, :h, :h] = z
    X[:, :h, h] = -1.
    X[:, h, :h] = 1.
    X[:, 7, :] = 0.
    X[:, 7, 7] = 1.
    u = np.linalg.solve(X, np.eye(h + 1)[:, 7:8])[..., 0]
    r = u[:, 7:h].sum(axis=1)
    out = np.sum(left * u[:, :h], axis=1) - u[:, h]
    require(np.max(abs(a - r)) < 1e-8 and np.max(abs(b - out)) < 1e-8, "full matrix mismatch")


@lru_cache(maxsize=None)
def feedthrough(width, label, index, link, variant, args):
    """The exact instantaneous current split and series inductance.

    Minimize magnetic energy for 1 A, with the full set of route mutuals.
    Purely resistive parallel paths can exchange current without changing
    this energy. The total current through the positive shunt inductance
    and the external drive voltage are unique.
    """
    m = local(*args)
    L = network(width, label, index, variant == "open_Y_load")[1] * 1e6
    L[7:, 7:] += link * .001
    ix = [7] + list(range(len(L), len(L) + m.n))
    order = list(range(len(L))) + [7] * m.n
    L = L[np.ix_(order, order)]
    L[np.ix_(ix, ix)] += m.L
    # A shorted far end at L121 adds 22 uH times the square of total
    # terminal current. The base test instead enforces zero total current.
    n = len(L)
    C = np.eye(n)[7:8]
    if variant == "L121":
        L += 22.
    else:
        C = np.vstack((C, np.ones_like(C)))
    A = np.block([[L, -C.T], [C, np.zeros((len(C), len(C)))]])
    rhs = np.eye(len(A))[:, n]
    x = np.linalg.lstsq(A, rhs, rcond=1e-11)[0]
    require(max(abs(A @ x - rhs)) < 1e-8 and x[n] > 0., "inductive limit")
    require(abs(x[:n] @ L @ x[:n] - x[n]) < 1e-9, "magnetic energy")
    return x[7:n].sum(), x[n]

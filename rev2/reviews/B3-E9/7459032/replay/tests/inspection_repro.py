"""From rev2/qualification/E919 at 7459032, run python3 -B /path/to/inspection_repro.py.
Default checks the retention function alone. Add --staged for the full checkout's
bench adapter. Exit zero reproduces historical decisions, including false passes.
"""
import argparse
import ast
from decimal import Decimal, InvalidOperation
import math
from pathlib import Path
import sys
import tempfile


def functions(src, names):
    tree = ast.parse(src.read_text())
    tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    assert {n.name for n in tree.body} == set(names)
    return tree


def standalone(e):
    # Apply the four retention edits in the project's own adapter to its inherited
    # inspector. Other inspection controls and full-traveler checks are out of scope.
    sys.path.insert(0, str(e / "operator"))
    import rails
    base = e.with_name("E9") / "bench/first-article/inspect_run.py"
    adapter = e / "tools/native_stage.py"
    src = base.read_text()
    edits = functions(adapter, {"inspector"}).body[0].body
    calls = [stmt for stmt in edits if stmt.lineno in (160, 161, 162, 165)]
    assert len(calls) == 4

    def change(s, old, new):
        assert s.count(old) == 1
        return s.replace(old, new)

    env = dict(s=src, change=change, rails=rails, Decimal=Decimal,
               InvalidOperation=InvalidOperation, math=math)
    exec(compile(ast.Module(body=calls, type_ignores=[]), str(adapter), "exec"), env)
    tree = ast.parse(env["s"])
    names = {"check", "finite", "D", "retention"}
    tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    exec(compile(tree, str(base), "exec"), env)
    return env["retention"]


def exercise(e, retention):
    fixture = e / "tools/dry_unit.py"
    env = {}
    exec(compile(functions(fixture, {"charge_trace"}), str(fixture), "exec"), env)
    rows = list(env["charge_trace"]("retained"))
    assert len(rows) == 2303
    assert retention(rows, "retained", .01) == 2.14
    print("A03 control 2.140 V")
    for label, fault, reason in [
        ("energized U405", dict(u405_in_min_V=4.8, u405_in_max_V=4.9,
                               u405_en_min_V=3.3, u405_en_max_V=3.3), "charger enable"),
        ("empty C407", dict(c407_min_V=.001, c407_max_V=.01), "inconsistent R412"),
    ]:
        trial = [dict(r, **fault) if r["start_s"] >= 0 else r for r in rows]
        try:
            retention(trial, "retained", .01)
        except ValueError as exc:
            assert reason in str(exc), exc
            print(f"A03 rejected {label}")
        else:
            raise AssertionError(label)

    high, step = [], []
    for r in rows:
        a, b = r.copy(), r.copy()
        high.append(a)
        step.append(b)
        if r["start_s"] < 0:
            continue
        # Pin and capacitor readings agree with a 15.20 mV Kelvin drop.
        a.update(r412_drop_min_mV=15.2, r412_drop_max_mV=15.2, r412_error_mV=.1)
        for edge, t in (("min", r["end_s"]), ("max", r["start_s"])):
            a[f"backup_{edge}_V"] = r[f"c407_{edge}_V"] - .0152
            # Slow the initial decay. At 1500.01 s remove the offset in one
            # second, preserving coincident C407, U405 and receiver extrema.
            for node in ("c407", "u405_out", "backup"):
                b[f"{node}_{edge}_V"] += .2*t/1500 if t <= 1500.01 else 0

    worst = retention(high, "retained", .01)
    assert worst == 2.138
    print(f"A03 false pass at {worst:.3f} V, R412 upper {15.30*1000/319.11:.3f} uA > 45 uA")
    worst = retention(step, "retained", .01)
    bin_ = next(r for r in step if r["start_s"] == 1500.01)
    delta = (bin_["c407_max_V"] - bin_["c407_min_V"])*1000
    limit = 20 + .164 + .205/.2961  # Two voltage errors, ESR, one second of draw.
    assert worst == 2.14 and delta > limit
    print(f"A03 false pass at {worst:.3f} V, 1 s C407 drop {delta:.3f} mV > {limit:.3f} mV")


def main():
    if not __debug__:
        raise SystemExit("Enable Python assertions")
    sys.dont_write_bytecode = True
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staged", action="store_true")
    e = Path.cwd()
    if parser.parse_args().staged:
        sys.path.insert(0, str(e / "tools"))
        import bench
        with tempfile.TemporaryDirectory() as tmp:
            staged = bench.scope["stage"](Path(tmp) / "E919")
            sys.path.insert(0, str(staged))
            import inspect_run
            exercise(e, inspect_run.retention)
    else:
        exercise(e, standalone(e))


if __name__ == "__main__":
    main()

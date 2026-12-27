"""Build an isolated JLC061621-7628 engineering trial. Never issue a file for fab."""

from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import sys

E = Path(__file__).resolve().parents[2]
PCB = Path("cad/GR86_Rev1.kicad_pcb")
SOURCE = "f79bf9eea6fd3c5834a2e32e804448757c8d59034c189308514750a7bc5fd741"
TRIAL = "98dae20006828b12eaef90bca3c64457870a179a1d9667f0e372316a4cc4758e"
EXTRACT = "b8d0ae67a47baf0d4e98c7b79b8848c046a43691efb2b42127163ec4a49c8bd3"
Z = (0, 0.253, 0.533, 0.969, 1.249, 1.502)
LAYERS = [
    0.01,
    0.07,
    0.203,
    0.030,
    0.25,
    0.03,
    0.406,
    0.03,
    0.25,
    0.03,
    0.203,
    0.07,
    0.01,
]
NAMES = {
    94: "3V3_ENABLE",
    168: "CAN2_SCK",
    170: "CAN2_INT_MCU",
    204: "USB_DP",
    205: "USB_DM",
}

# Keep existing 45-degree exits. Move the two enable vias with both fan-outs.
MOVES = {
    94: {
        "50 41.9": "50.09 41.81",
        "51.4 40.1": "51.5 40.1",
        "51.25 40.25": "51.35 40.25",
        "50 41.5": "50.09 41.51",
    },
    168: {
        "49.4393 41.2115": "49.5293 41.2665",
        "49.4393 45.8478": "49.5293 45.9378",
        "63.7208 26.93": "63.8658 26.93",
    },
    170: {
        "65.65 24.305": "65.51 24.305",
        "60.275 29.68": "60.135 29.68",
        "51.5 38.455": "51.5 38.333",
        "48.8389 41.1161": "48.8389 40.9941",
    },
}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def geometry(work):
    assert digest(work / PCB) == TRIAL
    path = work / "evidence/board.json"
    assert digest(path) == EXTRACT
    return json.loads(path.read_bytes())


def edit(pcb):
    s = pcb.read_text()
    for i, n in NAMES.items():
        assert f'(net {i} "{n}")' in s
    edits = Counter()
    touched = Counter()

    def change(m):
        block = m[0]
        net = int(re.search(r"\(net (\d+)\)", block)[1])
        if net not in NAMES:
            return block
        for xy, new in MOVES.get(net, {}).items():
            block, num = re.subn(
                r"\((start|end|at) " + re.escape(xy) + r"\)", r"(\1 " + new + ")", block
            )
            if num:
                assert num == 1
                edits[xy] += 1
        if '(layer "In3.Cu")' in block and net in (204, 205, 168):
            old = "0.2" if net == 168 else "0.15"
            assert block.count(f"(width {old})") == 1
            block = block.replace(f"(width {old})", "(width 0.18)")
        if block != m[0]:
            touched[m[1], net] += 1
        return block

    s = re.sub(r"(?ms)^\t\((segment|via)\n.*?^\t\)", change, s)
    assert edits == {
        xy: 3 if xy in ("50 41.9", "51.4 40.1") else 2
        for rows in MOVES.values()
        for xy in rows
    }
    assert touched["via", 94] == 2 and touched["segment", 168] == 13
    assert touched["segment", 204] + touched["segment", 205] == 8
    stack, remaining = s.split("(copper_finish", 1)
    for old, new, count in [
        ("0.035", "0.03", 4),
        ("0.16", "0.25", 2),
        ("0.574", "0.406", 1),
    ]:
        term = f"(thickness {old})"
        assert stack.count(term) == count
        stack = stack.replace(term, f"(thickness {new})")
    assert [
        float(v)
        for v in re.findall(r"\(thickness ([.\d]+)\)", stack.split("(stackup", 1)[1])
    ] == LAYERS
    pcb.write_text(stack + "(copper_finish" + remaining)
    print("Edited records", sorted(touched.items()), flush=True)


def build(work):
    assert __debug__ and not work.exists() and not work.is_relative_to(E.parents[2])
    assert digest(E / PCB) == SOURCE
    shutil.copytree(
        E / "cad", work / "cad", ignore=shutil.ignore_patterns("*.lck", "*.kicad_prl")
    )
    p = work / PCB
    edit(p)

    def run(*args):
        return subprocess.run(
            args, check=True, cwd=work, stdout=subprocess.PIPE, text=True
        ).stdout

    for v in (10, 9):
        cli = os.environ[f"K{v}"]
        assert run(cli, "version").strip() == {10: "10.0.6", 9: "9.0.9"}[v]
        if v == 9:
            run(os.environ["PY"], "-B", E / "design/refill.py", p)
            assert digest(p) == TRIAL
        flags = ["--refill-zones"] if v == 10 else []
        out = work / f"drc{v}.json"
        run(
            cli,
            "pcb",
            "drc",
            "--severity-all",
            "--schematic-parity",
            "--all-track-errors",
            *flags,
            "--format",
            "json",
            "-o",
            out,
            p,
        )
        r = json.loads(out.read_bytes())
        assert r["violations"] == r["schematic_parity"] == r["unconnected_items"] == []
        print(v, "zero violations, opens or parity errors", flush=True)
    reader = E.parents[1] / "reviews/ASC-R2D-B3-E6-engineering/tools/extract.py"
    key = "k.In2_Cu,k.B_Cu"
    assert reader.read_text().count(key) == 1
    (work / "extract.py").write_text(
        reader.read_text().replace(key, "k.In2_Cu,k.In3_Cu,k.In4_Cu,k.B_Cu")
    )
    (work / "evidence").mkdir()
    run(os.environ["PY"], "-B", "extract.py")
    b = geometry(work)
    assert len(b["v"]) == 903 and len(b["t"]) == 4991
    print("UNSELECTED native trial only", digest(p))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("native.py NEW_PRIVATE_DIRECTORY")
    build(Path(sys.argv[1]).resolve())


def output(name, records, write):
    """Bind auxiliary receipts to this issue without importing a historical writer."""
    import csv
    import io

    assert re.fullmatch("[a-z0-9-]+", name)
    if isinstance(records, dict):
        suffix = "json"
        data = json.dumps(records, sort_keys=True, indent=2, allow_nan=False) + "\n"
    else:
        suffix = "csv"
        stream = io.StringIO()
        table = csv.DictWriter(stream, list(records[0]), lineterminator="\n")
        table.writeheader()
        for r in records:
            assert list(r) == table.fieldnames
            table.writerow(
                {
                    k: format(v, ".10g") if isinstance(v, float) else v
                    for k, v in r.items()
                }
            )
        data = stream.getvalue()
    p = E / "checks/si" / f"stock-{name}-HOLD.{suffix}"
    if write:
        p.write_text(data)
    assert p.read_bytes() == data.encode(), p.name

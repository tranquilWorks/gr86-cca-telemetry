"""Exercise the native placement comparison with corrupt copies of the issued CPL."""
import argparse
import csv
import io
import json
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("kicad_python")
args = parser.parse_args()
source = (root/"manufacturing/CPL.csv").read_text()
results = []
cases = [("U201", "Layer", "Bottom"), ("L151", "Rotation", "0.000000"), ("D121", "Layer", "Top"),
         ("J1201", "Mid X", "0.050000mm")]
with tempfile.TemporaryDirectory() as scratch:
    temp = Path(scratch)
    for ref, field, replacement in cases:
        rows = list(csv.DictReader(io.StringIO(source)))
        row = next(r for r in rows if r["Designator"] == ref)
        if row[field] == replacement:
            raise ValueError("Control failed to introduce a change")
        row[field] = replacement
        with (temp/"bad.csv").open("w", newline="") as out:
            w = csv.DictWriter(out, rows[0].keys())
            w.writeheader()
            w.writerows(rows)
        run = subprocess.run([args.kicad_python, root/"tools/datums.py", root/"cad/GR86_Rev1.kicad_pcb",
                              temp/"bad.csv", temp/"result.csv"], text=True, capture_output=True)
        detected = run.returncode != 0 and f"{ref} native" in run.stderr
        if not detected:
            raise RuntimeError(f"Expected targeted failure for {ref} {field}: {run.stderr}")
        results.append({"reference":ref, "mutated_field":field, "detected":detected})
print(json.dumps(results, indent=2))

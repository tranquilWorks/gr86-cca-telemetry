"""Enable each rule KiCad listed as ignored in the sealed run on a disposable copy."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("assessment", type=Path, help="extracted assessment directory")
parser.add_argument("output", type=Path, help="new directory outside the assessment")
parser.add_argument("--kicad-cli", required=True, type=Path)
args = parser.parse_args()
root = args.assessment.resolve()
out = args.output.resolve()
if out.is_relative_to(root):
    raise ValueError("Use an output directory outside the original evidence")
out.mkdir(parents=True, exist_ok=False)
native = root / "runtime/native"
cad = out / "cad"
shutil.copytree(root / "submitted/cad", cad)
shutil.copytree(native / "tool-config", out / "config")
env = dict(os.environ, KICAD_CONFIG_HOME=str(out / "config"))
result = json.loads((native / "result.json").read_text())
project = cad / "GR86_Rev1.kicad_pro"
project.chmod(0o644)
config = json.loads(project.read_text())
tables = {
    "drc": config["board"]["design_settings"]["rule_severities"],
    "erc": config.setdefault("erc", {}).setdefault("rule_severities", {}),
}
requested = {}
for kind, settings in tables.items():
    requested[kind] = [row["key"] for row in result["ignored_checks"][kind]]
    settings.update(dict.fromkeys(requested[kind], "warning"))
project.write_text(json.dumps(config, indent=2) + "\n")
summary = {"kicad": subprocess.check_output([args.kicad_cli, "--version"], text=True).strip(),
           "project_sha256_after_severity_changes": hashlib.sha256(project.read_bytes()).hexdigest()}
for kind, domain, extension in (("erc", "sch", "sch"), ("drc", "pcb", "pcb")):
    options = ["--schematic-parity"] if kind == "drc" else []
    report = out / (kind + ".json")
    call = subprocess.run([args.kicad_cli, domain, kind, "--format", "json", "--units", "mm",
                           "--severity-all", "--severity-exclusions", "--exit-code-violations",
                           *options, "-o", report, cad / ("GR86_Rev1.kicad_" + extension)], env=env)
    if call.returncode not in (0, 5):
        raise RuntimeError(f"{kind} exited with {call.returncode}")
    observed = json.loads(report.read_text())
    still_ignored = [item["key"] for item in observed.get("ignored_checks", [])]
    if still_ignored:
        raise ValueError(f"{kind} reports ignored checks after enabling all rules: {still_ignored}")
    items = ([v for sheet in observed["sheets"] for v in sheet["violations"]] if kind == "erc"
             else observed["violations"] + observed["unconnected_items"] + observed["schematic_parity"])
    summary[kind] = dict(enabled=requested[kind], ignored=still_ignored, exit_code=call.returncode,
                         counts=dict(sorted(Counter(v["type"] for v in items).items())))
(out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")

"""Restore the exact pre-retirement worker only inside a disposable test tree."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys

HERE=Path(__file__).resolve().parent
BEFORE="250d2469375a2f16b25403790dfbf3a83b1e75923b8e7abb00ea70689550028f"


def restore(folder):
    dst=folder/"before"
    shutil.copytree(HERE.parent/"firmware-source",dst)
    tree=dst/"firmware/rev1"
    src=tree/"cca_telemetry/src/recording"
    subprocess.run(["patch","--batch","--fuzz=0","-p0","-i",HERE/"pre-retirement.patch"],
                   cwd=src,check=True,capture_output=True)
    for name,expected in (
        ("media_gate.h","ad9dcb30e76d96fc5b7cca9ffada5c2f9e603d7286688c4b527709ec625c4b57"),
        ("recorder.cpp","c05d3a4d368508bea0c3c5fd6c5ea24481dc0fb91ba78da6b5fd6fa646cd5e45")):
        assert sha256((src/name).read_bytes()).hexdigest()==expected
    subprocess.run([sys.executable,"-B",tree/"tools/update_manifest.py","--write"],check=True,capture_output=True)
    assert json.loads((tree/"SOURCE_MANIFEST.json").read_bytes())["input_sha256"]==BEFORE
    return tree

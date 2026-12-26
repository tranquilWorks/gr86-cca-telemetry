"""Restore the exact pre-retirement worker only inside a disposable test tree."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys

HERE=Path(__file__).resolve().parent
BEFORE="250d2469375a2f16b25403790dfbf3a83b1e75923b8e7abb00ea70689550028f"


OLD_PHASE="c95b3acbc4a154d9a13fc4919a28727ddd2d1af176c1d1ef65fd0cd231c66d62"


OLD_PARK="b16d870127c30ac3b043db6cdf3b308fa748bb34d1bb5815da7c31be29a88213"


def pre_publication(folder):
    dst=folder/"before"
    # The reverse patches and identities belong to the immutable E920 controls.
    shutil.copytree(HERE.parents[1]/"E920/firmware-source",dst)
    tree=dst/"firmware/rev1"
    subprocess.run(["patch","--batch","--fuzz=0","-p0","-i",HERE/"pre-publication.patch"],
                   cwd=tree,check=True,capture_output=True)
    subprocess.run([sys.executable,"-B",tree/"tools/update_manifest.py","--write"],check=True,capture_output=True)
    assert json.loads((tree/"SOURCE_MANIFEST.json").read_bytes())["input_sha256"]==(
        "4745297ffa86a14e2ce032c7220660142ee205703f16dc9a2e0326b6dcd47547")
    return tree


def restore_sketch(folder, patch, expected):
    tree=pre_publication(folder)
    subprocess.run(["patch","--batch","--fuzz=0","-p0","-i",HERE/patch],
                   cwd=tree,check=True,capture_output=True)
    subprocess.run([sys.executable,"-B",tree/"tools/update_manifest.py","--write"],check=True,capture_output=True)
    assert json.loads((tree/"SOURCE_MANIFEST.json").read_bytes())["input_sha256"]==expected
    return tree


def pre_priority(folder):
    return restore_sketch(folder, "pre-priority.patch",
        "562e93d69e09d2adf4c67828ba381d4ad3514a40a890bd30bec985d00d000d85")


def pre_admission(folder):
    return restore_sketch(folder, "pre-admission.patch",
        "eb20d82c4eff0d1e92a23f7b7ddfcf39b1eb8664b96533da859238b20ea95c28")


def pre_debounce(folder):
    tree=pre_priority(folder)
    subprocess.run(["patch","--batch","--fuzz=0","-p0","-i",HERE/"pre-debounce.patch"],
                   cwd=tree,check=True,capture_output=True)
    subprocess.run([sys.executable,"-B",tree/"tools/update_manifest.py","--write"],check=True,capture_output=True)
    assert json.loads((tree/"SOURCE_MANIFEST.json").read_bytes())["input_sha256"]==(
        "1c226683ffeda96dd8413eb15403c59595269aea3ca45c610031e5d55ffea7f6")
    return tree


def pre_sync(folder):
    tree=pre_debounce(folder)
    subprocess.run(["patch","--batch","--fuzz=0","-p0","-i",HERE/"pre-sync.patch"],
                   cwd=tree,check=True,capture_output=True)
    subprocess.run([sys.executable,"-B",tree/"tools/update_manifest.py","--write"],check=True,capture_output=True)
    assert json.loads((tree/"SOURCE_MANIFEST.json").read_bytes())["input_sha256"]==(
        "22ff916797afcf494a7eca66a42512ebfc29952ddbc77ef629b5069c260d840c")
    return tree


def pre_oil(folder):
    tree=pre_sync(folder)
    subprocess.run(["patch","--batch","--fuzz=0","-p0","-i",HERE/"pre-oil.patch"],
                   cwd=tree,check=True,capture_output=True)
    subprocess.run([sys.executable,"-B",tree/"tools/update_manifest.py","--write"],check=True,capture_output=True)
    assert json.loads((tree/"SOURCE_MANIFEST.json").read_bytes())["input_sha256"]==(
        "183ca597d35020522da3655815406d0aa6931d355b317d068f648b91c7784656")
    return tree


def pre_withdraw(folder):
    tree=pre_oil(folder)
    subprocess.run(["patch","--batch","--fuzz=0","-p0","-i",HERE/"pre-withdraw.patch"],
                   cwd=tree,check=True,capture_output=True)
    subprocess.run([sys.executable,"-B",tree/"tools/update_manifest.py","--write"],check=True,capture_output=True)
    assert json.loads((tree/"SOURCE_MANIFEST.json").read_bytes())["input_sha256"]==(
        "b2f02fda51c3f552ccd781f38531d4fde6c35e0951d9b4a7fad49af1efc6928e")
    return tree


def pre_park(folder):
    tree=pre_withdraw(folder)
    subprocess.run(["patch","--batch","--fuzz=0","-p0","-i",HERE/"pre-park.patch"],
                   cwd=tree,check=True,capture_output=True)
    subprocess.run([sys.executable,"-B",tree/"tools/update_manifest.py","--write"],check=True,capture_output=True)
    assert json.loads((tree/"SOURCE_MANIFEST.json").read_bytes())["input_sha256"]==OLD_PARK
    return tree


def pre_phase(folder):
    tree=pre_park(folder)
    subprocess.run(["patch","--batch","--fuzz=0","-p0","-i",HERE/"pre-phase.patch"],
                   cwd=tree,check=True,capture_output=True)
    subprocess.run([sys.executable,"-B",tree/"tools/update_manifest.py","--write"],check=True,capture_output=True)
    assert json.loads((tree/"SOURCE_MANIFEST.json").read_bytes())["input_sha256"]==OLD_PHASE
    return tree


def restore(folder):
    tree=pre_phase(folder)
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

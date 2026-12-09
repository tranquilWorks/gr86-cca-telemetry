"""Rebuild the PWR-E2 fabrication, service and mechanical drawings from its native board and RFQ."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from step_geometry import inspect

HERE = Path(__file__).resolve().parent
ISSUED = HERE.parents[1] / "ASC-R2D"
FACTORY = "ENGINEERING-REVIEW-Factory-films.zip"

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cad", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    cad = args.cad.resolve()
    board = cad / "GR86_Rev1.kicad_pcb"
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    rfq = HERE / "RFQ"
    factory = rfq / "DFM-only-factory-films.zip"
    cam = os.environ["CAM_PYTHON"]
    pcb = os.environ["CAM_PCB_PYTHON"]
    with TemporaryDirectory() as tmp:
        stage = Path(tmp)
        scripts = stage / "tools"
        scripts.mkdir()
        for subdir in ("assembly", "manufacturing", "verification", "films"):
            (stage / subdir).mkdir()
        (stage / "drawings").symlink_to(out, target_is_directory=True)
        (stage / "cad").symlink_to(cad, target_is_directory=True)
        (stage / "manufacturing" / FACTORY).symlink_to(factory)
        with ZipFile(factory) as archive:
            for name in archive.namelist():
                if name.endswith(".drl"):
                    (stage / "films" / Path(name).name).write_bytes(archive.read(name))
        for name in ("plot_copper", "plot_openings", "fab_drawing", "mated_fit", "service_artwork",
                     "film_changes", "cam_geometry", "drill_artwork", "check_copper_connectivity"):
            shutil.copyfile(ISSUED / "tools" / (name + ".py"), scripts / (name + ".py"))
        subprocess.run(["git", "apply", str(HERE / "drawings.patch")], cwd=scripts, check=True)
        def render(executable, name, *arguments, stdout=None):
            subprocess.run([executable, scripts / (name + ".py"), *arguments], check=True, stdout=stdout)
        render(pcb, "fab_drawing", stage / "films")
        shutil.copyfile(stage / "verification/drill.json", out / "drill.json")
        render(pcb, "mated_fit", board, out)
        with (out / "service-artwork.json").open("w") as report:
            render(pcb, "service_artwork", stdout=report)
        shutil.copyfile(stage / "assembly/test-points.csv", out / "test-points.csv")
        render(cam, "plot_copper", factory, out / "copper.pdf")
        render(cam, "plot_openings", factory, rfq / "placement-datums.csv", out / "mask-and-paste.pdf")
        render(cam, "film_changes", ISSUED / "manufacturing" / FACTORY, factory, out / "issued-to-pwr-e2-copper.pdf")
    # The archived Q1103 land references the KiCad 6 VRML name. Its matching
    # STEP is the assembly geometry. KiCad requires both files for substitution.
    model_env = os.environ.copy()
    for version in (6, 7, 8, 9, 10):
        model_env[f"KICAD{version}_3DMODEL_DIR"] = str(HERE / "drawing-models")
    subprocess.run([os.environ.get("KICAD_CLI", "kicad-cli"), "pcb", "export", "step", "--subst-models",
                    "--component-filter", "Q1103,L121,L151,D121,C131,C507,U122", "--user-origin", "0x0mm",
                    "--no-dnp", "--force", "-o", out / "board-and-power-envelopes.step", board], env=model_env, check=True)
    report = inspect(out / "board-and-power-envelopes.step")
    (out / "step-solids.json").write_text(json.dumps(report, indent=2) + "\n")
    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()
    outputs = [p for p in out.iterdir() if p.suffix in (".pdf", ".step", ".csv", ".json") and p.name != "manifest.json"]
    manifest = {"board_sha256": digest(board), "factory_sha256": digest(factory),
                "files": {p.name: digest(p) for p in sorted(outputs)}}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")

if __name__ == "__main__":
    main()

"""Bundle the current upload inputs and review drawings for an engineering quote."""
import csv
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from factory_stencil import build_factory_films

root = Path(__file__).resolve().parents[1]
factory_films = "manufacturing/Factory-Gerbers-and-drills.zip"
with (root / "manufacturing/owner-install.csv").open() as stream:
    if list(csv.DictReader(stream)) != [{"Designator": "U401", "MPN": "PA1616D"}]:
        raise ValueError("The Rev2 owner population changed; review the factory stencil")
with (root / "manufacturing/BOM.csv").open() as stream:
    if any("U401" in row["Designator"].split(",") for row in csv.DictReader(stream)):
        raise ValueError("Cannot suppress paste for a factory-fitted U401")
build_factory_films(root / "manufacturing/Gerbers-and-drills.zip", root / factory_films)
files = [
    "manufacturing/quote-notes.md", factory_films,
    "manufacturing/BOM.csv", "manufacturing/CPL.csv", "manufacturing/electrical-test.d356",
    "manufacturing/owner-install.csv", "assembly/stock-two.csv", "assembly/stock-five.csv", "assembly/quote-exceptions.csv",
    "assembly/placement-datums.csv", "drawings/schematic.pdf", "drawings/copper.pdf",
    "drawings/mask-and-paste.pdf", "drawings/assembly-orientation.pdf", "drawings/enclosure-fit.pdf",
    "drawings/mated-fit.pdf", "drawings/board-and-power-envelopes.step",
]
with ZipFile(root / "manufacturing/Rev2-JLC-quote.zip", "w", ZIP_DEFLATED) as packet:
    for name in files:
        packet.write(root / name, name)

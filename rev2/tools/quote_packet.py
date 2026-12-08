"""Bundle the current upload inputs and review drawings for an engineering quote."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parents[1]
files = [
    "manufacturing/quote-notes.md", "manufacturing/Gerbers-and-drills.zip",
    "manufacturing/BOM.csv", "manufacturing/CPL.csv", "manufacturing/electrical-test.d356",
    "manufacturing/owner-install.csv", "assembly/stock-five.csv", "assembly/quote-exceptions.csv",
    "assembly/placement-datums.csv", "drawings/schematic.pdf", "drawings/copper.pdf",
    "drawings/mask-and-paste.pdf", "drawings/assembly-orientation.pdf", "drawings/enclosure-fit.pdf",
    "drawings/mated-fit.pdf", "drawings/board-and-power-envelopes.step",
]
with ZipFile(root / "manufacturing/Rev2-JLC-quote.zip", "w", ZIP_DEFLATED) as packet:
    for name in files:
        packet.write(root / name, name)

"""Regenerate the held E913 design on a disposable worktree. Do not copy prior PDFs."""
import os
from pathlib import Path
import subprocess
import sys

here=Path(__file__).resolve().parents[1]
x=Path(sys.argv[1]).resolve()
board=Path(sys.argv[2]).resolve()
base=here.with_name("E913")
assert __debug__ and x.name=="E913" and not x.is_relative_to(here.parents[2])
assert subprocess.check_output(["git","rev-parse","HEAD:rev2/qualification/E913"],cwd=x,text=True).strip()=="c86669ae021b219a9b6e173f3a81fd9aea3e728e"
subprocess.run(["sha256sum","--quiet","-c","SHA256SUMS"],cwd=x,check=True)
assert (board/"cad/GR86_Rev1.kicad_pcb").read_bytes()==(base/"cad/GR86_Rev1.kicad_pcb").read_bytes()
extra="""
detail('J701   /   oil harness entry','Top',(62,72,76,84),'J701',[
    ('Connector', 'Verify 0430450402, pin 1 at X69.00 Y79.25. Maintain the leading zero. Pins 1 and 3 carry OIL_5V and OIL_SIG. Pin 2 is the return.'),
    ('Factory operation', 'Seat before soldering. Gauge the latch and pin holes. Inspect the rear joint next to D501 before applying power.'),
    ('Harness', 'Strain-relieve the 15 ft sensor run independently of the header. Verify key, latch engagement and return continuity.')])
detail('D501   /   rear clamp and joint access','Bottom',(62,72,76,84),'D501',[
    ('Rear solder clearance','At J701 pins 1 and 3 inspect the 0.155 mm nominal courtyard margin. The closest mask openings clear by 0.7527 mm. Check actual tip and fillet.'),
    ('Clamp return','Inspect the stitch at X69.69 Y77.75. D501 pin 3 returns to ground. Verify both ground planes and measure downstream clamping after separate test authorization.'),
    ('Polarity','Pin 1 is OIL_SIG. Pin 2 is OIL_5V. Do not confuse the mirrored rear view with top coordinates.')])
"""
for name in ("drawings.py","visual.sh","packet.py"):
    text=(here.with_name("E912")/"tools"/name).read_text()
    assert "B3-E9.12" in text
    text=text.replace("B3-E9.12","B3-E9.13").replace("E912-","E913-HOLD-")
    if name=="drawings.py":
        text=text.replace("20261218000000","20261219000000")
    if name=="visual.sh":
        text=text.replace("!=22","!=24")
    if name=="packet.py":
        assert text.count("0.2098")==1 and text.count("detail('C127")==1
        text=text.replace("0.2098","0.2998").replace("detail('C127",extra+"detail('C127")
        # New D501 ground stitch. Compare against both freshly matched NC sets.
        assert text.count("len(holes)==881")==1
        text=text.replace("len(holes)==881","len(holes)==882 and sum(h.kind=='PTH' for h in holes)==861")
        text=text.replace("len(pages)==22","len(pages)==24")
        text=text.replace("Check L121 head clearance and case height.","U121 current limiting blocks approval. Check L121 head clearance and height.")
        text=text.replace("Move C407 to the owner only if the factory cannot supply, fit or ship it.",
                          "Owner fitting needs a separately approved exception.")
    (x/"tools"/name).write_text(text)
subprocess.run(["bash","tools/visual.sh",board,*sys.argv[3:]],cwd=x,check=True)
out=here/"package"/"review"
out.mkdir(exist_ok=True,parents=True)
for name in ("E913-HOLD-schematics.pdf","E913-HOLD-visual-review.pdf","checks/probes.csv","checks/drawings.json","checks/atlas.json"):
    (out/Path(name).name).write_bytes((x/name).read_bytes())

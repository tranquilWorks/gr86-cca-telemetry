"""Read all C407 and J1201 slots from both drill exports and compare the whole drill program."""
import sys
from pathlib import Path
import pcbnew as k
from results import HOME, output, require
sys.path.insert(0,str(HOME.parents[1]/"reviews/ASC-R2D-B3-E6-engineering/tools"))
from drill_artwork import check, read_excellon

work=Path(sys.argv[1])
board=k.LoadBoard(str(work/"cad/GR86_Rev1.kicad_pcb"))
evidence={}
observed=None
for label,root in (("production_HOLD",work/"readback"),("diagnostic_HOLD",work/"ten")):
    f=root/"films"
    facts=check(board,f,"GR86_Rev1")
    slots=sorted(h.coordinates() for h in read_excellon(f/"GR86_Rev1-PTH.drl","PTH",6) if h.start!=h.end)
    require(len(slots)==6 and facts["counts"]["PTH_hits"]==855,"six finished slots")
    require(slots[-2:]==[(1.,36.175,5.63,37.175,5.63),(1.,41.175,5.63,42.175,5.63)],slots)
    require(observed in (None,slots),"plots disagree on slots")
    observed=slots
    if label=="diagnostic_HOLD":
        # Keep dimensional and population checks, omit timestamps present in raw CLI hashes.
        del facts["sha256"]
    evidence[label]=dict(**facts,slots=slots)
output("checks/drills.json",evidence)
print("PASS two drill programs",facts["counts"])

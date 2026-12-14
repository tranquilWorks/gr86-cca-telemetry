"""Produce a temporary stencil-only board containing factory placements."""
import csv,sys,json
from pathlib import Path
import pcbnew
source,positions,dest=sys.argv[1:4]
factory={r['Ref'] for r in csv.DictReader(open(positions))}
b=pcbnew.LoadBoard(source);removed=[]
for foot in list(b.GetFootprints()):
    if foot.GetReference() in factory:continue
    has_paste=any(p.IsOnLayer(pcbnew.F_Paste) or p.IsOnLayer(pcbnew.B_Paste) for p in foot.Pads())
    if not has_paste:continue
    removed.append(foot.GetReference());b.Delete(foot)
assert 'U401' in removed
pcbnew.SaveBoard(dest,b)
Path(sys.argv[4]).write_text(json.dumps(sorted(removed))+"\n")

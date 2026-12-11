"""Export every filled thermal conductor from the reopened KiCad board."""
import argparse,json
from pathlib import Path
import pcbnew as pcb
from compact_inputs import polys
def export(board,out):
    b=pcb.LoadBoard(str(board));rows=[]
    for zone in b.Zones():
        if zone.GetIsRuleArea():continue
        for num,layer in enumerate([pcb.F_Cu,pcb.In1_Cu,pcb.In2_Cu,pcb.B_Cu]):
            if zone.IsOnLayer(layer) and zone.HasFilledPolysForLayer(layer):
                shape=zone.GetFilledPolysList(layer).CloneDropTriangulation();shape.Unfracture()
                rows.append([num,zone.GetNetname(),polys(shape)])
    out.parent.mkdir(exist_ok=True,parents=True);out.write_text(json.dumps(rows,separators=(',',':')))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('board',type=Path);p.add_argument('out',type=Path);export(**vars(p.parse_args()))

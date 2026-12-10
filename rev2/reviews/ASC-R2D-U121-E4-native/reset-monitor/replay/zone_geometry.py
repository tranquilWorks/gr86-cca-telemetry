"""Export filled copper polygons with their native holes for component-level return-path analysis."""
import argparse,json
from pathlib import Path
import pcbnew as p
from compact_inputs import polys
def run(a):
    b=p.LoadBoard(str(a.board));records=[]
    for zone in b.Zones():
        if zone.GetNetname()!='GND' or zone.GetIsRuleArea():continue
        for index,layer in enumerate((p.F_Cu,p.In1_Cu,p.In2_Cu,p.B_Cu)):
            if not zone.IsOnLayer(layer) or not zone.HasFilledPolysForLayer(layer):continue
            shape=zone.GetFilledPolysList(layer).CloneDropTriangulation();shape.Unfracture()
            records.append([index,zone.GetZoneName(),polys(shape)])
    a.out.write_text(json.dumps(records,separators=(',',':')))
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('board','out'):ap.add_argument(k,type=Path)
    run(ap.parse_args())

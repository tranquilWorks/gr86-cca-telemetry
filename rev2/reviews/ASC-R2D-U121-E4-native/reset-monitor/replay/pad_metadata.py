import json,sys
from pathlib import Path
import pcbnew as p
sys.path.insert(0,'resetmon')
from place_board import xy,body
b=p.LoadBoard(sys.argv[1]);d={}
for f in b.GetFootprints():
    d[f.GetReference()]=dict(xy=xy(f.GetPosition()),angle=f.GetOrientationDegrees(),box=body(f),layer=3 if f.IsFlipped() else 0,sheet=f.GetSheetfile(),hole=any(pd.GetDrillSize().x for pd in f.Pads()),pads=[[pd.GetNumber(),pd.m_Uuid.AsString(),pd.GetNetname(),xy(pd.GetPosition())] for pd in f.Pads() if pd.GetNumber()])
Path(sys.argv[2]).write_text(json.dumps(d,separators=(',',':')))

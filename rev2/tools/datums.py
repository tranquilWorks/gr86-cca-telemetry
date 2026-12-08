"""Read assembly pad landmarks from the board in absolute top-view coordinates."""
import csv
from pathlib import Path
import sys
import pcbnew

board = pcbnew.LoadBoard(sys.argv[1])
with Path(sys.argv[2]).open() as stream:
    positions = list(csv.DictReader(stream))
head = ["reference","side","native_degrees","center_x_mm","center_y_mm","contact","contact_net","contact_x_mm","contact_y_mm"]
with Path(sys.argv[3]).open("w",newline="") as stream:
    writer=csv.writer(stream,lineterminator="\n")
    writer.writerow(head)
    for row in positions:
        ref=row["Designator"]
        fp=board.FindFootprintByReference(ref)
        pad=next((p for name in ("1","A1","A4","K","A") for p in fp.Pads() if p.GetNumber()==name),None)
        if pad is None:
            pad=next(p for p in fp.Pads() if p.GetNumber())
        x,y=pad.GetPosition()
        writer.writerow([ref,row["Layer"],row["Rotation"],row["Mid X"].removesuffix("mm"),
                         row["Mid Y"].removesuffix("mm"),pad.GetNumber(),pad.GetNetname(),
                         f"{pcbnew.ToMM(x):.6f}",f"{-pcbnew.ToMM(y):.6f}"])

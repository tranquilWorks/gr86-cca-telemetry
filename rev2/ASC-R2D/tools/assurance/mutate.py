"""Inject a single identified defect into an audit-only board copy."""
import sys
import pcbnew as pcb
path,kind=sys.argv[1:]
board=pcb.LoadBoard(path)
ref,number={"ring":("F1",""),"swap":("C1003","1"),"repeat":("U1401","7")}[kind]
pads=[p for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber()==number]
if kind=="ring":
    if pads[0].GetDrillSize().x!=pcb.FromMM(3):raise ValueError("Missing F1 locating hole")
    pads[0].SetSize(pcb.VECTOR2I(pcb.FromMM(3.4),pcb.FromMM(3.4)))
else:
    if kind=="repeat" and len(pads)<2:raise ValueError("Expected a repeated pad")
    pads[0].SetNet(board.FindNet("GND"))
pcb.SaveBoard(path,board)

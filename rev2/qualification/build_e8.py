"""Make a width-only variant of E7. Run under KiCad 9 pcbnew."""
import json
import sys
import shutil
import hashlib
from pathlib import Path
import pcbnew as pcb

HERE=Path(__file__).resolve().parent
LAYERS=[pcb.F_Cu,pcb.In1_Cu,pcb.In2_Cu,pcb.In3_Cu,pcb.In4_Cu,pcb.B_Cu]
NAME='GR86_Rev1.kicad_pcb'


def geometry(path):
    b=pcb.LoadBoard(str(path))
    def xy(v):
        return [v.x/1e6,v.y/1e6]
    tracks,vias=[],[]
    for t in b.GetTracks():
        if isinstance(t,pcb.PCB_VIA):
            vias.append(dict(n=t.GetNetname(),xy=xy(t.GetPosition()),w=t.GetWidth(pcb.F_Cu)/1e6,d=t.GetDrillValue()/1e6))
        else:
            tracks.append(dict(n=t.GetNetname(),a=xy(t.GetStart()),b=xy(t.GetEnd()),l=LAYERS.index(t.GetLayer()),w=t.GetWidth()/1e6))
    return dict(t=tracks,v=vias)


def build(dst,edits):
    original=HERE/'E7/cad'
    assert hashlib.sha256((original/NAME).read_bytes()).hexdigest()=='ea9ce3a9874248f25661408fed09870a4c9eedfb2dcbfc5c80df9f979c9d2fe2'
    shutil.copytree(original,dst,ignore=shutil.ignore_patterns('*.kicad_prl','*.lck','*-backups'))
    for p in [dst/NAME,*dst.glob('*.kicad_sch')]:
        p.write_bytes(p.read_bytes().replace(b'B3-E7',b'B3-E8').replace(b'E7 candidate.',b'E8 candidate.'))
    with (dst/"GR86_Rev1.kicad_dru").open("ab") as rules:
        rules.write((HERE/"usb.kicad_dru").read_bytes())
    board=pcb.LoadBoard(str(dst/NAME))
    def key(n,l,a,b,w):
        return (n,l,*a,*b,w)
    widths={key(*r[:-1]):r[-1] for r in edits}
    assert len(widths)==len(edits)
    def mm(v):
        return [v.x/1e6,v.y/1e6]
    for t in board.GetTracks():
        if isinstance(t,pcb.PCB_VIA):continue
        k=key(t.GetNetname(),LAYERS.index(t.GetLayer()),mm(t.GetStart()),mm(t.GetEnd()),t.GetWidth()/1e6)
        if k in widths:t.SetWidth(round(1e6*widths.pop(k)))
    assert not widths
    for z in board.Zones():z.UnFill()
    board.BuildConnectivity()
    pcb.ZONE_FILLER(board).Fill(board.Zones())
    pcb.SaveBoard(str(dst/NAME),board)
    (dst.parent/'geometry.json').write_text(json.dumps(geometry(dst/NAME)))


if __name__=='__main__':
    work=Path(sys.argv[1])
    if len(sys.argv)==2:
        work.mkdir(exist_ok=True,parents=True)
        (work/'original.json').write_text(json.dumps(geometry(HERE/'E7/cad'/NAME)))
    else:
        build(work/'cad',json.loads(Path(sys.argv[2]).read_text()))


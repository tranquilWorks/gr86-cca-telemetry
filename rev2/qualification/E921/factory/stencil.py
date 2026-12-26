"""Make an isolated, stencil-only board from the reviewed native source.

Use the pinned KiCad 9 Python. Leave the editable board and every copper,
mask, hole and footprint intact. No CAM or assembly authorization.
"""
import csv
import json
from collections import Counter
from pathlib import Path
import sys
import pcbnew as k

DRY={"U401":20,"C203":2,"R306":2,"R1006":2,"D1203":3,"R1217":2}
LAYERS=(k.F_Paste,k.B_Paste)


def layers(p):
    return tuple(int(v) for v in p.GetLayerSet().Seq())


def witness(board):
    result={}
    for f in board.GetFootprints():
        for p in f.Pads():
            key=p.m_Uuid.AsString()
            assert key not in result
            result[key]=(f.GetReference(),p.GetNumber(),p.GetPosition().x,p.GetPosition().y,
                         p.GetSize().x,p.GetSize().y,p.GetDrillSize().x,p.GetDrillSize().y,layers(p))
    return result


def stage(source,positions,out,report):
    assert len({p.resolve() for p in (source,positions,out,report)})==4
    assert not out.exists() and not report.exists()
    with positions.open(encoding="utf-8-sig",newline="") as f:
        ids=[r["Ref"] for r in csv.DictReader(f)]
    assert len(set(ids))==len(ids) and all(r and r==r.strip() for r in ids)
    factory=set(ids)
    expected={r for r,p in json.loads((Path(__file__).resolve().parents[1]/"parts.json").read_bytes()).items()
              if p.get("Assembly","").startswith("FACTORY_") and not p["dnp"]}
    assert factory==expected and "J1201" in factory and not factory.intersection(DRY)
    board=k.LoadBoard(str(source))
    pending=witness(board)
    seen=set()
    removed=Counter()
    for f in board.GetFootprints():
        ref=f.GetReference()
        assert ref not in seen,ref
        seen.add(ref)
        for p in f.Pads():
            stake=ref=="J1201" and p.GetNumber()=="S1"
            paste=[l for l in LAYERS if p.IsOnLayer(l)]
            if stake:
                assert paste==[k.B_Paste] and p.GetAttribute()==k.PAD_ATTRIB_PTH
            if not paste:
                continue
            assert len(paste)==1 and (ref in factory or ref in DRY),ref
            if not stake and ref not in DRY:
                continue
            removed[ref]+=1
            layer_set=p.GetLayerSet()
            layer_set.RemoveLayer(paste[0])
            p.SetLayerSet(layer_set)
            key=p.m_Uuid.AsString()
            before=pending[key]
            pending[key]=(*before[:-1],tuple(v for v in before[-1] if v not in LAYERS))
    assert factory<=seen and removed==dict(DRY,J1201=4),removed
    assert witness(board)==pending
    k.SaveBoard(str(out),board)
    assert witness(k.LoadBoard(str(out)))==pending,"stencil serialization drift"
    report.write_text(json.dumps(sorted(DRY))+"\n")
    print("HOLD stencil only. 31 dry SMT lands and four J1201 stakes suppressed.")


if __name__=="__main__":
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit("Use KiCad Python with input board, factory refs.csv, new scratch board, excluded.json")
    stage(*(Path(x) for x in sys.argv[1:]))

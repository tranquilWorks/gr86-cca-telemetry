"""Recreate installed land patterns from project libraries, without editing any source."""
from pathlib import Path
from hashlib import sha256
import pcbnew as k
import csv
import io
import math
import sys
E=Path(__file__).resolve().parents[1]

def pair(v):return (v.x,v.y)

def local(v):
    return (v.GetLocalSolderMaskMargin(),v.GetLocalSolderPasteMargin(),v.GetLocalSolderPasteMarginRatio(),
            v.GetLocalClearance(),v.GetLocalZoneConnection())

def pads(f):
    return sorted((p.GetNumber(),pair(p.GetPosition()),p.GetOrientationDegrees()%360,pair(p.GetSize()),
           p.GetShape(),p.GetAttribute(),p.GetDrillShape(),pair(p.GetDrillSize()),
           tuple(sorted(p.GetLayerSet().Seq())),
           round(p.GetRoundRectRadiusRatio(),7) if p.GetShape()==k.PAD_SHAPE_ROUNDRECT else 0,
           local(p),p.GetChamferPositions(),p.GetChamferRectRatio()) for p in f.Pads())

def zones(f,active):
    result=[]
    for z in f.Zones():
        layer=tuple(sorted(active.intersection(z.GetLayerSet().Seq())))
        rules=(z.GetIsRuleArea(),z.GetDoNotAllowCopperPour(),z.GetDoNotAllowFootprints(),
               z.GetDoNotAllowPads(),z.GetDoNotAllowTracks(),z.GetDoNotAllowVias())
        poly=z.Outline()
        points=tuple(pair(poly.CVertex(i)) for i in range(poly.TotalVertices()))
        result.append((layer,rules,points))
    return sorted(result)

def compare(a,b):
    assert len(a)==len(b)>0
    delta=0
    for x,y in zip(a,b,strict=True):
        assert x[0]==y[0] and x[2:]==y[2:],(x,y)
        delta=max(delta,math.dist(x[1],y[1]))
    assert delta<3.,delta  # independent rotations rounded to the integer nm grid
    return delta

def require_refusal(a,b):
    try:compare(a,b)
    except AssertionError:return
    raise AssertionError('wrong footprint accepted')

def main(cad,write):
    board=k.LoadBoard(str(cad/'GR86_Rev1.kicad_pcb'))
    assert board.GetCopperLayerCount()==6
    trial=k.BOARD()
    trial.SetCopperLayerCount(6)
    active={k.F_Cu,k.In1_Cu,k.In2_Cu,k.In3_Cu,k.In4_Cu,k.B_Cu}
    table=(cad/'fp-lib-table').read_text()
    rows=[]
    for f in sorted(board.GetFootprints(),key=lambda f:f.GetReference()):
        ref=f.GetReference()
        source=f.GetFPIDAsString()
        lib,name=source.split(':')
        assert '(name "'+lib+'")' in table and '(uri "$'+'{KIPRJMOD}/libraries/'+lib+'.pretty")' in table
        path=cad/'libraries'/(lib+'.pretty')
        disk=path/(name+'.kicad_mod')
        item=k.FootprintLoad(str(path),name)
        assert item and disk.is_file(),source
        # Flip needs a parent board to resolve the correct layer ordering.
        trial.Add(item)
        if f.IsFlipped()!=item.IsFlipped():item.Flip(item.GetPosition(),k.FLIP_DIRECTION_TOP_BOTTOM)
        item.SetPosition(f.GetPosition())
        item.SetOrientationDegrees(f.GetOrientationDegrees())
        assert f.GetLayer()==item.GetLayer() and local(f)==local(item),ref
        a=pads(f);b=pads(item)
        delta=compare(a,b)
        first=list(b[0])
        first[1]=(first[1][0]+1000,first[1][1])
        require_refusal(a,[tuple(first),*b[1:]])
        first=list(b[0])
        first[8]=()
        require_refusal(a,[tuple(first),*b[1:]])
        za=zones(f,active)
        zb=zones(item,active)
        assert za==zb,(ref,za,zb)
        if ref in ('J401','U201'):
            assert len(za)==1 and set(za[0][0])==active and all(za[0][1][3:])
            assert '(layers "*.Cu")' in disk.read_text()
            assert za!=zones(item,active-{k.In3_Cu,k.In4_Cu})
        rows.append([ref,source,len(a),round(delta,6),len(za),sha256(disk.read_bytes()).hexdigest(),'HOLD'])
    assert len({r[1]for r in rows})==116 and len(rows)==504
    assert sum(row[2] for row in rows)==1562 and sum(row[4] for row in rows)==10
    s=io.StringIO()
    out=csv.writer(s,lineterminator='\n')
    out.writerow(['ref','library_id','pads','worst_position_error_nm','rule_areas','kicad_mod_sha256','status'])
    out.writerows(rows)
    dest=E/'checks/library-refresh-HOLD.csv'
    if write:dest.write_text(s.getvalue())
    assert dest.read_bytes()==s.getvalue().encode()
    print(len(rows),'installed footprints,',len({r[1] for r in rows}),'local patterns,',len(rows)*2+2,'negative controls')

if __name__=='__main__':
    assert __debug__ and sys.argv[2:] in ([],['--write'])
    main(Path(sys.argv[1]).resolve(),len(sys.argv)==3)

"""Export native silk glyphs and mask openings, or apply verified legend positions."""
import argparse,json
from pathlib import Path
import pcbnew as p
from compact_inputs import polys
from place_board import point,xy
def go(a):
    board=p.LoadBoard(str(a.board))
    if a.mode=='apply':
        changes=json.loads(a.input.read_text())
        fields={x.m_Uuid.AsString():x for fp in board.GetFootprints() for x in fp.GetFields()}
        for uid,angle,dx,dy in changes:
            obj=fields.get(uid)
            if obj is None:obj=p.Cast_to_PCB_TEXT(board.GetItem(p.KIID(uid)))
            obj.SetTextAngle(p.EDA_ANGLE(angle,p.DEGREES_T));obj.Move(point(dx,dy))
        p.SaveBoard(str(a.output),board);return
    drc=json.loads(a.input.read_text());bad={i['uuid'] for v in drc['violations'] if v['type'].startswith('silk') for i in v['items']}
    shape=p.SHAPE_POLY_SET();assert board.GetBoardPolygonOutlines(shape)
    data={'outline':polys(shape),'blocked':[],'movable':[]}
    def geom(x,layer):
        q=p.SHAPE_POLY_SET();x.TransformShapeToPolygon(q,layer,0,5000,p.ERROR_OUTSIDE);return polys(q)
    def silk(x):
        layer=x.GetLayer()
        if layer not in (p.F_SilkS,p.B_SilkS) or (hasattr(x,'IsVisible') and not x.IsVisible()):return
        side='front' if layer==p.F_SilkS else 'back';uid=x.m_Uuid.AsString()
        if uid in bad and x.GetClass() in ('PCB_TEXT','PCB_FIELD'):
            angle=x.GetTextAngle().AsDegrees();forms=[]
            for turn in (0,90):
                x.SetTextAngle(p.EDA_ANGLE(angle+turn,p.DEGREES_T));forms.append([angle+turn,geom(x,layer)])
            x.SetTextAngle(p.EDA_ANGLE(angle,p.DEGREES_T))
            data['movable'].append([uid,side,x.GetText(),xy(x.GetPosition()),forms])
        else:data['blocked'].append([side,geom(x,layer)])
    for x in board.GetDrawings():silk(x)
    for fp in board.GetFootprints():
        for pd in fp.Pads():
            for layer,side in [(p.F_Mask,'front'),(p.B_Mask,'back')]:
                if pd.IsOnLayer(layer):data['blocked'].append([side,geom(pd,layer)])
        for x in [*fp.GetFields(),*fp.GraphicalItems()]:silk(x)
    a.output.write_text(json.dumps(data,separators=(',',':')))
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('mode',choices=['export','apply'])
    for k in ('board','input','output'):ap.add_argument(k,type=Path)
    go(ap.parse_args())

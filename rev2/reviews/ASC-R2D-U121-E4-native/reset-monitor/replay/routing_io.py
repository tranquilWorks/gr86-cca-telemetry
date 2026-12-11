"""Exchange native copper, rule areas and ratsnest endpoints with the grid router."""
import argparse,json,re
from pathlib import Path
import pcbnew as p
from compact_inputs import polys
from place_board import xy,point

LAYERS=[p.F_Cu,p.In1_Cu,p.In2_Cu,p.B_Cu]
def geometry(a):
    b=p.LoadBoard(str(a.board));report=json.loads(a.drc.read_text())
    shape=p.SHAPE_POLY_SET();assert b.GetBoardPolygonOutlines(shape)
    d={'outline':polys(shape),'metal':[],'rules':[],'holes':[],'links':[],'classes':{}}
    rules=a.board.with_suffix('.kicad_dru').read_text()
    clear={}
    for rule in re.split(r'(?m)^\(rule ',rules)[1:]:
        minimum=re.search(r'\(constraint clearance \(min ([.0-9]+)mm',rule)
        if minimum:
            for net in re.findall(r"NetName == '([^']+)'",rule):clear[net]=max(clear.get(net,0),float(minimum[1]))
    d['net_clearance_mm']=clear
    uid={};membership={}
    for t in b.GetTracks():
        id=t.m_Uuid.AsString();via=isinstance(t,p.PCB_VIA);layers=list(range(4)) if via else [LAYERS.index(t.GetLayer())]
        uid[id]=layers;membership[id]=t.GetNetname()
        d['classes'][t.GetNetname()]=t.GetNetClassName()
        radius=(t.GetWidth(p.F_Cu) if via else t.GetWidth())/2e6
        d['metal'].append([t.GetNetname(),layers,'via' if via else 'line',radius,[xy(t.GetStart()),xy(t.GetEnd())],id])
        if via:d['holes'].append([t.GetNetname(),xy(t.GetPosition()),t.GetDrillValue()/2e6,False])
    for f in b.GetFootprints():
        for pd in f.Pads():
            id=pd.m_Uuid.AsString();layers=[i for i,l in enumerate(LAYERS) if pd.IsOnLayer(l)]
            uid[id]=layers;membership[id]=pd.GetNetname()
            d['classes'][pd.GetNetname()]=pd.GetNetClassName()
            if pd.GetDrillSize().x:d['holes'].append([pd.GetNetname(),xy(pd.GetPosition()),max(pd.GetDrillSize())/2e6,True])
            for i in layers:
                q=polys(pd.GetEffectivePolygon(LAYERS[i],p.ERROR_OUTSIDE))
                if q:d['metal'].append([pd.GetNetname(),[i],'pad',.508 if f.GetReference()=='J201' else 0,q,id])
    for z in list(b.Zones())+[z for f in b.GetFootprints() for z in f.Zones()]:
        if z.GetIsRuleArea():d['rules'].append([[i for i,l in enumerate(LAYERS) if z.IsOnLayer(l)],z.GetDoNotAllowTracks(),z.GetDoNotAllowVias(),polys(z.Outline())])
    for r in report['unconnected_items']:
        v=r['items']; ids=[i['uuid'] for i in v]
        if len(ids)!=2 or any(id not in uid for id in ids):continue
        n=membership[ids[0]];assert n==membership[ids[1]]
        ends=[[i['pos']['x'],i['pos']['y'],uid[i['uuid']],i['description'],i['uuid']] for i in v]
        d['links'].append([n,*ends])
    a.out.write_text(json.dumps(d,separators=(',',':')))
def apply(a):
    b=p.LoadBoard(str(a.board))
    for n,items in json.loads(a.paths.read_text())['routed']:
        net=b.FindNet(n);assert net is not None
        for layer,end,start,w in items:
            if layer==-1:
                t=p.PCB_VIA(b);t.SetViaType(p.VIATYPE_THROUGH);t.SetPosition(point(*start));t.SetWidth(round(w*1e6));t.SetDrill({600000:300000,500000:200000,450000:200000}[round(w*1e6)])
            else:
                if end==start:continue
                t=p.PCB_TRACK(b);t.SetStart(point(*start));t.SetEnd(point(*end));t.SetLayer(LAYERS[layer]);t.SetWidth(round(w*1e6))
            t.SetNet(net);b.Add(t)
    p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(a.out),b)
if __name__=='__main__':
    app=argparse.ArgumentParser(description=__doc__);sub=app.add_subparsers(dest='mode',required=True)
    for name,fields in [('export',['board','drc','out']),('apply',['board','paths','out'])]:
        parser=sub.add_parser(name)
        for f in fields:parser.add_argument(f,type=Path)
    a=app.parse_args();(geometry if a.mode=='export' else apply)(a)

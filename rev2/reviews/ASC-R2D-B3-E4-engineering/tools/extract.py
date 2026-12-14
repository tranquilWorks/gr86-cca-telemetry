import pcbnew as k, json,collections
b=k.LoadBoard('cad/GR86_Rev1.kicad_pcb')
layers=[k.F_Cu,k.In1_Cu,k.In2_Cu,k.B_Cu]
def pt(v):return [round(v.x*1e-6,6),round(v.y*1e-6,6)]
def polys(z):
 return [[pt(y.CPoint(j)) for j in range(y.PointCount())] for y in (z.COutline(i) for i in range(z.OutlineCount()))]
def convert(p,l):
 z=k.SHAPE_POLY_SET()
 p.TransformShapeToPolygon(z,l,0,1000,k.ERROR_INSIDE)
 return polys(z)
tracks=[];vias=[];fp={};pads=[];zones=[];texts=[]
for i in b.GetTracks():
 if isinstance(i,k.PCB_VIA):
  vias.append(dict(xy=pt(i.GetPosition()),d=k.ToMM(i.GetDrillValue()),w=k.ToMM(i.GetWidth(k.F_Cu)),n=i.GetNetname()))
 else:
  tracks.append(dict(a=pt(i.GetStart()),b=pt(i.GetEnd()),l=layers.index(i.GetLayer()),w=k.ToMM(i.GetWidth()),n=i.GetNetname()))
for f in b.GetFootprints():
 ref=f.GetReference()
 assert ref not in fp
 f.BuildCourtyardCaches()
 fp[ref]=dict(xy=pt(f.GetPosition()),l=layers.index(f.GetLayer()),angle=f.GetOrientationDegrees(),part=f.GetFPIDAsString(),value=f.GetValue(),attr=f.GetAttributes(),dnp=f.IsDNP(),exc=f.IsExcludedFromBOM(),nopos=f.IsExcludedFromPosFiles(),court=polys(f.GetCourtyard(f.GetLayer())),refvisible=f.Reference().IsVisible(),models=len(list(f.Models())))
 for p in f.Pads():
  lay=list(p.GetLayerSet().Seq())
  cu=[i for i,j in enumerate(layers) if j in lay]
  pads.append(dict(ref=ref,num=p.GetNumber(),xy=pt(p.GetPosition()),n=p.GetNetname(),l=cu,shape=p.GetShape(),size=pt(p.GetSize()),drill=pt(p.GetDrillSize()),attr=p.GetAttribute(),ang=p.GetOrientationDegrees(),layers=lay,poly=convert(p,layers[cu[0]] if cu else lay[0]) if lay else []))
for z in b.Zones():
 for l in z.GetLayerSet().Seq():
  if l in layers:
   zones.append(dict(n=z.GetNetname(),l=layers.index(l),name=z.GetZoneName(),keep=z.GetIsRuleArea(),poly=polys(z.Outline()),fill=polys(z.GetFilledPolysList(l)) if not z.GetIsRuleArea() else []))
for s in b.GetDrawings():
 if isinstance(s,k.PCB_TEXT):texts.append([s.GetText(),s.GetLayerName(),pt(s.GetPosition()),pt(s.GetTextSize())])
print(len(fp),len(tracks),len(vias),len(pads),len(zones),len(texts))
print('pad counts',collections.Counter(p['shape'] for p in pads),'fp missing courtyard',sum(not f['court'] for f in fp.values()))
print('stack',collections.Counter(t['l'] for t in tracks))
json.dump(dict(fp=fp,t=tracks,v=vias,p=pads,z=zones,texts=texts),open('evidence/board.json','w'))

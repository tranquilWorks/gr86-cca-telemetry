"""Private placement and routing for the X supervisor. All coordinates are in mm."""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import parts as p
from parts import EN,N,LOCAL

NAME=p.NAME
OPEN='unconnected-(U155-~{MR}-Pad6)'
NETS=p.NETS+(OPEN,)
ALLOWED=(*p.ALLOWED,'3V3_ENABLE')
EXTRA=p.EXTRA
ALL=tuple(ref for ref in p.ALL if ref!='U155')
DRAW=p.DRAW
REWIRE=p.REWIRE
BACK=('R189',)
POSITION={
 'R188':(26.805,-4.27,0), 'R187':(26.95,-2.45,180), 'C168':(26.95,-.82,180),
 'R186':(27.475,1.63,90),'C186':(29.625,1.56,180),'C187':(31.735,-.65,-90),
 'R189':(31.10,1.56,0),'U155':(29.83,-1.475,90),
 'R162':(34.89,-3.97,0),'R163':(34.915,-5.83,180),
 'TP154':(33.89,-.78,0),
}
def verify_schema(q=p):
    new=ET.parse('new.xml')
    con={(node.get('ref'),node.get('pin')):net.get('name')
         for net in new.findall('nets/net') for node in net.findall('node')}
    for ref,names in q.EXPECTED.items():
        for pin,name in enumerate(names,1):
            assert con[ref,str(pin)]==(name or OPEN)
    assert con['U152','4']==con['TP154','1']==EN
    return new

def device(b,k,vec,q=p,ref='U155',locations=POSITION):
    # The DSE library uses three independent unnumbered paste apertures.
    # Do not assign these to electrical nets.
    node=verify_schema(q).find(f'components/comp[@ref="{ref}"]')
    name=node.findtext('footprint')
    assert name=='RevB:E920_DSE0006A'
    f=k.FootprintLoad('cad/libraries/RevB.pretty',name.split(':')[1])
    assert f and len(f.Models())==1
    f.SetFPIDAsString(name)
    f.SetReference(ref)
    path=k.KIID_PATH()
    path.clear()
    for ident in (node.find('sheetpath').get('tstamps')+node.findtext('tstamps')).strip('/').split('/'):
        path.push_back(k.KIID(ident))
    f.SetPath(path)
    b.Add(f)
    x,y,a=locations[ref]
    f.SetPosition(vec(x,y))
    f.SetOrientationDegrees(a)
    f.SetValue(node.findtext('value'))
    label=f.Reference()
    label.SetLayer(k.F_Fab)
    label.SetPosition(f.GetPosition())
    label.SetTextSize(vec(.55,.55))
    label.SetTextThickness(85000)
    label.SetTextAngle(k.EDA_ANGLE(0,k.DEGREES_T))
    label.SetVisible(True)
    f.Value().SetVisible(False)
    fields={a.get('name'):a.text or '' for a in node.findall('fields/field')}
    fields.update(Description=node.findtext('description'),Datasheet=node.findtext('datasheet'),
                  Drawing=q.DRAW[ref])
    for key,val in fields.items():
        if key not in ('Reference','Value','Footprint'):
            f.SetField(key,val)
            fld=f.GetFieldByName(key)
            if fld:
                fld.SetVisible(False)
    paste=0
    for pad in f.Pads():
        if pad.GetNumber():
            n=q.EXPECTED[ref][int(pad.GetNumber())-1] or OPEN
            assert b.FindNet(n)
            pad.SetNet(b.FindNet(n))
        else:
            assert list(pad.GetLayerSet().Seq())==[k.F_Paste]
            paste+=1
    assert paste==3

def clear(b,k,vec,xy,q=p):
    device(b,k,vec,q)
    f=b.FindFootprintByReference('TP154')
    assert f and xy(f.GetPosition())==(33.,-1.)
    f.SetPosition(vec(*POSITION['TP154'][:2]))
    discarded=[]
    for t in list(b.GetTracks()):
        if isinstance(t,k.PCB_VIA) or t.GetLayer()!=k.F_Cu:
            continue
        a,z=xy(t.GetStart()),xy(t.GetEnd())
        if ((t.GetNetname()==EN and min(a[0],z[0])<34.85) or
            (t.GetNetname()=='+5V' and (a,z)==((25.85,-4.),(30.3,.45))) or
            (t.GetNetname()=='GND' and (a,z) in (
             ((28.8,-2.9),(28.8,-2.65)),((28.8,-2.65),(29.38,-2.07))))):
            discarded.append(t.GetNetname())
            b.Delete(t)
    assert (discarded.count(EN),discarded.count('GND'),discarded.count('+5V'))==(10,2,1),discarded

    for t in list(b.GetTracks()):
        if t.GetNetname()!='3V3_ENABLE' or isinstance(t,k.PCB_VIA) or t.GetLayer()!=k.F_Cu:
            continue
        if xy(t.GetStart())==(26.225,-.5):
            b.Delete(t)
    f.Reference().SetTextAngle(k.EDA_ANGLE(0,k.DEGREES_T))
    f.Reference().SetPosition(vec(33.795,1.15))
    b.FindFootprintByReference('R160').Reference().SetPosition(vec(25.995,-5.956))
    for g in b.GetDrawings():
        if isinstance(g,k.PCB_TEXT):
            if g.GetText()=='152':
                g.SetPosition(vec(31.98,4.29))
                g.SetTextAngle(k.EDA_ANGLE(90,k.DEGREES_T))
            if g.GetText()=='SYS':
                g.SetPosition(vec(30.63,3.73))

def route():
    out=[]
    def path(n,*pts,w=.18,l=0):
        for a,b in zip(pts,pts[1:]):
            dx,dy=[abs(i-j) for i,j in zip(a,b)]
            assert max(dx,dy)>1e-6 and (min(dx,dy)==0 or abs(dx-dy)<1e-6),(n,a,b)
            out.append(dict(n=n,l=l,a=a,b=b,w=w))
    def via(n,x,y):
        out.append(dict(n=n,xy=(x,y),w=.6,d=.3))
    path('3V3_ENABLE',(25.1,-1.625),(25.1,-.125),(26.225,1.),w=.16)
    # Locally decouple the detector before R151. Reuse the X tap.
    path('+5V',(29.83,-.875),(29.83,-.02),(30.3,.45),(30.3,1.56),w=.20)
    path('+5V',(30.30,.45),(30.30,1.56),w=.205,l=5)
    path('+5V',(27.475,2.455),(28.255,3.235),(29.535,3.235),(30.3,2.47),(30.3,1.56),w=.20)
    path(LOCAL+p.SENSE,(27.75,-2.45),(27.75,-.925),(27.75,-.005),(27.475,.27),(27.475,.805))
    path(LOCAL+p.SENSE,(27.75,-.925),(29.315,-.925))
    path(LOCAL+p.TAP,(25.8925,-4.27),(25.8925,-3.4525),(26.125,-3.22),(26.125,-2.45))
    path(LOCAL+p.CT,(30.345,-.875),(30.95,-.875),(31.40,-1.325),(31.735,-1.325))
    # Open drain and divider meet at TP154.
    path(LOCAL+p.RESET,(30.33,-2.075),(30.33,-2.40),(30.83,-2.90),
         (31.9,-2.90),(33.02,-2.90),(34.09,-3.97))
    via(LOCAL+p.RESET,31.90,-2.90)
    path(LOCAL+p.RESET,(31.90,-2.90),(31.90,1.56),l=5)
    path(EN,(35.8275,-5.83),(35.8275,-4.9875),(35.69,-4.85),(35.69,-3.97),(35.69,-3.47),
         (33.89,-1.67),(33.89,-.78),(33.89,-.11),(34.85,.85))
    path('GND',(34.,-5.83),(33.45,-5.83),(32.25,-4.63),(32.25,-4.))
    path('GND',(27.7175,-4.27),(28.8,-3.1875),(28.8,-2.9))
    path('GND',(29.83,-2.075),(29.83,-2.51),(29.44,-2.9),(28.8,-2.9))
    path('GND',(31.735,.025),(31.735,.47),(31.995,.73))
    path('GND',(28.95,1.56),(28.95,2.574))
    via('GND',28.95,2.574)
    return out

if __name__=='__main__':
    N.scratch()
    N.build_board('new.xml',sys.modules[__name__],route(),refill='--fast' not in sys.argv)

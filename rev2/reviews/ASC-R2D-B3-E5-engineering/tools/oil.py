"""Draw the actual OIL_SIG copper on both revisions in a common top projection."""
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
import json
c=Canvas('review/Oil-entry.pdf',pagesize=(842,558),invariant=1)
navy='#143548';teal='#007962';orange='#BE4E28'
def text(x,y,s,size=10,color=navy,b=False):
 c.setFillColor(HexColor(color));c.setFont('Helvetica-Bold' if b else 'Helvetica',size);c.drawString(x,y,s)
text(34,522,'GR86     /     R2D     /     ENGINEERING HOLD                                         S01      •      OIL INPUT',11,teal,True)
text(34,487,'Moving D501 to the oil connector',24,navy,True)
text(34,461,'OIL_SIG in top projection. Color identifies the routing layer. Circles mark layer changes. Other nets and pours are omitted.')
outline=json.load(open('tools/outline.json'))
for j,name in enumerate(['prior','evidence']):
 d=json.load(open(name+'/board.json'));x=34+j*403
 text(x,423,['B3-E2     /     Remote clamp','B3-E5     /     Connector clamp'][j],14,navy,True)
 def p(a):return (x+74+3.03*a[0],367-3.03*a[1])
 c.setLineWidth(.75);c.setStrokeColor(HexColor('#7894A0'))
 for a,z in zip(outline,outline[1:]+outline[:1]):c.line(*p(a),*p(z))
 for a in d['p']:
  if a['num'] and a['n']!='OIL_SIG':
   c.setFillColor(HexColor('#CFDBDF'));c.circle(*p(a['xy']),.85,stroke=0,fill=1)
 c.setLineCap(1);c.setLineWidth(2)
 for t in d['t']:
  if t['n']=='OIL_SIG':
   c.setStrokeColor(HexColor([teal,'#8676AE','#C9880A',orange][t['l']]))
   c.line(*p(t['a']),*p(t['b']))
 for v in d['v']:
  if v['n']=='OIL_SIG':
   c.setStrokeColor(HexColor(navy));c.setFillColor(HexColor('#FFFFFF'));c.circle(*p(v['xy']),2.4,stroke=1,fill=1)
 for q in d['p']:
  if q['n']!='OIL_SIG':continue
  u,v=p(q['xy']);r=q['ref']
  c.setFillColor(HexColor(navy));c.circle(u,v,2.5,stroke=0,fill=1)
  a,b={'R511':(-16,10),'J701':(-39,-6),'D501':(6,-9) if j else (-12,10),'TP501':(3,-12)}[r]
  text(u+a,v+b,r+'.'+q['num'],9,navy,True)
 text(x,72,['131.056 mm    /    5 changes','3.215 mm    /    0 changes'][j],16,orange if not j else teal,True)
 text(x,55,'J701.3 to D501.1 along routed centerline and layer transitions',9)
for k,(s,col) in enumerate(zip(['Front','In1','In2','Back'],[teal,'#8676AE','#C9880A',orange])):text(34+k*50,24,s,10,col,True)
text(245,24,'The front signal leaves the through-hole separately. Validate residual clamp voltage on hardware.',10)
c.showPage();c.save()

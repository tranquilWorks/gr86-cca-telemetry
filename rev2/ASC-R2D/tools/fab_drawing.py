"""Dimension the native outline, plot every drill/slot and reconcile the two Excellon files."""
from collections import Counter
from hashlib import sha256
import json
import sys
from pathlib import Path
import pcbnew as pcb
import pymupdf as pdf
from drill_artwork import native_holes,check

root=Path(__file__).resolve().parents[1]
path=root/'cad/GR86_Rev1.kicad_pcb'
b=pcb.LoadBoard(str(path))
edge=pcb.SHAPE_POLY_SET()
if not b.GetBoardPolygonOutlines(edge,False) or edge.OutlineCount()!=1:raise ValueError("Expected one board outline")
loop=edge.COutline(0);points=[tuple(x/1e6 for x in loop.CPoint(i)) for i in range(loop.PointCount())]
xmin,ymin=map(min,zip(*points));xmax,ymax=map(max,zip(*points))
holes=native_holes(b)
report=check(b,Path(sys.argv[1]),path.stem)
report['board_sha256']=sha256(path.read_bytes()).hexdigest()
(root/'verification/drill.json').write_text(json.dumps(report,indent=2)+'\n')
d=pdf.open();page=d.new_page(width=595,height=842)
def text(x,y,t,s=10):page.insert_text((x,y),t,fontsize=s)
def pt(x,y):return pdf.Point(70+(x-xmin)*3.6,105+(y-ymin)*3.6)
text(40,40,'ASC-R2D  |  Fabrication drawing and drill map',18)
text(40,62,'Engineering quote candidate. All dimensions in mm. Use supplied Excellon for drill locations.')
page.draw_polyline([pt(*p) for p in points+[points[0]]],color=(0,0,0),width=.9)
for ref,h in holes:
    a=pt(h.start[0],-h.start[1]);z=pt(h.end[0],-h.end[1]);color=(.05,.32,.55) if h.kind=='PTH' else (.75,.22,.10)
    if a==z:page.draw_circle(a,h.diameter*1.8,color=color,width=.35)
    else:page.draw_line(a,z,color=color,width=h.diameter*3.6)
text(70,93,f'Outline width {xmax-xmin:.2f}')
text(70,125+(ymax-ymin)*3.6,f'Outline height {ymax-ymin:.2f}     Blue: plated      Red: non-plated')
text(40,545,'Finished board and hole requirements',13)
lines=['Four layers, finished board 1.47 to 1.67 at the Micro-Fit headers. Report measured values.',
       'F.Cu / In1 / In2 / B.Cu nominal 70 / 35 / 35 / 70 um. Requested minima 60 / 30 / 30 / 60 um.',
       'Minimum through-hole barrel plating 20 um. Quote at least 90% of drawn trace width.',
       'Seven Micro-Fit headers: 42 finished plated terminals, diameter 1.02 +/-0.05.',
       'Nine Micro-Fit snap pegs: finished non-plated diameter 3.00 +/-0.05.',
       'J1201 USB4105-GF-A: two diameter 0.65 locators and four plated 0.60 wide slots,',
       'two 1.40 long and two 1.70 long. Quote achievable finished slot and locator tolerances.',
       'U1301: common mask opening; U1401: 0.15 copper gaps between pins 9/10/11.',
       'Approve mask webs, stencil and inspection against the two supplied film ZIPs.',
       'Factory film removes all 20 U401 front paste deposits. Confirm top and bottom processes.',
       'Supplier drawing response, material stack, tolerances, coupon and first-article measurements pending.']
for i,line in enumerate(lines):text(40,570+18*i,line,9)
text(40,805,'Native board SHA-256 '+report['board_sha256'],8)
d.save(root/'drawings/fabrication-and-drill.pdf')

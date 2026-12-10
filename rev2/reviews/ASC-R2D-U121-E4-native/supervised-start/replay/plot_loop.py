"""Generate a vector PDF of the two measured-model limiting Bode curves. Requires PyMuPDF."""
import argparse,csv,math
from pathlib import Path
import pymupdf as pdf

TEAL=(.00,.37,.38)
ORANGE=(.72,.27,.06)
INK=(.12,.16,.19)
GRID=(.84,.87,.88)
def read(path):
    with path.open() as f:rows=list(csv.reader(f));points=[]
    prev=None
    for fr,db,angle in rows[1:]:
        angle=float(angle)
        if prev is not None:angle-=360*round((angle-prev)/360)
        prev=angle;points.append((float(fr),float(db),angle))
    return points

def panel(page,curves,top,bottom,lo,hi,marks,col,title,limit):
    left,right=75,685
    x=lambda freq:left+(right-left)*math.log(freq/1000)/math.log(300)
    y=lambda value:bottom-(bottom-top)*(value-lo)/(hi-lo)
    page.insert_text((23,top-11),title,fontsize=11,color=INK,fontname='hebo')
    for v in marks:
        yy=y(v);page.draw_line((left,yy),(right,yy),color=GRID,width=.5)
        page.insert_text((left-36,yy+3),str(v),fontsize=8.5,color=INK)
    for fr,label in [(1000,'1k'),(3000,'3k'),(10000,'10k'),(30000,'30k'),(100000,'100k'),(300000,'300k')]:
        xx=x(fr);page.draw_line((xx,top),(xx,bottom),color=GRID,width=.5);page.insert_text((xx-7,bottom+12),label,fontsize=8.5,color=INK)
    page.draw_line((left,y(limit)),(right,y(limit)),color=(.29,.32,.34),width=.8,dashes='[4 3] 0')
    for data,color in curves:
        segment=[]
        for j,r in enumerate(data):
            if not 1000<=r[0]<=300000:continue
            v=r[col]
            if lo<=v<=hi:segment.append((x(r[0]),y(v)))
            else:
                if len(segment)>1:page.draw_polyline(segment,color=color,width=1.4)
                segment=[]
        if len(segment)>1:page.draw_polyline(segment,color=color,width=1.4)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('common','separate','out'):p.add_argument(k,type=Path)
    a=p.parse_args();curves=[(read(a.common),ORANGE),(read(a.separate),TEAL)]
    doc=pdf.open();page=doc.new_page(width=720,height=560)
    page.insert_text((25,34),'5 V regulator loop response',fontsize=22,fontname='hebo',color=INK)
    page.insert_text((25,57),'Limiting phase-margin cases for the common and individually damped output banks',fontsize=11,color=INK)
    for xpos,color,txt in [(25,ORANGE,'E4.7   Shared 22 mOhm damper'),(322,TEAL,'E4.8   Separate 56 mOhm dampers')]:
        page.draw_line((xpos,82),(xpos+26,82),color=color,width=2.6);page.insert_text((xpos+33,85),txt,fontsize=10,color=INK)
    panel(page,curves,126,271,-60,45,[-60,-40,-20,0,20,40],1,'Return-ratio magnitude (dB)',0)
    panel(page,curves,319,449,-270,0,[-270,-225,-180,-135,-90,-45,0],2,'Unwrapped phase (degrees)',-180)
    page.insert_text((314,479),'Frequency (Hz)',fontsize=10,color=INK)
    page.insert_text((25,511),'Each curve uses its own limiting component values. The common-damper curve crosses unity three times.',fontsize=10,color=INK)
    page.insert_text((25,530),'The separate-damper curve crosses once, with 48.65 degrees of phase margin. Both replays use 4,097 frequency samples.',fontsize=10,color=INK)
    doc.set_metadata({'title':'5 V regulator loop response','subject':'E4.7 and E4.8 limiting cases'});doc.save(a.out,deflate=True)

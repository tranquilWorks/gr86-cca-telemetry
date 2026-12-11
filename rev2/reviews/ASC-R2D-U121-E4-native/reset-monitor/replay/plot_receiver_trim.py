"""Plot the switched receiver load transient and its measured margin at TP122."""
import argparse,csv
from pathlib import Path
import numpy as np
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor

def draw(before,after,output):
    old,new=[np.loadtxt(p,skiprows=1,usecols=(0,1)) for p in (before,after)]
    paper=canvas.Canvas(str(output),pagesize=(682,410),invariant=1)
    paper.setTitle('Rev 2 hot receiver load step')
    ink=HexColor('#142b38');gray=HexColor('#52636d');blue=HexColor('#007181');orange=HexColor('#a33d13')
    paper.setFillColor(ink);paper.setFont('Helvetica-Bold',21);paper.drawString(43,365,'A resistor trim restores the 5 V receiver margin')
    paper.setFont('Helvetica',11);paper.setFillColor(gray)
    paper.drawString(44,343,'TP122 relative to TP123 during the 0.15 to 0.99 A load step, 64 mA GPS, hot and thinner copper.')
    x0,x1,y0,y1=83,630,95,286
    xmin,xmax=3,31;ymin,ymax=4.897,4.935
    xx=lambda t:x0+(t-xmin)/(xmax-xmin)*(x1-x0)
    yy=lambda v:y0+(v-ymin)/(ymax-ymin)*(y1-y0)
    paper.setFont('Helvetica',9)
    for v in (4.90,4.91,4.92,4.93):
        paper.setStrokeColor(HexColor('#91a5ad'));paper.setLineWidth(.35);paper.line(x0,yy(v),x1,yy(v))
        paper.setFillColor(gray);paper.drawRightString(x0-9,yy(v)-3,f'{v:.3f}')
    for t in (5,10,15,20,25,30):
        paper.setFillColor(gray);paper.drawCentredString(xx(t),y0-14,str(t))
    paper.drawCentredString((x0+x1)/2,y0-31,'Time after load step (microseconds)')
    paper.setFont('Helvetica',9);paper.drawString(x0,y1+9,'TP122 (V)')
    paper.saveState();box=paper.beginPath();box.rect(x0,y0,x1-x0,y1-y0);paper.clipPath(box,stroke=0,fill=0)
    paper.setDash(3,3);paper.setLineWidth(1);paper.setStrokeColor(ink);paper.line(x0,yy(4.9),x1,yy(4.9));paper.setDash()
    for wave,color in [(old,orange),(new,blue)]:
        x=(wave[:,0]-.135)*1e6;m=(x>=xmin-1)&(x<=xmax+1)
        path=paper.beginPath();curve=list(zip(x[m],wave[m,1]));path.moveTo(xx(curve[0][0]),yy(curve[0][1]))
        for t,v in curve[1:]:path.lineTo(xx(t),yy(v))
        paper.setLineWidth(2);paper.setStrokeColor(color);paper.drawPath(path)
        i=wave[wave[:,0]>=.133,1].argmin();k=np.flatnonzero(wave[:,0]>=.133)[i]
        paper.setFillColor(color);paper.circle(xx(x[k]),yy(wave[k,1]),3,fill=1,stroke=0)
    paper.restoreState()
    for i,(name,color,wave) in enumerate([('E4.21   66.5 kohm',orange,old),('E4.22   69.8 kohm',blue,new)]):
        left=83+i*279;paper.setFillColor(color);paper.setFont('Helvetica-Bold',11)
        paper.drawString(left,316,name+'     '+format(min(wave[wave[:,0]>=.133,1]),'.6f')+' V minimum')
    paper.setFont('Helvetica',9);paper.setFillColor(gray)
    paper.drawString(44,35,'Transient simulation. The dashed line marks the 4.900 V minimum. Both curves use the same load, copper and solver settings.')
    paper.save()

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('before','after','output'):p.add_argument(name,type=Path)
    draw(**vars(p.parse_args()))

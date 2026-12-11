"""Plot the same two fine-step issued cases before and after the E4.17 compensation change."""
import argparse,csv,gzip,io
from pathlib import Path
from reportlab.pdfgen import canvas

def series(path,start,end):
    out=[]
    with path.open() as f:
        next(f)
        for line in f:
            t,v,*_=line.split(maxsplit=2);t=float(t)*1e3
            if t>end:break
            if t>=start:out.append((t,float(v)))
    if len(out)<100:raise ValueError(path)
    return out

def run(a):
    a.out.mkdir(parents=True,exist_ok=True)
    doc=canvas.Canvas(str(a.out/'voltage-margin.pdf'),pagesize=(740,490),invariant=1)
    doc.setTitle('TP122 voltage under the same load and input conditions')
    doc.setFont('Helvetica-Bold',20);doc.drawString(55,447,'5 V rail voltage on two limiting issued cases')
    doc.setFont('Helvetica',11);doc.drawString(55,424,'TP122 from the averaged circuit, replayed at a maximum internal step of 0.1875 µs.')
    palette=[(.33,.36,.40),(.02,.40,.50)]
    labels=('E4.17','E4.18') if a.unload_before else ('E4.13','E4.17')
    for i,n in enumerate(labels):
        x=55+i*120;doc.setStrokeColorRGB(*palette[i]);doc.setLineWidth(2);doc.line(x,402,x+26,402);doc.drawString(x+33,398,n)
    data=[]
    panels=[('timing-14',5.998,6.040,4.89,4.99,4.90,'8 V heavy load step'),('main-3711',5.3,5.9,5.025,5.11,5.10,'16 V startup peak')]
    if a.unload_before:panels[1]=('main-1654',7.999,8.035,5.00,5.11,5.10,'16 V heavy unload')
    for i,(case,start,end,low,high,limit,title) in enumerate(panels):
        left=65+i*352;right=left+278;bottom=114;top=337
        curves=[series(base/case/'wave.dat',start,end) for base in (a.unload_before if i and a.unload_before else a.before,a.after)]
        xx=lambda t:left+(t-start)/(end-start)*(right-left)
        yy=lambda v:bottom+(v-low)/(high-low)*(top-bottom)
        doc.setFont('Helvetica-Bold',13);doc.drawString(left,360,title)
        doc.setFont('Helvetica',9);doc.drawString(left,344,case.replace('-',' row '))
        doc.setStrokeColorRGB(.78,.80,.82);doc.setLineWidth(.5)
        for j in range(5):
            v=low+(high-low)*j/4;y=yy(v);doc.line(left,y,right,y);doc.drawRightString(left-5,y-3,f'{v:.3f}')
            t=start+(end-start)*j/4;doc.drawCentredString(xx(t),bottom-16,f'{t:.3f}')
        doc.setStrokeColorRGB(.65,.20,.12);doc.setDash(5,3);doc.line(left,yy(limit),right,yy(limit));doc.setDash([])
        for color,name,curve in zip(palette,labels,curves):
            doc.saveState();clip=doc.beginPath();clip.rect(left,bottom,right-left,top-bottom);doc.clipPath(clip,stroke=0,fill=0)
            doc.setStrokeColorRGB(*color);doc.setLineWidth(1.5);p=doc.beginPath()
            for j,(t,v) in enumerate(curve):
                data.append((name,case,t,v))
                if j==0:p.moveTo(xx(t),yy(v))
                else:p.lineTo(xx(t),yy(v))
            doc.drawPath(p);doc.restoreState()
        v=[(min if i==0 else max)(v for t,v in curve) for curve in curves]
        doc.drawCentredString((left+right)/2,bottom-34,'Time from start (ms)')
        doc.setFont('Helvetica-Bold',10);doc.drawString(left,56,f'{v[0]:.6f} V to {v[1]:.6f} V')
    doc.setFont('Helvetica',9);doc.drawString(55,27,'Dashed lines mark the 4.90 V and 5.10 V acceptance limits. The full case tables include the other extremes.');doc.save()
    with (a.out/'voltage-margin.csv.gz').open('wb') as f,gzip.GzipFile(filename='',mode='wb',mtime=0,fileobj=f) as z,io.TextIOWrapper(z,encoding='ascii',newline='') as text:
        w=csv.writer(text,lineterminator='\n');w.writerow(['revision','case','time_ms','TP122_V']);w.writerows(data)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('before','after','out'):p.add_argument(k,type=Path)
    p.add_argument('--unload-before',type=Path)
    run(p.parse_args())

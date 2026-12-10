"""Plot the old and revised simulated 8 V hot recovery from identical fine-step waveforms."""
import argparse,csv,gzip
from pathlib import Path
from reportlab.pdfgen import canvas
def sample(file):
    result=[];lo=1e3;seen=-1
    with file.open() as f:
        next(f)
        for line in f:
            t,v,*_=line.split(maxsplit=2);t=float(t)*1000;v=float(v)
            if t>=38:lo=min(lo,v)
            if 34<=t<=41 and int(t*400)!=seen:
                result.append((t,v));seen=int(t*400)
    return result,lo
def run(a):
    a.out.mkdir(exist_ok=True,parents=True);curves=[sample(p) for p in (a.old,a.new)]
    with (a.out/'hot-recovery.csv.gz').open('wb') as f,gzip.GzipFile(fileobj=f,filename='',mtime=0,mode='wb') as z:
        z.write(b'revision,time_ms,TP122_V\n')
        for label,(rows,_) in zip(('E4.12','E4.13'),curves):
            for t,v in rows:z.write(f'{label},{t:.7f},{v:.9f}\n'.encode())
    c=canvas.Canvas(str(a.out/'hot-recovery.pdf'),pagesize=(660,410),invariant=1)
    c.setTitle('5 V rail after an 8 V input brownout');c.setFont('Helvetica-Bold',20);c.drawString(46,365,'5 V rail after an 8 V input brownout')
    c.setFont('Helvetica',10);c.drawString(46,345,'Hot profile, 0.99 A load, simulated at 0.1875 µs maximum timestep.')
    left,right,bottom,top=76,625,88,311
    xx=lambda t:left+(t-34)*(right-left)/7
    yy=lambda v:bottom+(v-4.3)*(top-bottom)/.8
    c.setFont('Helvetica',9)
    for v in (4.3,4.5,4.7,4.9,5.1):
        y=yy(v);c.setStrokeColorRGB(.83,.85,.86);c.line(left,y,right,y);c.drawRightString(left-8,y-3,f'{v:.2f}')
    for t in range(34,42):c.drawCentredString(xx(t),bottom-16,str(t))
    c.drawString(23,top+8,'TP122 (V)');c.drawCentredString((right+left)/2,bottom-32,'Time from start of simulation (ms)')
    c.setDash(4,3);c.setStrokeColorRGB(.33,.36,.38);c.line(xx(38),bottom,xx(38),top);c.line(left,yy(4.9),right,yy(4.9));c.setDash()
    c.drawString(xx(38)+4,top+8,'Recovery deadline')
    for (data,low),color,name,x in zip(curves,[(.70,.25,.11),(0,.37,.36)],['E4.12','E4.13'],[52,337]):
        c.setStrokeColorRGB(*color);c.setLineWidth(1.6);path=c.beginPath()
        for i,(t,v) in enumerate(data):
            (path.lineTo if i else path.moveTo)(xx(t),yy(v))
        c.drawPath(path);c.line(x,33,x+22,33);c.setFont('Helvetica',10);c.drawString(x+29,29,f'{name}  minimum after 38 ms  {low:.4f} V')
    c.showPage();c.save()
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('old','new','out'):ap.add_argument(k,type=Path)
    run(ap.parse_args())

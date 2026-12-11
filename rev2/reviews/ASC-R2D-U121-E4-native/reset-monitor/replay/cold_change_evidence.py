"""Record the fitted soft-start effect on the accepted discharged-start switching output."""
import argparse
import csv
import gzip
import hashlib
import json
import shutil
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import numpy as np
from reportlab.pdfgen import canvas
from cold_regression import process

def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()

def make(work,out):
    out.mkdir(parents=True,exist_ok=True);cases=[];bands={};archive=[]
    for row in ('14','130'):
        for name,folder,cap in [
            ('E4.18-12ns',work/'balanced-cold/reference',work/'balanced-cold/reference-captures'),
            ('E4.18-6ns',work/'balanced-cold/reference-fine',work/'balanced-cold/fine-captures'),
            ('E4.19-12ns',work/'ss-internal/47-30.1/runs',work/'ss-internal/47-30.1/captures'),
            ('E4.19-6ns',work/'ss-internal/47-30.1/fine',work/'ss-internal/47-30.1/fine-captures'),
            ('E4.19-8ns',work/'ss-internal/47-30.1/eight-ns',work/'ss-internal/47-30.1/eight-ns-captures')]:
            if name=='E4.19-6ns' and row=='130' and (work/'ss-internal/47-30.1/fine-retry-captures'/row/'accepted-summary.json').is_file():
                folder=work/'ss-internal/47-30.1/fine-retry'
                cap=work/'ss-internal/47-30.1/fine-retry-captures'
            folder=folder/row;cap=cap/row
            if not (cap/'accepted-summary.json').exists():continue
            stats=json.loads((cap/'accepted-summary.json').read_text())
            assert stats['input_sha256']==digest(folder/'cold.cir') and stats['macro_sha256']==digest(folder/'controller.lib')
            r,b=process(folder);bands[row,name]=b
            for f in cap.iterdir():
                if f.is_file():archive.append((row+'/'+name+'/'+f.name,f))
            for fn in ('cold.cir','solver.log','solve.json'):archive.append((row+'/'+name+'/'+fn,folder/fn))
            cases.append(dict(row=row,version=name,**stats))
    interrupted=work/'ss-internal/47-30.1/fine/130'
    if interrupted.exists() and not (interrupted/'solve.json').exists():
        for filename in ('cold.cir','solver.log'):
            archive.append(('130/E4.19-6ns-first-attempt/'+filename,interrupted/filename))
    model=work/'ss-internal/47-30.1/runs/14/controller.lib';assert all(v['macro_sha256']==digest(model) for v in cases);archive.append(('controller.lib',model))
    for row in ('14','130'):
        a=(work/'balanced-cold/reference'/row/'cold.cir').read_text().splitlines()
        b=(work/'ss-internal/47-30.1/runs'/row/'cold.cir').read_text().splitlines()
        assert [l for l in a if not l.startswith(('Rassist ','Css '))]==[l for l in b if not l.startswith('Css ')]
    with (out/'cycle-and-rail-results.json').open('w') as f:json.dump(cases,f,indent=2);f.write('\n')
    with ZipFile(out/'fixtures-and-measurements.zip','w') as z:
        for name,f in sorted(archive):
            i=ZipInfo(name,(2026,12,11,0,0,0));i.external_attr=0o100644<<16;z.writestr(i,f.read_bytes(),compress_type=ZIP_DEFLATED)
    with ZipFile(out/'fixtures-and-measurements.zip') as z:assert z.testzip() is None
    with (out/'voltage-bands.csv.gz').open('wb') as f,gzip.GzipFile(fileobj=f,filename='',mode='wb',mtime=0) as z:
        z.write(b'row,version,begin_ms,end_ms,mean_TP122_V,min_TP122_V,max_TP122_V,mean_SS_V,mean_COMP_V,mean_FB_V\n')
        for (row,name),b in bands.items():
            for line in b:z.write((','.join([row,name]+[f'{v:.10g}' for v in line])+'\n').encode())
    can=canvas.Canvas(str(out/'cold-load-step.pdf'),pagesize=(670,485),invariant=1)
    can.setTitle('Discharged-start 5 V load step');can.setFont('Helvetica-Bold',17);can.drawString(53,445,'Discharged startup and 0.15 A to 0.99 A load step')
    for row,y in [('14',265),('130',92)]:
        left=70;width=540;h=113
        x=lambda ms:left+(ms-5.5)/2.5*width
        v=lambda voltage:y+(voltage-4.62)/.5*h
        can.setFont('Helvetica-Bold',10);can.setFillColorRGB(.10,.13,.17);can.drawString(left,y+h+16,('8 V source' if row=='14' else '16 V source')+'   |   timing row '+row)
        can.setFillColorRGB(.90,.96,.91);can.rect(left,v(4.9),width,v(5.1)-v(4.9),fill=1,stroke=0)
        for val in (4.7,4.8,4.9,5.,5.1):
            can.setFont('Helvetica',8);can.setFillColorRGB(.21,.22,.24);can.drawRightString(left-5,v(val)-3,f'{val:.1f} V');can.setStrokeColorRGB(.81,.82,.82);can.line(left,v(val),left+width,v(val))
        for ms in (5.5,6,6.5,7,7.5,8):can.drawCentredString(x(ms),y-12,f'{ms:g} ms')
        can.setDash(3,2);can.line(x(6),y,x(6),y+h);can.setDash()
        can.saveState();clip=can.beginPath();clip.rect(left,y,width,h);can.clipPath(clip,stroke=0)
        for name,color in [('E4.18-6ns',(.72,.29,.13)),('E4.19-6ns',(.04,.32,.57))]:
            if (row,name) not in bands:continue
            points=[(x((a+b)/2),v(avg)) for a,b,avg,*_ in bands[row,name] if b>=5.5]
            path=can.beginPath();path.moveTo(*points[0])
            for pt in points[1:]:path.lineTo(*pt)
            can.setStrokeColorRGB(*color);can.setLineWidth(1.8);can.drawPath(path)
        can.restoreState()
    can.setFillColorRGB(.16,.17,.19);can.setFont('Helvetica',9);can.drawString(54,46,'Orange shows E4.18 (6 ns). Blue shows E4.19 (6 ns). Lines show 10 us means.')
    can.drawString(54,31,'Shading shows the allowed voltage. The companion CSV gives extrema from every accepted step.');can.save()
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('work',type=Path);p.add_argument('output',type=Path);a=p.parse_args();make(a.work,a.output)

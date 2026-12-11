"""Compare two discharged switching runs on their actual shared prefix and chart accepted samples."""
import argparse
import csv
import gzip
import hashlib
import json
import re
from pathlib import Path
import numpy as np
from reportlab.pdfgen import canvas

def read(folder):
    f=folder/'stream.raw'
    with f.open('rb') as h:
        raw=h.read(8192);head,sep,_=raw.partition(b'Binary:\n')
        if not sep:raise ValueError('invalid raw header')
    names=[n.decode() for n in re.findall(rb'^\s*\d+\s+(\S+)\s+\w+',head.split(b'Variables:\n')[-1],re.M)]
    offset=len(head)+len(sep);count=(f.stat().st_size-offset)//(8*len(names))
    x=np.memmap(f,mode='r',offset=offset,dtype='float64',shape=(count,len(names)))
    t=np.ascontiguousarray(x[:,0])
    status=json.loads((folder/'solve.json').read_text())
    if status['deck_sha256']!=hashlib.sha256((folder/'cold.cir').read_bytes()).hexdigest():raise ValueError('deck hash mismatch')
    return names,x,t,status

def process(folder):
    names,x,t,status=read(folder);ms0=.006;ms1=.008
    arrived=float(t[-1]);lo,hi=t.searchsorted([ms0,ms1],side='left')
    volts=x[:,names.index('v(rail)')];valid=hi>lo
    # Non-overlapping 10 us windows, with time-uniform 50 ns sampling for the mean.
    # Minima and maxima for each band come directly from every solver-accepted step.
    bands=[];step=10e-6
    for j in range(int(arrived/step)):
        a=j*step;b=(j+1)*step;i,k=t.searchsorted([a,b]);sl=slice(max(0,i-1),min(k+1,len(t)))
        times=a+(np.arange(200)+.5)*step/200
        mean=lambda n:float(np.interp(times,t[sl],x[sl,names.index(n)]).mean())
        bands.append([a*1000,b*1000,mean('v(rail)'),float(volts[i:k].min()),float(volts[i:k].max()),mean('v(ss)'),mean('v(comp)'),mean('v(fb)')])
    return dict(end_ms=1000*arrived,solver_errors=status['errors'],observed_6_to_8ms_min_V=float(volts[lo:hi].min()) if valid else None,observed_6_to_8ms_max_V=float(volts[lo:hi].max()) if valid else None,complete=arrived>=ms1 and not status['errors'],accepted=len(t)),np.array(bands)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('original',type=Path);p.add_argument('converted',type=Path);p.add_argument('out',type=Path);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    output={};plots={}
    for row in ('14','130'):
        stats={};bands={}
        for mode,folder in (('original',a.original),('converted',a.converted)):
            stats[mode],bands[mode]=process(folder/row)
        n=min(map(len,bands.values()));d=bands['converted'][:n,2]-bands['original'][:n,2]
        stats['shared_prefix']=dict(end_ms=n*.01,mean_rail_RMS_difference_mV=float(np.sqrt(np.mean(d*d))*1000),largest_10us_mean_rail_difference_mV=float(np.abs(d).max()*1000))
        output[row]=stats;plots[row]=bands
    (a.out/'cold-comparison.json').write_text(json.dumps(output,indent=2)+'\n')
    with gzip.open(a.out/'cold-bands.csv.gz','wt') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow('row model begin_ms end_ms mean_rail_V minimum_rail_V maximum_rail_V mean_SS_V mean_COMP_V mean_FB_V'.split())
        for row,modes in plots.items():
            for mode,b in modes.items():w.writerows([[row,mode,*v] for v in b])
    can=canvas.Canvas(str(a.out/'cold-switching.pdf'),pagesize=(680,520),invariant=1)
    can.setTitle('Discharged startup and heavy load');can.setFont('Helvetica-Bold',17);can.drawString(52,477,'5 V rail after a discharged start')
    for i,(row,data) in enumerate(plots.items()):
        base=288-i*192;x0=74;span=540;h=110;vlow=4.60;vhi=5.12
        fx=lambda t:x0+(t-4)/4*span;fy=lambda v:base+(v-vlow)/(vhi-vlow)*h
        can.setFont('Helvetica-Bold',11);can.setFillColorRGB(.08,.12,.16);can.drawString(x0,base+h+16,('8 V input' if row=='14' else '16 V input')+'   |   timing row '+row)
        can.setFillColorRGB(.90,.97,.92);can.rect(x0,fy(4.90),span,fy(5.10)-fy(4.90),stroke=0,fill=1)
        for v in (4.6,4.7,4.8,4.9,5.0,5.1):
            can.setFont('Helvetica',8);can.setFillColorRGB(.18,.24,.26);can.drawRightString(x0-7,fy(v)-3,f'{v:.1f} V');can.setStrokeColorRGB(.80,.82,.83);can.line(x0,fy(v),x0+span,fy(v))
        can.setStrokeColorRGB(.50,.48,.45);can.setDash(3,2);can.line(fx(6),base,fx(6),base+h);can.setDash()
        can.saveState();clip=can.beginPath();clip.rect(x0,base,span,h);can.clipPath(clip,stroke=0)
        for mode,col,width in [('converted',(.09,.36,.60),1.9),('original',(.77,.32,.12),.9)]:
            points=[(fx((a+b)/2),fy(avg)) for a,b,avg,*_ in data[mode] if b>=4]
            path=can.beginPath();path.moveTo(*points[0])
            for pt in points[1:]:path.lineTo(*pt)
            can.setStrokeColorRGB(*col);can.setLineWidth(width);can.drawPath(path)
        can.restoreState();can.setFillColorRGB(.16,.19,.22);can.setFont('Helvetica',8)
        for t in (4,5,6,7,8):can.drawCentredString(fx(t),base-13,f'{t} ms')
    can.setFont('Helvetica',9);can.drawString(52,61,'Blue: revised solver model. Orange: original solver model. Lines show 10 us means over accepted steps.')
    can.drawString(52,46,'Shading marks the 4.90–5.10 V window. The load rises from 0.15 to 0.99 A at 6 ms.')
    can.drawString(52,31,'The 16 V run stops early. Full-resolution extrema and solver stop times accompany this chart.');can.save()

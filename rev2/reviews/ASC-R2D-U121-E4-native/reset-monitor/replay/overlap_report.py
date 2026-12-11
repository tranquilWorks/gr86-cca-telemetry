"""Extract actual gate waveforms and per-cycle integrated channel power for a matched trial."""
import argparse
import csv
import gzip
import io
import json
from pathlib import Path
import numpy as np
from reportlab.pdfgen import canvas
from channel_energy import measure

def samples(folder):
    with (folder/'closed.dat').open() as f:
        keys=f.readline().split()
        rows=np.loadtxt(f)
    return {k:rows[:,i] for i,k in enumerate(keys)}

def overlap(t,high,low,start,end):
    # Each gate is piecewise linear between accepted samples. Intersect the
    # exact above-threshold time intervals on each interval and clip to the cycle.
    left=np.maximum(t[:-1],start);right=np.minimum(t[1:],end)
    for gate in (high,low):
        a=gate[:-1]-2.5;b=gate[1:]-2.5;dt=np.diff(t)
        crossing=t[:-1]+np.divide(-a*dt,b-a,out=np.zeros_like(a),where=b!=a)
        left=np.where((a<0)&(b>=0),np.maximum(left,crossing),left)
        right=np.where((a>=0)&(b<0),np.minimum(right,crossing),right)
        right=np.where((a<0)&(b<0),left,right)
    return np.maximum(0,right-left).sum()*1e9

def analyse(tag,folder):
    v=samples(folder);t=v['time'];H=v['v(gh,sw)'];L=v['v(gl,ls)']
    cycle_results=list(measure(folder))
    rows=[]
    for _,_,us,ns,_,hi,lo,coil in cycle_results:
        a=float(us)*1e-6;dt=float(ns)*1e-9
        rows.append(dict(network=tag,case=folder.name,start_us=float(us),period_ns=float(ns),
                         high_W=hi,low_W=lo,pair_W=hi+lo,winding_W=coil,
                         both_VGS_above_2p5_ns=overlap(t,H,L,a,a+dt)))
    w=np.array([x['period_ns'] for x in rows])
    summary=dict(network=tag,case=folder.name,cycles=len(rows),peak_cycle_pair_W=max(x['pair_W'] for x in rows),
                 weighted_mean_pair_W=float(np.average([x['pair_W'] for x in rows],weights=w)),
                 max_overlap_ns=max(x['both_VGS_above_2p5_ns'] for x in rows),
                 max_abs_VGS_V=float(max(np.abs(H).max(),np.abs(L).max())),
                 minimum_high_VDS_V=float(v['v(vin,sw)'].min()),maximum_low_VDS_V=float(v['v(sw,ls)'].max()))
    return v,rows,summary

def draw(a):
    a.dest.mkdir(parents=True,exist_ok=True)
    result={};cycles=[];summary=[];wave=[]
    for tag,folder in [('direct',a.direct),('22 ohm',a.changed)]:
        v,rows,s=analyse(tag,folder);result[tag]=(v,rows);cycles+=rows;summary.append(s)
    def write(path,rows):
        with path.open('w') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
    write(a.dest/'selected-cycles.csv',cycles);write(a.dest/'selected-summary.csv',summary)
    best=max(result['direct'][1],key=lambda x:x['pair_W'])
    start=best['start_us']*1e-6;dur=best['period_ns']*1e-9
    raw=result['direct'][0];t=raw['time'];in_cycle=(t>=start)&(t<start+dur)
    sup='@supper[i]' if '@supper[i]' in raw else '@mupper[id]'
    low='@slower[i]' if '@slower[i]' in raw else '@mlower[id]'
    instantaneous=raw[sup]*raw['v(vin,sw)']+raw[low]*raw['v(sw,ls)']
    event=t[in_cycle][np.argmax(instantaneous[in_cycle])]
    def edges(v,start,duration):
        t=v['time'];g=v['v(ho,sw)']-.5*v['v(bst,sw)'];ix=np.flatnonzero((g[:-1]>=0)&(g[1:]<0))
        f=t[ix]-g[ix]*(t[ix+1]-t[ix])/(g[ix+1]-g[ix]);fall=f[(f>start)&(f<start+duration)]
        if len(fall)!=1:raise ValueError('missing gate fall')
        return [start,fall[0],start+duration]
    phase=int(np.argmin(np.abs(np.asarray(edges(raw,start,dur))-event)))
    pdf=canvas.Canvas(str(a.dest/'gate-transition.pdf'),pagesize=(752,390),invariant=1)
    pdf.setFont('Helvetica-Bold',20);pdf.drawString(40,350,'Gate handoff at 16 V and 0.15 A')
    pdf.setFont('Helvetica',10);pdf.drawString(40,330,'Matched 2 ns simulations. Each panel uses the highest-loss complete cycle for its gate network.')
    labels=['High-side gate','Low-side gate'];colors=[(.05,.34,.52),(.71,.32,.10)]
    for idx,(tag,(v,records)) in enumerate(result.items()):
        worst=max(records,key=lambda x:x['pair_W']);edge=edges(v,worst['start_us']*1e-6,worst['period_ns']*1e-9)[phase]
        rel=(v['time']-edge)*1e9;mask=(rel>=-50)&(rel<=85)
        x0=64+idx*365;x1=x0+280;y0=94;y1=263
        xx=lambda t:x0+(t+50)/135*(x1-x0)
        yy=lambda v:y0+(v+1)/10*(y1-y0)
        pdf.setFillColorRGB(.13,.15,.18);pdf.setFont('Helvetica-Bold',13);pdf.drawString(x0,290,('Direct gate drive' if idx==0 else '22 ohm turn-on trial'))
        pdf.setFont('Helvetica',9)
        for val in (0,2.5,5,7.5):
            pdf.setStrokeColorRGB(.81,.83,.84);pdf.setDash(3 if val==2.5 else 1,2);pdf.line(x0,yy(val),x1,yy(val));pdf.drawRightString(x0-6,yy(val)-3,str(val))
        pdf.setDash([])
        for tick in (-50,-25,0,25,50,75):pdf.drawCentredString(xx(tick),y0-15,str(tick))
        pdf.drawString(x0,270,'Gate-to-source voltage (V)');pdf.drawCentredString((x0+x1)/2,60,'Time from driver transition (ns)')
        pdf.saveState();clip=pdf.beginPath();clip.rect(x0,y0,x1-x0,y1-y0);pdf.clipPath(clip,stroke=0,fill=0)
        for j,key in enumerate(('v(gh,sw)','v(gl,ls)')):
            pdf.setStrokeColorRGB(*colors[j]);pdf.setLineWidth(1.4);p=pdf.beginPath()
            for h,(rt,vg) in enumerate(zip(rel[mask],v[key][mask])):
                (p.lineTo if h else p.moveTo)(xx(rt),yy(vg))
            pdf.drawPath(p)
        pdf.restoreState()
        for rt,h,l in zip(rel[mask],v['v(gh,sw)'][mask],v['v(gl,ls)'][mask]):wave.append((tag,rt,h,l))
    for i,label in enumerate(labels):
        x=210+i*170;pdf.setStrokeColorRGB(*colors[i]);pdf.setLineWidth(2);pdf.line(x,30,x+20,30);pdf.drawString(x+27,27,label)
    pdf.save()
    with (a.dest/'gate-transition.csv.gz').open('wb') as f,gzip.GzipFile(filename='',fileobj=f,mode='wb',mtime=0) as z,io.TextIOWrapper(z,newline='') as h:
        w=csv.writer(h,lineterminator='\n');w.writerow(['network','time_from_driver_edge_ns','high_VGS_V','low_VGS_V']);w.writerows(wave)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('direct','changed','dest'):p.add_argument(k,type=Path)
    draw(p.parse_args())

"""Plot a phase-correlated handover from numerical records. No bench capture."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from io import StringIO
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from clock_cut import HERE,simulate

# t = 0 marks complete disconnection, 3 ns after the host starts to fall.
WINDOW=np.arange(-400,4601,dtype=int)
NAMES=['relative_ns','host_V','switch_V','socket_V','plus_47_V','plus_100_V']


def observations():
    t=WINDOW*.01
    samples=[t]
    with TemporaryDirectory() as td:
        out=Path(td,'wave.dat')
        for damp in (0.,47.,100.):
            opts=dict(phase=3.,ps=2.5,damp=damp)
            result=simulate(opts,out)
            print('J801',damp,'held mV',result['held_mV'],file=sys.stderr)
            data=np.loadtxt(out,skiprows=1)
            old=data[:,0]*1.e9-8.
            assert old[0]<t[0] and old[-1]>t[-1]
            for col in ((7,2,1) if not damp else (1,)):
                samples.append(np.interp(t,old,data[:,col]))
    buf=StringIO()
    writer=csv.writer(buf,lineterminator='\n')
    writer.writerow(NAMES)
    for t,*vs in zip(*samples,strict=True):
        writer.writerow([f'{t:.2f}',*[f'{v:.9f}' for v in vs]])
    return buf.getvalue().encode()


def figure(data):
    table=csv.reader(StringIO(data.decode()))
    assert next(table)==NAMES
    t,host,src,clock,d47,d100=np.array(list(table),float).T
    assert len(t)==5001 and np.max(np.abs(t-WINDOW/100.))<1e-10
    assert min(clock)<.03 and max(clock)>3.4 and min(src)<.01 and max(src)>3.4
    ink='#142c40'
    muted='#475e77'
    orange='#bd4d1e'
    cyan='#00756d'
    blue='#2b5096'
    elements=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1160 790" width="1160" height="790">',
       '<title>GR86 E9.20 clock at an asynchronous SD power interruption</title>',
       '<desc>Simulated line voltage as the host disconnects during a falling edge. The socket can move repeatedly through a possible receiver threshold before the clamp arrives.</desc>',
       '<rect x="0" y="0" width="1160" height="790" fill="#ffffff"/>',
       '<g font-family="DejaVu Sans, sans-serif">']
    add=elements.append
    def label(x,y,msg,size=14,color=ink,weight=400,align='start'):
        add(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" text-anchor="{align}" fill="{color}">{msg}</text>')
    def line(x,y,X,Y,c,width=1,dash=''):
        d=f' stroke-dasharray="{dash}"' if dash else ''
        add(f'<path d="M{x:.2f},{y:.2f} L{X:.2f},{Y:.2f}" stroke="{c}" stroke-width="{width}"{d}/>')
    label(46,40,'SD clock during a falling-edge interruption',26,ink,700)
    label(1110,37,'GR86   /   E9.20     •     SIMULATION     •     HOLD',14,orange,700,'end')
    label(46,68,'20.1 MHz host, 10 pF card, 0.13 pF switch coupling, no injected charge. Time zero is the end of the opening transition.',15,muted)
    def draw(x,y,w,h,xlo,xhi,ylo,yhi,xt,yt,signals,shade):
        X=lambda v:x+w*(v-xlo)/(xhi-xlo)
        Y=lambda v:y+h*(yhi-v)/(yhi-ylo)
        add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#f7fafb"/>')
        if shade:
            a=Y(.625*3.41)
            b=Y(.25*3.41)
            add(f'<rect x="{x}" y="{a:.2f}" width="{w}" height="{b-a:.2f}" fill="#fae9d8"/>')
        for v in xt:
            u=X(v)
            line(u,y,u,y+h,'#d4dfe5')
            label(round(u,2),y+h+20,str(v),13,muted,400,'middle')
        for v in yt:
            u=Y(v)
            line(x,u,x+w,u,'#d4dfe5')
            label(x-11,round(u+4,2),f'{v:g}',13,muted,400,'end')
        line(x,y,x,y+h,muted)
        line(x,y+h,x+w,y+h,muted)
        for v in [0.,30.]:
            if xlo<=v<=xhi:
                line(X(v),y,X(v),y+h,ink,1.4,'6 4')
        r=(t>=xlo)&(t<=xhi)
        for values,color,weight in signals:
            assert min(values[r])>=ylo and max(values[r])<=yhi
            coords=' '.join(f'{a:.2f},{b:.2f}' for a,b in zip(X(t[r]),Y(values[r])))
            add(f'<polyline points="{coords}" fill="none" stroke="{color}" stroke-width="{weight}" stroke-linejoin="round"/>')
    for x,c,s in [(46,blue,'U806 input'),(231,orange,'J801 fitted'),(421,cyan,'J801 trial with 47 Ω added')]:
        line(x,102,x+32,102,c,3)
        label(x+41,107,s)
    label(1110,107,'Shaded band spans 25% to 62.5% of 3.41 V',14,muted,400,'end')
    draw(92,142,1018,223,-4.,46.,-.24,3.8,[-4,0,5,10,15,20,25,30,35,40,45],
         [0,1,2,3],((src,blue,1.5),(d47,cyan,1.8),(clock,orange,1.45)),True)
    label(61,135,'V',14,muted,600)
    label(185,135,'Host disconnected',13,ink,600)
    label(793,135,'Clamp starts',13,ink,600)
    label(601,411,'Time from disconnection (ns)',14,muted,400,'middle')
    label(46,451,'Voltage before clamp engagement',18,ink,700)
    label(1110,450,'The 47 Ω trial leaves little read timing margin.',14,muted,400,'end')
    draw(92,475,1018,162,6.,16.,1.45,2.12,list(range(6,17,1)),
         [1.5,1.7,1.9,2.1],((d47,cyan,2.),(clock,orange,1.8)),False)
    label(61,472,'V',14,muted,600)
    label(601,685,'Time from disconnection (ns)',14,muted,400,'middle')
    line(46,704,1110,704,'#cad6de')
    label(46,730,'A threshold within the band may be crossed again. The model cannot predict whether a particular card counts the edge.',15,ink,600)
    label(46,756,'An idealized line model omits package clamps and frequency-dependent loss. Record the actual switch and socket together.',14,muted)
    add('</g></svg>')
    return ('\n'.join(elements)+'\n').encode()


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--simulate',action='store_true')
    args=ap.parse_args()
    assert __debug__
    p=HERE/'clock-trace-HOLD.csv'
    data=p.read_bytes()
    if args.simulate:
        assert data==observations()
    assert figure(data)==p.with_suffix('.svg').read_bytes()


if __name__=='__main__':
    main()

"""Screen lossless coupled SPI and odd-mode USB with finite edges and capacitance.
Independent modal circuits are exact only for symmetric lines and loads.
These are sensitivity cases, not measured IC models or compliance tests.
"""
import csv,sys,os,math,itertools,subprocess,tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np

folder=Path(sys.argv[1]).resolve()
def rows(f):
    with (folder/f).open() as h:return list(csv.DictReader(h))
def mode(section,side=0,back=0):
    return next(r for r in rows('modes.csv') if r['case']==section and r['condition']=='nominal'
                and int(r['mesh'])==2 and (float(r['side_limit'])==1)==bool(side)
                and (section.endswith('rear') or (float(r['back_limit'])>1)==bool(back)))
spi=next(r for r in rows('parallel.csv') if r['board']=='E8' and r['trace']=='CAN2_SCK')
coupled=float(spi['overlap_mm'])
length=sum(float(r['mm']) for r in rows('results/runs.csv') if r['net']=='CAN2_SCK')
def case(params):
    target,source,edge,cap,side,back=params
    deck=['E8 step test',f'Vin in 0 PWL(0 0 1n 0 {1+edge}n 3.3)']
    def line(label,segments,termination=None):
        deck.append(f'R{label} in {label}0 {source}')
        for i,(z,td,c) in enumerate(segments):
            a=label+str(i)
            b=label+str(i+1)
            deck.append(f'T{a} {a} 0 {b} 0 z0={z} td={td}p rel=1 abs=1e14')
            if c:deck.append(f'C{a} {b} 0 {c}p')
        deck.append(f'Cl{label} {b} 0 {cap}p')
        if termination:deck.append(f'Rl{label} {b} 0 {termination}')
        return b
    if target=='SPI':
        r=mode('SCK_MOSI',side,back)
        z=math.sqrt(float(r['odd_ohm'])*float(r['even_ohm']))
        nodes=[]
        for m in ('odd','even'):
            # Equal-length victim and aggressor extensions. Extra 3.02 mm
            # for two vias. First transition is about 8 mm before overlap.
            segments=[(z,9.51*7.1,.5),
                      (float(r[m+'_ohm']),coupled*float(r[m+'_ps_mm']),0),
                      (z,(length-8-coupled+1.51)*7.1,.5)]
            nodes.append(line(m,segments))
    else:
        a=mode(target+'_rear',side)
        b=mode(target+'_inner',side,back)
        # Approximate A6 path from MCU toward connector. Preserve E6 planar
        # lengths, shorten barrels for E7/E8. Lump five 0.5 pF pad loads.
        def piece(r,mm,via=True):
            return (float(r['odd_ohm']),mm*float(r['odd_ps_mm'])+(10.6 if via else 0),.5 if via else 0)
        nodes=[line('usb',[piece(a,2),piece(a,3),piece(a,8),piece(b,23.809),
                            piece(a,27),piece(a,8.165,False)],45)]
    deck.extend(['.tran 5p 31n 0 5p','.control','run','set wr_singlescale',
                 'wrdata waves '+' '.join('v('+v+')' for v in nodes),'quit','.endc','.end'])
    with tempfile.TemporaryDirectory() as d:
        Path(d,'in.cir').write_text('\n'.join(deck)+'\n')
        r=subprocess.run([os.environ['NGSPICE'],'-b','in.cir'],cwd=d,capture_output=True,text=True)
        if r.returncode or 'Error:' in r.stderr: raise ValueError(r.stderr)
        trace=np.loadtxt(Path(d,'waves'))
    t=trace[:,0]*1e9-1
    assert t[-1]>=29.99 and np.isfinite(trace).all(), (params,t[-1],r.stderr[-500:])
    if target=='SPI':
        received=(trace[:,1]+trace[:,2])*.5
        induced=max(abs(trace[:,1]-trace[:,2]))*.5
        final=3.3
    else:
        received=trace[:,1]
        induced=''
        final=3.3*45/(source+45)
    cross=np.flatnonzero(np.diff((received>final*.5).astype(int)))
    unsettled=np.flatnonzero(abs(received-final)>.05*final)
    assert len(cross)>0
    last=t[unsettled[-1]+1] if unsettled[-1]+1<len(t) else math.inf
    return [*params,final,max(received),induced,len(cross),t[cross[0]+1],last]
cases=[('SPI',*args)for args in itertools.product((15,30,45,60),(1,3,6),(5,15,50),(0,1),(0,1))]
cases+=list(itertools.product(('E7','E8'),(37,52,67),(4,10),(2,8),(0,1),(0,1)))
with ThreadPoolExecutor(5) as pool,(folder/'steps.csv').open('w') as out:
    w=csv.writer(out)
    w.writerow('target source_ohm edge_ns load_pF side_open back_open final_V peak_V victim_peak_V mid_crossings first_mid_ns settled_5pct_ns'.split())
    w.writerows(pool.map(case,cases))


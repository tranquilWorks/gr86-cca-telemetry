"""Run modal extraction and tolerance sweeps on representative uniform sections."""
from pathlib import Path
import csv, math, json, subprocess, io, sys, itertools

def parallel(b):
    for t in b['t']:
        if t['n'] not in ('USB_DP','CAN2_SCK'):continue
        dx,dy=[u-v for u,v in zip(t['b'],t['a'])]
        length=math.hypot(dx,dy)
        if length<2:continue
        dx/=length
        dy/=length
        for z in b['t']:
            if z['l']!=t['l'] or z['n']==t['n']:continue
            if t['n']=='USB_DP' and z['n']!='USB_DM':continue
            p=[(u-t['a'][0],v-t['a'][1])for u,v in [z['a'],z['b']]]
            a,c=sorted(x*dx+y*dy for x,y in p)
            overlap=min(length,c)-max(0,a)
            lo,hi=sorted(x*dy-y*dx for x,y in p)
            gap=abs(hi)-(t['w']+z['w'])/2
            if hi-lo<.01 and overlap>=2 and gap<1:
                yield [t['n'],z['n'],t['l'],t['w'],z['w'],gap,overlap]

def sweep(work):
    jobs={}
    cases=[]
    def add(name,state,level,inside,width,pitch,h,t,er,pour,back):
        args=(int(inside),level,width,pitch-width,h,t,er,pour,back)
        idx=jobs.setdefault(args,len(jobs))
        cases.append((idx,name,state))
    with (work/'parallel.csv').open('w') as out:
        wr=csv.writer(out)
        wr.writerow('board trace neighbor layer width1 width2 edge_gap_mm overlap_mm'.split())
        for ver,fn in [('E7','original.json'),('E8','geometry.json')]:
            geo=json.loads((work/fn).read_text())
            pairs=list(parallel(geo))
            for pair in pairs:wr.writerow([ver,*pair])
            for label,l in [('rear',5),('inner',3)]:
                pair=max((p for p in pairs if p[0]=='USB_DP' and p[2]==l),key=lambda p:p[-1])
                w=pair[3];pitch=round(w+pair[5],5)
                assert abs(pitch-(.38 if l==3 else .44))<.00001
                assert w==pair[4]
                inside=l==3
                h,t,er=(.160,.035,4.6) if inside else (.203,.070,4.4)
                for side,back in itertools.product(((.1505 if ver=='E7' else .3505),1.),(.574,1.2) if inside else (1.2,)):
                    for level in (1,2,3):
                        add(ver+'_'+label,'nominal',level,inside,w,pitch,h,t,er,side,back)
                    for f in (-1,1):
                        # Coherent low/high impedance perturbations at fixed pitch.
                        for pct in (.05,.10):
                            add(ver+'_'+label,('low' if f<0 else 'high')+str(round(100*pct)),2,
                                inside,w*(1-f*pct),pitch,h*(1+f*pct),t*(1-f*pct),er-f*.2,side,back)
            if ver=='E8':
                spi=max((p for p in pairs if p[0]=='CAN2_SCK'),key=lambda p:p[-1])
                assert spi[1]=='CAN2_MOSI' and spi[3]==spi[4]==.2
                for side,back in itertools.product((.1505,1.),(.574,1.2)):
                    for level in (1,2):
                        add('SCK_MOSI','nominal',level,1,.2,.2+spi[5],.160,.035,4.6,side,back)
    binary=work/'modes'
    subprocess.run(['g++','-fopenmp','-std=c++17','-O3',Path(__file__).with_name('modes.cpp'),'-o',binary],check=True)
    data=''.join(' '.join(map(str,[i,*q]))+'\n' for q,i in jobs.items())
    raw=subprocess.run([binary],input=data,text=True,stdout=subprocess.PIPE,check=True)
    outputs={int(r['id']):r for r in csv.DictReader(io.StringIO(raw.stdout))}
    assert len(outputs)==len(jobs)
    params=list(jobs)
    with (work/'modes.csv').open('w') as f:
        wr=csv.writer(f)
        wr.writerow('case condition inner mesh width gap dielectric copper Dk side_limit back_limit odd_ohm odd_ps_mm odd_pF_m even_ohm even_ps_mm even_pF_m Zdiff coupling'.split())
        for idx,name,state in cases:
            values=list(map(float,list(outputs[idx].values())[1:]))
            odd,_,_,even,_,_=values
            assert 0<odd<even
            wr.writerow([name,state,*params[idx],*values,2*odd,(even-odd)/(even+odd)])

if __name__=='__main__':sweep(Path(sys.argv[1]).resolve())


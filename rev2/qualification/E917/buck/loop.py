"""Repeatable averaged outer-loop falsification. This is not a TI model."""
import cmath
import itertools
import math
from pathlib import Path
import sys
from inlet import write

PI=math.pi


def impedance(s,c,r,l=.7):
    return 1/(s*c*1e-6)+r+s*l*1e-9


def plant(ff,bank,esr,load,fs,tau,gain,delay):
    # Pair capacitance, polymer pair, C1401, post-link X, C162, Y ceramic.
    ct,poly,local,cx,cy,cer=bank
    def response(f):
        s=2j*PI*f
        ya=1/impedance(s,ct,.002,.4)+1/impedance(s,poly/2,esr,2)+1/impedance(s,poly/2,esr+.004,2)
        ya+=1/impedance(s,local,.005)
        yx=1/impedance(s,cx,.010)
        if load is not None:
            yy=load+1/impedance(s,cy,.040,2)+1/impedance(s,cer,.003)
            yx+=1/(.259+1/yy)
        ya+=1/(.025+1/yx)
        # Equation 25 gives fx~15.46/(Vo*C). Reconstruct outer-loop
        # transconductance about an ideal unity inner current loop.
        t=2*PI*15.46*gain*(1+1/(s*tau*1e-6))*cmath.exp(-s*delay/fs)/(1+s/(PI*fs))
        h=(1+s*1e4*ff*1e-12)/(1+10000/2505+s*1e4*ff*1e-12)
        return t*h/ya
    return response


def measure(ff,bank,esr,load,fs,tau,gain,delay):
    response=plant(ff,bank,esr,load,fs,tau,gain,delay)
    def cross(a,b,key):
        v0=key(response(a))
        for _ in range(22):
            z=math.sqrt(a*b)
            if v0*key(response(z))>0:
                a=z
            else:
                b=z
        return z,response(z)
    pm=[];gm=[];freq=[];clockwise=[]
    fo=100
    vo=response(fo)
    for k in range(1,321):
        f=100*(fs/200)**(k/320)
        v=response(f)
        if (abs(v)-1)*(abs(vo)-1)<=0:
            c,z=cross(fo,f,lambda w:abs(w)-1)
            pm.append((180+math.degrees(cmath.phase(z))+90)%360-90)
            freq.append(c)
        if v.imag*vo.imag<=0 and min(v.real,vo.real)<0:
            c,z=cross(fo,f,lambda w:w.imag)
            if z.real<0:
                gm.append(-20*math.log10(abs(z)))
                if vo.imag<0<=v.imag:
                    clockwise.append(gm[-1])
        fo,vo=f,v
    return dict(Cff_pF=ff,TDK_uF=bank[0],poly_uF=bank[1],C1401_uF=bank[2],X_uF=bank[3],
                C162_uF=bank[4],Ycer_uF=bank[5],R_leg_ohm=esr,
                G_load_S='isolated' if load is None else load,f_kHz=fs/1000,
                compensation_us=tau,EA_scale=gain,delay_cycles=delay,
                crossings=len(pm),frequency_kHz=max(freq)/1e3 if freq else None,PM_deg=min(pm) if pm else None,GM_dB=min(gm) if gm else None,
                clockwise_dB=min(clockwise) if clockwise else None,fc_over_fsw=max(freq)/fs if freq else None)


def run(dest):
    tables=[];extrema=[]
    banks=[(13.2,160,7.7,6.65,376,8.127),(16.5,240,7.7,6.65,564,8.127),
           (39.6,200,18,16.44,470,36.2232),(97.02,160,34.32,16.44,376,36.2232),
           (102.96,240,34.32,16.44,564,36.2232)]
    for study,ff in itertools.product(('base','stress'),(0,20.9,22,23.1,47,95,100,105,220,3300)):
        esrs=(.03237,.057) if study=='base' else (.065,.098)
        rows=[measure(ff,*args) for args in itertools.product(
            banks,esrs,[None,.15,-.15],[440000,560000],[20,21],[.8,1.2],[.5,1.])]
        nominal=measure(ff,banks[2],.057,.15,500000,20,1,.5)
        extrema.append(dict(bank=study,study='nominal',**nominal))
        for name,op in [('frequency_kHz',max),('PM_deg',min),('GM_dB',min),('clockwise_dB',min),('fc_over_fsw',max)]:
            adverse=op([r for r in rows if r[name] is not None],key=lambda r:r[name])
            extrema.append(dict(bank=study,study=name,**adverse))
        tables.append(dict(bank=study,Cff_pF=ff,cases=len(rows),nominal_kHz=nominal['frequency_kHz'],
            nominal_PM_deg=nominal['PM_deg'],nominal_GM_dB=nominal['GM_dB'],
            min_PM_deg=min(r['PM_deg'] for r in rows if r['PM_deg'] is not None),min_GM_dB=min(r['GM_dB'] for r in rows if r['GM_dB'] is not None),
            absent_GM=sum(r['GM_dB'] is None for r in rows),
            min_clockwise_dB=min(r['clockwise_dB'] for r in rows if r['clockwise_dB'] is not None),
            absent_clockwise=sum(r['clockwise_dB'] is None for r in rows),
            clockwise_misses=sum(r['clockwise_dB'] is not None and r['clockwise_dB']<6 for r in rows),
            PM_misses=sum(r['PM_deg'] is not None and r['PM_deg']<45 for r in rows),
            GM_misses=sum(r['GM_dB'] is not None and r['GM_dB']<6 for r in rows),
            crossing_count_misses=sum(r['crossings']!=1 for r in rows),
            max_fc_over_fsw=max(r['fc_over_fsw'] for r in rows if r['fc_over_fsw'] is not None),
            fc_misses=sum(r['fc_over_fsw'] is not None and r['fc_over_fsw']>.1 for r in rows)))
    write(dest/'loop-HOLD.csv',tables)
    write(dest/'loop-extrema-HOLD.csv',extrema)


if __name__=='__main__':
    run(Path(sys.argv[1]))

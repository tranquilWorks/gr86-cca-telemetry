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
    ct,poly,local,cx,cy,cer=bank[:6]
    tx,xy,aux,nH,ohm,xESR,yESR=(bank[6:13] or (.041,.206,22.,8.,.04,.010,.040))
    gpsCap,analogCap,gpsR,analogR=(bank[13:17] or (0.,0.,.01,1.))
    pR,tdkR,pL,tdkL,ybR=(bank[17:22] or (.0025,.002,.7,.4,.003))
    legExtra,xL,gpsL,anaL,yL,polyL=(bank[22:28] or (.004,.7,2.,5.,0.,2.))
    def block(s):
        ya=1/impedance(s,ct,tdkR,tdkL)+1/impedance(s,poly/2,esr,polyL)+1/impedance(s,poly/2,esr+legExtra,polyL)
        ya+=1/impedance(s,local/2,2*pR,pL)+1/impedance(s,local/2,2*pR,pL)
        yx=1/impedance(s,cx,xESR,xL)
        if gpsCap:
            yx+=1/impedance(s,gpsCap,gpsR,gpsL)
        if analogCap:
            yx+=1/impedance(s,analogCap,analogR,anaL)
        if load is not None:
            yy=load+1/impedance(s,cy,yESR,2)+1/impedance(s,cer,ybR)
            if aux>0:
                yy+=1/impedance(s,aux,ohm,nH)
            yx+=1/(xy+s*yL*1e-9+1/yy)
        ya+=1/(tx+1/yx)
        # Equation 25 gives fx~15.46/(Vo*C). Reconstruct outer-loop
        # transconductance about an ideal unity inner current loop.
        t=2*PI*15.46*gain*(1+1/(s*tau*1e-6))*cmath.exp(-s*delay/fs)/(1+s/(PI*fs))
        h=(1+s*1e4*ff*1e-12)/(1+10000/2505.8+s*1e4*ff*1e-12)
        return ya,t*h
    return block


def contour(block,fs,scale=1.,samples=96):
    # Count zeros of the driving point admittance and of its closed
    # characteristic in a right half-disk by the principle of the argument.
    # Shift the imaginary axis 0.001 rad/s into the RHP to exclude the
    # origin singularities. The conductance after the ≤.259-ohm link cannot
    # make 1+Rxy*Y vanish: Re Y >= -.15. Apply this argument again to the
    # T-X link. Both blocks are analytic inside this contour.
    sigma=.001
    radius=PI*fs
    def nodes():
        yield sigma
        for k in range(3*samples+1):
            yield sigma+1j*sigma*.01*(radius/(sigma*.01))**(k/(3*samples))
        for k in range(1,samples+1):
            yield sigma+radius*cmath.exp(.5j*PI*(1-k/samples))
    previous=None
    total=[0.,0.]
    largest=0.
    for s in nodes():
        y,a=block(s)
        now=(y,y+scale*a)
        if previous:
            for k in range(2):
                angle=cmath.phase(now[k]/previous[k])
                largest=max(largest,abs(angle))
                total[k]+=angle
        previous=now
    # Mirror about the real axis to complete this clockwise traversal.
    n=[-x/PI for x in total]
    if any(abs(x-round(x))>.0001 for x in n):
        raise ValueError(n)
    if largest>PI*.60 and samples<768:
        return contour(block,fs,scale,samples*2)
    return round(n[0]),round(n[1]),math.degrees(largest)


def measure(ff,bank,esr,load,fs,tau,gain,delay):
    block=plant(ff,bank,esr,load,fs,tau,gain,delay)
    def response(f):
        y,a=block(2j*PI*f)
        return a/y
    minimum=1e9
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
        minimum=min(minimum,abs(1+v))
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
    np,nz,step=contour(block,fs)
    return dict(open_RHP=np,closed_RHP=nz,contour_step_deg=step,min_distance=minimum,
                Cff_pF=ff,TDK_uF=bank[0],poly_uF=bank[1],P_pair_uF=bank[2],X_uF=bank[3],
                C162_uF=bank[4],Ycer_uF=bank[5],R_leg_ohm=esr,
                G_load_S='isolated' if load is None else load,f_kHz=fs/1000,
                compensation_us=tau,EA_scale=gain,delay_cycles=delay,
                crossings=len(pm),frequency_kHz=max(freq)/1e3 if freq else None,PM_deg=min(pm) if pm else None,GM_dB=min(gm) if gm else None,
                clockwise_dB=min(clockwise) if clockwise else None,fc_over_fsw=max(freq)/fs if freq else None)


def run(dest):
    tables=[];extrema=[];selected=[]
    banks=[(13.2,160,15.4,6.65,376,8.127),(16.5,240,15.4,6.65,564,8.127),
           (39.6,200,36,16.44,470,36.2232),(97.02,160,68.64,16.44,376,36.2232),
           (102.96,240,68.64,16.44,564,36.2232)]
    for study,ff in itertools.product(('legacy','base','installed','stress'),(0,20.9,22,23.1,36.66,37.05,39,40.95,41.34,47,63.92,64.6,68,71.4,72.08,95,100,105,220,3300)):
        esrs=(.03237,.057) if study=='legacy' else (.04418,.065) if study=='base' else (.04418,.07382) if study=='installed' else (.065,.098)
        rows=[measure(ff,*args) for args in itertools.product(
            banks,esrs,[None,.15,-.15],[440000,560000],[20,21],[.8,1.2],[.5,1.])]
        if ff in (36.66,39,41.34):
            selected.extend(dict(bank=study,**x) for x in rows)
        nominal=measure(ff,banks[2],.071,.15,500000,20,1,.5)
        extrema.append(dict(bank=study,study='nominal',**nominal))
        for name,op in [('frequency_kHz',max),('PM_deg',min),('GM_dB',min),('clockwise_dB',min),('fc_over_fsw',max)]:
            adverse=op([r for r in rows if r[name] is not None],key=lambda r:r[name])
            extrema.append(dict(bank=study,study=name,**adverse))
        tables.append(dict(bank=study,
            positive_open_RHP=sum(x['open_RHP']>0 for x in rows),
            positive_closed_RHP=sum(x['closed_RHP']>0 for x in rows),
            max_contour_step_deg=max(x['contour_step_deg'] for x in rows),
            min_modulus=max(0.,min(x['min_distance'] for x in rows)),Cff_pF=ff,cases=len(rows),nominal_kHz=nominal['frequency_kHz'],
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
    write(dest/'loop-selected-HOLD.csv',selected)
    write(dest/'loop-extrema-HOLD.csv',extrema)


if __name__=='__main__':
    run(Path(sys.argv[1]))

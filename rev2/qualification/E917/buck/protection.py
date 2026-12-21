"""U123 Schmitt, terminal, slew, control and switching-only stress checks."""
import itertools
from pathlib import Path
import sys
from inlet import write, require


def dc(v,offset,part,e):
    # With VIN supplied, solve the linear resistive network for VDD, OUTA,
    # SENSE and EN. No clamp leakage except in separate imposed Zener cases.
    r1,r2,r3,r4,r5,r6,r7=part
    bi,be,bo,iq=e
    zener=offset
    a=0.
    for _ in range(8):
        b=(v/r1+a/r3-bi)/(1/r1+1/r2+1/r3)
        active=bool(zener) and v>zener
        source=zener if active else v-iq*r7
        link=r4 if active else r4+r7
        a=(source/link+b/r3-bo-be*r6/(r5+r6))/(1/link+1/r3+1/(r5+r6))
    d=(v/r7+a/r4-iq)/(1/r4+1/r7)
    if zener:
        d=min(d,zener)
    c=(a-be*r5)*r6/(r5+r6)
    return d,a,b,c,max((v-d)/r7-iq-(d-a)/r4,0.)


def limits():
    rows=[]
    for case in ('pickup','drop','run8','run16','40cold','40hot','60cold','60hot'):
        values=[]
        for signs in itertools.product((-1,1),repeat=10):
            parts=[v*(1+e*s) for v,e,s in zip(
                [180000,11000,1500000,10000,10000,10000,4700],
                [.005,.005,.020,.005,.005,.005,.025],signs)]
            e=[25e-9*signs[7],200e-9*signs[8],300e-9*signs[9],11e-6]
            r1,r2,r3,r4,r5,r6,r7=parts
            if case in ('pickup','drop'):
                for threshold in ((.400,.413) if case=='pickup' else (.397,.403)):
                    for vol in ([0,.25] if case=='pickup' else [None]):
                        v=7.
                        for _ in range(9):
                            if case=='pickup':
                                a=vol
                            else:
                                a=((v-r7*e[-1])/(r4+r7)+threshold/r3-e[2]-e[1]*r6/(r5+r6))/(1/(r4+r7)+1/r3+1/(r5+r6))
                            v=threshold+r1*(threshold/r2+(threshold-a)/r3+e[0])
                        d=(v/r7+a/r4-e[-1])/(1/r7+1/r4)
                        c=(a-e[1]*r5)*r6/(r5+r6)
                        values.append([v,d,a,threshold,c,(v-d)**2/r7,0.,(d-a)/r4])
            else:
                v={'run8':8,'run16':16}.get(case,int(case[:2]) if case[0].isdigit() else 0)
                z=22.8 if 'cold' in case else 30.
                d,a,b,c,iz=dc(v,z,parts,e)
                values.append([v,d,a,b,c,(v-d)**2/r7,d*iz,(d-a)/r4])
        record=dict(case=case,count=len(values))
        for name,val in zip(('VIN_V','VDD_V','OUTA_V','INA_V','EN_V','R139_W','D122_W','I132_A'),zip(*values)):
            record[name+'_min']=min(val)
            record[name+'_max']=max(val)
        record.update(VDD_operating_spare=36-record['VDD_V_max'],VDD_abs_spare=40-record['VDD_V_max'],
                      OUTA_spare=25-record['OUTA_V_max'],INA_spare=6.5-record['INA_V_max'])
        rows.append(record)
    return rows


def ramp(legacy,start,fall,ratio,vddScale,delay,rise=500,h=.2):
    # Integration in microseconds and microfarads. Eliminate VDD/SENSE/EN to
    # solve for release voltage first, then back-substitute. Linear parasitics
    # and imposed PVIN. A forced ramp is separate from cable removal.
    enC,sen,lead=[x*ratio for x in ((.0047,.010,.00047) if legacy else (.00047,.00047,.000022))]
    vddC=.1*vddScale
    d=b=c=rel=age=persist=0.
    good=False
    vinOff=-1
    dvpeak=-1e6
    minSense=minEn=0.
    maxOff=maxVdd=maxSense=maxRel=0.
    first=None
    for step in range(int((fall+2900)/h)):
        t=h*step
        vin=start*max(0.,min(1.,(2500+fall-t)/fall,t/rise))
        age=age+h if d>=1.8 else 0.
        persist=persist+h if (b<=.397 if good else b>=.400) else 0.
        if age<155 or (good and persist>=delay):
            good=False
        elif not good and persist>=28.1:
            good=True
        gp=1/4700+vddC/h
        bp=vin/4700+d*vddC/h-.000011*min(1,d/1.8)
        gb=1/180000+1/11000+sen/h
        bb=vin/180000+b*sen/h
        gc=1/10000+enC/h
        bc=c*enC/h
        g=1/1500000+lead/h
        k=(rel-b)*lead/h
        bb-=k
        conduct=(1/50 if d>=.8 and not good else 0)+gb/(1+gb/g)+gc/(1+10000*gc)+gp/(1+10000*gp)
        cur=k+bb/(1+gb/g)+bc/(1+10000*gc)+bp/(1+10000*gp)
        rel=cur/conduct
        d=max(0.,(rel+bp*10000)/(1+gp*10000))
        b=(rel+bb/g)/(1+gb/g)
        c=(rel+bc*10000)/(1+gc*10000)
        if t<2500 and not good:
            maxOff=max(maxOff,c)
        if c>1.25 and first is None:
            first=t
        if t>2500:
            dvpeak=max(dvpeak,c-vin)
            if vinOff<0 and c<1.1:
                vinOff=vin
        maxVdd=max(maxVdd,d)
        maxSense=max(maxSense,b)
        minSense=min(minSense,b)
        minEn=min(minEn,c)
        maxRel=max(maxRel,rel)
    require(first is not None and vinOff>=0,'slew crossing')
    return dict(revision='slow' if legacy else 'fitted',VIN_V=start,rise_us=rise,down_us=fall,
                filter_scale=ratio,C133_scale=vddScale,fall_delay_us=delay,dt_us=h,
                EN_before_release=maxOff,first_on_us=first,off_at_V=vinOff,
                above_VIN_V=dvpeak,absolute_spare_V=.3-dvpeak,VDD_high_V=maxVdd,
                OUTA_high_V=maxRel,INA_max_V=maxSense,INA_min_V=minSense,EN_low_V=minEn)


def run(dest):
    write(dest/'thresholds-HOLD.csv',limits())
    cases=[ramp(rev,16,fall,ratio,bank,delay) for rev in [True,False]
           for fall in (50,100,125,150,200,300,500,600)
           for ratio,bank,delay in [(1.,1.,9.9),(1.05,1.56,20.)]]
    cases.extend(ramp(False,v,300,.95,.35,9.9,1.,.05) for v in [8,10,16,24])
    cases.extend(ramp(False,16,fall,1.,1.,9.9,500,.025) for fall in (100,150,300))
    write(dest/'slew-HOLD.csv',cases)


if __name__=='__main__':
    run(Path(sys.argv[1]))

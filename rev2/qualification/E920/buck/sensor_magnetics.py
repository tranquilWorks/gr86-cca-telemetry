"""Separate U1401 mode, L1401, boost-zero and capacitance checks."""
from itertools import product
from math import pi,sqrt
import xml.etree.ElementTree as etree

from inlet import HERE,require
from run_filter import consume

DEVICES={'U1401':'TPS63070RNMR','L1401':'XFL4020-152MEC','C1402':'CL32B106KBJNNNE',
         'C1408':'C0805C106J8RACAUTO','C1403':'GCM188R71H104KA57D',
         'C1404':'TCJB476M010R0070','C1405':'TCJB476M010R0070'}
PINS={'GND':'U1401.1 U1401.15 U1401.4 U1401.10 C1402.2 C1408.2 C1403.2 C1404.2 C1405.2',
      'EXC_VAUX':'U1401.3 C1403.1','+5V':'U1401.12 U1401.13 C1402.1 C1408.1',
      'SENSOR_REG':'U1401.7 U1401.8 C1404.1 C1405.1',
      'EXC_L1':'U1401.11 L1401.1','EXC_L2':'U1401.9 L1401.2'}


def pins(parts,nets):
    require(all(parts.get(k)==v for k,v in DEVICES.items()),'excitation device')
    for net,group in PINS.items():
        require(all(nets.get(p)==net for p in group.split()),'excitation '+net)


def board():
    doc=etree.parse(HERE.parent/'checks'/'native.xml')
    parts={x.get('ref'):x.findtext('fields/field[@name="MPN"]')for x in doc.findall('components/comp')}
    nets={k.get('ref')+'.'+k.get('pin'):n.get('name')for n in doc.findall('nets/net')for k in n.findall('node')}
    pins(parts,nets)
    for key in ('U1401.1','U1401.13','U1401.15','L1401.1','C1404.1','C1408.2','C1403.1'):
        try:pins(parts,dict(nets,**{key:'open'}))
        except ValueError:pass
        else:require(False,'mutated pin accepted '+key)
    try:pins(dict(parts,L1401='other'),nets)
    except ValueError:return
    require(False,'mutated inductor accepted')


def power():
    # TI SLVSC58B §§6.3, 6.5, 9.2.2.2 and equations 7..9.
    # Bootstrap through low setpoints is outside this CCM calculation.
    # Power transfer represents a boost interval, with a separate duty
    # stress attributing all efficiency loss to reduced input voltage.
    for x,y,L,hz,eta,loss,io in product((2.,4.10,4.65,4.87),(4.90,5.10),
          (.70,1.05,1.20,1.50,1.80,2.80),(2.1,2.7),(.70,.90),(False,True),(.085,.305,2.)):
        duty=1.-x*(eta if loss else 1.)/y
        pp=x*duty/(hz*L)
        current=io*y/(x*eta)
        peak=current+.5*pp
        rms=sqrt(current**2+pp**2/12.)
        zero=(1.-duty)**2*y/(2*pi*io*L)
        energy=peak**2*L*.5
        use=x>=4.65 and io<=.305 and L<=1.80
        # 10% saturation and 20 K rise entries are comparative
        # laboratory values only. Temperature and losses require tests.
        okay=zero>.4 and peak<4.1 and rms<6.7 and current<3.05
        yield dict(VIN=x,VOUT=y,L_uH=L,f_MHz=hz,eff=eta,reduced_input=loss,
             output_A=io,boost_duty=duty,average_A=current,ripple_A=pp,peak_A=peak,
             minimum_A=current-.5*pp,rms_A=rms,energy_uJ=energy,RHP_MHz=zero,
             RHP_guard_kHz=1000.*(zero-.400),Isat10_spare_A=4.1-peak,
             Irms20_spare_A=6.7-rms,hot_copper_mW=rms*rms*15.8*(1.+.00393*140.),
             design=use,within=okay)


def caps():
    # Independent installed C ratios on each named ceramic. Testing
    # 20% bias retention on both deliberately crosses the local floor.
    for a,b,L,ti in product((.20,.235,.35,.50,1.,1.47),(.20,.235,.35,.50,1.,1.47),
                           (.7,1.05,1.5,1.8,2.8),(.512,1.,1.716)):
        ci=10.*(a+b)
        co=94.*ti+6.9*.2
        target=max(40.,10.*L)
        yield dict(C1402=a,C1408=b,L_uH=L,TCJ=ti,input_uF=ci,lower_out_uF=co,
            in_spare_uF=ci-4.70,out_spare_uF=co-target,
            design=min(a,b)>=.35 and L<=1.8,within=ci>=4.70 and co>=target)


def limits():
    # Treat 3.05..4.15 A at the specified test point as an average
    # input current. This is not peak protection of the magnetic part.
    for avg,L,hz in product((3.05,3.6,4.15),(.7,1.05,1.20,1.5,1.8),(2.1,2.7)):
        pp=5.*(1.-5./6.5)/(L*hz)
        high=avg+pp*.5
        yield dict(VIN=5.,VOUT=6.5,L_uH=L,f_MHz=hz,average_A=avg,
            ripple_A=pp,peak_A=high,spare10_A=4.1-high,spare20_A=4.4-high,
            spare30_A=4.6-high,within10=high<4.1)


def check(update=False):
    board()
    p,c,l=map(list,(power(),caps(),limits()))
    require(len(p)==1152 and len(c)==540 and len(l)==30,'magnetic coverage')
    for table in (p,c):
        require(all(q['within']for q in table if q['design']) and
                any(not q['within']for q in table),'service or pressure')
    require(any(q['spare20_A']<0. for q in l)and
         any(q['minimum_A']<0. and q['design']for q in p),'current controls')
    consume('boost',p,update)
    consume('local',c,update)
    consume('coil',l,update)
    use=[q for q in p if q['design']]
    print('U1401',len(use),'limited intervals, RHP MHz',min(q['RHP_MHz']for q in use),
          'peak A',max(q['peak_A']for q in use),'check pulse mixing and overload')


if __name__=='__main__':
    import sys
    check(sys.argv[1:]==['--write'])

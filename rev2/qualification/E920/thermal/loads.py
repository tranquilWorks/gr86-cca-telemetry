"""Joint steady-state loss budgets. Dimensions are W, A, ohms, and V."""
import math
from common import read,require,HERE,E


def fitted():
    r=next(q for q in read(E/'buck/load-HOLD.csv')
           if q['population']=='fitted'and q['bound']=='simultaneous load')
    return float(r['total_A'])


def upstream():
    rows=read(HERE/'supply-HOLD.csv')
    return {pin:max(float(r['self_mOhm'])for r in rows if r['port']==pin)*.001
                  for pin in sorted({r['port']for r in rows})}


def profiles():
    # Independent corners. The steady scenarios are heat inputs; none
    # authorizes use outside the separate fuse time and load envelopes.
    rated=fitted()
    for scenario,current,main,display,eta in (
        ('lower duty',.38,.30,.45,.90),('fitted',rated,.60,.75,.80),
        ('screen',.930,.60,.75,.80),('no display',rated,.60,0.,.80),
        ('held peak',.930,.80,.90,.80)):
        yield scenario,heat(current,main,display,eta)


def heat(current,main,display,eta):
    r=upstream()
    p={}
    # Treat both 885 links at the inherited 120 mOhm stress. Charge
    # resistive copper to the nearby receiving part. Keep switched
    # output power separate from converter heat and external loads.
    p['F1']=(main+display)**2*max(r['F101.1'],r['F1101.1'])*1.65
    p['F101']=main**2*.12
    p['F1101']=display**2*.12
    p['D101']=main*.72+main**2*1.65*r['D101.2']
    p['D1111']=display*1.15+display**2*1.65*r['D1111.2']
    p['Q101']=main**2*(.24+1.65*r['Q101.2'])
    p['Q1103']=display**2*(.24+1.65*r['Q1103.2'])
    p['U1101']=display**2*(.25+1.65*r['U1101.1'])
    p['J705']=display**2*r['J705.1']*1.65
    p['R109']=main**2*(.05+1.65*r['R109.1'])
    p['R110']=main**2*(.035+1.65*(r['R110.1']+r['U121.21']))
    # All 5 V loss at the U121 area, including a 200 mW burden.
    # Allocate part of that same heat to L121 and the BLEED circuit.
    total=current*5.10
    loss=total*(1/eta-1)+.20
    p['L121']=(current**2+.57**2/12)*.042+.025
    gate=next(t for t in read(E/'buck/gate/thresholds4-HOLD.csv')if t['case']=='run16')
    p['Q121']=float(gate['Q121_screen_W_max'])
    p['R126']=float(gate['R126_upper_W_max'])
    p['R125']=float(gate['R125_W_max'])
    p['R132']=float(gate['I132_A_max'])**2*10024.
    p['R139']=float(gate['R139_W_max'])
    from divider_heat import powers
    p.update(powers())
    p['R134']=float(gate['INA_V_max'])**2/(2870.*.99575)
    p['R135']=float(gate['OUTA_V_max'])**2/19.2e6
    five_tags='U121 L121 R125 R126 Q121 R132 R133 R185 R812 R819 R813 R821 R134 R135 R139'.split()
    p['U121']=loss-sum(p[ref]for ref in five_tags if ref!='U121')
    require(loss-p['U121']-p['L121']<=.20,'EN allocation')
    # 3.46 V is the maximum voltage before R153/R177. Allocate
    # physically consumed heat without adding link losses twice.
    k=min(1.,current/fitted())
    v3=3.46
    digital=.6616*k
    delivered=digital*v3
    p['R153']=digital**2*.108
    p['R177']=digital**2*.038
    link=p['R153']+p['R177']
    vload=v3-link/digital
    p['U201']=.240*k*vload
    p['J801']=.180*k*vload
    # Preserve the 3.6 mA branch including 50 µA of switch bias.
    # Bound each clock component at its own worst case. Take the
    # excess over total CV²f from the distributed heat remainder.
    p['R809']=.00355*k*vload
    p['R807']=.00965*k
    p['U806']=.00270*k
    p['R822']=.00046*k
    for ref,amps in (('U1002',.055),('U301',.055),('U1102',.055),
                     ('U1001',.040),('U905',.030),('U803',.00288),('U1402',.00037),
                     ('U202',.000025),('U1403',.000078)):
        p[ref]=amps*k*vload
    p['L151']=(digital**2+.65**2/12)*.042+.020
    p['U151']=delivered*(1/eta-1)-p['L151']
    p['R128']=current**2*.042
    p['R151']=(.775*k)**2*.159
    p['U152']=(.775*k)**2*.023
    # Conservative RUN-to-enable current and continuous Q152 holdoff.
    # Account at each heated land even when this assigns more than the
    # added 1 mA. The full prior Y bias is included in the total load.
    # Count 1.350 mA through EACH gate resistor. This retains
    # the former direct MR load, even though the buffer removes it.
    # Allow 75 uA in the sensing legs. A forced 5.1 V RUN can drive
    # nearly 60 uA into R829, and R831 can add current at R830.
    gate_a=k*.001350
    for ref,resistance in (('R159',1130.),('R166',619.),('R167',2320.)):
        p[ref]=gate_a**2*(resistance*1.033)
    for ref,resistance in (('R827',1000.),('R829',68100.),('R830',19600.)):
        p[ref]=(.000075*k)**2*resistance*1.025
    p['R831']=3.49**2/(470000.*.965)
    p['U1404']=.000010*3.49
    p['R164']=k*5.1**2/(4420.*.975)
    p['R1408']=k*5.1**2/(47000.*.965)
    # Enabling the shunt on a precharged regulator is a pulsed event
    # handled separately. Nominal heat below represents an upper 5
    # cycles/s, 2.25 mJ per discharge. Include the upper estimates in
    # the nearby discharge components even when only one sees a peak.
    # The held-peak pressure stacks one full 2.25 mJ discharge
    # per 12 ms, again without crediting sharing or the earlier
    # loss of inlet power. Charge 0.022 W local switch stress
    # separately. Neither shunt treatment bounds a DC stuck short.
    p['R1409']=.19 if main>.70 else .012*k
    p['Q1402']=.022 if main>.70 else .001*k
    p['R204']=3.46**2/11850.
    p['R201']=3.46**2/11850.
    p['Q1401']=5.1**2/(47000.*.965)
    # Interlock allocation from the remaining digital wattage.
    for ref in ('U805','U807','U808','U809'):
        p[ref]=.000160*3.46
    p['R175']=k*5.1**2/(232000.*.965)
    p['R176']=(.450*k)**2*.035
    p['R131']=p['R136']=(.240*k)**2*.050
    p['U401']=.055*k*3.3
    p['U403']=.055*k*1.8
    # Hold the assigned .024106 A including the R413 charge stress.
    # Put the full differential drop on the LDO and independently
    # retain the resistor hot bound and U406 two-input nonrail bias.
    p['U405']=.024106*k*1.68
    p['R413']=3.83**2/163.8*k
    p['R415']=.024106**2*3.70*k
    p['U406']=.000154*3.49
    p['R416']=3.49**2/108625.
    # All external sensor power is exported; converter loss stays on
    # board. The remaining 5 V budget stays local near the sensor and
    # interconnection circuits. Do not export any digital or RF power.
    p['U1401']=.085*k*5.1*(1/eta-1)
    sensor=.075*k*5.1
    # Re-evaluate by label to avoid depending on the ordering of components.
    upstream_tags='F1 F101 F1101 D101 D1111 Q101 Q1103 U1101 J705 R109 R110'.split()
    heat5=sum(v for ref,v in p.items() if ref not in upstream_tags+five_tags)
    # Place steady U501, FLT pull, 300 uA of C507 leakage, and
    # UVLO, OVP and new SHDN divider loads beside the eFuse. This
    # includes 110.2 uA fitted or 111.8 uA over-stress on R531/R532.
    # Sensor startup and overcurrent pulses need a separate screen.
    p['U501']=(.085*k)**2*.25+k*(.0004*3.46+(.00039+.00030+.00028+.00012)*5.15)
    p['distributed']=total-sensor-heat5-p['U501']
    require(min(p.values())>=0,'invalid source balance')
    require(abs(sum(p.values())+sensor-sum(p[t]for t in upstream_tags)-loss-total)<1.e-10,
            '5 V loss allocation')
    return p


def sources():
    for label,p in profiles():
        for ref,watts in p.items():
            yield dict(profile=label,ref=ref,heat_W=watts,total_W=sum(p.values()))

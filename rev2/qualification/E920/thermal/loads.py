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
    p['R809']=.0036*k*vload
    for ref,amps in (('U1002',.055),('U301',.055),('U1102',.055),
                     ('U1001',.040),('U905',.030),('U803',.00288),('U1402',.00012)):
        p[ref]=amps*k*vload
    p['L151']=(digital**2+.65**2/12)*.042+.020
    p['U151']=delivered*(1/eta-1)-p['L151']
    p['R128']=current**2*.042
    p['R151']=(.775*k)**2*.159
    p['U152']=(.775*k)**2*.023
    # Conservative RUN-to-enable current and continuous Q152 holdoff.
    # Account at each heated land even when this assigns more than the
    # added 1 mA. The full prior Y bias is included in the total load.
    gate_a=k*(5.10/(4680.*.967)+.000010)
    for ref,resistance in (('R159',1300.),('R166',680.),('R167',2700.)):
        p[ref]=gate_a**2*(resistance*1.033)
    p['R164']=k*5.1**2/(4700.*.967)
    p['R175']=k*5.1**2/(232000.*.965)
    p['R176']=(.450*k)**2*.035
    p['R131']=p['R136']=(.240*k)**2*.050
    p['U401']=.055*k*3.3
    p['U403']=.055*k*1.8
    p['U405']=.02261*k*1.68
    p['R413']=.02261*k*3.42
    # All external sensor power is exported; converter loss stays on
    # board. The remaining 5 V budget stays local near the sensor and
    # interconnection circuits. Do not export any digital or RF power.
    p['U1401']=.085*k*5.1*(1/eta-1)
    sensor=.085*k*5.1
    # Re-evaluate by label to avoid depending on the ordering of components.
    upstream_tags='F1 F101 F1101 D101 D1111 Q101 Q1103 U1101 J705 R109 R110'.split()
    heat5=sum(v for ref,v in p.items() if ref not in upstream_tags+five_tags)
    p['U501']=(.085*k)**2*.25
    p['distributed']=total-sensor-heat5-p['U501']
    require(min(p.values())>=0,'invalid source balance')
    require(abs(sum(p.values())+sensor-sum(p[t]for t in upstream_tags)-loss-total)<1.e-10,
            '5 V loss allocation')
    return p


def sources():
    for label,p in profiles():
        for ref,watts in p.items():
            yield dict(profile=label,ref=ref,heat_W=watts,total_W=sum(p.values()))

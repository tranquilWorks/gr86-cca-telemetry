"""Can a replacement reset IC or one pull-up guarantee the RUN floor?

Read the actual seven-resistor tree. Solve the two arm currents by KCL.
A vendor data point is never extrapolated to a different current or supply.
The admissible load also includes both signs of the logic leakage and ground.
"""
import csv
from itertools import product
import json
import sys
from xml.etree import ElementTree
from prereg import E,digest,save

CHOICES='auxiliary/RUN-divider-choice-HOLD.csv'
RESULT='run-drive-HOLD.csv'
PARTS={
    'R159': (1130.,'RUN','3V3_ENABLE'),
    'R166': (619.,'3V3_ENABLE','3V3_BUCK_ENABLE'),
    'R167': (2320.,'3V3_BUCK_ENABLE','GND'),
    'R827': (1000.,'RUN','RUN_SENSE'),
    'R829': (68100.,'RUN_SENSE','RUN_DIV'),
    'R830': (19600.,'RUN_DIV','GND'),
    'R831': (470000.,'+3V3','RUN_DIV')
}


def connections():
    pins={(e.get('ref'),e.get('pin')):n.get('name')
          for n in ElementTree.parse(E/'checks/native.xml').find('nets') for e in n}
    fitted=json.loads((E/'parts.json').read_bytes())
    for ref,(ohms,a,b) in PARTS.items():
        assert (pins[ref,'1'],pins[ref,'2'])==(a,b)
        mark=fitted[ref]['Value'].split()[0]
        assert mark[-1] in ('R','k') and float(mark[:-1])*(1000 if mark[-1]=='k' else 1)==ohms
    assert fitted['U154']['MPN']=='MAX811MEUS+T'
    assert [pins['U154',str(i)] for i in range(1,5)]==['GND','RUN','/Power_3V3/ISO_PG','3V3_ISO_IN']
    assert pins['U151','15']=='3V3_BUCK_ENABLE' and pins['Q153','1']=='3V3_ENABLE'


def load(raw,values,supply,offset,en,gate,bias):
    p,q,r,s,k,f,t=values
    # EN and its two external currents. Positive means current to the return.
    vg=(raw/p-(gate+en*r/(q+r)))/(1/p+1/(q+r))
    ve=(vg/q-en)/(1/q+1/r)
    main=(raw-vg)/p
    assert abs(main-(ve/r+gate+en))<1.e-16
    # Offset includes ground movement relative to RUN. Local voltage is
    # measured from the moving reference. Comparator current enters the pin.
    vc=((raw-offset)/(s+k)+supply/t+bias)/(1/(s+k)+1/f+1/t)
    other=(raw-offset-vc)/(s+k)
    assert abs(other-(vc/f+(vc-supply)/t-bias))<1.e-16
    return 1.e6*(main+other)


def compare():
    signs=(-1,1)
    out=[]
    # Also challenge the less than or equal 0.30 V tail while the output
    # can only claim the 50 uA sink point at VCC > 1 V.
    points=(.30,3.001,3.34)
    for age in (.025,.05):
        rows={v:[] for v in points}
        for which in product(signs,repeat=7):
            values=[b[0]*(1+sig*(.0125 if i<6 else age))
                    for i,(b,sig) in enumerate(zip(PARTS.values(),which,strict=True))]
            for volt,gnd,a,b,c in product((1.57,1.60,2.97,3.49),signs,signs,signs,signs):
                for v in points:
                    rows[v].append(load(v,values,volt,gnd*.080,a*10e-6,b*2e-6,c*1e-6))
        assert all(len(q)==8192 for q in rows.values())
        with (E/CHOICES).open() as f:
            control,=[q for q in csv.DictReader(f)
                      if [float(q[x]) for x in ('R829','R830','R831','RT_fraction')]==[68100,19600,470000,age]]
        for key,v in (('load_3V001_uA',3.001),('load_3V340_uA',3.34)):
            assert abs(float(control[key])-max(rows[v]))<.00001
        one,two=max(rows[3.001]),max(rows[3.34])
        bleed=min(rows[.30])
        assert 0.<bleed and one<800<two
        # Necessary inequalities only, deliberately grant an ideal resistor.
        # X=4.84 V. The 800 uA test supplies at most the guaranteed credit.
        # A low assertion with X=5.10 V needs sink at RUN=.30 V even with MR
        # forced low. The 3.2 mA/.4 V point does not guarantee this.
        for candidate,hi,xlo,lo in (
                ('MAX811M with added pull-up',800.,5.10,50.),
                ('STM811M with added pull-up',800.,5.10,50.),
                ('TPS3808G50-Q1 open drain',0.,1.79,400.),
                ('TPS3890-Q1 open drain',0.,2.69,400.)):
            # 1.79 and 2.69 exercise the last 10 mV before a different sink bin.
            # Ignore off leakage and assume an ideal MR pull and no tolerance.
            upper=1.e6*(4.84-3.34)/(two-hi)
            lower=1.e6*(xlo-.30)/(lo+bleed)
            assert lower>upper
            out.append(dict(candidate=candidate,R831_pct=100*age,states_per_pin=len(rows[.30]),
                high_3001_uA=one,high_3340_uA=two,passive_min_300mV_uA=bleed,
                allowed_high_credit_uA=hi,low_test_supply_V=xlo,allowed_sink_uA=lo,
                max_pullup_ohm=upper,min_pullup_ohm=lower,ideal_window_ohm=upper-lower,
                status='NO GUARANTEE'))
    return out


def main():
    assert __debug__ and sys.argv[1:] in ([],['--write'])
    write='--write' in sys.argv
    connections()
    results=compare()
    save(RESULT,results,write)
    inputs=('design/reset_drive.py','cad/GR86_Rev1.kicad_pcb','parts.json',
            'checks/native.xml',CHOICES,'checks/'+RESULT)
    save('run-drive-HOLD.json',dict(status='HOLD',evaluations=2*8192*3,
        sha256={f:digest(f) for f in inputs}),write)
    print('Independent RUN load, µA',results[-1]['high_3340_uA'],'HOLD')


if __name__=='__main__':
    main()

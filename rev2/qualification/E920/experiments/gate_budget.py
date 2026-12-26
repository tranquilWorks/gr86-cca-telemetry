"""Project common-impedance coupling onto local U1401 and Q1402 references.

Host currents exclude the sensor converter. Sum delayed / forbidden
combinations as pressures too. Voltages are mV = A times milliohms.
No inductance, clamp credit, turn-on model or evidence of actual timing.
"""
from pathlib import Path
from itertools import product
import argparse
import csv
import math
import sys

AG='U1401.4'
PG='U1401.10'
COLD='C1408.2'
PRIMARY='U121.14'
PAIRS=(('U201.1','C204.2'),('U201.40','C204.2'),('U201.40','U201.40'),
       ('U201.1','U1001.7'),('U201.1','U1002.2'))
STATES=(
    ('acquire',.130,.120,0.),('mount',.240,.230,.244),
    ('mount-veto',.240,.2313,.244),('write',.240,.235,.1836),
    ('write-veto',.240,.236,.1836),('no-card',.240,.235,0.),('over',.400,.235,.244))
CAPS=('C1404.2','C1405.2','C1406.2','C1407.2','C502.2')
SOURCE=('U151.3','U151.4','U151.17')
RETURNS=('J701.2','J702.2','J703.2','J704.2')
LIFT=('R1410.2','R1411.2')
REAL=('R1404.2','Q1402.2')


def matrix(path,issued):
    with path.open() as f:
        labels,*data=csv.reader(f)
    left=REAL if issued else LIFT
    assert labels==['GND_at_mOhm',*left,'C1411.2','U1403.3','Q1401.2',PG]
    assert len(data)==100 and len({r[0] for r in data})==100
    q={r[0]:dict(zip(labels[1:],map(float,r[1:]),strict=True)) for r in data}
    assert all(v==0 for v in q[AG].values())
    for a in labels[1:]:
        assert 0<q[a][a]<10 and all(-1e-7<=row[a]<=q[a][a]+1e-7 for row in q.values())
        assert all(abs(q[a][b]-q[b][a])<1e-6 for b in labels[1:])
    for r in q.values():
        r[AG]=0.
    return q


def hosting():
    # Match the oil replay loads, but remove its sensor current so that
    # part can be applied independently at the actual converter grounds.
    # Yields both directions of host displacement when active or isolated.
    for (cpu,device),supply,vin,display,(mode,ic,ip,sd) in product(
            PAIRS,SOURCE,(8.,10.,12.,16.),(0.,.750,.900),STATES):
        controller=(ic+ip+sd+.003)*3.46/(4.55*.80)
        gps=.024106
        main=(controller+gps)*5.1/(vin*.80)
        demand=((cpu,supply,ic),(device,supply,ip),('J801.6',supply,sd),
                ('U804.4',supply,.003),(supply,PRIMARY,controller),
                ('U401.8',PRIMARY,gps),(PRIMARY,'F1.1',main),('J705.2','F1.1',display))
        nominal=vin>=10. and mode!='over' and device!='U201.40'
        witness='/'.join(map(str,(cpu,device,supply,vin,display,mode)))
        yield nominal,witness,demand


def solve(q,issued,mode):
    left=REAL if issued else LIFT
    voltage=[(tap,AG)for tap in left]+[(PG,AG),('U1403.3','Q1401.2')]
    # Split-source lifts are not assumed symmetric. Bound any convex share.
    feet=('Q1402.2',)if issued else LIFT
    voltage += [(tap,gate)for tap in feet for gate in ('C1411.2','Q1401.2')]
    voltage += [('U1403.3',AG),('C1411.2','Q1401.2')]
    for probe,ref in voltage:
        y={k:r[probe]-r[ref] for k,r in q.items()}

        def volts(p,n,current):
            return (y[p]-y[n])*current

        def drop(legs):
            return math.fsum(volts(*leg) for leg in legs)

        host=[(ok,drop(legs),name)for ok,name,legs in hosting()]
        # A second, independently derived sum must match using KCL.
        for ok,witness,legs in list(hosting())[::97]:
            load={p:0. for p in y}
            for p,n,i in legs:
                load[p]+=i
                load[n]-=i
            assert abs(math.fsum(load.values()))<1e-13
            assert abs(math.fsum(load[p]*y[p]for p in y)-drop(legs))<1e-12
        assert len(host)==1260 and sum(ok for ok,_,_ in host)==648
        for name in ('normal','pressure'):
            pool=[(v,label)for ok,v,label in host if (ok or name=='pressure')]
            pool.append((0.,'off'))
            low,lowkey=min(pool)
            high,highkey=max(pool)
            # A separate conservative combination. Treat the reflected input
            # and converter, port or pulse currents as independent. Add the
            # turn-off displacement and a full dump on top for the last case.
            vin=10. if name=='normal'else 8.
            active=[0.,volts(PG,PRIMARY,.140),volts(PRIMARY,'F1.1',.140*5.1/(.80*vin))]
            outs=[0.,*(volts(pin,PG,.085) for pin in RETURNS)]
            local=[0.,*(volts(pin,PG,.00081+.00025) for pin in left)]
            x=abs(volts(PG,COLD,.480))
            gate=abs(volts('Q1401.2','C1411.2',.050))
            dump=[0.,*(volts(tap,store,5.10/18.4) for tap,store in product(feet,CAPS))]
            bot=low+math.fsum(min(0.,v) for v in active)+min(outs)+min(local)
            top=high+math.fsum(max(0.,v) for v in active)+max(outs)+max(local)
            lo=bot-x-gate+min(dump)
            hi=top+x+gate+max(dump)
            assert lo<=bot<=low<=high<=top<=hi
            yield dict(hardware='issued'if issued else 'unfitted',mesh=mode,loads=name,
                       tap=probe,reference=ref,states=len(pool)-1,
                       host_low_mV=low,host_high_mV=high,low_witness=lowkey,high_witness=highkey,
                       PG140mA_mV=active[1],reflected_mV=active[2],port_low_mV=min(outs),
                       port_high_mV=max(outs),load_low_mV=bot,load_high_mV=top,
                       pulse_mV=x,gate_mV=gate,dump_low_mV=min(dump),dump_high_mV=max(dump),
                       opposed_min_mV=lo,opposed_max_mV=hi)


def output(base):
    for tag in ('issued','gate','arrayG','host'):
        issued=tag in ('issued','host')
        for mode in ('thin','fine','shift'):
            for row in solve(matrix(base/f'{tag}-{mode}-HOLD.csv',issued),issued,mode):
                if tag in ('arrayG','host'):
                    row['hardware']='array' if tag=='arrayG' else 'candidate'
                yield row


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('base',type=Path,nargs='?',default=Path(__file__).resolve().parent)
    o=ap.parse_args()
    assert __debug__
    rows=list(output(o.base))
    writer=csv.DictWriter(sys.stdout,list(rows[0]),lineterminator='\n')
    writer.writeheader()
    for r in rows:
        writer.writerow({k:f'{v:.12g}'if isinstance(v,float)else v for k,v in r.items()})


if __name__=='__main__':
    main()

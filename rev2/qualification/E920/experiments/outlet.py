"""External DC grounds for the complete 256 electrode experiment.

Use the same board twice, once with the six gate / feedback sources and
once with all four powered sensor connector returns as current sources.
Solve absolute displacements against AGND by reciprocity. The angular
frequency of a moving vehicle disturbance is outside this static model.
"""
import csv
import math
from itertools import product
from pathlib import Path
import sys

import gate_budget as b


def collect(folder,mode):
    with (folder/f'outlets-{mode}-HOLD.csv').open() as fd:
        keys,*data=csv.reader(fd)
    assert keys==['GND_at_mOhm',*b.RETURNS]
    assert len(data)==100
    outlet={r[0]:dict(zip(keys[1:],map(float,r[1:]),strict=True)) for r in data}
    local=b.matrix(folder/f'host-{mode}-HOLD.csv',True)
    assert outlet.keys()==local.keys()
    for k,t in product(b.RETURNS,outlet):
        assert 0.<outlet[k][k]<50.
        assert -1e-7<=outlet[t][k]<=outlet[k][k]+1e-7
        if t in b.RETURNS:
            assert abs(outlet[t][k]-outlet[k][t])<1e-6
        if t in local[k]:
            assert abs(outlet[t][k]-local[k][t])<1e-6,(t,k)
    return {p:{**row,**outlet[p]} for p,row in local.items()}


def bounds(q,port):
    # Every number below is in microvolts. A positive lower divider
    # displacement reduces the regulated voltage, just as a positive
    # connector return reduces the voltage available to an accessory.
    def drop(legs):
        def at(node):
            return math.fsum(i*(q[a][node]-q[z][node])*1000. for a,z,i in legs)
        return at('R1404.2'),at(port)
    for holds in (True,False):
        source=10. if holds else 8.
        population=[(*drop(legs),name) for selected,name,legs in b.hosting() if selected or not holds]
        assert len(population)==(648 if holds else 1260)
        population.append((0.,0.,'off'))
        # Primary and reflected demand are in phase here. The stronger
        # independent test breaks that correlation without relaxing it.
        converter=((b.PG,b.PRIMARY,.140),(b.PRIMARY,'F1.1',.140*5.1/(.80*source)))
        paths=[(0.,0.,'off'),(*drop(converter),'steady')]
        x=drop(((b.PG,b.COLD,.480),))
        pressures=[drop((leg,)) for leg in converter]+[x]
        for edge in (-1,1):
            # Test both ends of the 1/beta interval. The 6.30 end is
            # deliberately wider than the feedback ratios in the deck.
            for gain in (6.24,6.30):
                def effect(pair):
                    return edge*((gain-1.)*pair[0]+pair[1])
                u,v,record=max(population,key=effect)
                a,z,tag=max(paths,key=effect)
                indep=[]
                for i in (0,1):
                    extreme=max(edge*r[i] for r in population)
                    primary=sum(max(0.,edge*r[i]) for r in pressures[:2])
                    indep.append(edge*(extreme+primary+abs(x[i])))
                combined=(u+a,v+z)
                loss=effect(combined)
                assert effect(indep)>=loss-1e-8 and loss>=0.
                yield dict(port=port,group='selected'if holds else 'pressure',sign=edge,
                           gain=gain,states=len(population)-1,source=record,converter=tag,
                           foot_uV=u+a,port_uV=v+z,loss_uV=loss,
                           opposing_foot_uV=indep[0],opposing_port_uV=indep[1],
                           opposing_uV=effect(indep),ripple_foot_uV=x[0],ripple_port_uV=x[1])


def rows(folder):
    for mode in ('thin','fine','shift'):
        q=collect(folder,mode)
        for port in b.RETURNS:
            for values in bounds(q,port):
                yield dict(mode=mode,**values)


def render(folder):
    import io
    out=io.StringIO()
    for i,row in enumerate(rows(folder)):
        if i==0:
            writer=csv.DictWriter(out,fieldnames=list(row),lineterminator='\n')
            writer.writeheader()
        writer.writerow({k:f'{v:.12g}' if isinstance(v,float) else v for k,v in row.items()})
    assert i==95
    return out.getvalue()


if __name__=='__main__':
    assert __debug__ and len(sys.argv)<=2
    sys.stdout.write(render(Path(sys.argv[1]) if sys.argv[1:] else Path(__file__).resolve().parent))

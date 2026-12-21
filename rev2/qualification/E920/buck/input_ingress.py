"""Retain interpolation brackets at the actual warning levels for the new divider."""
from pathlib import Path
import sys
import coupled
from inlet import write,spice,require
from ingress import analyse
from input_derate import bias,GATE
from protection import follower
from input_check import get

HISTORIC=(7.937101,7.909806,6.929771,6.905754,6.810139,6.786342,
         6.778342,6.775,6.748322,6.526929,6.48891)

# Each tuple records OD, high, 3 V control, prior AC+DC, DC only,
# 3 V adverse, low-rail high, high-rail OD and previous high gate.
LIFE=((6.803884,7.894870,6.543811,6.765865,6.795884,6.505792,7.116032,7.574691,7.936855),
      (6.780110,7.922111,6.520935,6.742091,6.772110,6.482915,7.140577,7.548256,7.964096),
      (6.765113,7.939405,6.506505,6.727094,6.757113,6.468486,7.156158,7.531579,7.981390),
      (6.755134,7.950949,6.496903,6.717115,6.747134,6.458884,7.166559,7.520482,7.992934))
DIRECTION=tuple(round(v,6) for a,b,c,*_ in LIFE for v in (a-.048,b+.050,c-.048))
SPLIT=(6.769263,7.934453,6.721263,7.984453)
MARKERS=tuple(sorted(set(HISTORIC+sum(LIFE,())+DIRECTION+SPLIT),reverse=True))


def run(dest,folder):
    points=[];rows=[]
    with bias(*GATE):
        for tag,config in [('fast',(9.9,.95,'junction',.8,0.,.10,.003)),
                           ('cold',(20,1.05,'junction',2.4,0.,.04,.010))]:
            for case in (16,17,19,21,22,23):
                p=folder/tag
                results,_,_=spice(p,subset=(case,),power=.930*5.10/.8+.1,
                                    monitor_mA=1.084,overlay=follower(*config))
                edge,traces=analyse(p/'front.txt',tag,case,results[0],MARKERS)
                edge.update(R125=19100,R133=43200,R134=2870,R135=20e6,C132_pF=1500,C134_pF=5100,C135_pF=150,C141_pF=2200,monitor_mA=1.084)
                for level in MARKERS:
                    # Every threshold timestamp is already relative to F1 or
                    # ignition. Deduct both complete interpolation brackets.
                    margin=edge['VIN5_6.0_us']-edge[f'VIN5_{level}_us']
                    spare=margin-edge['bracket_6.0_us']-edge[f'bracket_{level}_us']
                    edge[f'to6V_from_{level}_us']=spare
                rows.append(edge)
                points.extend(traces)
    write(dest/'watch-ingress-HOLD.csv',points)
    write(dest/'watch-ingress-edges-HOLD.csv',rows)
    print('watch ingress',len(points),len(rows),min(r['to6V_from_6.748322_us']for r in rows),flush=True)
    with bias(*GATE):
        coupled.run(dest,folder/'coupled',1.084,'watch-coupled')


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))

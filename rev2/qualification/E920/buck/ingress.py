"""Time-stamped F1 and local VIN5 under the full upper converter / display load."""
from pathlib import Path
import sys
from inlet import spice,write,require
from protection import follower


def analyse(path,tag,case,q,extra_levels=()):
    levels=(7.953674,7.846719,7.836693,7.741367,7.135561,7.126209,7.076349,
            7.067314,6.644724,6.479249,6.397914,6.389511,6.381511,6.373511,6.342664,6.278,6.228700,
            6.195,6.149030,6.140946,6.095929,6.,5.88)+tuple(extra_levels)
    stamps={}
    before=None
    traces=[]
    t=0.
    with path.open()as stream:
        next(stream)
        for line in stream:
            v=line.split()
            t=float(v[0])*1e6-64000.
            if t < -1:continue
            f1,vin,en,active=map(float,(v[1],v[2],v[6],v[7]))
            now=(t,f1,vin)
            if before:
                for name,col,level in [('F1',1,12.)]+[(str(x),2,x)for x in levels]:
                    if name in stamps or not (before[col]>=level>now[col]):continue
                    frac=(before[col]-level)/(before[col]-now[col])
                    stamps[name]=(before[0]+frac*(t-before[0]),before[0],t)
            before=now
            traces.append(dict(group=tag,row=case,time_after_source_edge_us=t,
                          F1_V=f1,VIN5_V=vin,EN_V=en,enabled=active))
            if '5.88' in stamps and t>stamps['5.88'][0]+1.:break
    key=case in (16,17)
    require(all(str(x)in stamps for x in levels),'missing threshold')
    require(key or 'F1' in stamps,'F1 crossing')
    start=0. if key else stamps['F1'][0]
    edge=dict(group=tag,row=case,trigger='IGN source edge' if key else 'F1 below 12V',
              event_us=start,first_F1_low_us=stamps.get('F1',(None,))[0],
              minimum_F1_during_edge_V=min(r['F1_V']for r in traces),source_V=q['source_V'],bank=q['bank'],power_W=q['power_W'],
              F1_spare_V=q['F1_spare_V'],active_fall_V_us=q['active_fall_V_us'])
    for level in levels:
        value,early,late=stamps[str(level)]
        edge[f'VIN5_{level}_us']=value-start
        edge[f'bracket_{level}_us']=late-early
    edge['to_6V_from_OD_min_us']=stamps['6.0'][1]-stamps['6.479249'][2]
    edge['to_6V_from_R812_OD_us']=stamps['6.0'][1]-stamps['6.389511'][2]
    edge['to_6V_from_R812_8mV_us']=stamps['6.0'][1]-stamps['6.381511'][2]
    edge['to_6V_from_R812_16mV_us']=stamps['6.0'][1]-stamps['6.373511'][2]
    edge['to_6V_from_R812_low_us']=stamps['6.0'][1]-stamps['6.140946'][2]
    # Use every solver step for decisions. Store every threshold bracket,
    # extrema and F1 min/max within each 0.1 us bin for review.
    sample={row['time_after_source_edge_us']:i for i,row in enumerate(traces)}
    keep={0,len(traces)-1}
    for _,left,right in stamps.values():
        keep.update((sample[left],sample[right]))
    bins={}
    for i,r in enumerate(traces):
        bins.setdefault(int(r['time_after_source_edge_us']*10),[]).append(i)
    for col in ('F1_V','VIN5_V','EN_V'):
        for op in (min,max):
            keep.add(op(range(len(traces)),key=lambda i:traces[i][col]))
    for rows in bins.values():
        for op in (min,max):
            keep.add(op(rows,key=lambda i:traces[i]['F1_V']))
    edge['samples_solved']=len(traces)
    edge['samples_saved']=len(keep)
    return edge,[traces[i]for i in sorted(keep)]


def run(dest,folder):
    rows,points=[],[]
    for tag,config in [('fast',(9.9,.95,'junction',.8,0.,.10,.003)),
                       ('cold',(20,1.05,'junction',2.4,0.,.04,.010))]:
        for case in (16,17,19,21,22,23):
            p=folder/tag
            results,_,_=spice(p,subset=(case,),power=.930*5.10/.8+.1,overlay=follower(*config))
            edge,traces=analyse(p/'front.txt',tag,case,results[0])
            rows.append(edge)
            points.extend(traces)
    write(dest/'ingress-HOLD.csv',points)
    write(dest/'ingress-edges-HOLD.csv',rows)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))

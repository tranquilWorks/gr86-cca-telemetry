"""Rebuild altered-reservoir branches, inputs, support tables and timing."""
from concurrent.futures import ProcessPoolExecutor
from itertools import groupby
import json,os,csv,lzma

from panel import sim,bank,stress,assess,HERE,require,write
import panel,paired,score,ratings,coast,debits,controls

SUPPORT={'sense':ratings.bias,'active':ratings.ratings,'derate':ratings.capacitor,'loop':ratings.responses,
         'coast':coast.tests,'agehold':coast.held_age,'mixed':ratings.mixed,'finehold':coast.fine_age}
GROUPS={'bank':bank,'timing':stress,'position':paired.positions,'control':paired.controls}
FILES=('test.csv','phases-HOLD.csv','transitions-HOLD.csv','runs-HOLD.csv')
PARENTS='unperturbed-HOLD.jsonl.xz'
EVENTS='events-HOLD.csv.xz'

def selections():
    seen=set()
    for group,fn in GROUPS.items():
        for s in fn():
            require(s.name not in seen,'duplicate profile')
            seen.add(s.name)
            yield group,s

def select(name):
    # The position grid only needs the forked events. Other profiles
    # keep the independent three-attempt warmup, retries and write.
    sim.instrument=panel.oldcode if name=='position' else panel.source

def written(where,corners,starts,slices,proofs):
    for stem,rows in [('cases',corners),('startup',starts),('slices',slices),
                     ('witness',proofs),('ripple',list(controls.ripple(corners,starts))),('placement',list(controls.candidates(corners))),
                     ('resistors',list(debits.resistors(corners)))]:
        write(where/(stem+'-HOLD.csv'),rows)

def collect(dest,sources):
    proof=[]; starts=[]; corners=[]; slices=[]
    with (lzma.open(dest/EVENTS,'wt',newline='',preset=1) as e,
          lzma.open(dest/PARENTS,'wt',newline='',preset=1) as f):
        table=None
        for (group,s),base in zip(selections(),sources,strict=True):
            select(group)
            d=base/s.name
            rows=score.read(d/'out.csv')
            if table is None:
                table=csv.DictWriter(e,fieldnames=list(rows[0]),lineterminator='\n')
                table.writeheader()
            table.writerows(rows)
            summary,roll=assess.aggregate(group,s,rows)
            slices.extend(roll)
            corners.append(summary)
            prefix=(base/(f'{s.width}-{s.foil}-{s.timing}-{s.amplitude}-rms'))
            require((prefix/'test.cpp').is_file(),'absent generated source')
            proof.append(dict(sweep=s.name,**sim.seed(prefix,d/'0')))
            if group!='position':
                raw={k:(d/'0'/k).read_text()for k in FILES}
                f.write(json.dumps([s.name,raw],separators=(',',':'))+'\n')
                starts.append(dict(panel=group,name=s.name,**score.startup(d/'0')))
    written(dest,corners,starts,slices,proof)

def readback(dest):
    proof=[]; starts=[]; corners=[]; slices=[]
    with (lzma.open(HERE/EVENTS,'rt',newline='') as e,
          lzma.open(HERE/PARENTS,'rt',newline='') as f):
        grouped=groupby(csv.DictReader(e),key=lambda r:r['name'])
        for (group,s),(name,raw) in zip(selections(),grouped,strict=True):
            require(name==s.name,'branch order')
            select(group)
            summary,roll=assess.aggregate(group,s,raw)
            slices.extend(roll); corners.append(summary)
            prefix,d,_=sim.build(s,dest/group,False)
            proof.append(dict(sweep=name,**sim.seed(prefix,d)))
            if group!='position':
                k,archive=json.loads(next(f))
                require(k==name and tuple(archive)==FILES,'parent release order')
                require(archive['test.csv']==(d/'test.csv').read_text(),'input alteration')
                for path in FILES[1:]:
                    (d/path).write_text(archive[path])
                starts.append(dict(panel=group,name=s.name,**score.startup(d)))
        require(not f.read(),'extra parent records')
    written(dest,corners,starts,slices,proof)
    return corners,starts

def reconstruct(args):
    group,s,root=args
    select(group)
    base=root/str(os.getpid())/('exit' if group=='position' else 'full')
    sim.simulate(s,base)
    return base

def replay(dest,jobs):
    cases=[(group,s,dest/'simulation') for group,s in selections()]
    if jobs==1:
        collect(dest,map(reconstruct,cases))
    else:
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            collect(dest,pool.map(reconstruct,cases))
    for name,fn in SUPPORT.items():
        write(dest/(name+'-HOLD.csv'),list(fn()))

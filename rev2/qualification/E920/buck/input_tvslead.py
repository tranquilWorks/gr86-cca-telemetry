"""Route sensitivity for the secondary TVS. The package and vehicle are separate."""
from hashlib import sha256
import json
from math import dist
from pathlib import Path
import sys
import input_board as board
from input_check import sha
from inlet import HERE,write,require


REFERENCE='f2f08690b45dc6c98c9b0c0ea7343e271a301d5869c8cb60dd1bdfffa0ce4af6'
PROJECTION="d44090ac0e4877a31d6078650dec493389e3b1f27e9b8660dc00270e1377332d"


def signature(b):
    # Use the complete positive branch, every associated barrel and
    # the nearest ground return for each of those barrels and D105.
    group={k:[p for p in b[k]if p['n']=='REV_BLOCKED_12V']for k in ('p','t','v')}
    ground=next(p for p in b['p']if p['ref']=='D105'and p['num']=='2')
    g=[v for v in b['v']if v['n']=='GND']
    group['ground']=[ground,*[min(g,key=lambda v:(dist(v['xy'],p['xy']),v['xy']))
                      for p in [ground,*group['v']]]]
    dump=lambda x:json.dumps(x,sort_keys=True,separators=(',',':'))
    payload=dump({k:sorted(dump(p)for p in v)for k,v in group.items()})
    return sha256(payload.encode()).hexdigest()


def route(name,b):
    ground=next(p for p in b['p']if p['ref']=='D105'and p['num']=='2')
    g=sorted((dist(v['xy'],ground['xy']),v['xy'])for v in b['v']if v['n']=='GND')
    for stack,width in (('nominal',1.),('7628B',.90),('7628B',.80)):
        old=board.WIDTH
        try:
            board.WIDTH=width
            paths=board.path_graph(b,stack,width<1.,'REV_BLOCKED_12V','D101.1')
        finally:
            board.WIDTH=old
        d,l,track,barrel=paths['D105.1']
        yield dict(candidate=name,projection=signature(b),stack=stack,width=width,
              lead_mm=l,trace_nH=track,via_nH=barrel,image_nH=d,
              nearest_GND_mm=g[0][0],second_GND_mm=g[1][0])


def run(current,previous,dest):
    board.artwork.toolcheck()
    require(sha(HERE.parent/'controls/117/cad/GR86_Rev1.kicad_pcb')==REFERENCE,'archived geometry')
    prior=json.loads(previous.read_bytes())
    require(signature(prior)==PROJECTION,'former D105 layout')
    data=list(route('117 and 152',prior))
    data.extend(route('candidate',json.loads(current.read_bytes())))
    write(dest/'watch-tvslead-HOLD.csv',data)
    print('D101.1 to D105.1 nH proxy',data[2]['image_nH'],data[5]['image_nH'])


if __name__=='__main__':run(*map(Path,sys.argv[1:]))

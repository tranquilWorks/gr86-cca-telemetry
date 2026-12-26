"""16-port KEMET alternative using the same two-dimensional copper extraction."""
import argparse
from pathlib import Path
import json
import os
import sys
from hashlib import sha256

HERE=Path(__file__).resolve().parent
PROOF=HERE.parent/'ten-mesh'
sys.path.insert(0,str(PROOF))
import meshing as h

FINGER='74ca37d4febb81e9584c5853210e2f4968c6ea3e2ab37c91927af7b1b2831e31'
CHECK=h.check
BASE=h.groups
h.HERE=HERE
h.FINGER=FINGER
h.REMOTE=tuple(k for k in h.REMOTE if k!='C216')
sys.path.insert(0,str(HERE))


def authority(path):
    b=h.normalize(json.loads(path.read_bytes()))
    CHECK(h.identity(b)==FINGER and len(b['fp'])==512,'KEMET board identity')
    CHECK(sha256((h.E/'cad/GR86_Rev1.kicad_pcb').read_bytes()).hexdigest()==h.PRIMARY,
          'reference board')
    CHECK('C216' not in b['fp'] and len(h.LOCAL+h.REMOTE+h.SOCKET)==16,'remaining ports')
    for net,refs in (('3V3_SOURCE',h.LOCAL),('+3V3',h.REMOTE),('SD_3V3',h.SOCKET)):
        for r in refs:
            CHECK({p['num']:p['n'] for p in b['p'] if p['ref']==r}=={'1':net,'2':'GND'},
                  'connection '+r)
            x=b['fp'][r]
            if r=='C801':
                CHECK((x['part'],x['value'])==('RevB:E920_KEMET_0805','10u /10V X7R'),r)
            else:
                CHECK((x['part'],x['value'])==('RevB:E920_KEMET_J3','10u /25V X7R 5%'),r)
            CHECK(not x['dnp'],r)
    return b


def groups():
    template=BASE()
    net,source,nodes,*spec=template['load']
    CHECK(nodes.count('C216.1')==1 and 'C216.2' not in template['ground'][2],'basis')
    template['load']=(net,source,[name for name in nodes if name!='C216.1'],*spec)
    return template


h.authority=authority
h.groups=groups

if __name__=='__main__':
    if hasattr(os,'nice'):
        os.nice(max(0,5-os.nice(0)))
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('board',type=Path)
    p.add_argument('labels',nargs='+')
    args=p.parse_args()
    h.lane(args.board,args.labels)


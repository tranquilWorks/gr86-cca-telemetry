"""18-port KEMET alternative using the same two-dimensional copper extraction."""
import argparse
from pathlib import Path
import json
import os
import sys
from hashlib import sha256

import population as cfg
SHARED=Path(__file__).resolve().parent
HERE=Path(cfg.__file__).resolve().parent
if (SHARED.name, HERE.name)!=('b-mesh',cfg.BOARD) or SHARED.parent!=HERE.parent:
    raise ValueError("population path mismatch")
PROOF=HERE.parent/'ten-mesh'
sys.path.insert(0,str(PROOF))
import meshing as h

FINGER=cfg.FINGER
CHECK=h.check
BASE=h.groups
h.HERE=HERE
h.FINGER=FINGER
h.LOCAL+=('C185',)
EARLY=HERE.parent/'k-mesh'
sys.path.insert(0,str(EARLY))
sys.path.insert(0,str(SHARED))
sys.path.insert(0,str(HERE))


def authority(path):
    b=h.normalize(json.loads(path.read_bytes()))
    CHECK(h.identity(b)==FINGER and len(b['fp'])==514,'KEMET board identity')
    CHECK(sha256((h.E/'cad/GR86_Rev1.kicad_pcb').read_bytes()).hexdigest()==h.PRIMARY,
          'reference board')
    CHECK(len(h.LOCAL+h.REMOTE+h.SOCKET)==18,'electrodes')
    for net,refs in (('3V3_SOURCE',h.LOCAL),('+3V3',h.REMOTE),('SD_3V3',h.SOCKET)):
        for r in refs:
            CHECK({p['num']:p['n'] for p in b['p'] if p['ref']==r}=={'1':net,'2':'GND'},
                  'connection '+r)
            x=b['fp'][r]
            if r in ('C801','C216','C185'):
                required={'C185':cfg.LOCAL,'C801':cfg.REMOTE,'C216':cfg.LAST}[r]
                CHECK((x['part'],x['value'])==required,r)
            else:
                CHECK((x['part'],x['value'])==('RevB:E920_KEMET_J3','10u /25V X7R 5%'),r)
            CHECK(not x['dnp'],r)
    return b


def groups():
    template=BASE()
    for key in ('local','local40'):
        net,source,nodes,*spec=template[key]
        CHECK('C185.1' not in nodes,'electrode')
        template[key]=(net,source,nodes+['C185.1'],*spec)
    CHECK('C185.2' in template['ground'][2]and 'C216.2' in template['ground'][2],
          'low side')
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



def reuse(name):
    """Load one controller helper with this board's imports."""
    from importlib.util import spec_from_file_location,module_from_spec
    spec=spec_from_file_location('common_'+name,EARLY/(name+'.py'))
    module=module_from_spec(spec)
    sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    return module


# C185 is a separate local energy source during the shunt calculation.
import bleed
bleed.ADDED+=('C185',)

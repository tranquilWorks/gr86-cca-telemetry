"""Open one routed conductor at a time in independent copies of a board, retaining the native DRC for each fault."""
import argparse
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path


def run(board, geometry, out, kicad):
    nets=('5V_BST','5V_SYNC','5V_I_KMINUS')
    metal=json.loads(geometry.read_text())['metal']
    for net in nets:
        root=out/net
        root.mkdir(parents=True,exist_ok=True)
        items=[m for m in metal if m[0]==net and m[2]=='line']
        chosen=max(items,key=lambda m:math.dist(*m[4]))
        for f in board.parent.iterdir():
            if f.suffix in ('.kicad_pro','.kicad_dru','.kicad_sch') or f.name in ('fp-lib-table','sym-lib-table'):
                shutil.copyfile(f,root/f.name)
        for name in ('libraries','models'):
            if (board.parent/name).is_dir():shutil.copytree(board.parent/name,root/name,dirs_exist_ok=True)
        edit='''import sys,pcbnew as p
b=p.LoadBoard(sys.argv[1])
t,=[t for t in b.GetTracks() if t.m_Uuid.AsString()==sys.argv[3]]
b.Remove(t)
p.ZONE_FILLER(b).Fill(b.Zones())
p.SaveBoard(sys.argv[2],b)
'''
        subprocess.run([sys.executable,'-c',edit,str(board),str(root/board.name),chosen[-1]],check=True)
        subprocess.run([*kicad,'pcb','drc','--schematic-parity','--format','json','-o',str(root/'drc.json'),str(root/board.name)],check=True)
        d=json.loads((root/'drc.json').read_text())
        if d['schematic_parity'] or len(d['unconnected_items'])!=1 or any('['+net+']' not in i['description'] for i in d['unconnected_items'][0]['items']):
            raise ValueError((net,d['unconnected_items']))
        details=dict(net=net,removed_track_uuid=chosen[-1],track_endpoints_mm=chosen[4],width_mm=2*chosen[3],layer_index=chosen[1][0],expected_open_found=True)
        (root/'control.json').write_text(json.dumps(details,indent=2)+'\n')


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    for name in ('pcb','geometry','output'):a.add_argument(name,type=Path)
    a.add_argument('--kicad',nargs='+',default=['kicad-cli']);args=a.parse_args()
    run(args.pcb,args.geometry,args.output,args.kicad)

"""Export a routing trial with native clearances and a bounded, movable control region."""
import argparse
import json
import re
from pathlib import Path
import pcbnew as pcb

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('board',type=Path);p.add_argument('out',type=Path);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    b=pcb.LoadBoard(str(a.board));movable=set()
    for t in b.GetTracks():
        name=t.GetNetname();start=t.GetStart();end=t.GetEnd()
        x=(start.x+end.x)/2e6;y=(start.y+end.y)/2e6
        signal=name.startswith('5V_') or name in ('CORE_RAILS_GOOD','ESP_GPIO0','DISPLAY_TX','I2C_SCL','I2C_SDA','PORT_FAULT_N')
        protected=name in ('5V_LO','5V_HO','5V_SW','5V_LS_SENSE','5V_VIN_BLOCKED','5V_I_KPLUS','5V_I_KMINUS')
        move=signal and not protected and 37<x<74 and 15<y<61
        t.SetLocked(not move)
        if move:movable.add(t.m_Uuid.AsString())
    dst=a.out/'regional.dsn'
    if not pcb.ExportSpecctraDSN(b,str(dst)):raise RuntimeError('DSN export failed')
    s=dst.read_text()
    # The native .kicad_dru overrides the 0.20 mm netclass default with
    # 0.15 mm logic clearance. The protected/HV rules keep their higher values.
    s=s.replace('(clearance 200)','(clearance 150)')
    mask=[];layers=('F.Cu','B.Cu')
    for f in b.GetFootprints():
        for pd in f.Pads():
            if pd.GetAttribute()!=pcb.PAD_ATTRIB_SMD or not pd.GetNumber():continue
            side=layers[f.IsFlipped()];box=pd.GetBoundingBox()
            x,y,X,Y=[v/1000 for v in (box.GetLeft()-45000,-box.GetBottom()-45000,box.GetRight()+45000,-box.GetTop()+45000)]
            mask.append(f'    (via_keepout "OFF_{pd.m_Uuid.AsString()}" (rect {side} {x:.2f} {y:.2f} {X:.2f} {Y:.2f}))')
    pos=s.index('    (boundary');s=s[:pos]+'\n'.join(mask)+'\n'+s[pos:];dst.write_text(s)
    (a.out/'export.json').write_text(json.dumps(dict(movable_count=len(movable),movable_tracks_and_vias=sorted(movable),smd_via_keepouts=len(mask),dsn_fixed=s.count('(type fix)'),dsn_routable=s.count('(type route)')),indent=2)+'\n')
    print(len(movable),'movable items',len(mask),'SMD exclusions')

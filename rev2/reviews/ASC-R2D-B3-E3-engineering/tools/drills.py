import pcbnew as k,json
from pathlib import Path
from drill_artwork import check
b=k.LoadBoard('cad/GR86_Rev1.kicad_pcb')
r=check(b,Path('cam/factory'),'GR86_Rev1')
Path('evidence/drills.json').write_text(json.dumps(r,indent=2)+'\n')
print(r['counts'])

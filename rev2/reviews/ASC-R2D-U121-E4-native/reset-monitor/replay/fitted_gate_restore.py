"""Connect interrupted nets around the populated gate parts under the project's trace and via rules."""
import argparse,json,re
from pathlib import Path
from island_route import endpoints
from pad_route import solve

def plan(src,out,pitch,margin,capped=False):
    out.mkdir(exist_ok=True,parents=True);d=endpoints(json.loads((src/'geometry.json').read_text()))
    rules=(src/'cad/GR86_Rev1.kicad_dru').read_text()
    if capped:
        d['allow_capped_vias_on']={m[-1] for m in d['metal'] if m[2]=='pad'}
    signal=set(re.findall(r"A.NetName != '([^']+)'",next(s for s in rules.splitlines() if 'low current' not in s and 'CORE_RAILS_GOOD' in s)))
    for i,link in enumerate(d['links']):
        net=link[0]
        if net in ('GND','5V_HO','5V_LO','5V_LO_GATE','5V_SW') or link[1][5] is link[2][5]:continue
        small=net in signal;width=.2 if net in ('5V_CLK3V3','5V_VCC') else .16
        path=solve(d,link,pitch,width,margin,Path('work/island_kernel.so'),via_land=.5 if small else .6,via_hole=.2 if small else .3)
        if path:(out/f'{i:02}.json').write_text(json.dumps(dict(routed=[[net,path]])))
        print(net,len(path),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['src','out']:p.add_argument(n,type=Path)
    p.add_argument('--capped',action='store_true');p.add_argument('--pitch',type=float,default=.06);p.add_argument('--margin',type=float,default=8);plan(**vars(p.parse_args()))

"""Exercise both outer-copper processes and the old RNM pin spacing natively."""
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

if not __debug__ or sys.argv[1:] not in ([],['--write']):
    raise SystemExit('Run with assertions, optionally with --write.')
E=Path(__file__).resolve().parents[1]
BASE=E.with_name('E919')
pcb=Path('GR86_Rev1.kicad_pcb')
lib=Path('libraries/Rev1.pretty/TI_RNM0015A.kicad_mod')
source=(E/'cad'/pcb).read_text()
rules=(E/'cad'/pcb.with_suffix('.kicad_dru')).read_text()
old=(BASE/'cad'/pcb.with_suffix('.kicad_dru')).read_text()
bound='(rule "Protected automotive voltage clearance"'
stop='(rule "JLC 2oz component PTH annular ring"'
def high(s):return s[s.index(bound):s.index(stop)]
assert high(rules)==high(old)
assert high(rules).count('(min 0.25mm)')==high(rules).count('(min 0.6mm)')==1
assert '(rule "Outer track width"\n  (layer outer)\n  (constraint track_width (min 0.16mm)))' in rules
assert '(rule "Outer copper clearance"\n  (layer outer)\n  (constraint clearance (min 0.16mm)))' in rules
assert rules.count('0.16mm')==2
assert not any(name in rules for name in ('U1301','U1401'))
assert source.count('(size 1.85 1.85)')>=42
assert len(re.findall(r'\(size 1\.85 1\.85\)\s*\(drill 1\.02\)',source))==42
tracks=re.findall(r'\(segment\s.*?\(width ([\d.]+)\)\s+(?:\(locked yes\)\s+)?\(layer "([^"]+)"\)\s+\(net (\d+)\)',source,re.S)
assert len(tracks)==source.count('(segment\n')>4400
outer=[(float(w),n) for w,l,n in tracks if l in ('F.Cu','B.Cu')]
assert min(x for x,n in outer)==.160
def original(art):
    # Change exactly two lands plus four paste apertures. Preserve mask
    # definition, the connected tracks, and library-board concordance.
    fixed,n=re.subn(r'(\(at (?:0\.775|0\.4175[0-9]*|1\.132[0-9]*) -?)0\.51\)',r'\g<1>0.5)',art)
    assert n==6,n
    return fixed
with (BASE/'checks/header-growth-HOLD.csv').open() as f:
    before=list(csv.DictReader(f))
    assert [(r['od_mm'],int(r['clearance_pairs']),int(r['mask_bridges']),int(r['opens']))
            for r in before]==[('1.55',0,0,87),('1.64',32,0,87),('1.70',48,7,87)]
def check(ver,cli,root,model,limit):
    d=root/f'{ver}-{model}-{limit}'
    d.mkdir()
    shutil.copytree(E/'cad',d/'cad')
    p=d/'cad'/pcb
    if model=='original pitch':
        p.write_text(original(source))
        f=d/'cad'/lib
        f.write_text(original(f.read_text()))
    if limit==150:
        text=rules.replace('0.16mm','0.15mm')
        assert high(text)==high(old)
        p.with_suffix('.kicad_dru').write_text(text)
    key=hashlib.sha256(p.read_bytes()).hexdigest()
    report=d/'report.json'
    cmd=[cli,'pcb','drc','--severity-all','--schematic-parity','--all-track-errors',
         '--refill-zones','--format','json','-o',report,p]
    if ver=='9.0.9':
        # v9 lacks the CLI option. Independently fill every scratch copy.
        cmd.remove('--refill-zones')
        code="""import sys,pcbnew as k
b=k.LoadBoard(sys.argv[1])
k.ZONE_FILLER(b).Fill(b.Zones())
k.SaveBoard(sys.argv[1],b)
"""
        subprocess.run([os.environ['PY'],'-B','-c',code,p],cwd=d,check=True)
    subprocess.run(cmd,check=True,cwd=d,stdout=subprocess.PIPE)
    result=json.loads(report.read_bytes())
    problems=result['violations']
    assert result['unconnected_items']==result['schematic_parity']==[]
    pairs=set()
    for v in problems:
        detail=v['description']
        assert v['type']=='clearance' and '0.160' in detail and '0.150' in detail,v
        desc=[i['description'] for i in v['items']]
        assert all('U1401' in s for s in desc),desc
        pairs.add(tuple(sorted(int(re.search(r'[Pp]ad (\d+)',s)[1]) for s in desc)))
    expected={(9,10),(10,11)} if model=='original pitch' and limit==160 else set()
    assert pairs==expected and len(problems)==len(expected),problems[:3]
    print(ver,model,limit,'um',len(problems),'expected clearance reports',flush=True)
    return dict(engine=ver,variant=model,width_space_um=limit,outer_segments=len(outer),
                width_misses=sum(w<limit/1000 for w,n in outer),clearance_misses=len(problems),
                pins=' '.join(f'{x}-{y}' for x,y in sorted(pairs)),other_reports=0,opens=0,parity=0,
                input_board_sha256=key,status='HOLD')
def main():
    rows=[]
    with tempfile.TemporaryDirectory(prefix='e920-process-') as work:
        root=Path(work)
        for ver in ('9.0.9','10.0.6'):
            cli=os.environ['K'+ver.split('.')[0]]
            assert subprocess.check_output([cli,'version'],text=True).strip()==ver
            for kind in ('issued','original pitch'):
                for limit in (150,160):rows.append(check(ver,cli,root,kind,limit))
    buf=io.StringIO()
    csvout=csv.DictWriter(buf,fieldnames=rows[0],lineterminator='\n')
    csvout.writeheader()
    csvout.writerows(rows)
    path=E/'checks/outer-HOLD.csv'
    if sys.argv[1:]:path.write_text(buf.getvalue())
    assert path.read_text()==buf.getvalue()
if __name__=='__main__':main()

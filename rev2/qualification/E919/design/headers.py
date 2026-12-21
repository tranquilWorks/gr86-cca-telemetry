"""Native header growth experiment. All variants stay outside the project."""
from collections import Counter
from pathlib import Path
import csv
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

E=Path(__file__).resolve().parents[1]
if not __debug__ or sys.argv[1:] not in ([],['--write']):
    raise SystemExit('Run with assertions. Use --write only to regenerate evidence.')

def record(name,rows):
    text=io.StringIO()
    w=csv.DictWriter(text,fieldnames=rows[0],lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    out=E/'checks'/name
    if sys.argv[1:]:out.write_text(text.getvalue())
    assert out.read_text()==text.getvalue(),name

def run(folder):
    cli=os.environ.get('K10','kicad-cli')
    assert subprocess.check_output([cli,'version'],text=True).strip()=='10.0.6'
    project=folder/'cad'
    shutil.copytree(E/'cad',project)
    file=project/'GR86_Rev1.kicad_pcb'
    source=file.read_text()
    base=json.loads((E/'checks/drc10.json').read_text())
    def gaps(report):
        return Counter(re.search(r'\[([^]]+)\]',v['items'][0]['description'])[1] for v in report['unconnected_items'])
    totals=[]
    findings=[]
    for od in ('1.55','1.64','1.70'):
        text,n=re.subn(r'\(size 1\.55 1\.55\)(?=\s*\(drill 1\.02\))',
                      f'(size {od} {od})',source)
        assert n==42
        file.write_text(text)
        dest=folder/'study.json'
        subprocess.run([cli,'pcb','drc','--severity-all','--schematic-parity','--all-track-errors',
                        '--refill-zones','--format','json','-o',dest,file],check=True,stdout=subprocess.PIPE)
        report=json.loads(dest.read_bytes())
        assert not report['schematic_parity'] and gaps(report)==gaps(base)
        issues=report['violations']
        counts=Counter(v['type']for v in issues)
        assert set(counts)<={'clearance','solder_mask_bridge','lib_footprint_mismatch'},counts
        pins,tracks,rules=set(),set(),Counter()
        for v in issues:
            desc=v['description']
            if v['type']=='clearance':
                pin,=[i for i in v['items']if i['description'].startswith('PTH pad')]
                track,=[i for i in v['items']if i['description'].startswith('Track')]
                pins.add(pin['uuid'])
                tracks.add(track['uuid'])
                rule,=[key for key in ('Logic','Protected','Raw') if key in desc]
                rules[rule]+=1
                required=dict(Logic='0.150',Protected='0.250',Raw='0.600')[rule]
                assert required in desc,desc
            findings.append(dict(od_mm=od,kind=v['type'],detail=desc,
                objects=' | '.join(sorted(i['description']+' '+i['uuid']for i in v['items']))))
        observed=(counts['clearance'],len(tracks),len(pins),rules['Logic'],rules['Protected'],rules['Raw'],
                  counts['solder_mask_bridge'],counts['lib_footprint_mismatch'])
        print(od,observed)
        expected={'1.55':(0,0,0,0,0,0,0,0),'1.64':(32,29,18,20,9,3,0,7),'1.70':(48,40,20,31,10,7,7,7)}
        assert observed==expected[od],observed
        totals.append(dict(od_mm=od,drill_mm='1.02',pads=n,clearance_pairs=observed[0],tracks=len(tracks),
            pins=len(pins),logic_0150=rules['Logic'],protected_0250=rules['Protected'],raw_0600=rules['Raw'],
            mask_bridges=observed[6],scratch_library_changes=observed[7],opens=sum(gaps(report).values()),status='HOLD'))
    record('header-growth-HOLD.csv',totals)
    record('header-details-HOLD.csv',sorted(findings,key=lambda r:tuple(r.values())))

with tempfile.TemporaryDirectory(prefix='header-study-') as d:
    assert not Path(d).resolve().is_relative_to(E.parents[2])
    run(Path(d))

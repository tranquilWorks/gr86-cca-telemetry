"""Exercise every inherited disabled DRC in an isolated, stricter project."""
import json,os,sys,subprocess,tempfile,shutil
from pathlib import Path
E=Path(__file__).resolve().parents[1]
def run():
    with tempfile.TemporaryDirectory() as t:
        d=Path(t)
        shutil.copytree(E/'cad',d/'cad')
        path=d/'cad/GR86_Rev1.kicad_pro'
        a=json.loads(path.read_text())
        rules=a['board']['design_settings']
        assert not a['erc']['erc_exclusions'] and not rules['drc_exclusions']
        severity=rules['rule_severities']
        names=sorted(k for k,v in severity.items() if v=='ignore')
        assert names==['footprint_filters_mismatch','footprint_type_mismatch','missing_courtyard','npth_inside_courtyard']
        for k in names:severity[k]='error'
        path.write_text(json.dumps(a,indent=2)+'\n')
        subprocess.run([os.environ['K10'],'pcb','drc','--severity-all','--schematic-parity',
            '--refill-zones','--all-track-errors','--format','json','-o','drc.json','cad/GR86_Rev1.kicad_pcb'],
            cwd=d,check=True)
        report=json.loads((d/'drc.json').read_text())
        assert not report['unconnected_items']
        raw=report['violations']+report['schematic_parity']
        rows=[dict(kind=x['type'],detail=x['description'],items=[i['description'] for i in x['items']]) for x in raw]
        rows.sort(key=lambda x:(x['kind'],x['detail'],x['items']))
        return dict(exercised=names,reported=rows)
if __name__=='__main__':
    if not __debug__ or sys.argv[1:] not in ([],['--write']):raise SystemExit('enable assertions')
    data=run()
    assert not data["reported"],data["reported"][:5]
    s=json.dumps(data,indent=2,ensure_ascii=False)+'\n'
    p=E/'checks/expanded-HOLD.json'
    if sys.argv[1:]:p.write_text(s)
    assert s==p.read_text()
    print(len(data['reported']),'reports with all four ignored categories promoted to errors')

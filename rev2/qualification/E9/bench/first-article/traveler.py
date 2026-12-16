"""Open a new traveler or bind raw hashes to an immutable review copy."""
import argparse,json,re,csv
from pathlib import Path
from inspect_run import digest,required,check,population
here=Path(__file__).resolve().parent
p=argparse.ArgumentParser()
p.add_argument('directory',type=Path)
p.add_argument('--start',nargs=3,metavar=('LOT','SERIAL','RUN_ID'))
p.add_argument('--retest-of')
p.add_argument('--owner',nargs='*',default=['U401'])
args=p.parse_args()
d=args.directory
if args.start:
    lot,serial,run=args.start
    check(all(x.strip() for x in args.start) and args.retest_of!=run,'new lot, serial and unique run required')
    check(re.fullmatch('[A-Za-z0-9_-]+',run) and d.name==run,'directory name must match run ID')
    prior=None
    if args.retest_of:
        check(re.fullmatch('[A-Za-z0-9_-]+',args.retest_of),'parent ID')
        old=d.parent/args.retest_of/'run.json'
        prior=digest(old)
        parent=json.loads(old.read_text())
        check((parent['lot'],parent['serial'],parent['run_id'])==(lot,serial,args.retest_of),'parent identity')
    doc=json.loads((here/'run-template.json').read_text())
    doc.update(lot=lot,serial=serial,run_id=run,parent_run=args.retest_of)
    doc.update(parent_sha256=prior,owner_refs=' '.join(sorted(args.owner)))
    split=population(doc)
    d.mkdir()
    with (here/'record.csv').open() as f:rows=list(csv.DictReader(f))
    for r in rows:
        r.update(split,lot=lot,serial=serial,run_id=run,parent_run=args.retest_of or '',parent_sha256=prior or '',
                 board_sha=doc['board_sha'],logger_sha=doc['logger_sha'],display_sha=doc['display_sha'])
        if r['test_id']=='A09':r['result']='PENDING'
    with (d/'record.csv').open('x',newline='') as f:
        w=csv.DictWriter(f,list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (d/'draft.json').write_text(json.dumps(doc,indent=2)+'\n')
    print('BLOCKED. Record per-unit evidence in draft.json.')
else:
    doc=json.loads((d/'draft.json').read_text())
    check(doc['run_id']==d.name,'directory name must match run ID')
    for key in required:
        obj=doc['artifacts'][key]
        path=(d/obj['file']).resolve()
        check(path.is_relative_to(d.resolve()) and path.is_file() and path.stat().st_size,key)
        actual=digest(path)
        check(not obj['sha256'] or actual==obj['sha256'],key+' changed')
        obj['sha256']=actual
    with (d/'run.json').open('x') as f:json.dump(doc,f,indent=2)
    print('Evidence hashes recorded. Run inspect_run.py and retain for independent review.')

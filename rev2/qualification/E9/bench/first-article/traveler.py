"""Open a new traveler or bind raw hashes to an immutable review copy."""
import argparse,json,shutil
from pathlib import Path
from inspect_run import digest,required,check
here=Path(__file__).resolve().parent
p=argparse.ArgumentParser()
p.add_argument('directory',type=Path)
p.add_argument('--start',nargs=3,metavar=('LOT','SERIAL','RUN_ID'))
p.add_argument('--retest-of')
args=p.parse_args()
d=args.directory
if args.start:
    lot,serial,run=args.start
    check(all(x.strip() for x in args.start) and args.retest_of!=run,'new lot, serial and unique run required')
    d.mkdir()
    doc=json.loads((here/'run-template.json').read_text())
    doc.update(lot=lot,serial=serial,run_id=run,parent_run=args.retest_of)
    shutil.copy(here/'record.csv',d/'record.csv')
    (d/'draft.json').write_text(json.dumps(doc,indent=2)+'\n')
    print('BLOCKED. Record per-unit evidence in draft.json.')
else:
    doc=json.loads((d/'draft.json').read_text())
    for key in required:
        obj=doc['artifacts'][key]
        path=(d/obj['file']).resolve()
        check(path.is_relative_to(d.resolve()) and path.is_file() and path.stat().st_size,key)
        actual=digest(path)
        check(not obj['sha256'] or actual==obj['sha256'],key+' changed')
        obj['sha256']=actual
    with (d/'run.json').open('x') as f:json.dump(doc,f,indent=2)
    print('Evidence hashes recorded. Run inspect_run.py and retain for independent review.')

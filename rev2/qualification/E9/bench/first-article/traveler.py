"""Open a new traveler or bind raw hashes to an immutable review copy."""
import argparse,json,re,csv
from pathlib import Path
from inspect_run import loads,digest,required,check,population,partial,ancestry,artifact_paths
here=Path(__file__).resolve().parent
p=argparse.ArgumentParser(description='Start a new E9.11 traveler or seal its original evidence. Keep A09 separate.',
    epilog='Before a full seal use dispositions.py for I06 and then I07. Use --partial to preserve a stop.')
p.add_argument('directory',type=Path)
p.add_argument('--start',nargs=3,metavar=('LOT','SERIAL','RUN_ID'))
p.add_argument('--retest-of',help='direct sealed parent run ID in the same directory')
p.add_argument('--partial',nargs=2,metavar=('FAIL_OR_BLOCKED','STEP'))
p.add_argument('--reason')
p.add_argument('--owner',nargs='*',default=['U401'])
args=p.parse_args()
d=args.directory
if args.start:
    check(not args.partial and not args.reason,'use --partial only to seal an open run')
    lot,serial,run=args.start
    check(all(x.strip() for x in args.start) and args.retest_of!=run,'new lot, serial and unique run required')
    check(re.fullmatch('[A-Za-z0-9_-]+',run) and d.name==run,'directory name must match run ID')
    prior=None
    if args.retest_of:
        check(re.fullmatch('[A-Za-z0-9_-]+',args.retest_of),'parent ID')
        old=d.parent/args.retest_of/'run.json'
        check(not old.parent.is_symlink() and not old.is_symlink(),'parent location')
        prior=digest(old)
        parent=loads(old.read_text())
        check((parent['lot'],parent['serial'],parent['run_id'])==(lot,serial,args.retest_of),'parent identity')
        if 'partial' in parent:check(parent['completion']==partial(old.parent,parent),'partial parent')
    doc=loads((here/'run-template.json').read_text())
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
    doc=loads((d/'draft.json').read_text())
    check(doc['run_id']==d.name,'directory name must match run ID')
    if args.partial:
        check(args.reason and args.reason.strip(),'reason required')
        doc.update(partial=args.partial[0],stop_step=args.partial[1],reason=args.reason)
        doc['artifacts']={k:v for k,v in doc['artifacts'].items() if v['file'] or v['sha256']}
    else:check(not args.reason and 'partial' not in doc,'invalid seal')
    for key in (doc['artifacts'] if args.partial else required):
        obj=doc['artifacts'][key]
        path=(d/obj['file']).resolve()
        check(path.is_relative_to(d.resolve()) and path.is_file() and path.stat().st_size,key)
        actual=digest(path)
        check(not obj['sha256'] or actual==obj['sha256'],key+' changed')
        obj['sha256']=actual
    if args.partial:
        for k in ('board_sha','display_sha','logger_sha'):
            check(doc[k]==loads((here/'run-template.json').read_text())[k],'partial design')
        doc['completion']=partial(d,doc)
        with (here/'record.csv').open() as f:ancestry(d,doc,list(csv.DictReader(f)))
        print('Sealed partial',doc['partial'],doc['completion'])
    else:
        paths=artifact_paths(d,doc)
        with (here/'record.csv').open() as f:ancestry(d,doc,list(csv.DictReader(f)))
        from box_capture import read_csv
        from box_runs import public
        public(loads(paths['display_runs'].read_bytes()),paths,lambda k:read_csv(paths[k]),doc)
    with (d/'run.json').open('x') as f:json.dump(doc,f,indent=2)
    print('Evidence hashes recorded. Run inspect_run.py and retain for independent disposition.')

"""Bind qualification and independent review to the actual evidence, in order.

The approval files are produced under separate quality custody. This tool
only computes/verifies the evidence digests. It cannot sign or release a unit.
"""
import argparse
import hashlib
import json
from pathlib import Path

from inspect_run import check, digest, loads, records
from utc_time import observed as instant, end

MEASUREMENTS=('I01','I02','I03','I04','I05',*(f'A{i:02d}' for i in range(1,9)))
DECISIONS={'I06':'qualification','I07':'reviewer'}
ORDER=(*MEASUREMENTS,*DECISIONS,'A09')


def name(person):
    value=' '.join(person.split()).casefold()
    check(value and not value.startswith('<') and value not in ('pending','unknown','n/a'),
          'independent identity')
    return value


def hashed(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':'),
                                     allow_nan=False,ensure_ascii=True).encode()).hexdigest()


def included(step):
    # Do not hash record.csv into itself. Hash its exact ordered row values
    # through the stage under review. I07 includes the entire I06 attachment.
    return {'record.csv',*list(DECISIONS.values())[list(DECISIONS).index(step):]}


def evidence(meta,rows,step):
    scope={k:v for k,v in meta.items() if k not in
           ('artifacts','partial','reason','stop_step','completion')}
    files={k:v for k,v in meta['artifacts'].items() if k not in included(step)}
    index={r['test_id']:r for r in rows}
    check(set(index)==set(ORDER) and len(index)==len(rows),'review traveler steps')
    return hashed(dict(contract='GR86-review-1',step=step,scope=scope,files=files,
                       traveler=[index[k] for k in ORDER[:ORDER.index(step)+1]]))


def check_review(meta,rows,paths,row):
    step=row['test_id']
    key=DECISIONS[step]
    actor=meta['qualification_lead' if step=='I06' else 'reviewer_id']
    check(row['reviewer']==row['recorder']==actor and name(actor)!=name(meta['operator']),
          'independent '+step+' identity')
    check(all(name(actor)!=name(r['recorder']) for r in rows
              if r['test_id'] in MEASUREMENTS and r['result'] in ('PASS','FAIL')),
          step+' recorded measurements')
    if step=='I07':
        check(name(actor)!=name(meta['qualification_lead']), 'I06 and I07 independence')
    check(row['sign_date']==row['captured_utc'][:10] and row['sign_date']>=meta['utc_date'],
          step+' signature date')
    if row['result']=='FAIL':
        from acquisitions import typed_capture
        typed_capture(paths[key],step,meta['artifacts'][key],meta,row)
    obj=loads(paths[key].read_bytes())
    check(obj['run_id']==meta['run_id'] and obj['unit']==meta['unit'] and
          obj['recorder']==actor and obj['captured_utc']==row['captured_utc'] and
          obj['acquisition_id']==row['acquisition_id']==meta['artifacts'][key]['acquisition_id'],
          step+' review receipt')
    check(obj['evidence_sha256']==evidence(meta,rows,step),step+' stale evidence digest')


def measurement(row,meta):
    # Reusing a receipt is allowed only for applicable, unchanged measurements.
    # A run-wide boot field is not a measurement of an unrelated step.
    keys=('test_id','acquisition_id','result','measured','uncertainty','scope','deviations',
          'evidence','recorder','captured_utc')
    links={k:[meta['artifacts'][k]['sha256'],meta['artifacts'][k].get('acquisition_id')]
           for k in row['evidence'].split()}
    return hashed([dict((k,row[k]) for k in keys),links])


def acquired(step,paths,after,receipt):
    if step=='I05':
        data=loads(paths['station'].read_bytes())
        start,stop=data['started_utc'],data['finished_utc']
    elif step=='A07':
        data=loads(paths['phase'].read_bytes())
        start,stop=data['begin']['started_utc'],data['finish']['finished_utc']
    else:
        return
    check((after is None or instant(start)>=after) and instant(start)<=instant(stop) and end(stop)<=receipt,
          step+' acquisition outside receipt sequence')


def chronology(generations):
    """Oldest first. Carry retained work separately from newly performed work."""
    seen=set()
    available={}
    prior_end=None
    for meta,rows,paths in reversed(generations):
        index={r['test_id']:r for r in rows}
        receipt_end=prior_end
        next_available={}
        failed=False
        for step in ORDER[:-1]:
            r=index[step]
            if r['result'] not in ('PASS','FAIL'):
                if step in DECISIONS:
                    check(not any(r[k].strip() for k in ('sign_date','reviewer','acquisition_id','captured_utc')),
                          'unperformed review credit')
                continue
            uid=r['acquisition_id']
            stamp=instant(r['captured_utc'])
            if step in DECISIONS:
                check(uid not in seen,step+' reused review')
                check(receipt_end is not None and stamp>=receipt_end,
                      step+' precedes or overlaps current evidence')
                if r['result']=='PASS':
                    check(not failed and all(index[k]['result']=='PASS' for k in ORDER[:ORDER.index(step)]),
                          step+' disposition after failed or unperformed work')
                    check_review(meta,rows,paths,r)
                elif 'partial' not in meta:
                    check_review(meta,rows,paths,r)
            else:
                material=measurement(r,meta)
                if r['result']=='PASS':
                    next_available[uid]=material
                if uid in seen:
                    check(available.get(uid)==material and r['result']=='PASS',
                          'changed or replayed acquisition '+step)
                    continue
                if step=='A06' and r['result']=='PASS':
                    check(meta['artifacts']['presentation']['acquisition_id'] not in seen,
                          'A06 reused observer receipt')
                # A pre-existing lot authorization may precede an incomplete
                # unit's first observation. New unit work always follows it.
                if receipt_end is not None and step!='I01':
                    check(stamp>=receipt_end,'acquisition order or overlap '+step)
                if r['result']=='PASS':
                    acquired(step,paths,receipt_end,stamp)
            failed|=r['result']=='FAIL'
            limit=end(r['captured_utc'])
            receipt_end=max(limit,receipt_end) if receipt_end else limit
            seen.add(uid)
        seen.update(a['acquisition_id'] for a in meta['artifacts'].values() if a.get('acquisition_id'))
        available=next_available
        prior_end=receipt_end


def routine_digest(meta):
    header={k:v for k,v in meta.items() if k!='files'}
    return hashed(dict(contract='GR86-routine-review-1',unit=header,
                       files={k:v for k,v in meta['files'].items() if k!='I07'}))


def draft_digest(folder,step):
    """Use actual files, without relying on an operator-entered hash."""
    check(not (folder/'run.json').exists(),'sealed traveler')
    if step=='routine':
        check(not (folder/'unit.json').exists() and not folder.is_symlink(),'sealed or linked serial')
        from routine import artifacts
        meta=loads((folder/'unit-draft.json').read_bytes())
        check(meta['serial']==folder.name,'routine review serial')
        check(all((folder/k).is_file() and not (folder/k).is_symlink() for k in artifacts-{'I07'}),
              'routine review inputs')
        meta['files']={k:digest(folder/k) for k in artifacts-{'I07'}}
        return routine_digest(meta)
    from inspect_run import required,artifact_paths
    meta=loads((folder/'draft.json').read_bytes())
    check(meta['run_id']==folder.name,'review run')
    with (folder/'record.csv').open() as stream:
        rows=list(records(stream))
    for k in set(required)-included(step):
        obj=meta['artifacts'][k]
        path=folder/obj['file']
        check(path.resolve().is_relative_to(folder.resolve()) and path.is_file(), 'missing input '+k)
        obj['sha256']=digest(path)
    subset={k:v for k,v in meta['artifacts'].items() if k not in included(step)}
    artifact_paths(folder,dict(meta,artifacts=subset),True)
    return evidence(meta,rows,step)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description='Read-only SHA-256 of current inputs for independent review')
    parser.add_argument('folder',type=Path)
    parser.add_argument('step',choices=['I06','I07','routine'])
    args=parser.parse_args()
    print(draft_digest(args.folder,args.step))

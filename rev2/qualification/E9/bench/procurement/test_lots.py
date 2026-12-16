"""Use synthetic paperwork in a disposable directory."""
from lots import lots,returns,here,datetime,write,read,Path,hashlib,second_receipt,reviewed_returns
import tempfile,contextlib,io,subprocess,sys,shutil
from quote import physical,requests,selection,audit
with tempfile.TemporaryDirectory() as d:
    root=Path(d)
    now=datetime.date.today()
    a=now+datetime.timedelta(days=30)
    b=second_receipt(a)
    for start,end in [('2026-08-31','2027-02-28'),('2027-08-31','2028-02-29'),
                      ('2028-02-29','2028-08-29'),('2026-12-16','2027-06-16')]:
        assert second_receipt(datetime.date.fromisoformat(start)).isoformat()==end
    files=[]
    approved=root/'suppliers.csv'
    approved.write_text('supplier_id,approved_issuer,public_key\nSIM,SIM,pub\nSIM,Test Vendor,pub\n')
    def openssl(*cmd):subprocess.run(['openssl',*cmd],cwd=root,check=True,capture_output=True)
    openssl('genpkey','-algorithm','Ed25519','-out','key')
    openssl('pkey','-in','key','-pubout','-out','pub')
    def sign(path):openssl('pkeyutl','-sign','-inkey','key','-rawin','-in',path,'-out',str(path)+'.sig')
    for label,n,month in lots:
        docs=root/(label+'.txt')
        docs.write_text('synthetic file only '+label)
        sign(docs)
        rows=read(here.parent.parent/'checks/46c'/f'lot-{label}.csv')
        for r in rows:
            r.update(supplier_id='SIM',confirmed_qty=r['required'],issuer='SIM',quote_id='Q',quote_date=now.isoformat(),valid_through=b.isoformat(),
                lifecycle='active',allocated=r['required'],moq=1,loss=0,buy=r['required'],unit_usd=1,
                lead_days=1,approved_route=physical(r['refs'],{'U401'}),allocation_id=label,excess_owner='SIM',service_scope='test',
                reserve_through=b.isoformat(),shelf_life=b.isoformat(),excess_qty=0,signed_source_file=docs.name,
                signed_source_sha256=hashlib.sha256(docs.read_bytes()).hexdigest().upper())
        files.append(root/f'{label}.csv')
        write(files[-1],rows)
    calendar_file=root/'purchase-calendar.csv'
    cost_file=root/'inputs.csv'
    from cost import columns,compare
    write(cost_file,[dict(dict.fromkeys(columns,1),schedule=label,good_units=n,evidence='synthetic')
                     for label,n,_ in lots])
    def seal(**change):
        # Rebind synthetic paperwork after deliberate edits so field tests
        # still exercise all internal checks past the outer calendar guard.
        plan=dict(approved_by='SIM',date_A=str(a),date_B=str(b))
        for key,path in zip(('A','B','pool','cost'),[*files,cost_file],strict=True):
            plan[key+'_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
        plan.update(change)
        write(calendar_file,[plan])

    def exercise(ok, *, dates=None, bind=True, reason=None, cost=False):
        if bind:seal()
        if dates is None:dates=(a,b,a)
        with contextlib.redirect_stdout(io.StringIO()):
            try:
                if cost:
                    cash,basis=reviewed_returns(files,dates,cost_file,approved)
                    assert len(compare(cash,basis))==3
                else:returns(files,dates,approved)
            except ValueError as e:
                if ok:raise
                if reason:assert reason in str(e),e
            else:assert ok

    exercise(False,bind=False,reason='missing controlled')
    seal(approved_by='')
    exercise(False,bind=False,reason='one approved')
    exercise(True)
    exercise(True,cost=True)
    # Caller dates cannot move an otherwise valid calendar, even in lockstep.
    day=datetime.timedelta(days=1)
    shifted=a+day
    for moved in [(a,shifted,a),(shifted,second_receipt(shifted),shifted),(a,b-day,a),(a,b,b)]:
        for cost in (False,True):exercise(False,dates=moved,reason='schedule dates',cost=cost)
    # Even a fully rebound schedule claiming month 6 cannot use B=A+1.
    original=[read(f) for f in files]
    for f,data in zip(files,original):
        write(f,[dict(r,reserve_through=str(shifted),shelf_life=str(shifted)) for r in data])
    for cost in (False,True):
        exercise(False,reason='expiry',cost=cost)
        seal(date_B=str(shifted))
        exercise(False,dates=(a,shifted,a),bind=False,reason='schedule dates',cost=cost)
    for f,data in zip(files,original):write(f,data)
    # The boundary itself passes. One day short fails independently in B and pool.
    for idx in (1,2):
        data=original[idx]
        for key,reason in [('reserve_through','expiry'),('shelf_life','shelf life')]:
            write(files[idx],[dict(data[0],**{key:str(b-day)})]+data[1:])
            exercise(False,reason=reason)
            write(files[idx],data)
    # No substitution of inputs under an earlier calendar review.
    for f,key in zip([*files,cost_file],['A','B','pool','cost']):
        seal()
        raw=f.read_bytes()
        f.write_bytes(raw+b'\n')
        exercise(False,bind=False,cost=True,reason='calendar evidence mismatch for '+key)
        f.write_bytes(raw)
    exercise(True)
    print('PASS calendar month boundaries, date substitution, A+1 coverage, B and pool expiry, reviewed cost and return hashes')
    # Exercise both production entry points in a disposable purchasing copy.
    # Give it a temporary registry and no write path to real customer inputs.
    app=root/'qualification/E9/bench/procurement'
    app.mkdir(parents=True)
    for name in ('quote.py','cost.py','lots.py','uncoded.csv','assembler.csv'):
        shutil.copyfile(here/name,app/name)
    for name in ('signature.py','strict_records.py'):
        shutil.copyfile(here.parent/name,app.parent/name)
    for name in ('suppliers.csv','pub'):
        shutil.copyfile(root/name,app/name)
    for name in ('assembly','parts.json','../procurement.py'):
        (app.parents[1]/name).symlink_to(here.parents[1]/name,target_is_directory=name=='assembly')
    def command(name,receipt,ok,why):
        shutil.copyfile(calendar_file,app/calendar_file.name)
        args=[sys.executable,name,str(a),str(receipt),*files]
        if name=='cost.py':args.append(cost_file)
        p=subprocess.run(args,cwd=app,text=True,capture_output=True)
        assert (p.returncode==0)==ok and why in (p.stdout if ok else p.stderr),(p.stdout,p.stderr)
    for name in ('lots.py','cost.py'):
        command(name,shifted,False,'schedule dates')
    command('cost.py',b,False,'HOLD budget')
    for f,data in zip(files,original):write(f,[dict(r,unit_usd='0.01') for r in data])
    seal()
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
    import challenge98
    challenge98.sourcing(approved,files,seal,a,b,app,cost_file, baseline=False)
    command('lots.py',b,True,'Reviewed receipt dates')
    command('cost.py',b,True,'Independent review and funding required')
    for f,data in zip(files,original):write(f,data)
    seal()
    print('PASS lots.py and cost.py CLIs on signed synthetic returns including calendar and budget holds')
    for change in [dict(signed_source_sha256='x'*64),dict(signed_source_sha256='0'*64),
                   dict(signed_source_file='missing'),dict(signed_source_file='../outside'),
                   dict(signed_source_file='pool.csv'),dict(schedule='A'),dict(need_month=6)]:
        write(files[-1],[dict(rows[0],**change)]+rows[1:])
        exercise(False)
    write(files[-1],rows)
    one,two,pool=map(read,files)
    for supplier,identifier in [('SIM','A'),('sim','A '),('SIM',' A'),('sim','a'),('Test Vendor','A'),('unlisted','C'),('SIM','A\t')]:
        write(files[1],[dict(r,issuer=supplier,allocation_id=identifier) for r in two])
        exercise(False)
    write(files[1],two)
    write(files[2],[dict(pool[0],allocation_id='B')]+pool[1:])
    exercise(False)
    write(files[2],pool)
    write(files[1],[dict(two[0],signed_source_file=one[0]['signed_source_file'],
                         signed_source_sha256=one[0]['signed_source_sha256'].lower())]+two[1:])
    exercise(False)
    write(files[1],two)
    extra=root/'extra.txt'
    extra.write_text('Distinct line in A')
    sign(extra)
    write(files[0],[dict(one[0],allocation_id='STANDALONE',signed_source_file=extra.name,
          signed_source_sha256=hashlib.sha256(extra.read_bytes()).hexdigest())]+one[1:])
    exercise(True)
    for alias in ('SIM',' test  VENDOR ','ＳＩＭ'):
        write(files[2],[dict(pool[0],issuer=alias,allocation_id='a',signed_source_file=one[1]['signed_source_file'],
            signed_source_sha256=one[1]['signed_source_sha256'].lower())]+pool[1:])
        exercise(False)
    write(files[2],pool)
    for changed in ([dict(r,approved_route='owner' if r['refs']!='LOT' else 'service') for r in one],
                    [dict(one[0],valid_through='2000-01-01')]+one[1:],
                    [dict(one[0],approved_route='owner')]+one[1:]):
        write(files[0],changed)
        exercise(False)
    write(files[0],one)
    print('PASS alias and cross-material pool reuse rejected, owner-all, unauthorized route and expiry rejected')
    # The signed allocation explicitly splits the first material, 25 + 25.
    first=dict(one[0],split_id='S1',confirmed_qty=2*int(one[0]['allocated']))
    write(files[0],[first]+one[1:])
    write(files[1],[dict(first,schedule='B',need_month='6')]+two[1:])
    exercise(True)
    for delta in ({'confirmed_qty':1},{'split_id':''},{'split_id':'S2'},{'allocated':1},{'allocation_id':'a'}):
        write(files[1],[dict(first,schedule='B',need_month='6',**delta)]+two[1:])
        exercise(False)
    write(files[0],one)
    write(files[1],two)
    exercise(True)
    from quote import approvals
    import json
    proof=dict(ref='R122',failure='A.txt',approval='B.txt',approved_by='test',
        failure_sha256=one[0]['signed_source_sha256'].lower(),approval_sha256=two[0]['signed_source_sha256'].lower())
    record=root/'exceptions.json'
    record.write_text(json.dumps({'R122':proof}))
    assert approvals(record,{'R122'})=={'R122':proof}
    record.write_text(json.dumps({'R122':dict(proof,approval_sha256='a'*64)}))
    try:approvals(record,{'R122'})
    except ValueError as e:assert 'evidence mismatch' in str(e)
    else:raise AssertionError('damaged exception accepted')
    (root/'pool.txt.sig').write_bytes(b'bad')
    exercise(False)
    sign(docs)
    docs.write_text('modified')
    exercise(False)
print('PASS signed-source document binding on 507 synthetic rows including originals, aliases, allocation reuse, pool exclusion and reconciled splits')

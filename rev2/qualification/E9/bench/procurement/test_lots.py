"""Use synthetic paperwork in a disposable directory."""
from lots import lots,returns,here,datetime,write,read,Path,hashlib
import tempfile,contextlib,io,subprocess
from quote import physical,requests,selection,audit
with tempfile.TemporaryDirectory() as d:
    root=Path(d)
    now=datetime.date.today()
    a,b=[now+datetime.timedelta(days=n) for n in (30,210)]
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
    def exercise(ok):
        with contextlib.redirect_stdout(io.StringIO()):
            try:returns(files,(a,b,a),approved)
            except ValueError:
                if ok:raise
            else:assert ok
    exercise(True)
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

"""Use synthetic paperwork in a disposable directory."""
from lots import lots,returns,here,datetime,write,read,Path,hashlib
import tempfile,contextlib,io
with tempfile.TemporaryDirectory() as d:
    root=Path(d)
    now=datetime.date.today()
    a,b=[now+datetime.timedelta(days=n) for n in (30,210)]
    files=[]
    docs=(root/'example.txt')
    docs.write_text('synthetic file only')
    for label,n,month in lots:
        rows=read(here.parent.parent/'checks/46c'/f'lot-{label}.csv')
        for r in rows:
            r.update(issuer='SIM',quote_id='Q',quote_date=now.isoformat(),valid_through=b.isoformat(),
                lifecycle='active',allocated=r['required'],moq=1,loss=0,buy=r['required'],unit_usd=1,
                lead_days=1,approved_route='SIM',allocation_id=label,excess_owner='SIM',service_scope='test',
                reserve_through=b.isoformat(),shelf_life=b.isoformat(),excess_qty=0,signed_source_file=docs.name,
                signed_source_sha256=hashlib.sha256(docs.read_bytes()).hexdigest().upper())
        files.append(root/f'{label}.csv')
        write(files[-1],rows)
    def exercise(ok):
        with contextlib.redirect_stdout(io.StringIO()):
            try:returns(files,(a,b,a))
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
    docs.write_text('modified')
    exercise(False)
print('PASS signed-source document binding on 507 synthetic rows and eight rejection controls')

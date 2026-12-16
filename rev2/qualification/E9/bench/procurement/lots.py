"""Prepare three independent unsigned requests. Never infer allocation from stock."""
import re,sys,csv,json,hashlib,datetime
from pathlib import Path
from quote import read,write,requests,audit,here,board,terms
out=board/'checks/46c'
materials=read(board/'assembly/sourcing.csv')
manual={r['Designator'] for r in read(board/'assembly/manual.csv')}
mount={r['Designator'] for r in read(board/'assembly/SMT.csv')}
contacts=read(board/'assembly/contact-landmarks.csv')
assert len(contacts)==366 and {r['reference'] for r in contacts}==manual|mount
assert not manual & mount
uncoded={r['mpn']:r for r in read(here/'uncoded.csv')}
assembler={r['mpn']:r for r in read(here/'assembler.csv')}
assert assembler.keys()==uncoded.keys()
missing=[r for r in materials if not r['code'] and r['route']!='owner']
assert len(missing)==17 and sum(len(r['refs'].split()) for r in missing)==20
for r in missing:
    a=assembler[r['MPN']]
    assert a['refs']==r['refs'] and a['candidate_code']==uncoded[r['MPN']]['candidate_code']
parts=json.loads((board/'parts.json').read_text())
status=[]
for r in materials:
    refs=r['refs'].split()
    assert all(ref in mount|manual|{'U401'} for ref in refs)
    alias=' '.join(ref for ref in refs if ref in ('R1403','R161','R163','R170','R129','R509'))
    status.append(dict(refs=r['refs'],mpn=r['MPN'],source=parts[refs[0]].get('Datasheet',''),
        manufacturer_alias_review=alias,lifecycle='pending',PCN='pending',as_of='',issuer='',
        replenishment='refresh before B',source_risk='no approved alternate',qualification='HOLD'))
lots=[('A',25,0),('B',25,6),('pool',50,0)]
if __name__=='__main__' and len(sys.argv)==1:
    write(out/'lifecycle.csv',status)
    for label,n,month in lots:
        rows=requests(n)
        assert len(rows)==169
        for i,r in enumerate(rows):
            r.update(schedule=label,need_month=month,allocation_id='',signed_source_file='',signed_source_sha256='',currency='USD',
                     excess_owner='',service_scope='',reserve_through='',shelf_life='',excess_qty='')
        write(out/f'lot-{label}.csv',rows)
    print('PASS 367 placements and three independent 156 material + 13 service schedules')
def verify_source(schedule,row):
    folder=schedule.parent.resolve()
    name=row['signed_source_file']
    claimed=row['signed_source_sha256']
    if not name.strip() or Path(name).is_absolute() or not re.fullmatch('[a-fA-F0-9]{64}',claimed):
        raise ValueError('missing relative source or invalid SHA-256')
    source=(folder/name).resolve()
    if (not source.is_relative_to(folder) or not source.is_file() or source==schedule.resolve()
        or source.stat().st_size==0 or hashlib.sha256(source.read_bytes()).hexdigest()!=claimed.lower()):
        raise ValueError('source missing, outside directory or digest mismatch')
def returns(files,dates):
    money=[]
    reservations=set()
    for (label,n,month),path,need in zip(lots,files,dates,strict=True):
        rows=read(path)
        cost=audit(rows,n,datetime.date.today())
        for r in rows:
            verify_source(path,r)
            end=dates[1] if label=='pool' else need
            if (r['schedule']!=label or r['currency']!='USD' or not r['allocation_id'].strip() or
                not r['excess_owner'].strip() or not r['service_scope'].strip() or
                int(r['need_month'])!=month or datetime.date.fromisoformat(r['reserve_through'])<end or
                datetime.date.today()+datetime.timedelta(days=int(r['lead_days']))>need or
                int(r['excess_qty'])!=int(r['buy'])-int(r['required'])-int(r['loss'])):
                raise ValueError('schedule, evidence, expiry or cash terms')
            if r['refs']!='LOT':
                if datetime.date.fromisoformat(r['shelf_life'])<end:raise ValueError('shelf life')
                key=(r['issuer'],r['allocation_id'],r['mpn'])
                if label=='B' and key in reservations:raise ValueError('reservation reused')
                if label=='A':reservations.add(key)
        money.append(cost)
    print('Two lots USD',sum(money[:2]),'pooled USD',money[2],'cash delta before carrying costs',sum(money[:2])-money[2])
if __name__=='__main__' and len(sys.argv)>1:
    a,b=map(datetime.date.fromisoformat,sys.argv[1:3])
    if b<=a:raise ValueError('lot order')
    returns([Path(x) for x in sys.argv[3:]],(a,b,a))

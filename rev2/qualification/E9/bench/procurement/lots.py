"""Prepare three independent unsigned requests. Never infer allocation from stock."""
import re,sys,csv,json,hashlib,datetime,calendar,io
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from signature import verify
from strict_records import records
import subprocess
from quote import read,write,requests,audit,here,board,terms,approvals,selection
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
            r.update(schedule=label,need_month=month,supplier_id='',allocation_id='',split_id='',confirmed_qty='',signed_source_file='',signed_source_sha256='',currency='USD',
                     excess_owner='',service_scope='',reserve_through='',shelf_life='',excess_qty='')
        write(out/f'lot-{label}.csv',rows)
    print('PASS 367 placements and three independent 156 material + 13 service schedules')
def verify_source(schedule,row):
    folder=schedule.parent.resolve()
    name=row['signed_source_file']
    claimed=row['signed_source_sha256']
    if not name.strip() or Path(name).is_absolute() or not re.fullmatch('[a-fA-F0-9]{64}',claimed):
        raise ValueError('missing relative source or invalid SHA-256')
    if '..' in Path(name).parts or any((folder/p).is_symlink() for p in [Path(name),*Path(name).parents]):
        raise ValueError('linked or indirect source')
    source=(folder/name).resolve()
    if (not source.is_relative_to(folder) or not source.is_file() or source==schedule.resolve()
        or source.stat().st_size==0 or hashlib.sha256(source.read_bytes()).hexdigest()!=claimed.lower()):
        raise ValueError('source missing, outside directory or digest mismatch')
    return source

def canonical(value):
    import unicodedata
    return ' '.join(unicodedata.normalize('NFKC',value).split()).casefold()

def registry(path):
    result={}
    keys={}
    if path.is_symlink():raise ValueError('uncontrolled supplier registry')
    for r in read(path):
        supplier=r['supplier_id']
        issuer=canonical(r['approved_issuer'])
        if not re.fullmatch('[A-Z0-9_-]+',supplier) or not issuer or issuer in result:
            raise ValueError('ambiguous supplier registry')
        key=path.parent/r['public_key']
        if (key.is_symlink() or not key.is_file() or not key.resolve().is_relative_to(path.parent.resolve())
                or any(s==supplier and k!=key for s,k in result.values())):
            raise ValueError('uncontrolled verification key')
        # Bind supplier identity to the decoded key even if the PEM is copied or rewrapped.
        der=subprocess.check_output(['openssl','pkey','-pubin','-in',key,'-outform','DER'])
        if keys.setdefault(der,supplier)!=supplier:
            raise ValueError('supplier key reused under different IDs')
        result[issuer]=(supplier,key)
    return result

def second_receipt(first):
    # Calendar months, with a final-day clamp when the target month is shorter.
    year,month=divmod(first.month-1+6,12)
    year+=first.year
    month+=1
    return datetime.date(year,month,min(first.day,calendar.monthrange(year,month)[1]))

def approved_calendar(approved,dates):
    # The calendar is maintained with the trusted issuer registry, outside
    # the supplier returns. The same receipt pair governs both alternatives.
    path=approved.with_name('purchase-calendar.csv')
    if path.is_symlink() or not path.is_file():
        raise ValueError('missing controlled purchase calendar')
    records=read(path)
    if len(records)!=1 or not records[0]['approved_by'].strip():
        raise ValueError('one approved purchase calendar required')
    plan=records[0]
    a,b=(datetime.date.fromisoformat(plan[k]) for k in ('date_A','date_B'))
    if b!=second_receipt(a) or tuple(dates)!=(a,b,a):
        raise ValueError('schedule dates must match approved A, A plus six calendar months, A')
    return plan

def reviewed_csv(path,plan,label):
    # Parse precisely the bytes Purchasing reconciled against the calendar.
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=plan[label+'_sha256'].lower():
        raise ValueError('calendar evidence mismatch for '+label)
    return list(records(io.StringIO(raw.decode('utf-8'),newline='')))

def returns(files,dates,approved=here/'suppliers.csv',owner=frozenset({'U401'}),exceptions=None):
    money,_=reviewed_returns(files,dates,None,approved,owner,exceptions)
    return money

def reviewed_returns(files,dates,cost_path,approved=here/'suppliers.csv',owner=frozenset({'U401'}),exceptions=None):
    plan=approved_calendar(approved,dates)
    basis=reviewed_csv(cost_path,plan,'cost') if cost_path is not None else None
    money=[]
    suppliers=registry(approved)
    reservations={}
    originals={}
    usage={}
    verified=set()
    for (label,n,month),path,need in zip(lots,files,dates,strict=True):
        rows=reviewed_csv(path,plan,label)
        cost=audit(rows,n,datetime.date.today(),owner,exceptions)
        for r in rows:
            source=verify_source(path,r)
            end=dates[1] if label=='pool' else need
            if (r['schedule']!=label or r['currency']!='USD' or not r['allocation_id'].strip() or
                not r['excess_owner'].strip() or not r['service_scope'].strip() or
                int(r['need_month'])!=month or datetime.date.fromisoformat(r['reserve_through'])<end or
                datetime.date.today()+datetime.timedelta(days=int(r['lead_days']))>need or
                int(r['excess_qty'])!=int(r['buy'])-int(r['required'])-int(r['loss'])):
                raise ValueError('schedule, evidence, expiry or cash terms')
            if r['refs']!='LOT' and datetime.date.fromisoformat(r['shelf_life'])<end:
                raise ValueError('shelf life')
            supplier,pub=suppliers.get(canonical(r['issuer']),(None,None))
            allocation=r['allocation_id']
            if (not supplier or supplier!=r['supplier_id'] or
                not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_.:/-]*',allocation)):
                raise ValueError('unregistered supplier or ambiguous allocation ID')
            # One signed document may cover many lines. The same bytes cannot
            # establish two reservations, even if renamed or re-encoded in hex.
            key=(supplier,allocation.casefold())
            sha=r['signed_source_sha256'].lower()
            if originals.setdefault(sha,key)!=key:raise ValueError('relabelled signed source')
            if (source,pub,sha) not in verified:
                verify(source,pub)
                verified.add((source,pub,sha))
            # Check scheduling scope *before* partitioning by material.
            for token in (key,sha):
                labels=usage.setdefault(token,set())
                labels.add(label)
                if 'pool' in labels and len(labels)>1:raise ValueError('pooled reservation reused')
            reservations.setdefault((*key,r['mpn']),[]).append((label,sha,r))
        money.append(cost)
    for group in reservations.values():
        labels={x[0] for x in group}
        if len(group)==1:
            row=group[0][2]
            if len(usage[(row['supplier_id'],row['allocation_id'].casefold())])>1 and not row['split_id']:
                # A document can include unsplit lines only alongside a real A/B split.
                related=[g for k,g in reservations.items() if k[:2]==(row['supplier_id'],row['allocation_id'].casefold()) and len(g)==2]
                if not related:raise ValueError('cross-lot document without approved split')
            if row['split_id'] or int(row['allocated'])!=int(row['buy']) or int(row['confirmed_qty'])!=int(row['allocated']):
                raise ValueError('orphan split or inconsistent quantity')
            continue
        if len(group)!=2 or labels!={'A','B'}:raise ValueError('reservation reused')
        (_,sha,a),(_,other,b)=group
        if (not re.fullmatch('[A-Z0-9_-]+',a['split_id']) or sha!=other or
            any(a[k]!=b[k] for k in ('allocation_id','split_id','confirmed_qty','quote_id')) or
            int(a['confirmed_qty'])!=sum(int(r['allocated']) for r in (a,b)) or
            any(int(r['allocated'])!=int(r['buy']) for r in (a,b))):
            raise ValueError('unconfirmed or oversubscribed split')
    print('Reviewed receipt dates A and pool',dates[0],'B and pooled coverage through',dates[1])
    print('Two lots USD',sum(money[:2]),'pooled USD',money[2],'cash delta before carrying costs',sum(money[:2])-money[2])
    return money,basis
if __name__=='__main__' and len(sys.argv)>1:
    a,b=map(datetime.date.fromisoformat,sys.argv[1:3])
    if b<=a:raise ValueError('lot order')
    extra=sys.argv[6:]
    returns([Path(x) for x in sys.argv[3:6]],(a,b,a),owner=selection(extra),exceptions=approvals(here/'exceptions.json',extra))

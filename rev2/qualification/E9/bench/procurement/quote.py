"""Generate quote workbooks as CSV, audit returned terms and cost per start. No supplier API."""
from pathlib import Path
import sys,csv,datetime as dt,hashlib,json
from decimal import Decimal as D
here=Path(__file__).resolve().parent
board=here.parents[1]
sys.path.insert(0,str(board.parent))
from procurement import estimate,catalog,prior
sys.path.insert(0,str(here.parent))
from strict_records import records,loads
def read(path):
    with path.open() as f:return list(records(f))
def write(path,rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
terms='issuer quote_id quote_date valid_through lifecycle allocated moq loss buy unit_usd lead_days approved_route'.split()
services=['pcb','smt','manual','fixture_amortization','test','calibration','owner_labor','housing_if_included','harness_if_included','programming','yield_and_rework','freight_and_duty','tax_and_fees']
allowed={'R122','R123','C407'}

def selection(extra):
    extra=list(extra)
    if len(extra)>2 or len(set(extra))!=len(extra) or not set(extra)<=allowed:
        raise ValueError('choose at most two distinct exceptions from C407 R122 R123')
    return {'U401',*extra}

def physical(refs,owner):
    if refs=='LOT':return 'service'
    modes={'owner' if ref in owner else 'factory' for ref in refs.split()}
    if len(modes)!=1:raise ValueError('mixed population on quote line')
    return modes.pop()

def requests(n,owner=frozenset({"U401"})):
    if selection(set(owner)-{'U401'})!=set(owner):raise ValueError('unauthorized owner set')
    result=[]
    for r in read(board/'assembly/sourcing.csv'):
        result.append(dict(starts=n,refs=r['refs'],manufacturer=r['manufacturer'],mpn=r['MPN'],lcsc=r['code'],
                           required=int(r['net'+str(n)]),route='owner' if r['refs'] in owner else r['route'],**dict.fromkeys(terms,'')))
    for service in services:
        result.append(dict(starts=n,refs='LOT',manufacturer='',mpn=service,lcsc='',required=1,
                           route='lot total',**dict.fromkeys(terms,'')))
    return result

def approvals(path,extra):
    if not extra:return None
    # Purchasing stores reviewed failure and approval bytes under its own
    # directory. Never accept an approval key from a supplier schedule.
    doc=loads(path.read_text())
    if set(doc)!=set(extra):raise ValueError('exception scope')
    for ref,proof in doc.items():
        for label in ('failure','approval'):
            artifact=path.parent/proof[label]
            if (artifact.is_symlink() or not artifact.resolve().is_relative_to(path.parent.resolve())
                or not artifact.is_file() or not artifact.stat().st_size
                or hashlib.sha256(artifact.read_bytes()).hexdigest()!=proof[label+'_sha256']):
                raise ValueError('exception evidence mismatch')
    return doc

def audit(rows,n,today,owner=frozenset({"U401"}),exceptions=None):
    extra=set(owner)-{'U401'}
    if set(exceptions or {})!=extra:raise ValueError('missing or mismatched exception approvals')
    for ref in extra:
        proof=exceptions[ref]
        if not (proof['failure'].strip() and proof['approved_by'].strip() and
                proof['approval'].strip() and proof['ref']==ref):
            raise ValueError('factory failure and approval required')
    req=requests(n,owner)
    if len(req)!=len(rows):raise ValueError('incomplete or extra rows')
    errors=[]
    total=D(0)
    for i,(r,a) in enumerate(zip(req,rows)):
        if any(str(r[k])!=str(a[k]) for k in r if k not in terms):
            raise ValueError('changed identity or quantity on row '+str(i+2))
        if a['approved_route']!=physical(r['refs'],owner):
            raise ValueError('assembly responsibility on row '+str(i+2))
        try:
            cost=D(a['unit_usd'])
            loss,buy,moq,allocated,days=[int(a[k]) for k in ['loss','buy','moq','allocated','lead_days']]
            if (not all(str(a[k]).strip() for k in terms) or not cost.is_finite() or cost<0 or
                not dt.date.fromisoformat(a['quote_date'])<=today<=dt.date.fromisoformat(a['valid_through']) or
                min(loss,days)<0 or moq<1 or buy<max(moq,r['required']+loss) or allocated!=buy or
                (r['refs']!='LOT' and (a['lifecycle']!='active' or cost==0)) or
                (r['refs']=='LOT' and (buy!=1 or loss!=0))):
                raise ValueError('invalid terms')
            total+=cost*buy
        except (ArithmeticError,TypeError,ValueError,KeyError):errors.append(r['mpn'])
    if errors:raise ValueError(f'{len(errors)} rows unresolved, first {errors[:6]}')
    print('Validated fields only. Independently review supplier documents, process and allocations.')
    print('USD cash',total,'per start',total/n,'remaining at $150 scenario per start',96-total/n)
    return total
def generate():
    history=read(board/'assembly/sourcing.csv')
    allowed={'C476815','C505074','C587568','C587577'}
    ledgers=[]
    for n in (25,50):
        write(here/f'RFQ-{n}.csv',requests(n))
        exact=alias=D(0)
        for r in history:
            if r['code'] in allowed:
                key=r['code'],r['MPN'][1:]
                data,old=catalog[key],prior[key]
                assert r['MPN'].startswith('0') and data['brand'].upper()=='MOLEX'
                qty=int(r['net'+str(n)])+n//25*(int(old['lot_25_allowance_qty'])-25*int(old['per_board']))
                cost,count=estimate(qty,data['price_tiers_usd'])
                alias+=cost
                ledgers.append(dict(starts=n,refs=r['refs'],drawing=r['MPN'],candidate=key[1],code=key[0],
                                    retrieved=data['retrieved_utc'],qty=count,stock=data['overseas_stock'],
                                    subtotal_usd=cost,url=data['url']))
            if r['historical_USD25']:
                exact+=D(r['historical_USD25']) if n==25 else min(D(r['historical_USD25'])*2,D(r['historical_USD50']))
        cost=(exact+alias)/n
        print(n,'starts, USD/start: exact subset',exact/n,'four connector candidates',alias/n,
              'subtotal',cost,'remaining at $150',D(96)-cost,'component-only retail at 30% + $5 reserve',round((cost/D('.96')+5)/D('.7'),2))
    write(here/'connector-screen.csv',ledgers)
    verify_leads(read(here/'leads.csv'))
    assert sum(r['required'] for r in requests(25) if r['refs']!='LOT')==367*25

def verify_leads(leads):
    parts={r['refs']:r for r in read(board/'assembly/sourcing.csv')}
    for lead in leads:
        ref=lead['ref']
        if lead['exact_or_trial']=='trial':
            if (ref,lead['mpn']) not in {('R122','RT0805BRD071K33L'),('R123','RT0603BRD0715K8L')}:
                raise ValueError('unknown alternate')
            manufacturer='YAGEO'
        elif lead['exact_or_trial']=='exact':
            if lead['mpn']!=parts[ref]['MPN']:raise ValueError('MPN mismatch')
            manufacturer=parts[ref]['manufacturer']
        else:raise ValueError('unknown evidence type')
        if lead['listing_manufacturer']!=manufacturer or lead['listing_mpn']!=lead['mpn']:
            raise ValueError('listing differs from claimed identity')
        if ref=='R513 R523' and (lead['evidence_url']!='https://www.lcsc.com/product-detail/C4131290.html'
                or any(lead[k] for k in ('public_quantity','unit','currency','tier'))):
            raise ValueError('TE identity only, no pricing or allocation')
    if len(leads)!=len({(x['ref'],x['exact_or_trial']) for x in leads}):
        raise ValueError('duplicate listing')
    for r in parts.values():
        if r['historical_USD50'] and int(r['historical_stock'])<int(r['historical_buy50']):
            if not any(x['ref']==r['refs'] and x['exact_or_trial']=='exact' for x in leads):
                raise ValueError('missing shortage disposition')
if __name__=='__main__':
    if len(sys.argv)==1:generate()
    else:
        n=int(sys.argv[1])
        if n not in (25,50):sys.exit('starts must be 25 or 50')
        try:audit(read(Path(sys.argv[2])),n,dt.date.today(),selection(sys.argv[3:]),approvals(here/'exceptions.json',sys.argv[3:]))
        except (ValueError,KeyError) as e:sys.exit(str(e))

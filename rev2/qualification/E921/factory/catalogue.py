"""Offline cross-check of the fixed CAD population and public JLC search keys.

Nothing here can place an order, select an alternate, allocate a single part or
replace a dated JLC quote. Capture reads already saved public detail pages only.
"""
from collections import Counter
from datetime import date,datetime,timezone
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
import argparse
import csv
import html
import io
import json
import re
import tempfile

import intake

F = Path(__file__).resolve().parent
E = F.parent
OBSERVED = '2026-12-26'
EXTRA = {"U406":"C545925",
         "R166":"C1694494",
         "R830":"C2079053",
         "R812":"C4343501",
         "C1409":"C2180026",
         "R159":"C2080712",
         "R167":"C2088589",
         "R829":"C2079079",
         "R1401":"C2601956"}
ALIASES = {'0430450402', '0430450602', '0430450802', '0430451202'}
JLC = 'https://jlcpcb.com/partdetail/'


def require(test, what):
    if not test:
        raise ValueError(what)


def read(path):
    with path.open('r',newline='') as f:
        r=csv.DictReader(f)
        require(r.fieldnames and len(set(r.fieldnames)) == len(r.fieldnames), 'duplicate column')
        data=list(r)
    require(data and all(None not in a and None not in a.values() for a in data),'incomplete table')
    return data


def extract(f, code):
    page = f.read_bytes()
    text = page.decode()
    title = html.unescape(re.search('<title>([^<]+)</title>',text)[1])
    require(title.endswith(' | JLCPCB'), (code,title))
    # Parse static public page data as JSON. Ignore other parts and recommendations.
    # Strings may be split across script tags or immediately follow length-coded text.
    decoder=json.JSONDecoder(parse_float=Decimal)
    raw=''.join(json.loads(m[1])[1] for m in re.finditer(
        r'self\.__next_f\.push\((\[1,".*?"\])\)</script>',text,re.S))
    objs = []
    for m in re.finditer(r'\{"(?:componentCode|componentModelEn|componentPriceKeyId)"\s*:',raw):
        rec,_ = decoder.raw_decode(raw,m.start())
        if rec.get('componentCode') == code:
            objs.append(rec)
    def unique(key, fields):
        parts = [z for z in objs if key in z]
        require(parts and all(len({p[f] for p in parts if p.get(f) is not None}) <= 1 for f in
            ['componentModelEn','componentCode','componentBrandEn','assemblyMode',*fields]), (code,'conflicting records',key))
        return max(parts,key=lambda p:sum(p.get(f) is not None for f in ['assemblyMode',*fields]))
    info = unique('isBuyComponent',['componentSpecificationEn','componentLibraryType','isBuyComponent','noBuyReason',
                    'preMinPurchaseNum','canPresaleNumber','leastPatchNumber','lossNumber','encapsulationNumber','initialPrice'])
    item = unique('componentProductType',['needAuditFlag','fixtureFlag','xrayFlag','moistureSensitivityLevelEn'])
    for k in ('componentModelEn','componentCode','componentBrandEn','assemblyMode'):
        require(info[k] == item[k],(code,k))
    require(title == ' | '.join((info['componentModelEn'],info['componentBrandEn'],'JLCPCB')), (code,'page identity'))
    prices = sorted({(int(z['startNumber']),int(z['endNumber']),z['productPrice'])
                     for z in objs if 'productPrice' in z and not z.get('deleted')})
    require(prices and '"priceCurrency":"USD"' in text,('price identity',code))
    return dict(observed_UTC=OBSERVED, initialPrice=info['initialPrice'], code=code, listed_mpn=info['componentModelEn'],
        brand=info['componentBrandEn'], package=info['componentSpecificationEn'],
        process=info['assemblyMode'], audit=item['needAuditFlag'], fixture=item['fixtureFlag'],
        xray=item['xrayFlag'], MSL=item.get('moistureSensitivityLevelEn') or '',
        library=info['componentLibraryType'], isBuyComponent=info['isBuyComponent'],
        noBuyReason=info.get('noBuyReason') or '',
        preMinPurchaseNum=info['preMinPurchaseNum'], canPresaleNumber=info['canPresaleNumber'],
        leastPatchNumber=info['leastPatchNumber'], lossNumber=info['lossNumber'],
        reel=info['encapsulationNumber'],
        price_USD='|'.join(f'{a}:{b}:{v}' for a,b,v in prices),
        source=JLC+code, page_sha256=sha256(page).hexdigest(),status='HOLD')


def source_rows(lots, root):
    for row in lots:
        code = row['catalog_lead'] or EXTRA[row['refs']]
        yield extract(root/('short-'+code+'.html'),code)

BRANDS = {
    'Würth Elektronik':'Wurth Elektronik', 'Vishay':'Vishay Intertech',
    'Murata':'Murata Electronics', 'KOA Speer':'KOA Speer Elec', 'Samwha':'Samwha Capacitor',
    'ROHM':'ROHM Semicon', 'Stackpole Electronics':'SEI(Stackpole Elec)',
    'Analog Devices / Maxim Integrated':'Analog Devices Inc./Maxim Integrated',
    'Viking':'Viking Tech', 'Espressif':'Espressif Systems', 'Vishay Dale Thin Film':'Vishay Intertech',
    'Resistor.Today':'RESI', 'Hirose':'HRS(Hirose)',
}
PROCESS = {'F1101'}
TAPE = PROCESS | {'C177','D101'}
CONFLICTS = TAPE | {'L121','C1404 C1405'}


def serialize(rows):
    b=io.StringIO()
    out=csv.DictWriter(b, fieldnames=list(rows[0]), lineterminator='\n')
    out.writeheader()
    out.writerows(rows)
    return b.getvalue().encode()


def capture(lots,folder):
    # This extracts identity and a subset of factual fields only. No network.
    output=list(source_rows(lots,folder))
    return serialize(output)


def tiers(row):
    schedule=[]
    for ticket in row['price_USD'].split('|'):
        lo,hi,us=ticket.split(':')
        lo,hi,us=int(lo),int(hi),Decimal(us)
        require((not schedule and lo==1 or schedule and lo==schedule[-1][1]+1)
                and lo>=1 and (hi==-1 or hi>=lo) and us.is_finite() and us>0,
                ('invalid tier',row['code'],ticket))
        schedule.append((lo,hi,us))
    require(schedule[-1][1]==-1,'open top tier')
    def price(n):
        require(isinstance(n,int) and n>=1,'quantity')
        unit,=[v for l,h,v in schedule if l<=n and (h==-1 or n<=h)]
        return unit
    # The headline is sometimes a price at the preorder minimum. Never
    # substitute that for the tier containing a specific build quantity.
    require(Decimal(row['initialPrice']) in (price(1),price(max(1,int(row['preMinPurchaseNum'])))),
            ('unreconciled headline',row['code']))
    return price


def combine(lots,public,requests):
    require(len(lots)==len(public)==len(requests)==217,'parts count')
    unique=set()
    count=Counter()
    prospective=[]
    rows=[]
    for lot,r,s in zip(lots,public,requests,strict=True):
        name=lot['mpn']
        maker=lot['maker']
        refs=lot['refs']
        code=lot['catalog_lead'] or EXTRA[refs]
        require(code not in unique and r['code']==code and r['source']==JLC+code
                and r['observed_UTC']==OBSERVED and r['status']==s['status']==lot['status']=='HOLD'
                and re.fullmatch('[a-f0-9]{64}',r['page_sha256']), ('source',code))
        require((name,maker,refs,lot['catalog_lead'])==(s['mpn'],s['maker'],s['refs'],s['code']),('CAD',refs))
        require((refs in EXTRA)==(not lot['catalog_lead']),('unexpected code omission',refs))
        require(r['listed_mpn']==(name[1:] if name in ALIASES else name),('MPN',refs))
        if code=='C308912':
            require(maker=='KYOCERA AVX' and r['brand']=='--' and name=='TCJB476M010R0070','maker control')
        else:
            require(r['brand'].casefold()==BRANDS.get(maker,maker).casefold(),('maker',maker,r['brand']))
        expected='manualWeld' if lot['assembly']=='FACTORY_THT' or refs in PROCESS else 'smtWeld'
        require(r['process']==expected and r['package'],('process',refs))
        blocked=refs=='L121'
        require(r['isBuyComponent']==('0' if blocked else '1') and bool(r['noBuyReason'])==blocked,
                ('public buy flag',refs))
        unique.add(code)
        minimum,avail,loss,floor,reel=[int(r[k]) for k in
            ('preMinPurchaseNum','canPresaleNumber','lossNumber','leastPatchNumber','reel')]
        require(min(minimum,avail,loss,floor,reel)>=0, ('quantity',refs))
        net=25*len(refs.split())
        require(net==int(lot['A_net'])==int(lot['B_net']) and 2*net==int(lot['pool_net']),('usage',refs))
        # Keep raw net prices apart from a stress case that debits the larger
        # of historical and displayed hints independently at each setup.
        usage=max(net+max(loss,int(lot['historical_loss_each'] or 0)),
                  floor,int(lot['historical_setup_floor'] or 0))
        a=max(int(lot['A_floor']),minimum,usage)
        ab=max(int(lot['pool_floor']),minimum,2*usage)
        quote=tiers(r)
        note='check inventory and preorder'
        if refs=='L121':
            note='resolve lifecycle and disabled buy flag, confirm Global intake or verified correction'
        elif refs in PROCESS:
            note='require factory SMT approval or exact Global tape and reel, no manual placement'
        elif code=='C308912':
            note='require KYOCERA AVX trace or accepted Global intake'
        elif name in ALIASES:
            note='confirm Molex leading zero and plating'
        elif avail<a:
            note='refresh inventory and seek exact Global intake'
        elif avail<ab:
            note='confirm second lot or exact Global fallback'
        count['units']+=net
        count['added']+=refs in EXTRA
        count['manual']+=refs in PROCESS
        count['no_flag']+=blocked
        count['no_brand']+=code=='C308912'
        count['zero']+=not avail
        count['mass']+=name in ALIASES
        count['short_A']+=avail<a
        count['short_AB']+=avail<ab
        count['headline_delta']+=quote(1)!=Decimal(r['initialPrice'])
        count['best_tier_USD']+=net*min(Decimal(v.split(':')[2]) for v in r['price_USD'].split('|'))
        count['net_USD']+=net*quote(net)
        count['annual_net_USD']+=2*net*quote(2*net)
        count['trial_A_USD']+=a*quote(a)
        count['trial_pool_USD']+=ab*quote(ab)
        count['trial_A']+=a
        count['trial_pool']+=ab
        prospective.append(dict(lot,catalog_lead=code))
        rows.append(dict(rank=lot['rank'],refs=refs,mpn=name,maker=maker,
            CAD_code=lot['catalog_lead'],public_lookup=code,public_url=r['source'],
            issue=note,exact_Global_key=s['JLC_Global_search_text'],original_basis=s['identity_source'],
            net_each=net,net_annual=2*net,per_setup_trial=a,pool_trial=ab,public_pre_hint=avail,
            delta_A=avail-a,delta_AB=avail-ab,USD_at_net=net*quote(net),USD_at_annual_net=2*net*quote(2*net),
            USD_at_trial=a*quote(a),USD_at_pool=ab*quote(ab),confirmed_intake='',reserved='',status='HOLD'))
    require((count['units'],count['added'],count['manual'],count['mass'],count['no_flag'],count['no_brand'])==
            (11250,9,1,4,1,1),'drift')
    return prospective,rows,count

SNAPSHOT='f66d4657a071a8576f4c36549942228fc3116b1f6815d149a2531fc3d06205d6'
FLAGS=('buy_status_resolved','OEM_trace','automated_SMT')


def decisions(ref):
    return {flag: 'CONFIRMED' if must else '' for flag,must in
            zip(FLAGS,(ref=='L121',ref=='C1404 C1405',ref in TAPE),strict=True)}


def template(lot):
    return dict(intake.blank(lot),**{k:'' for k in FLAGS})


def validate(lots,replies,today,evidence):
    """Apply the same two-lot checker and require supporting files.

    Supplemental exceptions need a dated disposition before use at the
    planning desk. File integrity cannot attest to supplier authenticity.
    """
    require(evidence.is_dir() and not evidence.is_symlink(),'invalid evidence directory')
    base=[]
    refs={row['mpn']:row['refs'] for row in lots}
    seen=set()
    for src in replies:
        require(set(src)==template(lots[0]).keys(),'supplemental schema')
        ref=refs.get(src['mpn'])
        require(ref is not None,'wrong part')
        for flag,value in decisions(ref).items():
            require(src[flag]==value,('supplier decision',ref,flag))
        digest=src['evidence_sha256']
        require(re.fullmatch('[0-9a-f]{64}',digest),'invalid evidence name')
        if digest not in seen:
            p=evidence/digest
            require(not p.is_symlink() and p.is_file(),('missing or linked quote',ref))
            data=p.read_bytes()
            require(data.strip() and sha256(data).hexdigest()==digest,('missing or altered quote',ref))
            seen.add(digest)
        base.append({k:v for k,v in src.items() if k not in FLAGS})
    return intake.evaluate(lots,base,today)


def challenge(lots,public,requests,lookup):
    def reject(fn):
        try:
            fn()
        except (KeyError,ValueError,AssertionError):
            return
        raise ValueError('unexpected acceptance')
    def find(name):
        return next(i for i,t in enumerate(lots) if t['refs']==name)
    # Challenge distinct orderable components and cross-reel substitutions.
    for ref,change in [('L121',dict(isBuyComponent='1',noBuyReason='')),
            ('L121',dict(listed_mpn='7443551181')),('D122',dict(listed_mpn='BZT52H-C24-QX')),
            ('U406',dict(code='C546099')),('R1401',dict(listed_mpn='RNCF0603TKY4K99')),
            ('R1404',dict(code='C861136')),('R1404',dict(listed_mpn='RT0603BRD0714R3L')),
            ('R1404',dict(code='C1696796')),('R511 R521',dict(listed_mpn='RU73X2A24K9LTDF')),
            ('R511 R521',dict(code='C4231814')),('R512 R514 R522 R524',dict(code='C2601959')),
            ('R513 R523',dict(code='C4161841')),('R513 R523',dict(listed_mpn='RNCF0805TKW10K0')),
            ('R816',dict(listed_mpn='TNPW060340K2BEEA')),('R816',dict(code='C2088702')),
            ('R816',dict(listed_mpn='RN73H1JTTD4072A10')),('R816',dict(code='C4071841')),
            ('C177',dict(process='manualWeld')),('D101',dict(process='manualWeld')),('F1101',dict(process='smtWeld')),('C1404 C1405',dict(brand='KYOCERA AVX')),
            ('R503',dict(price_USD='1:40:0.01|40:-1:0.001')),
            ('F1',dict(listed_mpn='430450802')),('R812',dict(status='RELEASED'))]:
        i=find(ref)
        mod=list(public)
        mod[i]=dict(mod[i],**change)
        reject(lambda:combine(lots,mod,requests))
    # No synthetic response or supplier attestation escapes this temporary test.
    with tempfile.TemporaryDirectory() as d:
        folder=Path(d)
        receipt=b'Illustrative software test fixture only'
        digest=sha256(receipt).hexdigest()
        (folder/digest).write_bytes(receipt)
        today=date.fromisoformat(OBSERVED)
        rows=[]
        for j,lot in enumerate(lookup):
            ref=lot['refs']
            item=template(lot)
            item.update(route='JLC_PREORDER',verified_date=OBSERVED,expiry='2027-01-05',
                intake_id=f'example{j}',assembly_approval='CONFIRMED', lifecycle='IN_PRODUCTION',
                sku=lot['catalog_lead'],package='illustrative',stock='50000',orderable='50000',
                moq='10',pack='10',storage_loss='1',mode='POOLED',evidence_sha256=digest)
            for flag,must in zip(FLAGS,(ref=='L121',ref=='C1404 C1405',ref in TAPE),strict=True):
                if must:
                    item[flag]='CONFIRMED'
            for tag,when in [('A','2027-01-05'),('B','2027-07-05')]:
                item.update({'build_date_'+tag:when,'purchase_date_'+tag:OBSERVED,'loss_'+tag:'2',
                    'setup_min_'+tag:'3','date_code_'+tag:'fixture','lot_'+tag:'fixture',
                    'usable_through_'+tag:when,'allocation_'+tag:f'LINE-{j}-{tag}',
                    'quantity_'+tag:'2000','landed_USD_'+tag:'1.25'})
            rows.append(item)
        for mode in ('POOLED','SEPARATE'):
            q=validate(lookup,[dict(row,mode=mode) for row in rows],today,folder)
            require(q['A']==q['B']==Decimal('271.25'),'two-lot acceptance')
            for early in ('2027-01-06','2027-07-04'):
                altered=[dict(row,mode=mode,build_date_B=early,usable_through_B=early) for row in rows]
                try:validate(lookup,altered,today,folder)
                except ValueError as exc:
                    require(str(exc)=='second setup before month six','unexpected schedule refusal')
                else:raise AssertionError('month six untested')
        for ref,change in [('L121',dict(buy_status_resolved='')),('C1404 C1405',dict(OEM_trace='')),
              ('D101',dict(automated_SMT='')),('F1101',dict(automated_SMT='')),
              ('C177',dict(automated_SMT='')),('U406',dict(sku='C545926')),
              ('R829',dict(candidate_code='')),('R166',dict(allocation_B='line 00.A')),
              ('D122',dict(usable_through_B='2027-07-04')),('R830',dict(orderable='3999')),
              ('R1404',dict(evidence_sha256='1'*64))]:
            i=find(ref)
            mod=list(rows)
            mod[i]=dict(mod[i],**change)
            reject(lambda:validate(lookup,mod,today,folder))
        for field,value in [('lot_A','N/A'),('lot_B','p.e.N.d.i.N.g'),('date_code_B','ＴＢＤ'),
                            ('date_code_A','not available'),('package','PENDING'),('intake_id','TBC'),
                            ('sku','Unconfirmed'),('allocation_A','PENDING'),('allocation_B','Unallocated')]:
            bad=[dict(rows[0],**{field:value})]+rows[1:]
            try:validate(lookup,bad,today,folder)
            except ValueError as exc:
                require(str(exc)=='placeholder in supply record','wrong reason for refusing '+field)
            else:raise AssertionError('accepted supply placeholder')
        empty=b'  \n\t'
        blank=sha256(empty).hexdigest()
        (folder/blank).write_bytes(empty)
        reject(lambda:validate(lookup,[dict(x,evidence_sha256=blank)for x in rows],today,folder))
        link=folder/'alias'
        link.symlink_to(folder,target_is_directory=True)
        reject(lambda:validate(lookup,rows,today,link))
        (folder/digest).write_bytes(receipt+b' changed')
        reject(lambda:validate(lookup,rows,today,folder))
        reject(lambda:validate(lookup,[template(x) for x in lookup],today,folder))


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--pages',type=Path,help='optional readback from the original cached public pages')
    cli.add_argument('--quote',type=Path,help='optional complete two-lot response for arithmetic review')
    cli.add_argument('--evidence',type=Path,help='directory of receipt files named by SHA-256')
    opt=cli.parse_args()
    require(__debug__ and bool(opt.quote)==bool(opt.evidence),'enable assertions and supply both quote and evidence')
    lots=read(F/'lots-HOLD.csv')
    requests=read(F/'requests-HOLD.csv')
    raw=F/'public-20261226-HOLD.csv'
    require(sha256(raw.read_bytes()).hexdigest()==SNAPSHOT,'fixed public observation')
    if opt.pages:
        require(capture(lots,opt.pages)==raw.read_bytes(),'public record drift')
    public=read(raw)
    lookup,rows,sums=combine(lots,public,requests)
    require(serialize(rows)==(F/'intake-20261226-HOLD.csv').read_bytes(),'lookup plan')
    require(serialize([template(lot)for lot in lookup])==(F/'response-20261226-HOLD.csv').read_bytes(),
            'blank response changed')
    challenge(lots,public,requests,lookup)
    print('217 public keys, 9 new lookups, 41 original controls plus 11 trace and receipt refusals',dict(sums))
    if opt.quote:
        require(opt.quote.is_file() and not opt.quote.is_symlink(),'invalid quote file')
        print('Conditional two-lot arithmetic',validate(lookup,read(opt.quote),datetime.now(timezone.utc).date(),opt.evidence))
    print('No supplier authorization, allocation or release. HOLD.')


if __name__=='__main__':
    main()

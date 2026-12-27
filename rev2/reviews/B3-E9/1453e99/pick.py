"""Fast local parts triage for any Rev 2 BOM. No orders, writes to CAD or release verdicts."""
import argparse
from collections import Counter
from datetime import date, datetime, timezone
from math import isfinite
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[4]
E = ROOT / 'rev2/qualification/E921'
sys.path.insert(0, str(E/'order'))
import pilot  # reuse the existing public quantity and USD tier model
from procurement import BRAND, MOLEX, PUBLIC, records, require, write

def index(path, key, columns):
    result = {}
    for row in records(path, columns):
        name = row[key]
        require(name and name not in result, 'empty or duplicate '+key+' '+name)
        result[name] = row
    return result

def bom(path):
    site, parts, owners = {}, {}, {}
    for row in records(path, ['Designator','Manufacturer','Footprint']):
        mpn = (row.get('Manufacturer Part Number') or row.get('MPN') or '').strip()
        code = (row.get('JLCPCB Part #') or row.get('LCSC Part #') or '').strip()
        maker = row['Manufacturer'].strip()
        require(maker and mpn and row['Footprint'].strip(), 'missing identity '+str(row))
        require(not code or re.fullmatch('C[1-9][0-9]*',code), 'bad lookup '+code)
        if code:
            require(owners.setdefault(code,mpn)==mpn, 'conflicting MPNs for '+code)
        part = parts.setdefault(mpn, dict(mpn=mpn, maker=maker, public_lookup=code, refs=[]))
        require(code==part['public_lookup'] and BRAND.get(maker,maker)==BRAND.get(part['maker'],part['maker']),
                'reconcile supplier identities for '+mpn)
        refs = [x.strip() for x in row['Designator'].split(',')]
        if 'Quantity' in row:
            require(int(row['Quantity'])==len(refs), 'quantity mismatch '+mpn)
        for ref in refs:
            require(ref and ref not in site and ref!='U401' and not mpn.startswith('PA1616D'),
                    'empty, repeated or owner-installed reference '+ref)
            site[ref]=(mpn,maker,row["Footprint"].split(":")[-1])
            part['refs'].append(ref)
    require(site, 'empty BOM')
    return site,parts

def check_files(site,a):
    if a.cpl:
        places=index(a.cpl,'Designator',['Designator','Layer','Mid X','Mid Y','Rotation'])
        require(places.keys()==site.keys(), 'BOM/CPL difference '+str(sorted(places.keys() ^ site.keys())[:10]))
        for ref,row in places.items():
            require(row['Layer'] in ('Top','Bottom') and all(isfinite(float(row[k].removesuffix('mm')))
                    for k in ('Mid X','Mid Y','Rotation')), 'invalid placement '+ref)
    if a.population:
        m=index(a.population,'Reference',['Reference','Assembly','MPN','Manufacturer','Footprint','side'])
        require({r:x['MPN'] for r,x in m.items() if x['Assembly']=='OWNER'}=={'U401':'PA1616D'},
                'owner fit differs from U401 only')
        require(all(x['Assembly'] in ('OWNER','FACTORY_SMT','FACTORY_THT','DNP','BARE_PCB') for x in m.values()),
                'unknown assembly role')
        expected={r:(x['MPN'],x['Manufacturer'],x['Footprint'].split(':')[-1])
                  for r,x in m.items() if x['Assembly'].startswith('FACTORY_')}
        require(expected==site, 'CAD/BOM difference '+str(sorted(r for r in set(site)|set(expected)
                                               if expected.get(r)!=site.get(r))[:10]))

        if a.cpl:
            for ref in expected:
                require(places[ref]['Layer']=={'F':'Top','B':'Bottom'}.get(m[ref]['side']),
                        'wrong side '+ref)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bom',type=Path)
    for k in ('cpl','population','public'):
        parser.add_argument('--'+k,type=Path)
    parser.add_argument('--out',type=Path,required=True,help='fresh external folder')
    parser.add_argument('--qty',type=int,choices=(2,5,25),default=2)
    a=parser.parse_args()
    require(not a.out.resolve().is_relative_to(ROOT),'keep private output outside checkout')
    site,parts=bom(a.bom)
    check_files(site,a)
    pages=index(a.public,'code',PUBLIC) if a.public else {}
    prior=index(E/'factory/lots-HOLD.csv','mpn',['mpn','maker','catalog_lead'])
    today=datetime.now(timezone.utc).date()
    rows=[]
    for mpn,item in parts.items():
        code=item['public_lookup']
        row=dict(item, refs=' '.join(item['refs']), units=len(item['refs'])*a.qty,
                 flags='', date='', demand='', hint='', short='', buy='', USD='', excess_USD='')
        rows.append(row)
        p=pages.get(code)
        if not p:
            row['flags']='NO_CAPTURE' if code else 'NO_CODE'
            continue
        maker=item['maker']
        match=p['listed_mpn']==mpn or (maker=='MOLEX' and mpn in MOLEX and p['listed_mpn']==mpn[1:])
        observed=date.fromisoformat(p['observed_UTC'])
        require(observed<=today and p['source']=='https://jlcpcb.com/partdetail/'+code
                and re.fullmatch('[0-9a-f]{64}',p['page_sha256']), 'check capture '+code)
        row['date']=str(observed)
        unknown_brand = p['brand'].strip() in ('','--')
        if not match or (not unknown_brand and p['brand'].casefold() not in (maker.casefold(),BRAND.get(maker,maker).casefold())):
            row['flags']='CHECK_ID'
            continue
        old=prior.get(mpn,{})
        if old.get('maker')!=maker or old.get('catalog_lead')!=code:
            old={}
        basis={k:old.get(k,'') for k in ('historical_loss_each','historical_setup_floor','historical_moq')}
        counts=pilot.demand(dict(basis,per_start=len(item['refs'])),p,1,a.qty)
        trial=pilot.trial({},p,counts)
        flags=[]
        if unknown_brand: flags.append('CHECK_ID')
        if observed < today: flags.append('HISTORICAL')
        if p['isBuyComponent']!='1' or p['noBuyReason']: flags.append('BUY_FLAG')
        if trial['short_of_setup']: flags.append('SHORT')
        if p['process']!='smtWeld': flags.append('CHECK_PROCESS')
        if p['listed_mpn']!=mpn: flags.append('CHECK_SUFFIX')
        cost,units=trial['trial_USD'],trial['trial_units']
        row.update(flags='|'.join(flags),demand=counts['required'],hint=p['canPresaleNumber'],
                   short=trial['short_of_setup'],buy=units,USD=cost,excess_USD=cost*(units-row['units'])/units)
    def priority(row):
        flags=set(row['flags'].split('|'))-{'','HISTORICAL'}
        rank=0 if flags & {'NO_CODE','BUY_FLAG','CHECK_ID','NO_CAPTURE'} else 1 if flags else 2
        return rank, -(row['USD'] or 0), row['mpn']
    rows.sort(key=priority)
    a.out.mkdir(mode=0o700,parents=True,exist_ok=False)
    write(a.out/'intake.csv',rows)
    print(f"{len(site)} factory sites | {len(parts)} MPNs | {a.qty} boards | public screen only")
    if a.public:
        priced=[r for r in rows if r['USD']!='']
        print('Observed',sorted({r['date'] for r in rows if r['date']}),'flags',
              dict(Counter(f for r in rows for f in r['flags'].split('|') if f)))
        print(f"Includes flagged prices. {len(priced)}/{len(rows)} lines subtotal "
              f"${sum(r['USD'] for r in priced):.2f} excluding PCB, assembly, U401 and delivery")
        for r in rows[:5]:
            print(r['mpn'],r['public_lookup'],r['flags'] or 'CHECK_JLC',r['USD'] or '?')
    print('Ranked list and refresh input:',a.out/'intake.csv')

if __name__=='__main__':
    main()

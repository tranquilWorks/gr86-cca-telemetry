"""Historical component-only price sensitivity. No new pricing or reservations."""
from pathlib import Path
from decimal import Decimal
import csv,json,sys
root=Path(__file__).resolve().parent
old=root.parent/'ASC-R2C/production'
base=root.parent/'reviews/ASC-R2D-B3-E6-engineering'
def rows(f):
    with f.open() as h:return list(csv.DictReader(h))
catalog={(r['code'],r['mpn']):r for r in json.loads((old/'factory-catalog.json').read_text())}
prior={(r['code'],r['mpn']):r for r in rows(old/'cost-25x2.csv')}
def estimate(qty,tiers):
    options=[]
    for level in tiers:
        n=max(qty,int(level['minimum']))
        if level['maximum']!=-1 and n>int(level['maximum']):continue
        cost=n*Decimal(level['unit_usd'])
        if cost>0:options.append((cost,n))
    return min(options) if options else (None,None)

def screen(target):
    data=[]
    for r in rows(base/'forms/material.csv'):
        key=r['code'],r['mpn']
        c=catalog.get(key)
        p=prior.get(key)
        qty=int(r['net_25'])
        fields=[*key,r['refs'],qty]
        if not c or not p:
            data.append([*fields,'unpriced',*['']*9])
            continue
        # Preserve the historical two-load feeder allowance per lot.
        extra=int(p['lot_25_allowance_qty'])-25*int(p['per_board'])
        assert extra>=0
        one,n=estimate(qty+extra,c['price_tiers_usd'])
        two,m=estimate(2*(qty+extra),c['price_tiers_usd'])
        assert one and two
        # Never suggest pooling if the next break costs more in total.
        savings=max(Decimal(0),2*one-two)
        data.append([*fields,'snapshot',c['retrieved_utc'],extra,n,one,m,two,savings,c['overseas_stock'],c['url']])
    assert len(data)==138
    with (target/'sourcing.csv').open('w') as f:
        w=csv.writer(f)
        w.writerow('code MPN refs net25 status date allowance25 buy25 USD25 buy50 USD50 saving50 historical_stock url'.split())
        w.writerows(sorted(data,key=lambda a:-float(a[11] or 0)))
    priced=[r for r in data if r[4]=='snapshot']
    a=sum(r[8] for r in priced);b=sum(min(r[10],2*r[8]) for r in priced)
    print('Matched',len(priced),'of',len(data),'USD per start',a/25,b/50,'pooling per 50',2*a-b)
    eligible=[r for r in priced if r[12] is not None and int(r[12])>=r[9]]
    print('Historically stocked at modeled quantity',len(eligible),'pooling difference',sum(r[11]for r in eligible))
    with (target/'cost-envelope.csv').open('w') as f:
        w=csv.writer(f)
        w.writerow('starts sold retail_USD margin_pct warranty_per_sale matched_parts_USD_per_start available_for_all_other_costs_USD_per_start'.split())
        for n,cost in ((25,a),(50,b)):
            for price in (100,125,150):
                for margin in (0,20,30):
                    for warranty in (0,5):
                        sold=n*24//25
                        room=(sold*(price*Decimal(100-margin)/100-warranty)-cost)/n
                        w.writerow([n,sold,price,margin,warranty,cost/n,room])
if __name__=='__main__':screen(Path(sys.argv[1]))


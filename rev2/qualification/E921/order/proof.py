"""Alternate price solver. Integer microdollars and an exhaustive quantity vector.
No use of pilot.py, of the reconciled counts as inputs, or of a supplier API.
"""
import csv
from collections import Counter
from decimal import Decimal
from pathlib import Path
from math import ceil

O=Path(__file__).resolve().parent
E=O.parent
if not __debug__:
    raise SystemExit('Enable assertions')


def rows(file):
    with file.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f,strict=True))


def usd(s):
    amount=Decimal(s)*1000000
    assert amount==int(amount)
    return int(amount)


def check():
    counts=Counter()
    seen={}
    mpn={}
    for row in rows(E/'quote/BOM-HOLD.csv'):
        code=row['JLCPCB Part #']
        name=row['Manufacturer Part Number']
        assert code and mpn.setdefault(code,name)==name
        for site in row['Designator'].split(','):
            assert site not in seen
            seen[site]=name
            counts[code]+=1
    assert len(seen)==450 and 'U401' not in seen and seen['C407']=='PHV-5R4V474-R'
    assert seen=={x['ref']:x['mpn'] for x in rows(E/'factory/positions-HOLD.csv')}
    lots={x['mpn']:x for x in rows(E/'factory/lots-HOLD.csv')}
    assert len(counts)==len(lots)==217
    cases={'pilot2':(2,1),'pilot5':(5,1),'lot25':(25,1),'pooled':(25,2),'stored':(25,2)}
    tables={label:{r['code']:r for r in rows(O/(label+'-HOLD.csv'))} for label in (*cases,'mix')}
    summary=Counter()
    proof={}
    n=0
    for s in rows(O/'public-20261227-0410.csv'):
        code=s['code']
        assert code in counts and code not in proof
        lot=lots[mpn[code]]
        prices=[0]
        unit_min=None
        for text in s['price_USD'].split('|'):
            a,b,c=text.split(':')
            u=usd(c)
            assert int(a)==len(prices) and u>0
            unit_min=min(u,unit_min or u)
            # For all quantities above the final step the spend is strictly increasing.
            top=max(int(a),int(s['preMinPurchaseNum']),int(lot['historical_moq']or 0),
                    counts[code]*50+500) if b=='-1' else int(b)
            prices.extend(u*j for j in range(int(a),top+1))
        n+=len(prices)-1
        summary['floor']+=unit_min*counts[code]
        proof[code]={}
        hint=int(s['canPresaleNumber']) if (s['isBuyComponent'],s['library'])==('1','expand') else 0
        per=counts[code]
        for label,(qty,starts) in cases.items():
            min_solder=max(int(lot['historical_setup_floor']or 0),int(s['leastPatchNumber']))
            waste=max(int(s['lossNumber']),int(lot['historical_loss_each']or 0))
            use=max(per*qty+waste,min_solder)*starts
            if label=='stored':
                use+=ceil(Decimal(s['reel'])*Decimal('0.0003'))
            buy=max(use,int(s['preMinPurchaseNum']),int(lot['historical_moq']or 0))
            row=tables[label][code]
            assert (int(row['required']),int(row['preorder']))==(use,buy)
            pre=prices[buy]
            high=min(prices[buy:])
            trial=min(prices[use:hint+1]) if hint>=use else high
            proof[code][label]=(pre,high,trial)
            for basis,amount in zip(('preorder','break','trial'),(pre,high,trial),strict=True):
                assert usd(row[basis+'_USD'])==amount
            for field,amount in (('break_units',high),('trial_units',trial)):
                assert prices[int(row[field])]==amount
            if hint>=use:
                assert use<=int(row['trial_units'])<=hint
            assert not row['confirmed_units'] and not row['actual_USD'] and row['status']=='HOLD'
            if label=='lot25':
                # Same line and same count for each purchase. Two independent
                # minimums with a single stock count, never twice the public balance.
                double=2*min(prices[use:hint//2+1]) if hint>=use*2 else 2*high
                proof[code]['separate']=(2*pre,2*high,double)
        mix=tuple(map(min,zip(proof[code]['separate'],proof[code]['stored'],strict=True)))
        proof[code]['mix']=mix
        x=tables['mix'][code]
        assert mix[2]==usd(x['trial_USD'])==proof[code][x['trial']][2]
    assert counts.keys()==proof.keys()
    all_costs=rows(O/'cost-HOLD.csv')
    assert len({(x['plan'],x['component_basis'],x['fee_basis'])for x in all_costs})==len(all_costs)==63
    for x in all_costs:
        field=('preorder','break','trial').index(x['component_basis'])
        parts=sum(t[x['plan']][field] for t in proof.values())
        assert parts==usd(x['parts_USD'])
        qty=int(x['assembled'])
        starts=int(x['starts'])
        assert (qty//starts,starts)==cases.get(x['plan'],(25,2))
        sites={'flag':1,'leadless':11,'extra':12}[x['fee_basis']]
        exposures=sites*qty//starts
        rate=164 if exposures<=10 else 82 if exposures<=50 else 49 if exposures<=200 else 33
        assert usd(x['xray'])==qty*sites*rate*10000
        overhead=(5112+1642+358+45+50+153*211)*starts*10000
        if sites==12:
            overhead+=(153*32+1642)*starts*10000
        overhead+=qty*(1277*1600+52*16400+rate*sites*10000)
        total=(Decimal(parts+overhead)/10**6+Decimal('0.00358776')*qty+
               Decimal('17.96' if qty//starts>=10 else '19.95')*qty)
        assert total==Decimal(x['subtotal_USD']) and round(total/qty,6)==Decimal(x['subtotal_each_USD'])
        assert not x['landed_USD'] and x['status']=='HOLD'
    print(n,'discrete quantities,',len(proof),'part numbers,',len(all_costs),'scenarios')
    print('Fictitious lowest-tier unit cost without MOQ or excess',Decimal(summary['floor'])/10**6)


if __name__=='__main__':
    check()

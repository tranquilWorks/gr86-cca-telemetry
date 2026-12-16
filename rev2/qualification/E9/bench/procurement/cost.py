"""Lot economics. All historical values are partial. No fallback to zero."""
from decimal import Decimal as D
from pathlib import Path
from quote import read,write,here,board,requests,physical,selection,approvals
from lots import lots,reviewed_returns
import datetime,sys

out=board/'checks/82e'
columns='setup_usd packaging_usd carrying_usd excess_disposal_usd scrap_usd operator_minutes owner_minutes rework_minutes loaded_hourly_usd good_units evidence'.split()

def compare(cash,inputs):
    if len(inputs)!=3 or len(cash)!=3:raise ValueError('three schedules required')
    totals=[]
    for amount,(label,n,_),row in zip(cash,lots,inputs):
        if row['schedule']!=label or not row['evidence'].strip():raise ValueError('missing cost basis')
        values=[D(row[k]) for k in columns[:-1]]
        if not all(v.is_finite() and v>=0 for v in values):raise ValueError('invalid cost')
        setup,pack,carry,excess,scrap,operator,owner,rework,rate,good=values
        if not (0<good<=n and good==int(good) and operator>0 and owner>0 and rate>0):
            raise ValueError('yield or labor')
        labor=(operator+owner+rework)*rate/60
        cost=amount+setup+pack+carry+excess+scrap+labor
        budget=min(D(96)*n,D(100)*good)
        totals.append(dict(schedule=label,starts=n,good=good,cash=amount,labor=labor,total=cost,
               per_start=cost/n,per_sale=cost/good,limit=budget,within_budget=cost<=budget))
    return totals

def inventory():
    sourcing=read(board/'assembly/sourcing.csv')
    connectors={(int(r['starts']),r['refs']):r for r in read(here/'connector-screen.csv')}
    ledger=[]
    totals=[]
    blanks=[]
    for label,n,month in lots:
        schedule=read(board/'checks/46c'/f'lot-{label}.csv')
        assert len(schedule)==169
        unknown=0
        subtotal=D(0)
        for i,(req,row) in enumerate(zip(requests(n),schedule,strict=True)):
            assert all(row[k]==str(v) for k,v in req.items())
            assert row['schedule']==label and not row['issuer']
            refs=row['refs']
            amount=stock=buy=short=''
            status='service unquoted'
            if refs!='LOT':
                r=sourcing[i]
                assert r['refs']==refs and int(row['required'])==len(refs.split())*n
                x=connectors.get((n,refs))
                if x:
                    status='Molex candidate only'
                    amount,stock,buy=map(x.get,['subtotal_usd','stock','qty'])
                elif r['historical_USD25']:
                    status='December historical only'
                    amount=D(r['historical_USD25'])
                    stock=r['historical_stock']
                    buy=r['historical_buy'+str(n)]
                    if n==50:
                        amount=min(amount*2,D(r['historical_USD50']))
                else:
                    unknown+=1
                    status='price and stock unknown'
                if amount!='':subtotal+=D(amount)
                if stock and buy:short=max(0,int(buy)-int(stock))
            ledger.append(dict(as_of='2026-12-16',schedule=label,month=month,refs=refs,mpn=row['mpn'],
                route=physical(refs,{'U401'}),code=row['lcsc'],required=row['required'],historical_buy=buy,
                historical_stock=stock,historical_short=short,partial_usd=amount,basis=status,
                lifecycle='unverified' if refs!='LOT' else 'service',alternate='none approved',
                allocation='unsigned',decision='BLOCKED'))
        assert unknown==41
        assert round(subtotal/n,2)==(D('109.15') if n==25 else D('97.30'))
        totals.append(dict(as_of='2026-12-16',schedule=label,month=month,starts=n,historical_partial=subtotal,
            partial_per_start=subtotal/n,missing_material=unknown,unquoted_services=13,uncoded_factory=17,
            cash_limit=96*n,over_even_before_missing_costs=subtotal-96*n,approved='NO'))
        blanks.append(dict(schedule=label,**dict.fromkeys(columns,'')))
    write(out/'shortfalls.csv',ledger)
    write(out/'economics.csv',totals)
    write(here/'cost-input.csv',blanks)
    print('HOLD 507 unsigned rows, 41 unpriced lines plus 13 services per option. Historical partial A+B and pool USD',
          sum(x['historical_partial'] for x in totals[:2]),totals[-1]['historical_partial'])
    try:compare([D(1)]*3,blanks)
    except ValueError:pass
    else:raise AssertionError('blank costs')
    synthetic=[dict.fromkeys(columns,1) for _ in lots]
    for row,(label,n,_) in zip(synthetic,lots):
        row.update(schedule=label,good_units=n,evidence='test')
    assert all(x['within_budget'] for x in compare([D(1)]*3,synthetic))
    assert not any(x['within_budget'] for x in compare([D(4801)]*3,synthetic))
    synthetic[0]['good_units']=10
    assert not compare([D(1050)]*3,synthetic)[0]['within_budget']
    print('PASS complete synthetic cash, missing inputs, excess spending and yield loss controls')

if __name__=='__main__':
    if len(sys.argv)==1:inventory()
    else:
        a,b,lot_a,lot_b,pool,inputs,*extra=sys.argv[1:]
        dates=tuple(map(datetime.date.fromisoformat,(a,b,a)))
        cash,basis=reviewed_returns(list(map(Path,(lot_a,lot_b,pool))),dates,Path(inputs),
                                    owner=selection(extra),exceptions=approvals(here/'exceptions.json',extra))
        totals=compare(cash,basis)
        for row in totals:print(row)
        print('A+B minus pooled USD',totals[0]['total']+totals[1]['total']-totals[2]['total'])
        if not all(r['within_budget'] for r in totals):sys.exit('HOLD budget')
        print('Cost screen only. Independent review and funding required.')

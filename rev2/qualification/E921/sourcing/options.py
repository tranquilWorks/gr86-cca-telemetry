"""Independent two-start estimate using the second public observation. No quote credit."""
import csv
from decimal import Decimal as D
import io
from pathlib import Path
import re
import sys

S = Path(__file__).resolve().parent
F = S.parent/'factory'


def read(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f, strict=True))


def save(name, rows):
    s=io.StringIO()
    output=csv.DictWriter(s,fieldnames=rows[0],lineterminator='\n')
    output.writeheader()
    output.writerows(rows)
    if sys.argv[1:]:
        (S/name).write_text(s.getvalue())
    assert (S/name).read_text()==s.getvalue(),name


def optimize(row, part):
    # At most two purchases. Price every admissible start of a tier. All
    # unit prices are positive so a later point in one tier cannot win.
    levels=[]
    for step in part['price_USD'].split('|'):
        lo,hi,p=step.split(':')
        levels.append((int(lo),int(hi),D(p)))
    assert levels[0][0]==1 and levels[-1][1]==-1
    assert all(p>0 for _,_,p in levels)
    assert all(a[1]+1==b[0] for a,b in zip(levels,levels[1:]))
    def offers(n):
        return [(max(n,lo),price*max(n,lo)) for lo,hi,price in levels if hi<0 or n<=hi]
    a=int(row['A_units'])
    annual=int(row['reserve_units'])
    assert a==int(row['B_units']) and annual>=int(row['pool_units'])
    stock=int(part['canPresaleNumber']) if part['isBuyComponent']=='1' else 0
    table=[(cash,'pooled',qty,0) for qty,cash in offers(annual)]
    table.extend((p1+p2,'separate',u,v) for u,p1 in offers(a) for v,p2 in offers(a))
    cash,strategy,q1,q2=min(table)
    gap=D(row['A_best_USD'])*2-D(row['reserve_best_USD'])
    assert cash==min(D(row['reserve_best_USD']),D(row['A_best_USD'])*2)
    assert (strategy=='separate') == (gap<0)
    # The bounded comparison charges the same counter for both starts.
    feasible=[t for t in table if t[2]+t[3]<=stock]
    limited=min(feasible) if feasible else ('','', '', '')
    if feasible:
        assert limited[0]>=cash and limited[2]+limited[3]<=stock
    return dict(code=row['code'],mpn=row['mpn'],refs=row['refs'],public_hint=part['canPresaleNumber'],
                buy_flag=part['isBuyComponent'],setup_need=max(int(row['net_A'])+int(row['loss_each']),int(row['setup_min'])),
                single_min=a,pooled_with_reserve_min=annual,pool_advantage_before_fees_USD=gap,
                trial=strategy,first=q1,second=q2,trial_USD=cash,counter_only=limited[1],
                counter_first=limited[2],counter_second=limited[3],counter_USD=limited[0],
                actual_route='',actual_cost='',status='HOLD')


def estimate():
    parts={x['code']:x for x in read(S/'recheck-HOLD.csv')}
    qty=read(S/'quantities-HOLD.csv')
    assert len(qty)==len(parts)==217 and {x['code'] for x in qty}==parts.keys()
    rows=[optimize(r,parts[r['code']]) for r in qty]
    save('mix-HOLD.csv',rows)
    mixed=sum(x['trial_USD'] for x in rows)
    sep=sum(x['trial']=='separate' for x in rows)
    print('Separate, pooled, total, blocked on quantity or flag',sep,len(rows)-sep,mixed,
          sum(not x['counter_only'] for x in rows))
    leadless=set()
    flags=set()
    for x in qty:
        p=parts[x['code']]
        if re.search(r'QFN|SON|DFN|LGA|BGA|-EP',p['package']):
            leadless.update(x['refs'].split())
        if p['xray']=='True':
            flags.update(x['refs'].split())
    assert flags=={'U1301'} and flags < leadless
    print('X-ray package review',sorted(leadless))
    physical=read(F/'process-HOLD.csv')
    feeders={(r['face'],r['mpn']) for r in physical if r['role']=='FACTORY_SMT'}
    assert len({mpn for side,mpn in feeders})==211 and len(feeders)==243
    setup_diff=D('1.53')*(len(feeders)-211)
    scenario={r['scenario']:r for r in read(S/'scenarios-HOLD.csv')}
    def xray(n):
        return n*next(p for limit,p in [(10,D('1.64')),(50,D('.82')),(200,D('.49')),(500,D('.33'))] if n<=limit)
    results=[]
    for label,base in [('FA','FA sensitivity 5'),('A','lot A'),('B','lot B'),
                       ('separate','A and B separate'),('pooled','pooled'),('mix','pooled')]:
        s=scenario[base]
        boards=int(s['boards'])
        setups=int(s['setups'])
        assert boards%setups==0
        factory=mixed if label=='mix' else D(s['parts'])
        expense=D(s['indicative_USD'])-D(s['parts'])-D(s['owner_U401'])
        for kind,sites in [('page flag',flags),('package screen',leadless),
                           ('also module',leadless|{'U201'})]:
            # Two lots use two independent X-ray tiers. $0.45 is a
            # per-setup sensitivity, not a confirmed product charge.
            scans=xray(len(sites)*boards//setups)*setups
            extra=setup_diff*setups if kind!='page flag' else D(0)
            pack=(D('.50')+D('.00003')*D('12.08')*D('9.90')*boards/setups)*setups
            confirm=D('.45')*setups
            gps=D('19.55')*boards
            total=factory+expense+extra+scans+pack+confirm+gps
            results.append(dict(scenario=label,screen=kind,boards=boards,starts=setups,parts=factory,
                assembly=expense,extra_feeders=extra,sites_per_board=len(sites),Xray=scans,packing=pack,
                placement_review=confirm,U401_order_in=gps,subtotal_USD=total,each_USD=total/boards,
                bare_PCB='',landed='',status='HOLD'))
    save('sensitivity-HOLD.csv',results)
    for r in results:
        if r['screen']=='package screen':
            print(r['scenario'],r['sites_per_board'],r['Xray'],r['subtotal_USD'],r['each_USD'])


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in ([],['--write'])
    estimate()

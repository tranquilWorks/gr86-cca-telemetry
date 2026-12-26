"""Fresh offline reconciliation of the 26 December public captures.
These are list-price stresses. Leave supplier and full product cost fields blank.
"""
from datetime import date
from decimal import Decimal as D
import csv,io,json,sys,tempfile
from pathlib import Path

S=Path(__file__).resolve().parent
E=S.parent
F=E/'factory'
B=E.with_name('E920')
K=E.parents[1]/'reviews/B3-E9/1eaaa67/tools'
sys.path.insert(0,str(K))
import procurement as demand
import brief

def read(path):
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f,strict=True))
def keep(name,data):
    if isinstance(data,list):
        x=io.StringIO()
        w=csv.DictWriter(x,data[0],lineterminator='\n')
        w.writeheader();w.writerows(data)
        data=x.getvalue().encode()
    if sys.argv[1:]==['--write']:(S/name).write_bytes(data)
    assert (S/name).read_bytes()==data,name
def price(parts,k,override=None):
    r=parts[k]
    tiers=[(int(a),int(b),D(c)) for a,b,c in (s.split(':') for s in r['price_USD'].split('|'))]
    assert tiers[0][0]==1 and tiers[-1][1]==-1 and all(t[2]>0 for t in tiers)
    def cost(q):
        val,=[v for l,h,v in tiers if l<=q and (h==-1 or q<=h)]
        return q*val
    if override is not None:return cost(override)
    def best(q,avail=None):
        # At constant unit price only the lowest quantity in each tier
        # can minimize spend. Check both sides of every discontinuity.
        options=[q]+[a for a,_,_ in tiers if a>q]
        if avail is not None:options=[x for x in options if x<=avail]
        if not options:return ('','')
        result=min((cost(x),x) for x in options)
        for l,h,v in tiers:
            for z in [l-1,l,l+1,h,h+1]:
                if z>=q and (avail is None or z<=avail):assert result<=(cost(z),z)
        return result
    return cost,best

def tally(folder):
    info=demand.compare(F/'lots-HOLD.csv',F/'intake-20261226-HOLD.csv',
              F/'public-20261226-HOLD.csv',None,date(2026,12,26),folder)
    assert info['unquoted']==217 and info['status']=='HOLD'
    brief.brief(folder)
    keep('priorities-HOLD.csv',(folder/'queue.csv').read_bytes())
    keep('public-HOLD.json',(folder/'summary.json').read_bytes())
    data=read(folder/'report.csv')
    public={r['code']:r for r in read(F/'public-20261226-HOLD.csv')}
    m={r['mpn']:r for r in read(F/'lots-HOLD.csv')}
    routes={r['mpn']:r for r in read(F/'routes-HOLD.csv')}
    assert len(public)==len(m)==len(data)==len(routes)==217
    details=[]
    for r in data:
        k=r['public_lookup']
        p=public[k]
        lot=m[r['mpn']]
        trace=routes[r['mpn']]
        assert r['refs']==lot['refs']==trace['refs'] and r['route']=='PUBLIC'
        q=int(r['net_each'])
        assert q==25*len(r['refs'].split())
        waste=max(int(p['lossNumber']),int(lot['historical_loss_each'] or 0))
        floor=max(int(p['leastPatchNumber']),int(lot['historical_setup_floor']or 0))
        moq=max(int(p['preMinPurchaseNum']),int(lot['historical_moq']or 0))
        n=max(q+waste,floor)
        a,b,pool=[int(r['buy_'+key]) for key in ('A','B','pool')]
        assert a==b==max(n,moq) and pool==max(n*2,moq)
        stock=int(p['canPresaleNumber'])
        cost,best=price(public,k)
        assert D(r['USD_A'])==D(r['USD_B'])==cost(a) and D(r['USD_pool'])==cost(pool)
        assert cost(a)+cost(b)==D(r['USD_separate'])
        # Use one visible counter exactly once. Neither stock nor pack
        # multiples are confirmed. Reserve a full year's fractional loss on
        # one listed reel as a stress only, rounding away from zero.
        reserve=(3*int(p['reel'])+9999)//10000
        row=dict(mpn=r['mpn'],refs=r['refs'],code=k,listed=p['listed_mpn'],observed_UTC=p['observed_UTC'],
            process=p['process'],buy_flag=p['isBuyComponent'],net_A=q,net_B=q,
            loss_each=waste,setup_min=floor,preorder_min=moq,public_hint=stock,
            historical_Global_sku=trace['global_20261217_sku'],
            headroom_A=stock-a,headroom_B_after_A=stock-a-b,headroom_pool=stock-pool,
            pool_excess=pool-q*2,pool_usable_after_two_setups=pool-n*2,
            reserve_stress=reserve,reserve_stress_gap=max(0,2*n+reserve-pool),
            Global_min_each_if_two_short=n+2,Global_min_AB_if_two_short=2*n+2,
            month6_approved='',allocation_A='',allocation_B='',status='HOLD')
        for tag,units in (('A',a),('B',b),('pool',pool),('reserve',max(2*n+reserve,moq)),
                          ('net_pool',2*q),('five',max(q//5+waste,floor,moq))):
            amount,count=best(units)
            bounded,available=best(units,stock) if p['isBuyComponent']=='1' else ('','')
            row.update({tag+'_units':units,tag+'_USD':cost(units),tag+'_best_units':count,
                tag+'_best_USD':amount,tag+'_eligible_quantity_only':available,
                tag+'_eligible_cost_only':bounded})
        details.append(row)
    assert sum(r['net_A'] for r in details)==11250
    keep('quantities-HOLD.csv',details)
    return details,public

def total(rows,key):return sum(r[key] for r in rows)
def compare(r):
    # Compare five changed lines, including the shared locations once.
    old={frozenset(x['refs'].split()):x for x in read(B/'factory/intake-20261226-HOLD.csv')}
    trials=[]
    for line in r:
        tags=set(line['refs'].split())
        if not tags&{'C177','D101','R1403','R203','R1407'}:continue
        base=next(v for k,v in old.items() if (tags-{'R203','R1407'})<=k)
        trials.append(dict(refs=line['refs'],mpn=line['mpn'],before_refs=base['refs'],before_mpn=base['mpn'],
           delta_A_USD=line['A_USD']-D(base['USD_at_trial']),
           delta_AB_USD=line['pool_USD']-D(base['USD_at_pool']),
           per_board_separate=(line['A_USD']-D(base['USD_at_trial']))/25,
           per_board_pool=(line['pool_USD']-D(base['USD_at_pool']))/50,status='HOLD'))
    assert len(trials)==len({x['before_mpn'] for x in trials})==5
    keep('delta-HOLD.csv',trials)
    print('Five-line board delta before unrelated public repricing',total(trials,'per_board_separate'),total(trials,'per_board_pool'))

def scenario(rows):
    process=read(F/'process-HOLD.csv')
    smt=[r for r in process if r['role']=='FACTORY_SMT']
    feeders=len({r['mpn'] for r in smt})
    mounts=read(F/'landmarks-HOLD.csv')
    joints=sum(int(r['numbered_pads']) for r in mounts if r['role']=='FACTORY_SMT')-sum(int(r['thru'])for r in smt)
    manual=len(read(E/'checks/manual-joints-HOLD.csv'))
    assert (feeders,joints,manual)==(211,1277,52)
    out=[]
    for case,boards,setups,parts in [
        ('FA sensitivity 5',5,1,total(rows,'five_USD')),
        ('lot A',25,1,total(rows,'A_USD')),('lot B',25,1,total(rows,'B_USD')),
        ('A and B separate',50,2,total(rows,'A_USD')+total(rows,'B_USD')),
        ('pooled',50,2,total(rows,'pool_USD')),
        ('pooled plus storage stress',50,2,total(rows,'reserve_USD')),
        ('pooled all breaks',50,2,total(rows,'pool_best_USD')),
        ('pooled net only',50,2,total(rows,'net_pool_USD'))]:
        # Standard double side. Count one loading per unique SMT MPN per
        # setup. All shipping, packing, exceptions and extra charges pending.
        fees=dict(setup=D('51.12')*setups,stencils=D('16.42')*setups,
                  feeders=D('1.53')*feeders*setups,manual_labor=D('3.58')*setups,
                  placement=D('.0016')*joints*boards,secondary=D('.0164')*manual*boards)
        gps=(D('17.96') if boards>=10 else D('19.95'))*boards
        known=parts+gps+sum(fees.values())
        out.append(dict(scenario=case,boards=boards,setups=setups,parts=parts,parts_per_board=parts/boards,
            **fees,owner_U401=gps,owner_uncovered=max(0,boards-14),indicative_USD=known,
            indicative_per_board=known/boards,over_150=known/boards-150,bare_board='',enhanced_stencil='',
            packing='',Xray='',tooling='',extra_setup='',processing='',programming='',inspection_calibration_ATP='',
            storage='',freight='',duties='',tax='',harness='',accessories='',actual_cash='',actual_each='',status='HOLD'))
    keep('scenarios-HOLD.csv',out)
    for k in ('A','pool','reserve'):
        print(k,total(rows,k+'_USD'),total(rows,k+'_best_USD'),
              sum(x[k+'_USD']>x[k+'_best_USD']for x in rows),
              sum(x[k+'_USD']-x[k+'_eligible_cost_only'] for x in rows if x[k+'_eligible_cost_only']!=''))
    print('Pooled indicative before unknowns',out[4]['indicative_per_board'])

if __name__=='__main__':
    if not __debug__ or sys.argv[1:] not in ([],['--write']):raise SystemExit('enable assertions')
    with tempfile.TemporaryDirectory() as d:
        r,public=tally(Path(d)/'price')
    compare(r)
    scenario(r)

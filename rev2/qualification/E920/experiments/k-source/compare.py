"""Reconcile the 15-site material alternatives to issue 256. Offline only."""
import argparse
from collections import Counter
from decimal import Decimal as D
from hashlib import sha256
import json
from pathlib import Path
import sys

P = Path(__file__).resolve().parent
E = P.parents[1]
F = E/'factory'
sys.path.insert(0,str(F))
import catalogue as cat

if not __debug__:
    raise SystemExit('Run without -O')

TY22, K08, K12, ADD, FOUR = 'C5372271','C599861','C1893295','C599894','C696371'
MIX = 'TY_Global_only'
PART = {TY22:'MCAST32MSB7226KPNA01', K08:'C0805C106J8RACAUTO',
        MIX:'MCAST32MSB7106KPNA01', K12:'C1210C106J3RACAUTO',
        ADD:'C0805C225K4RACAUTO', FOUR:'C0805C475K3RACAUTO'}
ISSUED = {**dict.fromkeys('C151 C155 C156 C157 C175 C179 C201 C204 C408 C411 C803'.split(),TY22),
          **dict.fromkeys('C501 C801 C1408'.split(),K08)}
COMMON = 'C155 C156 C179 C180 C181 C182 C183 C201 C204 C213 C214 C215 C803 C817'.split()
K_SITES = dict.fromkeys(COMMON+['C157'],K12)
TRIAL = {
    '256': ISSUED,
    'TY15': {**ISSUED,**dict.fromkeys(COMMON+['C216'],MIX)},
    'K15': {**ISSUED,**K_SITES},
    'balance': {**ISSUED,**K_SITES,'C801':FOUR,'C216':FOUR,'C185':ADD},
}


def fitted(root):
    return {r:(v['MPN'],v['LCSC'],v['Footprint']) for r,v in
            json.loads((root/'parts.json').read_text()).items()
            if v.get('Assembly','').startswith('FACTORY')}


def load(pages=None):
    table=P/'public-HOLD.csv'
    assert sha256(table.read_bytes()).hexdigest()=='44a588b833d86ee363db584b4e086e8f53748169aaa501114b23bc851beb1983'
    data=cat.read(table)
    if pages:
        assert cat.serialize([cat.extract(pages/('short-'+x['code']+'.html'),x['code']) for x in data])==table.read_bytes()
    items={r['code']:r for r in data}
    assert len(items)==len(data)==15
    assert all(r['status']=='HOLD' and r['source']==cat.JLC+r['code'] for r in data)
    for key in PART.keys()-{MIX}:
        r=items[key]
        assert r['listed_mpn']==PART[key] and r['isBuyComponent']=='1' and r['process']=='smtWeld'
        assert r['brand']==('Taiyo Yuden' if key==TY22 else 'KEMET')
        assert r['package']==('1210' if key in (TY22,K12) else '0805') and r['MSL']=='MSL 1'
        assert int(r['reel'])==(1000 if key in (TY22,K12) else 2500)
    assert items[K12]['canPresaleNumber']=='0' and items[ADD]['preMinPurchaseNum']=='152'
    assert items[ADD]['lossNumber']=='4'
    assert items['C2171358']['listed_mpn']=='C1206X106J3RACAUTO'
    assert items['C2171358']['package']=='1206' and int(items['C2171358']['canPresaleNumber'])>=750
    assert items['C2327464']['listed_mpn']=='C1206X106J3RACAUTO7210'
    assert items['C2327464']['canPresaleNumber']=='0' and items['C2327464']['reel']=='8000'
    master = cat.read(F/'public-20261226-HOLD.csv')
    plan = cat.read(F/'intake-20261226-HOLD.csv')
    assert len(master)==len(plan)==217 and all(r['status']=='HOLD' and not r['reserved'] for r in plan)
    for key in (K08,TY22):
        live,=[r for r in master if r['code']==key]
        assert all(live[k]==items[key][k] for k in live if k not in ('page_sha256','canPresaleNumber'))
    assert not ({MIX,PART[MIX],PART[K12],PART[ADD],PART[FOUR]} & {r['mpn'] for r in plan})
    actual=fitted(E)
    assert len(actual)==450
    assert {ref:key for ref,(_,key,_) in actual.items() if key in PART}==ISSUED
    layouts=E/'cad/libraries/RevB.pretty'
    check_pattern(layouts,False)
    assert all(actual[r][0]==PART[k] for r,k in ISSUED.items())
    assert all(actual[r][2]=='RevB:E920_KEMET_0805' for r,k in ISSUED.items() if k==K08)
    for typ,sites in TRIAL.items():
        if typ!='256':
            assert sum(sites[r] in {K12,MIX} for r in sites)==15
        assert set(sites)-set(ISSUED) == set(sites)-set(actual)
    return items,master,plan


def check_pattern(root,large):
    if large:
        name,offset,size,web,span='E920_KEMET_J3','1.5','1.15 2.7','1.85','4.15'
    else:
        name,offset,size,web,span='E920_KEMET_0805','0.9','1.15 1.45','.65','2.95'
    text=(root/(name+'.kicad_mod')).read_text()
    for pin,s in ((1,'-'),(2,'')):
        shape=f'(pad "{pin}" smd roundrect (at {s}{offset} 0) (size {size}) (layers "F.Cu" "F.Paste" "F.Mask")'
        assert text.count(shape)==1
    assert D(offset)*2-D('1.15')==D(web) and D(offset)*2+D('1.15')==D(span)
    if large:
        assert '(start -2.35 -1.6) (end 2.35 1.6)' in text


def challenge_trial(root):
    # Compare every factory part, including unchanged ones. This is not a film replay.
    prior=fitted(E)
    trial=fitted(root)
    selected='balance' if 'C185' in trial else 'K15'
    for ref,key in TRIAL[selected].items():
        if key==TY22:
            continue
        footprint='RevB:E920_KEMET_J3' if key==K12 else 'RevB:E920_KEMET_0805'
        prior[ref]=PART[key],key,footprint
    assert prior==trial,sorted(k for k in prior.keys()|trial.keys() if prior.get(k)!=trial.get(k))
    for large in (True,False):
        check_pattern(root/'cad/libraries/RevB.pretty',large)
    print(f'{selected}: {len(trial)} factory part identities and both KEMET library patterns match')


def piece_price(key,n,items):
    if key==MIX:
        # Mouser 963-T32MSB7106KPNA01 public distributor illustration, no JLC offer.
        assert 375<=n<=1000
        return D('.406' if n<500 else '.353' if n<1000 else '.204')
    return cat.tiers(items[key])(n)


def quantities(items,typ,mode):
    count=Counter(TRIAL[typ].values())
    repeat=2 if mode.startswith('separate') else 1
    floor=mode not in ('separate_net','pooled_net')
    if mode=='reel':
        assert typ!='256'
    amounts={}
    costs={}
    for key,uses in count.items():
        if key==MIX:
            minimum,loss,mount=1,0,0
        else:
            minimum,loss,mount=[int(items[key][field]) for field in
                                ('preMinPurchaseNum','lossNumber','leastPatchNumber')]
        each=max(uses*25+loss,mount) if floor else uses*25
        q=max(minimum if floor else 0,each*(2//repeat))
        if mode=='reel' and key in {MIX,K12}:
            assert q<=1000
            q=1000
        costs[key]=repeat*q*piece_price(key,q,items)
        amounts[key]=repeat*q
        assert amounts[key]>=50*uses
    assert not ({K12,MIX}<=set(count))
    return amounts,costs


def screen(items,master,plan):
    # Scale the issued intake amounts by two only when the purchases are independent.
    rows=[]
    y0=sum(D(r['USD_at_pool']) for r in plan)
    priced={r['code']:r for r in master}
    fantasy=sum(int(r['net_annual'])*min(D(t.split(':')[2]) for t in priced[r['public_lookup']]['price_USD'].split('|')) for r in plan)
    assert y0==D('11039.4516') and fantasy==D('7386.97')
    values={}
    for mode in ('separate_net','pooled_net','separate_floor','pooled_floor','reel'):
        mult=2 if mode.startswith('separate') else 1
        col={'separate_net':'USD_at_net','pooled_net':'USD_at_annual_net',
             'separate_floor':'USD_at_trial','pooled_floor':'USD_at_pool','reel':'USD_at_pool'}[mode]
        issued=mult*sum(D(r[col]) for r in plan)
        base=mult*sum(D(r[col]) for r in plan if r['public_lookup'] in {TY22,K08})
        for variant in TRIAL:
            if mode=='reel' and variant=='256':
                continue
            amount,cost=quantities(items,variant,mode)
            bank=sum(cost.values())
            if variant=='256':
                assert bank==base
            delta=bank-base
            total=issued+delta
            values[variant,mode]=bank
            rows.append(dict(variant=variant,mode=mode,purchases=mult,
               factory_per_board=450+len(TRIAL[variant])-len(ISSUED),
               **{k+'_pieces': amount.get(k,0) for k in PART},
               bank_USD=bank,delta_USD=delta,delta_per_board_USD=delta/50,
               components_USD=total,per_board_USD=total/50,status='HOLD'))
    assert values['256','pooled_net']==D('144.12')
    assert values['TY15','pooled_net']==D('343.26') and values['TY15','reel']==D('282.51')
    assert values['K15','pooled_net']==D('529.575')
    assert values['balance','pooled_floor']-values['K15','pooled_floor']==D('20.989')
    assert values['balance','pooled_floor']==D('550.564')
    # Apply impossible deepest price breaks to the net population to test target headroom.
    def best(code):
        return min(D(t.split(':')[2]) for t in items[code]['price_USD'].split('|'))
    kfloor=fantasy/50-7*best(TY22)+15*best(K12)
    balanced=kfloor-best(K08)+2*best(FOUR)+best(ADD)
    assert (kfloor,balanced)==(D('155.6989'),D('155.8547'))
    assert fantasy/50-6*best(TY22)+20*D('.204')==D('150.8684')
    assert kfloor-15*best(K12)+15*best('C2171358')==D('153.8359')
    assert D('150')-balanced+15*best(K12)==D('3.2143')
    return rows


def offers(items):
    # All comparisons below isolate the fifteen proposed 1210 sites.
    sources={'JLC index':('.6389','.616','.6046'),'DigiKey':('3.181','2.84042','2.73495'),
             'Mouser':('4.11','3.67','2.61')}
    for source,rates in sources.items():
        prices=list(map(D,rates))
        if source=='JLC index':
            assert [piece_price(K12,n,items) for n in (375,750,1000)]==prices
        totals=tuple(n*u for n,u in zip((750,750,1000),prices))
        expected={'JLC index':('479.175','462','604.60'),'DigiKey':('2385.75','2130.315','2734.95'),
                  'Mouser':('3082.5','2752.5','2610')}[source]
        assert totals==tuple(map(D,expected))
        print(source,'USD: two cuts, one cut, one full reel',*(str(v) for v in totals))
    # Five additional placements lost per setup plus two short pieces per purchase as a sensitivity.
    assert 2*(375+5+2)*D('.6389')==D('488.1196')
    assert (750+2*5+2)*D('.616')==D('469.392')
    assert piece_price('C2171358',750,items)*750==D('379.875')
    assert piece_price('C2327464',8000,items)*8000==820


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--pages',type=Path,help='Original saved public page directory')
    ap.add_argument('--trial',type=Path,action='append',help='Isolated K15 or balanced trial root')
    ap.add_argument('--sheets',type=Path,help='Original external manufacturer PDFs')
    args=ap.parse_args()
    docs=P/'sheets-HOLD.csv'
    assert sha256(docs.read_bytes()).hexdigest()=='fe768f641d1da80fc8f679a75ada0af9e9b8759d1b0b00033f4872527b88c592'
    if args.sheets:
        for r in cat.read(docs):
            assert sha256((args.sheets/r['document']).read_bytes()).hexdigest()==r['sha256']
    items,master,plan=load(args.pages)
    assert cat.serialize(screen(items,master,plan))==(P/'comparison-HOLD.csv').read_bytes()
    offers(items)
    for root in args.trial or []:
        challenge_trial(root)
    print('Issue 256, mixed TY, isolated K15 and balanced K15: 19 cost views. No offer or approval. HOLD.')


if __name__=='__main__':
    main()

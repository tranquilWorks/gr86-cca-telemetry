"""Compare the two 50 V trim trials with the exact 256 factory set. Offline only."""
import argparse
from collections import Counter
from decimal import Decimal as D
from hashlib import sha256
from pathlib import Path

import compare as base
from compare import K08,K12,TY22,P,cat

TRIM={
 'C2182222':('C0805C475J4RACAUTO','0805',2500,48),
 'C3855810':('C1210C335K5RACAUTO','1210',2000,1000),
 'C1864363':('C1210C475J5RACAUTO','1210',1000,1000),
 'C129678':('C1210C225K5RACAUTO','1210',2500,1000),
}
TRIALS={
 'spread':dict(C185='C2182222',C216='C3855810',C801='C3855810'),
 'aged':dict(C185='C1864363',C216='C129678',C801='C1864363')}
NAMES=base.PART|{k:v[0] for k,v in TRIM.items()}
LEVELS=dict(separate_net='USD_at_net',pooled_net='USD_at_annual_net',
            separate_floor='USD_at_trial',pooled_floor='USD_at_pool',reel='USD_at_pool')
PUBLIC=P/'additional-HOLD.csv'
SHEETS=P/'additional-sheets-HOLD.csv'
TABLE=P/'additional-cost-HOLD.csv'


def gather(pages):
    return cat.serialize([cat.extract(pages/('short-'+k+'.html'),k) for k in TRIM])


def receipts(documents):
    for k,(pn,_,_,hours) in TRIM.items():
        f=pn+'.pdf'
        yield dict(code=k,MPN=pn,observed_UTC='2026-12-26',document=f,
                 url='https://search.kemet.com/component-documentation/download/specsheet/'+pn,
                 reference_h=hours,rate_pct=3,sha256=sha256((documents/f).read_bytes()).hexdigest(),status='HOLD')


def input_check(pages=None,documents=None):
    if pages:
        assert gather(pages)==PUBLIC.read_bytes()
    if documents:
        assert cat.serialize(list(receipts(documents)))==SHEETS.read_bytes()
    assert sha256(PUBLIC.read_bytes()).hexdigest()=='4c3bfc7a95e5d0caa124040bfa7cb6622b6b7dc5ff411c75a44461b72efddb5d'
    assert sha256(SHEETS.read_bytes()).hexdigest()=='047f94a93ae72cae59421bdc4ac08cdb8e228ceaa8dbcc2a7599eab903f19dc4'
    items,_,plan=base.load()
    a=cat.read(PUBLIC)
    b=cat.read(SHEETS)
    for code,r,s in zip(TRIM,a,b,strict=True):
        pn,form,reel,h=TRIM[code]
        assert code==r['code']==s['code'] and pn==r['listed_mpn']==s['MPN']
        assert r['status']==s['status']=='HOLD' and int(s['reference_h'])==h and s['rate_pct']=='3'
        assert r['process']=='smtWeld' and r['isBuyComponent']=='1' and r['brand']=='KEMET'
        assert r['package']==form and int(r['reel'])==reel and r['MSL']=='MSL 1'
        assert code not in items
        items[code]=r
    return items,plan


def expected(key):
    return base.ISSUED|base.K_SITES|TRIALS[key]


def check_board(d):
    t=base.fitted(d)
    selected,=[key for key,row in TRIALS.items() if row['C185']==t['C185'][1]]
    prior=base.fitted(base.E)
    assert len(t)==460 and len(prior)==450 and 'U401' not in t
    for ref,code in expected(selected).items():
        if code==TY22:
            continue
        package=('J3' if code in (K12,'C1864363')
                 else '1210' if code in ('C3855810','C129678') else '0805')
        prior[ref]=(NAMES[code],code,'RevB:E920_KEMET_'+package)
    assert prior==t,sorted(k for k in prior.keys()|t.keys() if prior.get(k)!=t.get(k))
    for size in (True,False):
        base.check_pattern(d/'cad/libraries/RevB.pretty',size)
    print(selected,'all',len(t),'factory identities matched, U401 separate, HOLD')


def comparison(items,plan):
    for key in TRIALS:
        uses=Counter(expected(key).values())
        assert uses[K12]==15 and uses[K08]==2 and uses[TY22]==4
        assert sum(uses.values())==len(base.ISSUED)+10
        for kind,column in LEVELS.items():
            repeat=2 if kind.startswith('separate') else 1
            setups=2//repeat
            issue=repeat*sum(D(r[column])for r in plan)
            bank=repeat*sum(D(r[column])for r in plan if r['public_lookup']in (TY22,K08))
            total=D('0')
            overs={}
            for code,n in uses.items():
                record=items[code]
                q=n*25
                floor=kind not in ('separate_net','pooled_net')
                if floor:
                    q=max(q+int(record['lossNumber']),int(record['leastPatchNumber']))
                q*=setups
                if floor:
                    q=max(q,int(record['preMinPurchaseNum']))
                if kind=='reel' and code==K12:
                    assert q<=1000
                    q=1000
                assert q*repeat>=n*50
                if q*repeat>int(record['canPresaleNumber']):
                    overs[code]=q*repeat-int(record['canPresaleNumber'])
                total+=q*repeat*cat.tiers(record)(q)
            delta=total-bank
            assert delta>0 and K12 in overs and overs[K12]>=750
            yield dict(choice=key,purchase=kind,orders=repeat,per_board_placements=460,
                       annual_selected_USD=total,change_per_board_USD=delta/50,
                       new_total_USD=issue+delta,parts_per_board_USD=(issue+delta)/50,
                       short_public_counts=' '.join(f'{k}:{v}'for k,v in sorted(overs.items())),
                       status='HOLD')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--trial',type=Path,action='append',default=[])
    parser.add_argument('--pages',type=Path)
    parser.add_argument('--sheets',type=Path)
    args=parser.parse_args()
    if not __debug__:
        parser.error('Require assertions')
    items,plan=input_check(args.pages,args.sheets)
    data=list(comparison(items,plan))
    assert len(data)==10 and cat.serialize(data)==TABLE.read_bytes()
    for d in args.trial:
        check_board(d)
    for row in data:
        if row['purchase']=='pooled_floor':
            print(row['choice'],row['parts_per_board_USD'],'component pressure only, HOLD')


if __name__=='__main__':
    main()

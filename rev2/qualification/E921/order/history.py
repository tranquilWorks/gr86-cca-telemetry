"""Challenge carryover from E9.11 and reconcile both counters on the E9.21 public pages."""
import argparse
from collections import Counter
from decimal import Decimal as D, ROUND_CEILING
from hashlib import sha256
import json
import os
from pathlib import Path
import re

from pilot import E, O, Q, CAPTURE, best, breaks, index, read, require, save

OFFERS = E.parents[1]/'reviews/B3-E9/3e4f6ba/jlc/offers'
EXTRA = 'balances-20261226-HOLD.csv'


def balances(folder, part):
    code = part['code']
    f = folder/('short-'+code+'.html')
    require(f.is_file() and not f.is_symlink() and f.stat().st_size < 12*1024**2, code)
    body = f.read_bytes()
    require(sha256(body).hexdigest()==part['page_sha256'], 'different public capture '+code)
    text = ''.join(json.loads(s[1])[1] for s in re.finditer(
        r'self\.__next_f\.push\((\[1,".*?"\])\)</script>', body.decode(), re.S))
    # Join only the corresponding order-information object. Never add related items.
    dec = json.JSONDecoder(parse_float=D)
    keys = ('canPresaleNumber','overseasStockCount','largeUsageLossRatio')
    seen = {k:set() for k in keys}
    complete = False
    for m in re.finditer(r'\{"(?:componentCode|componentModelEn|componentPriceKeyId)"\s*:',text):
        row, _ = dec.raw_decode(text,m.start())
        if row.get('componentCode') == code and 'isBuyComponent' in row:
            complete |= all(row.get(k) is not None for k in keys)
            for k in keys:
                if row.get(k) is not None:
                    seen[k].add(row[k])
    require(complete and all(len(v)==1 for v in seen.values()),'conflicting balances '+code)
    pre,stock,rate = (seen[k].pop() for k in keys)
    require(type(pre) is int and str(pre)==part['canPresaleNumber'] and
            type(stock) is int and stock>=0 and D(0)<=rate<1, 'invalid balance '+code)
    return dict(code=code,canPresaleNumber=pre,overseasStockCount=stock,
                largeUsageLossRatio=rate,page_sha256=part['page_sha256'],status='HOLD')


def expand(file,field):
    result={}
    for row in read(file):
        for ref in row['Designator'].split(','):
            require(ref and ref==ref.strip() and ref not in result,'unexpected placement '+ref)
            result[ref] = row[field]
    return result


def volume(part, plan, rate, additive):
    # Ask for the threshold, rate base and rounding. Two explicit sensitivities,
    # both charged separately for every 25-board start and before storage.
    extra = int((int(plan['net_per_start'])*rate).to_integral_value(rounding=ROUND_CEILING))
    loss = int(plan['loss_per_start'])
    loss = loss+extra if additive else max(loss, extra)
    use = max(int(plan['net_per_start'])+loss,int(plan['min_per_start']))
    need = max(use*2,int(plan['preorder_floor']))
    require(need>=int(plan['preorder']), 'volume credit')
    return need, best(breaks(part),need)[0]


def drill_check(source):
    # Through vias only. Reject a parser miss, including an alternate via type.
    hits = re.findall(r'^\t\(via\n(.*?)^\t\)$',source,re.S|re.M)
    require(len(hits)==source.count('\n\t(via')==903, 'via coverage')
    sizes = Counter()
    for hit in hits:
        require('(layers "F.Cu" "B.Cu")' in hit,'layer change')
        pad, = re.findall(r'\(size ([0-9.]+)\)',hit)
        bore, = re.findall(r'\(drill ([0-9.]+)\)',hit)
        sizes[D(bore),D(pad)] += 1
    require(sizes=={(D('0.2'),D('0.6')):68,(D('0.3'),D('0.6')):820,
                    (D('0.3'),D('0.7')):1,(D('0.4'),D('0.85')):14}, 'changed via class')
    tools = {D(r['diameter_mm']):int(r['round_hits']) for r in read(Q/'fill-HOLD.csv') if r['kind']=='ViaDrill'}
    require(tools=={d:sum(n for (b,_),n in sizes.items() if b==d) for d,_ in sizes},'PTH drill mismatch')
    return min((p-d)/2 for d,p in sizes)


def reconcile(write=False):
    pages = index(CAPTURE,'code')
    path = os.environ.get('JLC_ORDER_PAGES')
    require(path or not write, 'original public captures required for refresh')
    if path:
        save(EXTRA,[balances(Path(path),pages[c]) for c in sorted(pages)],write)
    info = index(O/EXTRA,'code')
    a = expand(OFFERS/'one-owner-BOM-HOLD.csv','MPN')
    b = expand(Q/'BOM-HOLD.csv','Manufacturer Part Number')
    old = index(OFFERS/'schedule-HOLD.csv','mpn')
    lib = index(OFFERS/'library.csv','mpn')
    glob = index(OFFERS/'global.csv','mpn')
    now = index(O/'pooled-HOLD.csv','mpn')
    require(len(a)==366 and len(b)==450 and set(b.values())==now.keys()
            and set(a.values())==old.keys() and info.keys()==pages.keys()=={p['code'] for p in now.values()},
            'historical population coverage')
    rows=[]
    for m in sorted(old.keys()|now.keys()|lib.keys()|glob.keys()):
        o, n, l, g = (x.get(m,{}) for x in (old,now,lib,glob))
        x, y = ({r for r,v in k.items() if v==m} for k in (a,b))
        require(x==set(o.get('refs','').split()) and y==set(n.get('refs','').split()),'wrong refs '+m)
        global_need = ''
        if n and g:
            # Do not carry a library-only minimum over to Global Sourcing.
            loss = max(int(g['est_loss']),int(n['loss_per_start']))
            setup = max(int(n['net_per_start'])+loss,int(g['assembly_min']),int(n['min_per_start']))
            global_need = max(int(g['moq']),2*setup)
        if n:
            code = n['code']
            require(all(z['code']==code for z in (o,l) if z), 'unreviewed C-number change '+m)
            p, i = pages[code], info[code]
            require(i['page_sha256']==p['page_sha256'] and i['canPresaleNumber']==p['canPresaleNumber']
                    and i['status']==n['status']=='HOLD' and int(i['overseasStockCount'])>=0,
                    'balance does not match capture '+code)
            pre,stock,need = int(i['canPresaleNumber']),int(i['overseasStockCount']),int(n['preorder'])
            rate = D(i['largeUsageLossRatio'])
            require(rate in (D('.002'),D('.004')), 'new loss ratio')
            max_need,max_cost = volume(p,n,rate,False)
            add_need,add_cost = volume(p,n,rate,True)
            challenge = ('disabled' if n['buy']!='1' else 'insufficient on both' if max(pre,stock)<need
                         else 'counters disagree on coverage' if min(pre,stock)<need else 'both indicate coverage')
        category = ('offer only' if not n and not o else 'retired' if not n else 'new' if not o
                    else 'same refs' if x==y else 'different refs')
        rows.append(dict(mpn=m,compared=category,was=o.get('refs',''),now=n.get('refs',''),
            same_ref_mpn=len(x&y),old_code=o.get('code',''),current_code=n.get('code',''),
            library_old_code=l.get('code',''),library_old_available=l.get('orderable_now',''),
            library_old_quote_units=l.get('qty_priced',''),library_old_USD=l.get('display_usd',''),
            Global_old_SKU=g.get('supplier_part',''),Global_old_units=g.get('qty_priced',''),
            Global_old_USD=D(g['extended_usd'])+D(g['shown_extra_usd']) if g else '',
            current_pool_units=n.get('preorder',''),pool_public_USD=n.get('preorder_USD',''),
            same_library_qty=int(l['qty_priced'])==need if n and l.get('qty_priced') else '',
            Global_vs_preorder_qty=int(g['qty_priced'])==need if n and g else '',
            Global_need=global_need,same_Global_qty=int(g['qty_priced'])==global_need if n and g else '',
            presale=pre if n else '',overseas=stock if n else '',check=challenge if n else '',
            max_rate_units=max_need if n else '',max_rate_USD=max_cost if n else '',
            added_rate_units=add_need if n else '',added_rate_USD=add_cost if n else '',
            allocation='',status='HOLD'))
    save('history-HOLD.csv',rows,write)
    active=[r for r in rows if r['now']]
    for field in ('pool_public_USD','max_rate_USD','added_rate_USD'):
        print(field,sum(D(r[field]) for r in active))
    print(Counter(r['compared'] for r in rows),Counter(r['check'] for r in active))
    print('common refs with same MPN',sum(r['same_ref_mpn'] for r in rows),
          'changed',sum(a[r]!=b[r] for r in a.keys()&b.keys()),'removed',len(a.keys()-b.keys()),
          'added',len(b.keys()-a.keys()))
    for f in ('same_library_qty','same_Global_qty'):
        print(f,Counter(r[f] for r in active))
    source=(E/'cad/GR86_Rev1.kicad_pcb').read_text()
    print('minimum native annulus, mm',drill_check(source))
    # A 0.20/0.40 substitution must not hide behind an unchanged tool count.
    bad = re.sub(r'\(size 0\.6\)(\s+\(drill 0\.2\))',r'(size 0.4)\1',source,count=1)
    try:
        drill_check(bad)
    except ValueError:
        pass
    else:
        raise ValueError('accepted smaller annulus')


if __name__=='__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--write',action='store_true')
    reconcile(ap.parse_args().write)

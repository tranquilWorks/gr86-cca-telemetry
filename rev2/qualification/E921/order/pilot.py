"""Independently reconcile the fabrication BOM with the newest public review.
Cost alternatives are questions for JLC, never allocations or supplier quotes.
"""
import argparse
import csv
from collections import Counter
from datetime import date
from decimal import Decimal as D
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
import sys
import tempfile

O = Path(__file__).resolve().parent
E = O.parent
F = E/'factory'
Q = E/'quote'
CAPTURE = O/'public-20261226-2357.csv'
OBSERVED = date(2026,12,26)
sys.path.insert(0, str(E.parents[1]/'reviews/B3-E9/1eaaa67/tools'))
import procurement
import brief


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        obj = csv.DictReader(f, strict=True)
        rows = list(obj)
        require(rows and len(set(obj.fieldnames)) == len(obj.fieldnames)
                and all(None not in r and None not in r.values() for r in rows), 'ragged '+path.name)
        return rows


def keyed(rows, field):
    index = {r[field]:r for r in rows}
    require('' not in index and len(index) == len(rows), 'empty or duplicate '+field)
    return index


def index(path, field='ref'):
    return keyed(read(path),field)


def save(name, records, write):
    if isinstance(records, list):
        s = StringIO()
        w = csv.DictWriter(s,fieldnames=records[0],lineterminator='\n')
        w.writeheader()
        w.writerows(records)
        records = s.getvalue().encode()
    elif isinstance(records, dict):
        records = (json.dumps(records,indent=2,sort_keys=True,ensure_ascii=False,default=str)+'\n').encode()
    path = O/name
    if write:
        path.write_bytes(records)
    require(records == path.read_bytes(), 'stale '+name)


def population():
    lots = index(F/'lots-HOLD.csv','mpn')
    search = index(F/'intake-20261226-HOLD.csv','mpn')
    positions = index(F/'positions-HOLD.csv')
    machine = index(Q/'CPL-HOLD.csv','Designator')
    datums = index(Q/'datums-HOLD.csv')
    process = index(F/'process-HOLD.csv')
    intended = {ref for ref,x in process.items() if x['role'].startswith('FACTORY_')}
    require(intended == machine.keys() == positions.keys() == datums.keys()
            and len(intended)==450, 'factory coverage')
    require({r for r,p in process.items() if p['role']=='OWNER'}=={'U401'}
            and process['U401']['mpn']=='PA1616D' and process['C407']['role']=='FACTORY_THT'
            and sum(r['role']=='DNP' for r in process.values())==5,'manual work outside contract')
    require(lots.keys()==search.keys() and len(lots)==217, 'line map')
    seen = set()
    counts = Counter()
    for b in read(Q/'BOM-HOLD.csv'):
        refs = b['Designator'].split(',')
        mpn = b['Manufacturer Part Number']
        p = search[mpn]
        require(b['JLCPCB Part #']==p['public_lookup'] and b['Manufacturer']==lots[mpn]['maker']
                and len(refs)==int(b['Quantity']), 'BOM identity '+mpn)
        for ref in refs:
            require(ref in intended and ref not in seen and ref in p['refs'].split(), 'placement '+ref)
            seen.add(ref)
            counts[mpn] += 1
            x, y, z, k = positions[ref], machine[ref], datums[ref], process[ref]
            require(x['mpn']==k['mpn']==mpn and x['role']==k['role']==lots[mpn]['assembly']
                    and x['native_footprint'].split(':')[-1]==b['Footprint'], 'site changed '+ref)
            require(x['side']==y['Layer'].lower() and k['face']==z['face']=={'top':'F','bottom':'B'}[x['side']]
                    and D(x['x_mm'])==D(z['native_x_mm']) and D(x['y_mm'])==D(z['native_y_mm'])
                    and D(y['Mid X'])==D(z['envelope_center_x_mm'])
                    and D(y['Mid Y'])==D(z['envelope_center_y_mm'])
                    and D(x['native_rotation_deg'])==D(z['native_angle_deg'])
                    and 0 <= D(y['Rotation']) < 360
                    and (D(y['Rotation'])-D(x['native_rotation_deg']))%360==0,'CPL datum '+ref)
    require(seen==intended and counts.keys()==lots.keys() and all(counts[m]==int(r['per_start'])
            and set(r['refs'].split())==set(search[m]['refs'].split()) for m,r in lots.items()),'net population')
    return lots,search,process


def breaks(part):
    # Quantities are integral. Source prices are exact decimal amounts per piece.
    levels=[]
    for entry in part['price_USD'].split('|'):
        lo,hi,unit = entry.split(':')
        require(re.fullmatch(r'[0-9]+(?:\.[0-9]+)?',unit) and D(unit)>0, 'invalid price')
        levels.append((int(lo),int(hi),D(unit)))
    require(levels[0][0]==1 and levels[-1][1]==-1
            and all(a<=b and b+1==c for (a,b,_),(c,_,_) in zip(levels,levels[1:])), 'price bands')
    return levels


def best(levels,need,available=None):
    # For positive flat prices only the first feasible integer of a band can win.
    at_min = next(p*need for lo,hi,p in levels if lo<=need and (hi<0 or hi>=need))
    bids = [(p*max(lo,need),max(lo,need)) for lo,hi,p in levels
            if (hi<0 or hi>=need) and (available is None or max(lo,need)<=available)]
    price,units = min(bids)
    require(price<=at_min and units>=need,'tier optimizer')
    return at_min,price,units


def demand(r, part, setups, boards, reserve=False):
    require(boards>=2 and setups in (1,2) and (setups==1 or boards==25), 'start size')
    loss=max(int(part['lossNumber']),int(r['historical_loss_each'] or 0))
    floor=max(int(part['leastPatchNumber']),int(r['historical_setup_floor'] or 0))
    moq=max(int(part['preMinPurchaseNum']),int(r['historical_moq'] or 0))
    per=int(r['per_start'])
    net=boards*per
    use=max(net+loss,floor)
    # One annual minimum package per line, rounded up, as a storage sensitivity.
    stored=(3*int(part['reel'])+9999)//10000 if reserve else 0
    pooled=setups*use+stored
    return dict(net_per_start=net,loss_per_start=loss,min_per_start=floor,preorder_floor=moq,
                assembly_each=use,reserve=stored,required=pooled,preorder=max(pooled,moq))


def trial(r,p,counts):
    hint=int(p['canPresaleNumber'])
    need=counts['required']
    # A visible counter never proves orderability. Only model a no-purchase-MOQ
    # alternative when the entire run fits a single enabled extended line.
    direct=p['library']=='expand' and p['isBuyComponent']=='1' and hint>=need
    levels=breaks(p)
    pre,scaled,n=best(levels,counts['preorder'])
    path='confirm in-stock' if direct else 'price preorder or Global'
    if p['isBuyComponent']!='1':
        path='resolve buy block'
    if direct:
        base,price,buy=best(levels,need,hint)
        if scaled<price:
            # A higher tier can be cheaper while exceeding the public counter.
            # Do not credit a larger in-stock allocation than the one observed.
            path='confirm in-stock and quote break'
    else:
        base,price,buy=pre,scaled,n
    return dict(hint_scope=path,short_of_preorder=max(0,counts['preorder']-hint),
                short_of_setup=max(0,need-hint),preorder_USD=pre,break_units=n,break_USD=scaled,
                trial_units=buy,trial_USD=price,conditional_saving_USD=scaled-price,
                excess_beyond_setup=buy-need,Global_if_two_short=need+2)


def assemble(process, lookup, lots):
    # The two foil faces share some reels. Keep the charge basis explicit.
    smt = [p for p in process.values() if p['role']=='FACTORY_SMT']
    feeders = len({p['mpn'] for p in smt})
    sides = len({(p['mpn'],p['face']) for p in smt})
    joints = sum(int(x['numbered_pads']) for x in read(F/'landmarks-HOLD.csv')
                 if x['role']=='FACTORY_SMT')-sum(int(p['thru']) for p in smt)
    secondary = len(read(E/'checks/manual-joints-HOLD.csv'))
    flag=set()
    screen=set()
    for m,p in lookup.items():
        refs=lots[m]['refs'].split()
        if p['xray']=='True':
            flag.update(refs)
        if re.search(r'QFN|SON|DFN|LGA|BGA|-EP',p['package']):
            screen.update(refs)
    require((feeders,sides,joints,secondary)==(211,243,1277,52) and flag=={'U1301'}
            and flag<screen and len(screen)==11 and 'U201' not in screen,'fee identity')
    return dict(feeders=feeders,by_face=sides,smt=joints,manual=secondary,flag=sorted(flag),
                leadless=sorted(screen),extra=sorted(screen|{'U201'}))


def fees(coverage,starts,qty,profile):
    boards=qty*starts
    sites=len(coverage[profile])
    feeders=coverage['by_face' if profile=='extra' else 'feeders']
    inspected=sites*qty
    require(2<=qty<=25 and qty*coverage['smt']<=50000 and qty*coverage['manual']<=10000,
            'outside quoted fee tiers')
    xray=next(D(p) for cap,p in ((10,'1.64'),(50,'.82'),(200,'.49'),(500,'.33')) if inspected<=cap)
    return dict(setup=D('51.12')*starts,stencil=D('16.42')*starts,hand=D('3.58')*starts,
                feeders=D('1.53')*feeders*starts,SMT=D('.0016')*coverage['smt']*boards,
                secondary=D('.0164')*coverage['manual']*boards,review=D('.45')*starts,
                packing=D('.50')*starts+D('.00003')*D('120.8')*D('99')*boards/100,
                xray=xray*inspected*starts,fixture=D('16.42')*starts if profile=='extra' else D(0))


def case(name,starts,qty,items,coverage):
    result=[]
    boards=qty*starts
    require(len(items)==217 and len({r['mpn'] for r in items})==217,'case coverage')
    for basis in ['preorder','break','trial']:
        parts=sum(r[basis+'_USD'] for r in items)
        for profile in ['flag','leadless','extra']:
            f=fees(coverage,starts,qty,profile)
            # One price source, single date and tier even when stock does not cover the count.
            gps=D('17.96' if qty>=10 else '19.95')*boards
            subtotal=parts+gps+sum(f.values())
            unknown='barePCB tooling premiumStencil additionalInspection store MSL freight duty tax programming test rework accessories harness landed_USD'.split()
            result.append(dict(plan=name,starts=starts,assembled=boards,component_basis=basis,
                               fee_basis=profile,parts_USD=parts,owner_U401_USD=gps,**f,subtotal_USD=subtotal,
                               subtotal_each_USD=round(subtotal/boards,6),above150_each_USD=round(subtotal/boards-150,6),
                               GNSS_short=max(0,boards-14),**{k:'' for k in unknown},status='HOLD'))
    return result


def build(write=False):
    lots,search,process=population()
    current=index(CAPTURE,'code')
    prior=index(E/'sourcing/recheck-HOLD.csv','code')
    lookup={m:current[x['public_lookup']] for m,x in search.items()}
    require(current.keys()==prior.keys()=={p['code'] for p in lookup.values()} and len(current)==217,'capture map')
    require(all(p['observed_UTC']==OBSERVED.isoformat() and p['status']=='HOLD' for p in current.values()),'date')
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)/'triage'
        info=procurement.compare(F/'lots-HOLD.csv', F/'intake-20261226-HOLD.csv',
                                 CAPTURE,None,OBSERVED,folder)
        brief.brief(folder)
        require(info['status']=='HOLD' and info['unquoted']==217,'supplier evidence state')
        save('triage-HOLD.csv',(folder/'queue.csv').read_bytes(),write)
        results=index(folder/'report.csv','mpn')
    coverage=assemble(process,lookup,lots)
    summary=[]
    tables={}
    totals=[]
    for title,qty,starts,reserve in [('pilot2',2,1,False),('pilot5',5,1,False),('lot25',25,1,False),
                                     ('pooled',25,2,False),('stored',25,2,True)]:
        rows=[]
        for m,l in lots.items():
            pub=lookup[m]
            c=demand(l,pub,starts,qty,reserve)
            plan=trial(l,pub,c)
            if title in ('lot25','pooled'):
                k='A' if starts==1 else 'pool'
                require(plan['preorder_USD']==D(results[m]['USD_'+k])
                        and c['preorder']==int(results[m]['buy_'+k]), 'independent reconciliation '+m)
            ref=results[m]
            rows.append(dict(mpn=m,refs=l['refs'],code=pub['code'],public_hint=pub['canPresaleNumber'],
                        buy=pub['isBuyComponent'],**c,**plan,process=pub['process'],
                        identity_process='|'.join(k for k in ref['issues'].split('|') if 'HINT_SHORT' not in k),
                        global_search=search[m]['exact_Global_key'],confirmed_units='',actual_USD='',status='HOLD'))
        rows.sort(key=lambda r:(r['buy']!='0','OEM_TRACE_MISSING' not in r['identity_process'],
                                 'AUTOMATED_SMT_UNCONFIRMED' not in r['identity_process'],
                                 not r['short_of_setup'],-r['trial_USD'],r['mpn']))
        tables[title]={r['mpn']:r for r in rows}
        save(title+'-HOLD.csv',rows,write)
        totals.extend(case(title,starts,qty,rows,coverage))
        summary.append(dict(plan=title,short_preorder=sum(r['short_of_preorder']>0 for r in rows),
                            short_setup=sum(r['short_of_setup']>0 for r in rows),
                            direct_trial=sum(r['hint_scope'].startswith('confirm') for r in rows),
                            disabled=sum(r['buy']!='1' for r in rows),quotes=0,status='HOLD'))
    # Separate starts require separate stock or a documented allocation for both.
    # Test one counter once and reprice one planner's choice across both starts.
    independent=[]
    blend=[]
    for m,r in tables['lot25'].items():
        p=lookup[m]
        both=dict(r,preorder_USD=2*r['preorder_USD'],break_USD=2*r['break_USD'])
        candidate=best(breaks(p),r['required'],int(p['canPresaleNumber'])//2) if (
            p['isBuyComponent']=='1' and p['library']=='expand'
            and int(p['canPresaleNumber'])>=2*r['required']) else None
        both['trial_USD']=2*candidate[1] if candidate else both['break_USD']
        require(both['preorder_USD']==D(results[m]['USD_separate']), 'two starts '+m)
        independent.append(both)
        pooled=tables['stored'][m]
        choose=pooled['trial_USD']<=both['trial_USD']
        blend.append(dict(mpn=m,refs=r['refs'],code=r['code'],direct_two_starts=candidate is not None,
                          separate_each=candidate[2] if candidate else r['break_units'],
                          pooled_incl_storage=pooled['trial_units'],separate_USD=both['trial_USD'],
                          stored_USD=pooled['trial_USD'],trial='stored' if choose else 'separate',
                          trial_USD=min(pooled['trial_USD'],both['trial_USD']),
                          preorder_USD=min(pooled['preorder_USD'],both['preorder_USD']),
                          break_USD=min(pooled['break_USD'],both['break_USD']),actual_USD='',status='HOLD'))
    save('mix-HOLD.csv',blend,write)
    totals.extend(case('separate',2,25,independent,coverage))
    totals.extend(case('mix',2,25,blend,coverage))
    save('cost-HOLD.csv',totals,write)
    save('coverage-HOLD.csv',summary,write)
    info['fee_population']=coverage
    info['vs_previous_read']={k:sum(r[k]!=prior[c][k] for c,r in current.items()) for k in prior['C1331247']
                              if k not in ('page_sha256','observed_UTC')}
    info['population']={x:sha256((Q/x).read_bytes()).hexdigest()
                        for x in ('BOM-HOLD.csv','CPL-HOLD.csv','datums-HOLD.csv','HOLD.sha256')}
    save('estimate-HOLD.json',info,write)
    for r in totals:
        if r['fee_basis']=='leadless' and r['component_basis'] in ('preorder','trial'):
            print(r['plan'],r['component_basis'],r['parts_USD'],r['subtotal_each_USD'])


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--write',action='store_true')
    build(ap.parse_args().write)

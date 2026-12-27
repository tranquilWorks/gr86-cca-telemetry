"""Offline intake of one priced pilot. Never submits a design or grants approval."""
import argparse
from datetime import date,datetime,timezone
from decimal import Decimal as D
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from pilot import E,Q,F,population,index,require
sys.path.insert(0,str(F))
import intake
import catalogue

COSTS = ('bare_board setup feeders extended stencil SMT secondary Xray fixture '
         'other_inspection component_fees programming test owner_U401 packing storage '
         'freight duty tax other').split()
ASSEMBLY = ('exact_stack vias panel stencil dry_lands polarity orientations '
            'secondary C407_install_and_ship J1201_stakes').split()
SCOPE = ('mpn manufacturer search_code fitted factory_process refs').split()
BOARDS = (2,5,25)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def template(n):
    require(type(n) is int and n in BOARDS,'unsupported scenario')
    sealed={}
    for line in (Q/'HOLD.sha256').read_text().splitlines():
        fingerprint,name=line.split('  ')
        require(Path(name).name==name and name not in sealed and not (Q/name).is_symlink()
                and digest(Q/name)==fingerprint,'stale fabrication inputs')
        sealed[name]=fingerprint
    require(set(sealed)=={'BOM-HOLD.csv','CPL-HOLD.csv','CAM-HOLD.zip','datums-HOLD.csv',
                           'electrical-HOLD.d356','fill-HOLD.csv','readback-HOLD.json','stack-HOLD.csv'}
            and json.loads((Q/'readback-HOLD.json').read_text())['pcb_sha256']==digest(E/'cad/GR86_Rev1.kicad_pcb'),
            'wrong artwork')
    lots,search,_=population()
    lines=[]
    for m,x in sorted(lots.items()):
        fixed=dict(mpn=m,manufacturer=x['maker'],search_code=search[m]['public_lookup'],
                   fitted=n*int(x['per_start']),factory_process=x['assembly'],refs=x['refs'])
        decisions={k:'' for k,v in catalogue.decisions(x['refs']).items() if v}
        lines.append(dict(**fixed,exceptions=decisions,**dict.fromkeys(('route sku supplier_package verified expiry '
            'orderable MOQ pack setup_min loss quantity allocation date_code lot usable_through '
            'intake_id OEM_exact in_production process_accepted extended_USD evidence_sha256').split(),'')))
    overlay=[]
    for ref,x in sorted(index(Q/'datums-HOLD.csv').items()):
        overlay.append(dict(ref=ref,datum_pad=x['pad'],side='',x_mm='',y_mm='',mapped_degrees='',
                            pad_x_mm='',pad_y_mm='',accepted=''))
    return dict(native_sha256=digest(E/'cad/GR86_Rev1.kicad_pcb'),
                request_sha256=digest(E/'order/inquiry-HOLD.csv'),
                package_sha256=digest(Q/'HOLD.sha256'),currency='USD',boards=n,
                customer_solder='U401 PA1616D',verified='',expiry='',purchase='',build='',
                quote_sha256='',overlay_sha256='',owner_offer_sha256='',owner_quantity='',
                supplier_acceptance=dict.fromkeys(ASSEMBLY,''),USD=dict.fromkeys(COSTS,''),
                total_USD='',items=lines,overlay=overlay)


def unique(entries):
    result={}
    for k,v in entries:
        require(k not in result,'duplicate JSON key')
        result[k]=v
    return result


def amounts(s):
    require(type(s) is str and re.fullmatch(r'(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,6})?',s),'unpriced')
    return D(s)


def day(s):
    require(type(s) is str and re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}',s),'missing date')
    return date.fromisoformat(s)


def fields(d, sample):
    require(type(d) is dict and d.keys()==sample.keys(),'schema')


def keyed(rows,k):
    require(type(rows) is list,'list required')
    entries=unique((x[k],x) for x in rows)
    require('' not in entries,'empty key')
    return entries


def validate(obj,evidence,today,model):
    fields(obj,model)
    for k in ('native_sha256','package_sha256','request_sha256','currency','boards','customer_solder'):
        require(type(obj[k])==type(model[k]) and obj[k]==model[k],'wrong '+k)
    n=obj['boards']
    require(day(obj['verified'])<=today<=day(obj['purchase'])<=day(obj['expiry'])
            and day(obj['purchase'])<=day(obj['build']), 'offer window')
    require(obj['supplier_acceptance']==dict.fromkeys(ASSEMBLY,'CONFIRMED'),'missing assembly decision')
    require(intake.quantity(obj['owner_quantity'])>=n,'U401 not covered')
    receipts=set()
    def receipt(sha):
        require(type(sha) is str and re.fullmatch('[0-9a-f]{64}',sha),'invalid evidence reference')
        if sha not in receipts:
            p=evidence/sha
            require(p.is_file() and not p.is_symlink() and p.stat().st_size>0 and digest(p)==sha
                    and p.read_bytes().strip(),
                    'missing, linked or altered evidence')
            receipts.add(sha)
    for k in ('quote_sha256','overlay_sha256','owner_offer_sha256'):
        receipt(obj[k])
    fees=obj['USD']
    fields(fees,model['USD'])
    total=sum(amounts(v) for v in fees.values())
    require(amounts(fees['owner_U401'])>0,'unpriced owner part')
    allocations=set()
    skus=set()
    expected=keyed(model['items'],'mpn')
    actual=keyed(obj['items'],'mpn')
    require(actual.keys()==expected.keys(),'unpriced or substituted MPN')
    codes={t:m for m,x in expected.items() for t in intake.allocation_signatures(x['search_code'])}
    for m,line in actual.items():
        x=expected[m]
        fields(line,x)
        require(all(type(line[k])==type(x[k]) and x[k]==line[k] for k in SCOPE),'wrong item identity')
        require(line['route'] in intake.ROUTES,'unknown sourcing route')
        require(all(line[k]=='CONFIRMED' for k in ('OEM_exact','in_production','process_accepted')),
                'missing lifecycle, identity or process')
        require(line['exceptions']==dict.fromkeys(x['exceptions'],'CONFIRMED'),
                'missing or unexpected factory exception')
        if line['route']!='JLC_GLOBAL':
            require(line['sku']==x['search_code'],'library mapping')
        sku=intake.allocation_signatures(line['sku'])
        require(skus.isdisjoint(sku) and all(codes.get(t,m)==m for t in sku),'ambiguous SKU')
        skus.update(sku)
        allocation=intake.allocation_signatures(line['allocation'])
        require(allocations.isdisjoint(allocation),'reused allocation')
        allocations.update(allocation)
        for k in ('intake_id','lot','date_code','supplier_package','sku','allocation'):
            intake.trace_value(line[k])
        require(day(line['verified'])<=today<=day(obj['purchase'])<=day(line['expiry'])
                and day(obj['build'])<=day(line['usable_through']),'expired allocation')
        orderable,moq,pack,minimum,loss,count=(intake.quantity(line[k]) for k in
            ('orderable','MOQ','pack','setup_min','loss','quantity'))
        minimum_buy=intake.round_pack(line['fitted'],loss,minimum,moq,pack)
        require(minimum_buy<=count<=orderable and count%pack==0,'short allocation or wrong multiple')
        cost=amounts(line['extended_USD'])
        require(cost>0,'unpriced line')
        total+=cost
        receipt(line['evidence_sha256'])
    require(total==amounts(obj['total_USD']),'cash mismatch')
    plan=keyed(model['overlay'],'ref')
    overlay=keyed(obj['overlay'],'ref')
    require(plan.keys()==overlay.keys(),'placement coverage')
    datums=index(Q/'datums-HOLD.csv')
    for ref,x in overlay.items():
        fields(x,plan[ref])
        p=datums[ref]
        require(x['side']==p['face'] and x['datum_pad']==p['pad'] and x['accepted']=='CONFIRMED',
                'side, pad or approval mismatch')
        # Compare the supplier's inverse-mapped board-frame overlay with the
        # placement drawing, including the offset of any asymmetric package.
        # A proposed correction needs a new matching packet before automatic reconciliation.
        for key,col in (('x_mm','envelope_center_x_mm'),('y_mm','envelope_center_y_mm'),
                        ('pad_x_mm','pad_x_mm'),('pad_y_mm','pad_y_mm'),('mapped_degrees','native_angle_deg')):
            require(type(x[key]) is str and re.fullmatch(r'-?[0-9]{1,5}(?:\.[0-9]{1,9})?',x[key]),
                    'missing placement coordinate')
            delta=D(x[key])-D(p[col])
            require((delta%360 if key=='mapped_degrees' else delta)==0,'overlay mismatch')
    return total


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('boards',type=int,choices=BOARDS)
    mode=ap.add_mutually_exclusive_group(required=True)
    mode.add_argument('--template',type=Path)
    mode.add_argument('--review',type=Path)
    args=ap.parse_args()
    target=args.template or args.review
    require(not target.is_symlink() and not target.resolve().is_relative_to(E.parents[2]),
            'use a private directory outside Git')
    model=template(args.boards)
    if args.template:
        target.mkdir(mode=0o700)
        (target/'receipts').mkdir(mode=0o700)
        (target/'pilot.json').write_text(json.dumps(model,ensure_ascii=False,indent=2)+'\n')
    else:
        path=target/'pilot.json'
        evidence=target/'receipts'
        require(not path.is_symlink() and not evidence.is_symlink(),'symlink')
        obj=json.loads(path.read_bytes(),object_pairs_hook=unique)
        total=validate(obj,evidence,datetime.now(timezone.utc).date(),model)
        print('Arithmetic and coverage reconciled. USD',total,'for',args.boards,'boards.')
        print('HOLD. Review the actual source receipts, authority, design gates and physical qualification.')


if __name__=='__main__':
    try:
        main()
    except (ValueError,KeyError,TypeError,OSError,ArithmeticError) as exc:
        # Avoid echoing private contents or local identifiers into public logs.
        raise SystemExit('HOLD. Pilot evidence incomplete or inconsistent ('+type(exc).__name__+').')

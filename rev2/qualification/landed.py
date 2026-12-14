"""Calculate A12 per-good-unit margin from a single returned quote and yield lot.

Use a separate directory per lot. material.csv follows the E6 material
columns, with pcb set to the selected copper revision and dated supplier
evidence. lot.json contains pcb, lot_id, units, good_units, price_USD,
warranty_per_good_USD, target_margin_fraction and the named lot charges.
Each charge is an object with USD, quoted_on, expires, supplier, proof_path
and proof_sha256. Explicitly include zero-cost bundled lines. Attach the
yield and commercial decisions as lot-level proof_path and proof_sha256.
Supply quoted_on in each material row or via material_quoted_on on the lot.
The result checks arithmetic, dates and file linkage. It cannot approve
a quote, verify yield or authorize a purchase.
"""
import argparse
import csv
from datetime import date
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
E6 = ROOT.parent/'reviews/ASC-R2D-B3-E6-engineering'
CHARGES = ('pcb_build','stencil','assembly','programming','owner_parts_and_labor',
           'test_and_rework','enclosure','freight_and_duties')
LOTS = {1:'article',5:'pilot',25:'production',50:'production'}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def money(v):
    x = Decimal(str(v))
    require(x.is_finite() and x >= 0, 'Invalid cost or target')
    return x


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def proof(folder, row):
    path = (folder/row['proof_path']).resolve()
    require(path.is_relative_to(folder) and path.is_file() and path.stat().st_size>0
            and digest(path)==row['proof_sha256'], 'Invalid supporting record')


def calculate(folder, revision, today=None):
    folder = folder.resolve()
    today = today or date.today()
    pcb = digest(revision/'cad/GR86_Rev1.kicad_pcb')
    lot = json.loads((folder/'lot.json').read_text(),parse_float=Decimal)
    units, good = lot['units'], lot['good_units']
    require(type(units)==type(good)==int and units in LOTS and 0<good<=units, 'Lot or yield')
    require(lot['lot_id'].strip() and lot['pcb']==pcb, 'Lot identity')
    proof(folder,lot)

    def check_quote(q, fallback=None):
        require(q['supplier'].strip() and date.fromisoformat(q.get('quoted_on') or fallback)
                <=today<=date.fromisoformat(q['expires']), 'Undated or expired quote')
        proof(folder,q)

    charges = lot['charges']
    require(set(charges)==set(CHARGES), 'Missing or unknown landed cost')
    for q in charges.values():
        check_quote(q)
    other = sum(money(q['USD']) for q in charges.values())

    with (E6/'forms/material.csv').open(newline='') as f:
        baseline = {r['mpn']:r for r in csv.DictReader(f)}
    require(len(baseline)==138, 'Changed material inventory')
    material = Decimal(0)
    with (folder/'material.csv').open(newline='') as f:
        for q in csv.DictReader(f):
            ref = baseline.pop(q['mpn'],None)
            require(ref and q['pcb']==pcb and q['confirmed_mpn']==ref['mpn']
                    and all(q[k]==ref[k] for k in ('manufacturer','refs','code')),
                    'Changed, duplicate or unconfirmed part '+q['mpn'])
            require(q['disposition']=='PASS' and q['reviewer'].strip() and q['lot_trace'].strip()
                    and int(q['lead_days'])>=0, 'Missing material review '+q['mpn'])
            check_quote(q,lot.get('material_quoted_on'))
            loss, minimum, reserved = (int(q[k]) for k in ('feeder_loss','MOQ','allocated'))
            need = max(minimum,int(ref['net_'+str(units)])+loss)
            price = money(q['unit_USD'])
            require(loss>=0 and minimum>=1 and reserved>=need and price>0,
                    'Allocation or cost shortfall '+q['mpn'])
            material += need*price
    require(not baseline, 'Missing material lines')
    price = money(lot['price_USD'])
    warranty = money(lot['warranty_per_good_USD'])
    target = money(lot['target_margin_fraction'])
    require(price>0 and target<1,'Invalid sale or margin')
    landed = (material+other)/good
    net = price-warranty-landed
    return dict(pcb=pcb,lot_id=lot['lot_id'],stage=LOTS[units],yield_fraction=Decimal(good)/units,
                landed_per_good=landed,after_warranty_USD=net,margin_fraction=net/price,
                minimum_price_USD=(landed+warranty)/(1-target),target_met=net>=target*price)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('revision',choices=['E6','E7','E8'])
    args=parser.parse_args()
    try:
        result=calculate(args.folder,E6 if args.revision=='E6' else ROOT/args.revision)
        print(json.dumps(result,indent=2,default=str))
        if not result['target_met']:
            parser.exit(2,'Margin below target\n')
    except (KeyError, ValueError, TypeError, OSError, ArithmeticError) as exc:
        parser.exit(1,str(exc)+'\n')


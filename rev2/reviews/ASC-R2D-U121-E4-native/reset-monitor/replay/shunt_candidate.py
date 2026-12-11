"""Fit the same-land 100 pF reference capacitor and audit its effect on all issued native decks."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import shutil

from issued import HASHES
from native import read, verify
from sheet import children
from softstart_issued import fit_native
from title_revision import update


def build(source, contract, out):
    cad = out / 'cad'
    shutil.copytree(source, cad, dirs_exist_ok=True)
    spec = json.loads(contract.read_text())
    old = spec['C130']
    assert old['value'] == '10n /50V C0G 1%' and old['mpn'] == 'GRM1885C1H103FA01D'
    mpn = 'C0603C101F5GACAUTO'
    label = '100p /50V C0G 1%'
    for filename in ('Power_5V.kicad_sch', 'GR86_Rev1.kicad_pcb'):
        path = cad / filename
        source_text = path.read_text()
        block, = [b for b in children(source_text) if b.startswith(('(footprint ', '(symbol ')) and '(property "Reference" "C130"' in b]
        edits = {
            'Value': (old['value'], label),
            'MPN': (old['mpn'], mpn),
            'SupplierMPN': (old['mpn'], mpn),
            'Manufacturer': ('Murata', 'KEMET'),
            'LCSC': ('C5299898', 'C3839226'),
            'Datasheet': ('https://www.murata.com/en-us/products/productdetail?partno='+old['mpn'], 'https://yageogroup.com/download/specsheet/'+mpn),
        }
        updated = block
        for field, (prior, new) in edits.items():
            prefix = '(property "'+field+'" "'
            assert updated.count(prefix+prior+'"') == 1
            updated = updated.replace(prefix+prior+'"', prefix+new+'"')
        text = source_text.replace(block, updated)
        if filename.endswith('.kicad_pcb'):
            assert text.count('GR86 R2D E4.22 TRIAL') == 1
            text = text.replace('GR86 R2D E4.22 TRIAL', 'GR86 R2D E4.24 TRIAL')
        path.write_text(text)
    update(cad, 'E4.24')
    old.update(mpn=mpn, value=label)
    (out/'contract.json').write_text(json.dumps(spec, indent=2)+'\n')


def issue(old_xml, xml, contract, corpus, previous, out):
    original, revised = read(old_xml), read(xml)
    verify(revised, json.loads(contract.read_text()))
    assert original.keys() == revised.keys() and original.unfitted == revised.unfitted
    assert [r for r in original if original[r] != revised[r]] == ['C130']
    assert original['C130'][2] == revised['C130'][2]
    with (previous/'issued.csv').open() as f:
        prior = {(r['source'], int(r['source_row'])):r['deck_sha256'] for r in csv.DictReader(f)}
    out.mkdir(parents=True, exist_ok=True)
    with (out/'issued.csv').open('w') as dest:
        writer = csv.writer(dest, lineterminator='\n')
        writer.writerow(['source', 'source_row', 'bank', 'deck_sha256', 'previous_hash'])
        for group, digest in HASHES.items():
            path = corpus / (group+'.csv')
            assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
            with path.open() as f:
                for i, row in enumerate(csv.DictReader(f), 1):
                    old_hash = prior[group, i]
                    old = (previous/old_hash/'board.cir').read_bytes()
                    assert hashlib.sha256(old).hexdigest() == old_hash
                    new = fit_native(revised, row)[0]
                    before, after = old.decode().splitlines(), new.splitlines()
                    diff = [(a,b) for a,b in zip(before, after) if a!=b]
                    assert len(before)==len(after) and len(diff)==1
                    a,b = [s.split() for s in diff[0]]
                    assert a[:3]==b[:3]==['Cshunt','rail','za'] and abs(float(a[3])/float(b[3])-100)<1e-10
                    key = hashlib.sha256(new.encode()).hexdigest()
                    destdir = out/key
                    destdir.mkdir(exist_ok=True)
                    (destdir/'board.cir').write_text(new)
                    writer.writerow([group, i, row['bank_start'], key, old_hash])


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(dest='mode', required=True)
    for name, args in [('build','source contract out'),('issue','old_xml xml contract corpus previous out')]:
        sub = cmd.add_parser(name)
        for arg in args.split():
            sub.add_argument(arg, type=Path)
    opts = vars(parser.parse_args())
    mode = opts.pop('mode')
    (build if mode=='build' else issue)(**opts)

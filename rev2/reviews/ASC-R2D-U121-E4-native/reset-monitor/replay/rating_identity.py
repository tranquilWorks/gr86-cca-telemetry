"""Bind a rating-only schematic correction to the exact previously measured transient fixtures."""
import argparse,csv,gzip,hashlib,json
from pathlib import Path
from averaged import deck
from cap_ratings import MPN,OLD,NEW
from issued import fixture,HASHES
from native import read,verify

def sha(data):return hashlib.sha256(data).hexdigest()
def run(a):
    parts=read(a.xml);old=read(a.before);verify(parts,json.loads(a.contract.read_text()));report=json.loads(a.ratings.read_text())
    refs={r for listed in report['sheets'].values() for r in listed}
    if old.keys()!=parts.keys() or {r for r in old if old[r]!=parts[r]}!=refs:raise ValueError('changed reference set')
    for r in refs:
        if old[r]!=(OLD,MPN,parts[r][2]) or parts[r][:2]!=(NEW,MPN):raise ValueError('changed population or wiring '+r)
    a.output.mkdir(parents=True,exist_ok=True)
    with (a.issued_run/'issued.csv').open() as f:index={(r['source'],int(r['source_row'])):r['deck_sha256'] for r in csv.DictReader(f)}
    totals={}
    with (a.output/'fixture-digests.csv.gz').open('wb') as out,gzip.GzipFile(fileobj=out,filename='',mode='wb',mtime=0) as log:
        log.write(b'suite,row,matched_sha256\n')
        for name,source_hash in HASHES.items():
            source=a.issued/(name+'.csv')
            if sha(source.read_bytes())!=source_hash:raise ValueError(name)
            with source.open() as f:
                for i,row in enumerate(csv.DictReader(f),1):
                    h=sha(fixture(parts,row)[0].encode())
                    if index.pop((name,i))!=h:raise ValueError((name,i))
                    log.write(f'{name},{i},{h}\n'.encode())
            totals[name]=i
        if index:raise ValueError('unused measured cases')
        with (a.local/'averaged.csv').open() as f:
            for i,row in enumerate(csv.DictReader(f),1):
                args=[row[k] for k in ('source_V','floor_V','initial_A','test_A','bank','profile')]
                def number(s):return float(s) if '.' in s else int(s)
                v,floor,load0,load,bank,profile=args
                circuit=deck(parts,number(v),number(floor),float(load),float(load0),int(bank),profile)
                saved=(a.local/'-'.join(args)/'board.cir').read_bytes()
                if saved!=circuit.encode():raise ValueError(args)
                log.write(f'local,{i},{sha(saved)}\n'.encode())
            totals['local']=i
    (a.output/'rating-identity.json').write_text(json.dumps({'verified_values_only':sorted(refs),'same_part_numbers_and_pins':True,'current_xml_sha256':sha(a.xml.read_bytes()),'prior_xml_sha256':sha(a.before.read_bytes()),'current_contract_sha256':sha(a.contract.read_bytes()),'previously_measured_decks_matched':totals},indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('before','xml','contract','ratings','issued','issued_run','local','output'):p.add_argument(k,type=Path)
    run(p.parse_args())

"""Assemble a private review directory. No supplier operations."""
import argparse,hashlib,json,os,re,tempfile,zipfile
from pathlib import Path

Q=Path(__file__).resolve().parent
E=Q.parent
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()

def fabrication(lines):
    files=set()
    pending={'BOM-HOLD.csv','CAM-HOLD.zip','CPL-HOLD.csv','datums-HOLD.csv',
             'electrical-HOLD.d356','fill-HOLD.csv','readback-HOLD.json','stack-HOLD.csv'}
    for line in lines:
        key,name=line.split('  ')
        assert name in pending and digest(Q/name)==key
        pending.remove(name)
        files.add(Q/name)
    assert not pending, sorted(pending)
    return files

def selection():
    lines=(Q/'HOLD.sha256').read_text().splitlines()
    files=fabrication(lines)
    # Challenge omissions, repeated items and foreign files even if their
    # hashes are correct. Also challenge a corrupted digest of the real map.
    entry,=[r for r in lines if r.endswith('  fill-HOLD.csv')]
    foreign=digest(Q/'README.md')+'  README.md'
    corrupt=('1' if entry[0]=='0' else '0')+entry[1:]
    for bad in ([s for s in lines if s!=entry],lines+[entry],lines+[foreign],
                [corrupt if s==entry else s for s in lines]):
        try: fabrication(bad)
        except AssertionError: continue
        raise AssertionError('accepted an invalid fabrication manifest')
    files.update({Q/'README.md',Q/'HOLD.sha256'})
    for source in (
        'checks/E921-HOLD.pdf','checks/placement-HOLD.pdf','factory/RFQ.md','factory/landmarks-HOLD.csv',
        'factory/stencil-HOLD.csv','factory/process-HOLD.csv','case/changed-HOLD.csv',
        'inspection/population-HOLD.csv','bench/first-article/ITP.md','bench/first-article/ATP.md',
        'bench/first-article/ROUTINE.md','sourcing/quantities-HOLD.csv','sourcing/priorities-HOLD.csv',
        'factory/response-20261226-HOLD.csv','factory/CATALOGUE.md','factory/MODELS.md',
        'README.md','VERIFY.md','interfaces/H2-HOLD.pdf','interfaces/contacts-HOLD.csv',
        'interfaces/README.md','interfaces/USB.md','audit/sheets-HOLD.csv','checks/placement-index-HOLD.csv',
        'images/README.md','images/build-check-HOLD.txt','images/provisioning-HOLD.json',
        'images/logger-blank-HOLD.zip','images/display-blank-HOLD.zip',
        'operator/SEQUENCE.md','operator/TRAVELER.md','operator/INTERLOCK.md',
        'bench/first-article/record.csv','bench/first-article/CAPTURES.md','bench/first-article/run-template.json',
        'power/README.md','power/BRANCH.md','power/MEASURE.md','display/EXPIRY.md','system/TRIP.md','dash-link/README.md',
        'power/prebias-HOLD.csv','display/monitor-phase-HOLD.csv','dash-link/sim/monitor-cadence-HOLD.csv',
        'power/admission-HOLD.csv','power/redrive-HOLD.csv','power/reverse-parts-20261227.csv',
        'dash-link/sim/monitor-cadence-incoming-HOLD.csv','dash-link/sim/monitor-cadence-alias-HOLD.csv',
        'dash-link/sim/monitor-fast-HOLD.csv',
        'case/WALL.md','inspection/README.md','inspection/CARD_SAG.md','access/README.md',
        'sourcing/DECISIONS.md','sourcing/ORDER.md',
        'design/STACK.md','checks/si/stack-HOLD.csv','checks/si/stack-extrema-HOLD.csv',
        'sourcing/mix-HOLD.csv','sourcing/scenarios-HOLD.csv','sourcing/sensitivity-HOLD.csv',
        'sourcing/public-HOLD.json','sourcing/recheck-HOLD.csv',
        'checks/si/stock-clock-HOLD.json','checks/si/stock-spi-HOLD.json','checks/si/stock-usb-HOLD.json',
        'checks/si/stock-control-HOLD.json','checks/si/stock-oil-HOLD.json','checks/si/stock-films-HOLD.json',
        'checks/si/stock-socket-HOLD.csv','checks/si/stock-mesh-HOLD.csv','checks/si/stock-wall-HOLD.csv',
        'checks/si/stock-dielectric-HOLD.csv',
        'order/public-20261226-2357.csv','order/README.md','order/public-20261227-0410.csv','order/coverage-HOLD.csv',
        'order/keys-HOLD.csv','order/triage-HOLD.csv','order/exceptions-HOLD.csv',
        'order/pilot2-HOLD.csv','order/pilot5-HOLD.csv','order/lot25-HOLD.csv',
        'order/pooled-HOLD.csv','order/stored-HOLD.csv','order/mix-HOLD.csv',
        'order/history-HOLD.csv','order/balances-20261227-HOLD.csv',
        'order/cost-HOLD.csv','order/estimate-HOLD.json',
        'order/ESTIMATOR-20261227-HOLD.csv','order/cash-HOLD.csv',
        'order/indices-20261227.csv','order/break-even-HOLD.csv',
        'sourcing/ten-sites-20261227.csv','sourcing/ten-fit-HOLD.csv','sourcing/ten-split-HOLD.csv',
        'interfaces/REFERENCE.md','interfaces/reference-cost-HOLD.csv','interfaces/reference-range-HOLD.csv',
        'interfaces/reference-load-HOLD.csv','interfaces/reference-cycles-HOLD.csv','interfaces/reference-dc-HOLD.csv',
        'interfaces/reference-coast-HOLD.csv','interfaces/reference-unplug-HOLD.csv',
    ):
        files.add(E/source)
    f=E/'factory/RFQ.md'
    rows=re.findall(r'^\| \[.+?\]\(([^)]+)\) \| \x60([0-9a-f]{64})\x60 \|$',f.read_text(),re.M)
    assert len(rows)>=20
    for filename,key in rows:
        path=(f.parent/filename).resolve()
        assert path.is_relative_to(E) and digest(path)==key,filename
        files.add(path)
    assert E/'cad/GR86_Rev1.kicad_pcb' in files and E/'factory/positions-HOLD.csv' in files
    r=json.loads((Q/'readback-HOLD.json').read_bytes())
    assert r['status']=='HOLD' and digest(E/'cad/GR86_Rev1.kicad_pcb')==r['pcb_sha256']
    with zipfile.ZipFile(Q/'CAM-HOLD.zip') as pack:
        assert len(pack.namelist())==len(r['films'])==15
        assert all(hashlib.sha256(pack.read(file)).hexdigest()==r['films'][file] for file in pack.namelist())
    assert all(p.is_file() and not p.is_symlink() and p.stat().st_size for p in files)
    return {p.relative_to(E).as_posix():digest(p) for p in sorted(files)}

def manifest(root,items):
    rows=[]
    for n,h in sorted(items.items()):
        file=root/n
        assert file.resolve().is_relative_to(root) and digest(file)==h
        rows.append(f'{h}  {n}\n')
    return ''.join(rows)

def archive(folder, output, items):
    # Package only the sealed review, including the internal instructions.
    # A fixed timestamp keeps separate clean checkouts byte-comparable.
    assert output.name.endswith('-HOLD.zip') and output.parent.is_dir()
    assert not output.resolve().is_relative_to(E.parents[2]) and not output.is_symlink()
    assert not output.resolve().is_relative_to(folder)
    hashes=dict(items)
    for name in ('START-HERE.md','HOLD.sha256'):
        hashes[name]=digest(folder/name)
    with zipfile.ZipFile(output,'x') as z:
        for name in sorted(hashes):
            entry=zipfile.ZipInfo(name)
            entry.external_attr=0o100600 << 16
            entry.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(entry,(folder/name).read_bytes())
    with zipfile.ZipFile(output) as z:
        assert z.namelist()==sorted(hashes)
        assert all(hashlib.sha256(z.read(name)).hexdigest()==value for name,value in hashes.items())
    print('Checked internal HOLD archive',len(hashes),digest(output))

def review(folder, destination=None):
    items=selection()
    text=manifest(E,items)
    assert (Q/'internal-HOLD.sha256').read_text()==text,'reconcile the reviewed manifest'
    assert not folder.exists() and not folder.is_symlink()
    assert not folder.resolve().is_relative_to(E.parents[2])
    folder.mkdir(mode=0o700)
    for name in items:
        file=folder/name
        file.parent.mkdir(parents=True,exist_ok=True)
        file.write_bytes((E/name).read_bytes())
    assert manifest(folder,items)==text
    (folder/'HOLD.sha256').write_text(text)
    (folder/'START-HERE.md').write_text('# Internal review only · E9.21 HOLD\n\n'
        'Start with [the order decision](README.md), [current cost and shortages](order/README.md), '
        '[power limits](power/MEASURE.md) and [factory index](quote/README.md) alongside the matching engineering tree. '
        'No submissions, manufacture, purchasing or programming. '
        'The native board here binds the quote inputs. Use the complete project in Git for editing. '
        'Historical references and linked instructions resolve in the repository.\n\n'
        'Verify from this folder with `sha256sum -c HOLD.sha256`. '
        'Only the eight entries in `quote/HOLD.sha256` are proposed fabrication inputs. '
        'The public stack trial is unselected. No alternate CAM is included.\n')
    print(len(items),'checked inputs, local review HOLD',hashlib.sha256(text.encode()).hexdigest())
    if destination is not None:
        archive(folder,destination,items)

if __name__=='__main__':
    assert __debug__
    os.umask(0o077)
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out',type=Path,help='new directory outside repository, private parent')
    ap.add_argument('--archive',type=Path,help='new internal review archive ending in -HOLD.zip outside repository')
    o=ap.parse_args()
    if o.out:
        assert not o.out.is_symlink()
        review(o.out.resolve(),o.archive)
    else:
        with tempfile.TemporaryDirectory() as d:review(Path(d)/'internal-HOLD',o.archive)

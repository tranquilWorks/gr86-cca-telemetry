"""E9.20 offline evidence replay. No procurement, power or physical disposition."""
import argparse
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from time import monotonic
from urllib.parse import unquote

E = Path(__file__).resolve().parent
R = E.parents[2]
REVIEW = R / 'rev2/reviews/B3-E9/7459032'
# No engineering record is silently resealed during verification.
PINS = {
    REVIEW / 'PERSISTENT.md': '4c8c073660c07dd67b0a6910d9065148f5f71968945ec78e981f9411dca3952b',
    REVIEW / 'INDEPENDENT.md': 'e69460c5aa7fd0b29bbc85f5d365947928dc95d04af1f26d32d2b6a4ddf4afa4',
    REVIEW / 'replay/MANIFEST.sha256': '686a93150485512b9f279bfcf55d1896651b7159d7d56e266683c8b679cee661',
    E.parent / 'E916/SHA256SUMS': 'c24523502730227b81c38f51100d1deea57cd5f4c1aa14c4378ba57f20452e74',
    E.parent / 'E917/SHA256SUMS': '32f71f82dc9284a93c47adc5f9afb8d489fb0dd1ac9317a0c92ae3e9c4544020',
    E.parent / 'E918/SHA256SUMS': 'c237d14357a41fa3fbbe8141c2efc9fe376cf47a09f1927426cf501ce0710912',
    E.parent / 'E919/SHA256SUMS': '655db8cb207c6fc251f6100a2e5c178befdfa291a948e19e9244736b8142ebfa',
    E / 'provenance/incoming.txt': '325a7d99224abcb0a7f75bb0ef86d1654e02a87a2156004c1310af2c2a76be39',
    E / 'cad/GR86_Rev1.kicad_pcb': '0f3bb50bfd050eca80fc35454d09e192c7d3ddb82fc44edd05978269dc381d2a',
    E / 'parts.json': '9b3cccec3ed5c3b9f7caea4bc1dc7a02a9fb6458cc1d3699372e53ee8b6e3a7e',
    E / 'placement.json': 'fb64d8e5afd99bec6e2deff0f372c3797df2a1e7244166f62ce3f78fd2386be6',
    E / 'checks/native.xml': '249441149c91a4bf1651e68289d8de2f4b877964873b237987b9611704e2bcc9',
    E / 'inspection/inspection-HOLD.sha256': '6abff7d89a0b821958a1c31b8e8c40a5a2c38aad1c3a670901ac7eaf5de2e720',
}
TREES = {
    'qualification/E9': 'a576d0bf82674cf92384fe4c27f157e2b2beba29',
    'qualification/E912': '9a0c5783ab2cbd8fff2ad932e291db378d6af21d',
    'qualification/E913': 'c86669ae021b219a9b6e173f3a81fd9aea3e728e',
    'qualification/E914': 'c4788eb2da0e4a4246e338f1e8b83dd280cc7049',
    'qualification/E915': '53ceb24135a8e9f851c0b8aaa4abf2d21c18c213',
    'qualification/E916': '934c942140c2ececceabed84948ad58d01eee080',
    'qualification/E917': 'fb71ea19dfed5e7b4e50a9693d5caa1132e65089',
    'qualification/E918': 'bf6eb7ee88afca31bd975e3e44716900ba6991bd',
    'qualification/E919': '24ba8b90e13b5f88a58c4e3de988a619a30927ac',
    'reviews/ASC-R2D-B3-E6-engineering/tools': 'eda1c7cc85f45c8244f63e0a6e9a81101caa4ff4',
    'reviews/B3-E9/8d9e71d': 'f25ca3584c271114bc5aee528ab1c38acc60afe5',
    'reviews/B3-E9/f4c8288': 'ad431376cd4d80d29939f8f623d0ee01a04db22c',
    'reviews/B3-E9/e6a6e9c': '60d5956a3f33c109df767fa6ef732d33ed1a0910',
    'reviews/B3-E9/54cac7d': '08f6577c1450208bfb833171bd1624c328818ece',
    'reviews/B3-E9/4633528': '14643cab04f7e1f511396305d973af73c50ec015',
    'reviews/B3-E9/7459032/replay': 'f11f010891ddb5af1daded08f2523bc420b409aa',
}

def require(test, reason):
    if not test:
        raise SystemExit('Verification failed at ' + str(reason))

def digest(path):
    return sha256(path.read_bytes()).hexdigest()

def listing():
    paths = sorted(E.rglob('*'), key=lambda p: p.relative_to(E).as_posix())
    for p in paths:
        rel = p.relative_to(E)
        require(not p.is_symlink(), ('unexpected symlink', rel))
        if p.is_dir() or rel == Path('SHA256SUMS'):
            continue
        require(p.is_file(), ('unexpected type', rel))
        if '__pycache__' in rel.parts and p.suffix == '.pyc':
            continue
        require(not any(c in rel.as_posix() for c in '\n\r\\'), rel)
        yield f'{digest(p)}  {rel.as_posix()}\n'

def inventory():
    exp = (E / 'SHA256SUMS').read_text().splitlines(keepends=True)
    actual = list(listing())
    if exp != actual:
        changes = sorted({s[66:].strip() for s in set(exp) ^ set(actual)})
        raise SystemExit('Inventory mismatch ' + str(changes[:15]))
    print('Matched', len(actual), 'E9.20 files including rejected controls', flush=True)

def history():
    for path, value in PINS.items():
        require(digest(path) == value, path.relative_to(R))
    require((R / '.git').exists(), 'full Git checkout for immutable tree comparisons')
    paths = ['rev2/' + path for path in TREES]
    hashes = subprocess.check_output(['git', 'rev-parse', *('HEAD:' + p for p in paths)],
                                     cwd=R, text=True).splitlines()
    for path, expected, actual in zip(paths, TREES.values(), hashes, strict=True):
        require(expected == actual, path)
    changes = subprocess.check_output(['git', 'status', '--porcelain', '--', *paths], cwd=R)
    require(not changes, changes[:800])
    for cwd, name in [(REVIEW / 'replay', 'MANIFEST.sha256'),
                      (E.parent / 'E919', 'SHA256SUMS'),
                      (E, 'inspection/inspection-HOLD.sha256')]:
        subprocess.run(['sha256sum', '--quiet', '-c', name], cwd=cwd, check=True)
    data = (E / 'provenance/incoming.txt').read_text()
    for marker in ('Reproduced E9.19 retry after terminal failure without removal.',
                   'Missing sequences 50 through 57, zero losses reported.', '5.724746',
                   '-0.109202', '47.946 uA > 45 uA', '200.681 mV > 20.856 mV',
                   'with display owner missing', '87 opens on 34 nets', '125 distinct pairs',
                   '22 16.44 28 16 5 932.815', '305.140', '280.496',
                   'Factory lines 163 placements 367 secondary joints 52 dry SMT lands 31'):
        require(marker in data, marker)
    require('Traceback' not in data and data.endswith('BASELINE_OK\n'), 'incoming control replay')
    print('Immutable trees, historical failure witnesses and identities match', flush=True)

def links():
    count, failures = 0, []
    docs = [*E.rglob('*.md'), REVIEW/'RESULTS.md', REVIEW/'PROGRESS.md', REVIEW/'PERSISTENT.md',
            REVIEW/'INDEPENDENT.md', REVIEW/'replay/README.md', R/'rev2/reviews/CURRENT.md']
    for p in docs:
        if E / 'firmware-source' in p.parents:
            continue  # Upstream guides assume a full firmware project.
        for link in re.findall(r'\]\(([^)\n]+)\)', p.read_text()):
            if link.startswith(('https://', 'http://', 'mailto:')):
                continue
            name, _, anchor = unquote(link).partition('#')
            dest = (p.parent/name).resolve() if name else p
            ok = dest.is_relative_to(R) and dest.exists()
            if ok and anchor and dest.suffix == '.md':
                heads = re.findall(r'^#+\s+(.+)$', dest.read_text(), re.M)
                slugs = [re.sub(r'[^\w -]', '', h.lower()).replace(' ', '-') for h in heads]
                ok = anchor in slugs
            if not ok:
                failures.append((str(p.relative_to(R)), link))
            count += 1
    require(not failures, failures[:40])
    print('Checked', count, 'local links and heading targets', flush=True)

def csvrows(name):
    with (E / name).open(newline='') as f:
        return list(csv.DictReader(f))

def physical():
    pcb = PINS[E / 'cad/GR86_Rev1.kicad_pcb']
    opens = csvrows('checks/open-delta-HOLD.csv')
    require(len(opens) == 34 and sum(int(r['E919']) for r in opens) == 87 and
            all(int(r['E920']) == 0 for r in opens), 'open transition')
    require(not csvrows('checks/unrouted-HOLD.csv'), 'unrouted connections')
    art = json.loads((E/'checks/plated-HOLD.json').read_bytes())
    require(art['pcb_sha256'] == pcb, 'film identity')
    for engine in ('K9', 'K10'):
        report = art[engine]
        require(report['nets'] == 301 and report['plated_barrels'] == 921 and
                all(not report[k] for k in ('opens', 'shorts', 'unmatched', 'unprobed_conductive_groups')),
                ('plated connectivity', engine))
    for filename in ('reflow', 'contact', 'si/spi-gates', 'si/coupled-gates', 'si/usb-step-gates'):
        item = json.loads((E / 'checks' / (filename + '-HOLD.json')).read_bytes())
        require(item['pcb_sha256'] == pcb and
                item['native_extract_sha256'] == art['native_extract_sha256'], filename)
    processes = csvrows('checks/outer-HOLD.csv')
    require(len(processes) == 8, 'outer process matrix')
    for item in processes:
        expected = 2 if (item['variant'], item['width_space_um']) == ('original pitch', '160') else 0
        require(int(item['clearance_misses']) == expected and
                all(int(item[k]) == 0 for k in ('width_misses', 'other_reports', 'opens', 'parity')),
                ('width, space and pitch control', item))
    parts = json.loads((E/'parts.json').read_bytes())
    bare = {r for r,v in parts.items() if not v['dnp'] and not v.get('Assembly')}
    require(bare == {'TP1001', 'TP1301'}, 'unnumbered assembly tags')
    pop = {r: v for r, v in parts.items() if not v['dnp'] and
           v.get('Assembly') not in (None, 'BARE_PCB', 'BARE PCB')}
    factory = {r for r, v in pop.items() if v['Assembly'].startswith('FACTORY_')}
    require(sum(v['Assembly']=='FACTORY_SMT' for v in pop.values()) == 399 and
            sum(v['Assembly']=='FACTORY_THT' for v in pop.values()) == 10 and
            len(factory) == 409 and set(pop) - factory == {'U401'} and pop['U401']['MPN'] == 'PA1616D',
            'assembly split')
    print('87 connections resolved, 0 opens, 409 factory placements, U401 only by owner', flush=True)

def replay(only, full, jobs, scratch):
    def execute(*argv):
        start = monotonic()
        print('>', *argv, flush=True)
        subprocess.run(argv, cwd=E, check=True, env=env)
        print('Completed', argv[1:], round(monotonic() - start, 2), 'seconds', flush=True)
    def py(path, *argv):
        execute(sys.executable, '-B', path, *argv)
    env = dict(os.environ, TMPDIR=str(scratch), TZ='UTC', LC_ALL='C', LANG='C',
               PYTHONDONTWRITEBYTECODE='1', PYTHONHASHSEED='0', OMP_NUM_THREADS='1',
               OPENBLAS_NUM_THREADS='1', SD_JOBS=str(jobs), EN_JOBS=str(jobs))
    for k in ('PYTHONOPTIMIZE', 'GR86_I05_CUSTODY', 'GR86_A08_RAW'):
        env.pop(k, None)
    if only in ('all', 'design'):
        py('design/compare.py')
        py('design/fit.py')
        py('design/prereg.py')
        if full:
            for name in ('tracker','disturbance'):
                execute(env['CAM'],'-B',f'design/{name}.py','--simulate','--jobs',str(jobs))
        else:
            py('design/tracker.py')
            py('design/disturbance.py')
        if full:
            execute('bash', 'design/replay.sh')
    if only in ('all', 'station'):
        execute('bash', 'tools/recheck_station.sh', '--rebuild' if full else '--quick')
    if only in ('all', 'main'):
        py('buck/verify.py', *(['--replay'] if full else []))
        for test in ('input_native', 'shape_check', 'ft_check', 'watch_check', 'edition'):
            py(f'buck/{test}.py')
        py('thermal/verify.py')
        if full:
            execute('bash', 'thermal/replay.sh', '--deep')
    if only in ('all', 'case'):
        py('case/verify.py', *(['--deep','--workers',str(jobs)] if full else []))
    if only in ('all', 'auxiliary'):
        py('auxiliary/report.py', *(['--spice'] if full else []))
        py('auxiliary/routed.py', *(['--jobs', str(jobs)] if full else ['--quick']), '--legacy')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--full', action='store_true', help='Regenerate selected evidence in scratch, including firmware builds for station')
    parser.add_argument('--group', choices=['all', 'design', 'station', 'main', 'auxiliary', 'case'], default='all')
    parser.add_argument('--jobs', type=int, default=4, help='Parallel workers for power studies')
    parser.add_argument('--list', action='store_true', help='Print the current candidate inventory only. Does not verify.')
    a = parser.parse_args()
    require(__debug__ and not os.environ.get('PYTHONOPTIMIZE'), 'Python assertions required')
    require(a.jobs > 0, 'positive worker count')
    if a.list:
        sys.stdout.writelines(listing())
        return
    inventory()
    history()
    links()
    physical()
    with tempfile.TemporaryDirectory(prefix='E920-') as scratch:
        replay(a.group, a.full, a.jobs, Path(scratch).resolve())
    inventory()
    print('Matched offline', 'full replay' if a.full else 'readback', a.group,
          'including expected adverse cases. Both production lots HOLD.', flush=True)

if __name__ == '__main__':
    main()

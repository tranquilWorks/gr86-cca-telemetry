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
    E / 'cad/GR86_Rev1.kicad_pcb': '6336da91507fb06dad61b83387dd0f436b414441b2adaa2e6e4bb6bb765d7328',
    E / 'parts.json': 'ffa4449ad10b867866bce62a91e21b4ec12fcc7a5128c198ddee804553290c9f',
    E / 'placement.json': 'c215c65d967971989637ca4d0a3a168d01485b44f1038ae9047bf67d4f08d002',
    E / 'checks/native.xml': 'e157e8c3c099a1b55ac147596af99218538d85633315900344127d980c3acb29',
    E / 'inspection/inspection-HOLD.sha256': '3adeb4007ea90399a588406f7e0ecddb2919fe10b4570006095cf4ead547bc05',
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
    etch = csvrows('checks/etch-HOLD.csv')
    ref = {r['net'] for r in etch if r['issue'] == '256' and r['test'] == 'as_drawn'}
    require(len(etch) == 6480 and len(ref) == 324, 'etched copper inventory')
    for issue in ('253','254','255','256'):
        for name in ('as_drawn','common_edge','foil90','foil80','extra75'):
            pieces = [r for r in etch if r['issue'] == issue and r['test'] == name]
            require(len(pieces) == 324 and {r['net'] for r in pieces} == ref and
                    [sum(int(r[k]) for r in pieces) for k in ('pads','tracks','vias','orphans')] ==
                    [1408, 4992 if issue == '253' else 4994, 903, 0], (issue,name,'terminal coverage'))
            fault = issue == '253' and name in ('foil90','foil80','extra75')
            for row in pieces:
                isolated = fault and row['net'] == 'SENSOR_REG'
                require(row['isolated_pin'] == ('R1401.1' if isolated else '') and
                        int(row['groups']) == 1 + isolated, (issue,name,row['net']))
                if row['net'] == 'SENSOR_REG' and name != 'common_edge':
                    area = float(row['R1401_overlap_mm2'])
                    gap = float(row['R1401_line_distance_less_radius_um'])
                    require((area == 0 and gap > 25) if isolated else
                            (gap < 0 and area > (0 if issue == '253' else .19)), (issue,name,area,gap))
    for engine in ('K9', 'K10'):
        report = art[engine]
        require(report['nets'] == 324 and report['plated_barrels'] == 955 and
                report['records'] == {'317': 955, '327': 1356, '367': 21} and
                all(not report[k] for k in ('opens', 'shorts', 'unmatched', 'unprobed_conductive_groups')),
                ('plated connectivity', engine))
    for filename in ('reflow', 'contact', 'bridge', 'si/antenna', 'si/reset-input', 'si/spi-gates', 'si/coupled-gates', 'si/usb-step-gates'):
        item = json.loads((E / 'checks' / (filename + '-HOLD.json')).read_bytes())
        require(item['pcb_sha256'] == pcb and
                item['native_extract_sha256'] == art['native_extract_sha256'], filename)
    trial = json.loads((E/'checks/bypass-0603-HOLD.json').read_bytes())
    alternatives = csvrows('checks/bypass-0603-HOLD.csv')
    require(trial['status']=='REJECT' and trial['clearance_um']==160 and
            all(sha256((E/p).read_bytes()).hexdigest()==d for p,d in trial['sha256'].items()) and
            trial['sha256']['cad/GR86_Rev1.kicad_pcb']==pcb and
            [item['version'] for item in trial['engines']]==['9.0.9','10.0.6'] and
            all(item[k]==0 for item in trial['engines'] for k in ('drc','opens','parity')) and
            [r['ref'] for r in alternatives]==trial['ports']==['C1408','C1407'] and
            all(int(r['temperature_margin_K'])==-40 and r['status']=='REJECT' and
                float(r['original_pin_chord_mm'])>float(r['alternate_pin_chord_mm'])
                for r in alternatives), 'disposable bypass challenge')
    bridge = json.loads((E/'checks/bridge-HOLD.json').read_bytes())
    prior = bridge['controls']
    baseline = prior['226']['case']['C801_mOhm']
    split = prior['236']['case']['C801_mOhm']
    require(abs(baseline-28.5473675) < .0001 and abs(split-58.6919036) < .0001 and
            [r['offset_cells'] for r in bridge['issued']] == [0., .5] and
            all(0. < r['C801_mOhm'] < baseline for r in bridge['issued']), 'card feed controls')
    processes = csvrows('checks/outer-HOLD.csv')
    expected_trials = {(k, t, str(w)) for k in ('9.0.9', '10.0.6')
                       for t in ('issued', 'original pitch') for w in (150, 160)}
    require(len(processes) == 8 and
            {(r['engine'], r['variant'], r['width_space_um']) for r in processes} == expected_trials,
            'outer process matrix')
    for item in processes:
        expected = 2 if (item['variant'], item['width_space_um']) == ('original pitch', '160') else 0
        reference = pcb if item['variant'] == 'issued' else (
            '6ed75008172aff35532110f35953c63fe2748b310914106bf8016c2e2e5da00d')
        require(int(item['outer_segments']) == 3991 and item['input_board_sha256'] == reference and
                int(item['clearance_misses']) == expected and item['pins']==('9-10 10-11' if expected else '') and
                all(int(item[k]) == 0 for k in ('width_misses', 'other_reports', 'opens', 'parity')),
                ('width, space and pitch control', item))
    geometry = json.loads((E/'checks/geometry-HOLD.json').read_bytes())
    require(geometry['track_counts_L1_to_L6'] == [1800, 0, 392, 611, 0, 2191] and
            geometry['vias'] == 903 and geometry['zone_layers'] == 99,
            'as-issued copper counts')
    faces = csvrows('checks/via-requests-HOLD.csv')
    require(len(faces) == len({(r['side'], r['x'], r['y']) for r in faces}) == 69 and
            len({(r['x'], r['y']) for r in faces}) == geometry['via_distinct_drills'] == 68 and
            sum(r['action'] == 'fill and cap' for r in faces) == 47, 'via face inventory')
    require(len(csvrows('checks/manual-joints-HOLD.csv')) == 52, 'factory through holes')
    libs = csvrows('checks/library-refresh-HOLD.csv')
    require(len(libs) == len({r['ref'] for r in libs}) == 504 and
            len({r['library_id'] for r in libs}) == 117 and
            sum(int(r['pads']) for r in libs) == 1562, 'library inventory')
    for row in libs:
        name, pattern = row['library_id'].split(':')
        require(digest(E / 'cad/libraries' / (name + '.pretty') / (pattern + '.kicad_mod')) ==
                row['kicad_mod_sha256'], ('library', row['ref']))
    bearing = csvrows('checks/contact-HOLD.csv')
    require(len(bearing) == 686 and all(float(r['margin_100um']) > 0 for r in bearing) and
            [sum(float(r[k]) <= 0 for r in bearing) for k in ('margin_125um', 'margin_175um')] ==
            [12, 28], 'chip placement screen and rejected excursions')
    require([sum(float(r[k]) <= 0 for r in bearing if r['ref'] != 'R816')
             for k in ('margin_125um','margin_175um')] == [10,26], 'prior adverse sites retained')
    reflow = csvrows('checks/reflow-HOLD.csv')
    require(len(reflow) == 262 and len({(r['ref'],r['pin']) for r in reflow})==len(reflow)
            and all(float(r[k]) > 0 for r in reflow for k in
                ('registered_overlap_mm2','certificate_inset_mm','certificate_half_width_mm')),
            'reflow registration')
    koa = [r for r in reflow if r['group']=='RN73H1J']
    require(len(koa)==6 and {r['ref'] for r in koa}=={'R133','R814','R816'}
            and all(float(r['shift_per_axis_mm'])==.05 and float(r['yaw_deg'])==1
                    and float(r['registered_overlap_mm2'])>.054 for r in koa)
            and all(r['MPN']=='RN73H1JTTD4072A05' for r in koa if r['ref']=='R816'),
            'tightly placed 1J resistors')
    te = [r for r in reflow if r['group']=='RU73X2A']
    require(len(te)==4 and {r['ref'] for r in te}=={'R511','R521'}
            and all(r['MPN']=='RU73X2A20KLTDF' and r['land']=='RevB:E920_RU73X_2A'
                    and float(r['registered_overlap_mm2'])>.165 for r in te),
            'oil divider termination and overlay')
    traces = csvrows('checks/si/runs-HOLD.csv')
    require(len(traces) == 4994 and sum(int(r['selected']) for r in traces) == 1964,
            'complete trace inventory')
    for side, placed, regions in [('Top', 178, 591), ('Bottom', 262, 720)]:
        foil = geometry['mask_paste'][side]
        require(foil['smt_sites'] == placed and foil['paste_regions'] == regions and
                foil['min_web_mm'] >= .15, (side, 'mask and paste'))
    parts = json.loads((E/'parts.json').read_bytes())
    bare = {r for r,v in parts.items() if not v['dnp'] and not v.get('Assembly')}
    require(bare == {'TP1001', 'TP1301'}, 'unnumbered assembly tags')
    pop = {r: v for r, v in parts.items() if not v['dnp'] and
           v.get('Assembly') not in (None, 'BARE_PCB', 'BARE PCB')}
    factory = {r for r, v in pop.items() if v['Assembly'].startswith('FACTORY_')}
    require(sum(v['Assembly']=='FACTORY_SMT' for v in pop.values()) == 440 and
            sum(v['Assembly']=='FACTORY_THT' for v in pop.values()) == 10 and
            len(factory) == 450 and set(pop) - factory == {'U401'} and pop['U401']['MPN'] == 'PA1616D',
            'assembly split')
    print('87 connections resolved, 0 opens, 450 factory placements, U401 only by owner', flush=True)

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
        py('design/directory.py')
        py('design/kemet.py')
        py('design/fit.py')
        py('design/prereg.py')
        py('design/receive.py')
        py('design/launch_fraction.py')
        py('design/reset_drive.py')
        for name in ('metrology', 'fit_budget', 'threshold', 'retrigger'):
            py(f'design/{name}.py', *(['--simulate'] if full else []))
        if full:
            execute(env['PY'], '-B', 'design/hf_trial.py')
            execute(env['CAM'], '-B', 'design/fuse_test.py', '--simulate')
            for name in ('quiet','tracker','disturbance','limiter','feed_check'):
                execute(env['CAM'],'-B',f'design/{name}.py','--simulate','--jobs',str(jobs))
        else:
            py('design/fuse_test.py')
            py('design/quiet.py')
            py('design/tracker.py')
            py('design/disturbance.py')
            py('design/limiter.py')
            py('design/feed_check.py')
        if full:
            execute('bash', 'design/replay.sh')
    if only in ('all', 'station'):
        execute('bash', 'tools/recheck_station.sh', '--rebuild' if full else '--quick')
        py('design/family_test.py')
        py('factory/catalogue.py')
    if only in ('all', 'main'):
        py('buck/verify.py', *(['--replay'] if full else []))
        for test in ('input_native', 'shape_check', 'ft_check', 'watch_check', 'edition', 'relay_check'):
            py(f'buck/{test}.py')
        py('thermal/verify.py')
        py('hf_study/verify.py', *(['--deep'] if full else []))
        py('launch_study/verify.py', *(['--deep'] if full else []))
        if full:
            py('thermal/staged.py', str(scratch/'main-replay'))
    if only in ('all', 'experiments'):
        py('experiments/verify.py', '--jobs', str(jobs), *(['--full'] if full else []))
    if only in ('all', 'case'):
        py('case/verify.py', *(['--deep','--workers',str(min(2, jobs))] if full else []))
    if only in ('all', 'auxiliary'):
        py('oil_study/check.py', *(['--full', '--ground'] if full else []))
        py('auxiliary/report.py', *(['--spice'] if full else []))
        py('auxiliary/run_quartets.py', *(['--full'] if full else []))
        py('auxiliary/routed.py', *(['--jobs', str(min(5, jobs))] if full else ['--quick']), '--legacy')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--full', action='store_true', help='Regenerate selected evidence in scratch, including firmware builds for station')
    parser.add_argument('--group', choices=['all', 'design', 'station', 'main', 'auxiliary', 'case', 'experiments'], default='all')
    parser.add_argument('--jobs', type=int, default=8, help='One to eight workers, bounded per solver')
    parser.add_argument('--list', action='store_true', help='Print the current candidate inventory only. Does not verify.')
    a = parser.parse_args()
    require(__debug__ and not os.environ.get('PYTHONOPTIMIZE'), 'Python assertions required')
    require(1 <= a.jobs <= 8, 'use one to eight workers')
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

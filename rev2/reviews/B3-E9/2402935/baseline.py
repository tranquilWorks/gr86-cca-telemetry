"""Replay the E9.10 findings on a disposable Git export. Linux host only."""
from collections import Counter
from difflib import unified_diff
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
BASE = '2402935af858844291e6a80098c7eb924db0ef34'
E9 = 'rev2/qualification/E9'
TREE = 'df57ad0b23aa43ac29aba136e0addc989c912bec'
EXTRA = ('rev2/qualification/procurement.py',
         'rev2/ASC-R2C/production/factory-catalog.json',
         'rev2/ASC-R2C/production/cost-25x2.csv')


def run(cwd, *cmd, **options):
    return subprocess.run(cmd, cwd=cwd, check=True, **options)


def exact(name, expected, actual):
    if expected != actual:
        print(''.join(unified_diff(expected.splitlines(True), actual.splitlines(True),
                                   fromfile=name + ' archived', tofile=name + ' observed')))
        raise SystemExit('Mismatch in ' + name)


def replay(cwd):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONPATH='station:bench/first-article')
    env.pop('PYTHONUNBUFFERED', None)

    def probe(script, settings):
        return run(cwd, sys.executable, '-B', script, env=settings, text=True,
                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout

    for name in ('identity', 'expiry', 'sd_bounce', 'utc'):
        print('Checking', name, flush=True)
        actual = probe(HERE / (name + '.py'), env)
        exact(name, (HERE / (name + '.txt')).read_text(), actual)
        print(actual.rstrip(), flush=True)

    # Reproduce the sole transcript difference without running two full suites.
    records = (cwd / 'checks/host-tests.txt').read_text().splitlines(keepends=True)
    start = records.index('PASS delayed void 10 ms dated\n') - 1
    end = records.index('PASS midnight, wrong day and delayed withdrawal after remount\n') + 1
    archived = ''.join(records[start:end])
    default = probe('desktop/test_late.py', env)
    unbuffered = probe('desktop/test_late.py', dict(env, PYTHONUNBUFFERED='1'))
    exact('unbuffered late test', archived, unbuffered)
    if Counter(default.splitlines()) != Counter(unbuffered.splitlines()):
        raise SystemExit('Late test decisions differ beyond output ordering')
    print('Default redirected output matches archive:', default == archived)
    print('Unbuffered redirected output matches archive:', unbuffered == archived)
    if default == archived:
        print('Ordering did not diverge here. See both archived default driver logs.')


def main():
    if sys.version_info < (3, 11) or not __debug__:
        raise SystemExit('Use Python 3.11+ with assertions enabled.')
    root = HERE.parents[3]
    run(HERE, 'sha256sum', '--quiet', '-c', 'SHA256SUMS')
    tree = run(root, 'git', 'rev-parse', BASE + ':' + E9, text=True, capture_output=True)
    if tree.stdout.strip() != TREE:
        raise SystemExit('Unexpected historical E9 tree')
    print('Historical diagnostics only', BASE, flush=True)
    with tempfile.TemporaryDirectory(prefix='gr86-e910-') as temp:
        archive = Path(temp) / 'export.zip'
        run(root, 'git', 'archive', '--format=zip', '-o', archive, BASE, '--', E9, *EXTRA)
        with zipfile.ZipFile(archive) as snapshot:
            snapshot.extractall(temp)
        cwd = Path(temp) / E9
        run(cwd, 'sha256sum', '--quiet', '-c', 'SHA256SUMS')
        replay(cwd)
    print('E9.10 diagnostic replay complete. No successor or physical acceptance implied.')


if __name__ == '__main__':
    main()

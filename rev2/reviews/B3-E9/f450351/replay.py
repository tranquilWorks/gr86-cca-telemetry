"""Reproduce the seven E9.8 findings from Git objects. Never grades a later candidate."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
BASE = 'f450351f9fab14d51c7ec9999a22f79312f80184'
MANIFEST = '18b996efa5cec94f9611ef134e2887949377403742af2895eb065d52f50de7aa'
SOURCES = ('rev2/qualification/E9', 'rev2/qualification/procurement.py',
           'rev2/ASC-R2C/production/factory-catalog.json', 'rev2/ASC-R2C/production/cost-25x2.csv')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_files(root, count):
    items = (root / 'SHA256SUMS').read_text().splitlines()
    if len(items) != count:
        raise SystemExit(f'Unexpected manifest size in {root}')
    for row in items:
        expected, name = row.split(maxsplit=1)
        if digest(root / name) != expected:
            raise SystemExit(f'Unexpected content in {name}')


def run_probe(e9, name, *args, paths=(), status=0, tail=None):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONUNBUFFERED='1',
               PYTHONPATH=os.pathsep.join(str(e9 / p) for p in paths))
    proc = subprocess.run([sys.executable, '-B', HERE / (name + '.py'), *args],
                          cwd=e9, env=env, capture_output=True, text=True)
    # Only the final decisions are stable across compilers and temporary keys.
    expected = (HERE / (name + '.txt')).read_text().splitlines()
    actual = [line.rstrip() for line in proc.stdout.splitlines()]
    if tail:
        expected, actual = expected[-tail:], actual[-tail:]
    if proc.returncode != status or actual != expected:
        print(proc.stdout, proc.stderr, file=sys.stderr)
        raise SystemExit(f'{name} differs from E9.8. Expected exit {status}, got {proc.returncode}. Inspect before proceeding.')
    print(f'REPRODUCED {name} (exit {status})', flush=True)
    for line in actual:
        print(' ', line)


def main():
    if not __debug__ or sys.version_info < (3, 11):
        raise SystemExit('Use Python 3.11+ with assertions enabled.')
    check_files(HERE, 11)
    with tempfile.TemporaryDirectory(prefix='gr86-e98-') as directory:
        area = Path(directory)
        archive = area / 'baseline.zip'
        subprocess.run(['git', 'archive', '--format=zip', '-o', archive, BASE, '--', *SOURCES],
                       cwd=HERE.parents[3], check=True)
        with zipfile.ZipFile(archive) as z:
            z.extractall(area)
        e9 = area / SOURCES[0]
        if digest(e9 / 'SHA256SUMS') != MANIFEST:
            raise SystemExit('Expected the original E9.8 manifest.')
        check_files(e9, 1133)
        print('Verified E9.8 at', BASE, flush=True)
        run_probe(e9, 'installed_boot', paths=('station', 'bench/first-article'))
        run_probe(e9, 'worker98', e9)
        run_probe(e9, 'bench98', e9, tail=6)
        run_probe(e9, 'retest98', e9, tail=3)
        run_probe(e9, 'pps_chain', paths=('desktop',), status=1)
        check_files(e9, 1133)
        print('All seven baseline findings reproduced. Candidate fixes and physical qualification remain separate.')


if __name__ == '__main__':
    main()

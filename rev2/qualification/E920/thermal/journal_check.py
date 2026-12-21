"""Exercise an actual warning trim replay and corrupt only disposable outputs."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import shutil
import sys

import staged as run


def test(folder):
    root = folder/'journal'
    root.mkdir()
    (root/'manifest.json').write_bytes(run.inputs())
    digest = run.sha(root/'manifest.json')
    os.environ.update(E920_DEEP_STAGE=str(root), E920_DEEP_SEAL=digest,
                      E920_EXTRACTION=str(folder/'extraction'), E920_BOARD_DIGEST='a'*64)

    def trim(number, *extra):
        target = folder/str(number)/'80'
        target.mkdir(parents=True)
        source = run.B/'watch-stationary-HOLD.csv'
        shutil.copyfile(source,target/source.name)
        if number==10:
            with (target/source.name).open('ab') as out:
                out.write(b'!')
        run.step('trim', str(target), sys.executable, '-B', str(run.B/'input_trim.py'), str(target), *extra)
        return run.sha(target/'watch-trim-HOLD.csv')

    need = run.need
    actual = trim(1)
    need(trim(2) == actual == run.sha(run.B/'watch-trim-HOLD.csv'), 'resume bytes')
    where = root/'trim'
    def reject(n,*extra):
        try:
            trim(n,*extra)
        except ValueError:
            return
        raise RuntimeError('accepted a corrupted checkpoint '+str(n))

    n = 3
    for path in (where/'watch-trim-HOLD.csv',where/'stdout.log',root/'manifest.json'):
        data = path.read_bytes()
        path.write_bytes(data+b'!')
        reject(n)
        path.write_bytes(data)
        n += 1
    for path in (where/'receipt.json',where/'watch-trim-HOLD.csv'):
        data = path.read_bytes()
        path.unlink()
        reject(n)
        path.write_bytes(data)
        n += 1
    reject(n,'changed')
    reject(n+1,'--write')
    reject(10)
    os.environ['E920_BOARD_DIGEST']='b'*64
    reject(11)
    print('One actual warning replay, one cache replay, nine negative controls. HOLD.')


if __name__ == '__main__':
    os.environ.setdefault('SD_JOBS','2')
    with TemporaryDirectory() as scratch:
        test(Path(scratch))

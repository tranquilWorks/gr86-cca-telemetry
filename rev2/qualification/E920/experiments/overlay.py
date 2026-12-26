"""Build a disposable KiCad overlay and read it back. No CAM or ordering files."""
import argparse
import hashlib
import lzma
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
E = HERE.parent
KIT = E.parents[1]/'reviews/ASC-R2D-B3-E6-engineering/tools'
PCB = 'cad/GR86_Rev1.kicad_pcb'
MARK = 'unfitted-scratch'
ISSUE = '2ab5be5a64c80f0f2a74e048dee976b81f4850d0efa3d2e983ef08b0670d77a7'


PARENT = 'a4cb8be4726d90711db51178a39282c715e20a3ef208b98c7f45a4559b200df4'
XML = '022d3fbef35ba29d36f3236959d0ab437e096431efd67f97114e188161e5b420'
PATCH = (PCB, 'cad/SD_Interlock.kicad_sch', 'cad/Oil_Pressure.kicad_sch',
         'cad/Sensor_Supply.kicad_sch', 'cad/Analog_Acquisition.kicad_sch',
         'cad/Display_Interface.kicad_sch')
ADDED = ('cad/libraries/RevB.pretty/E920_RU73X_2A.kicad_mod',
         'cad/models/REVIEW_E920_RU73X_2A.step')


def installed():
    """Return the actual candidate identity before and after a scratch run."""
    return hashlib.sha256((E/PCB).read_bytes()).hexdigest()


def restore(work):
    """Recover the frozen 254 control with a complete tree check.

    These studies preceded the 255 SD and 256 oil/trim changes. No implicit
    transplant of pass, timing or grounding results to a new population.
    """
    if work.resolve().is_relative_to(E) or not (work/MARK).is_file():
        raise ValueError('Expected a disposable location')
    shutil.copytree(E/'cad',work/'cad')
    for f in ADDED:
        (work/f).unlink(missing_ok=True)
    for f in PATCH:
        src = HERE/('254-'+Path(f).name+'.xz')
        (work/f).write_bytes(lzma.decompress(src.read_bytes()))
    entries = sorted((work/'cad').rglob('*'))
    assert not any(p.is_symlink() for p in entries)
    tree = hashlib.sha256(b''.join(p.relative_to(work).as_posix().encode()+b'\0'+
            hashlib.sha256(p.read_bytes()).digest() for p in entries if p.is_file()))
    assert tree.hexdigest() == PARENT
    assert hashlib.sha256((work/PCB).read_bytes()).hexdigest() == ISSUE
    data = lzma.decompress((HERE/'254-native.xml.xz').read_bytes())
    assert hashlib.sha256(data).hexdigest()==XML
    (work/'parent.xml').write_bytes(data)


def extract_file(dst):
    raw = (KIT/'extract.py').read_text()
    token = 'k.In2_Cu,k.B_Cu'
    assert raw.count(token) == 1
    dst.write_text(raw.replace(token, 'k.In2_Cu,k.In3_Cu,k.In4_Cu,k.B_Cu'))


def build(study, work):
    assert study in ('oil','launch','bank','film')
    work = work.resolve()
    if work.is_relative_to(E) or work.exists() or not __debug__:
        raise ValueError('Use a new disposable location outside the candidate')
    candidate = installed()
    work.mkdir()
    (work/MARK).write_text('Do not build, submit or order this design.\n')
    restore(work)
    (work/'evidence').mkdir()
    extract_file(work/'extract.py')

    def run(*args):
        subprocess.run(args,cwd=work,check=True)

    py, cam, k9, k10 = [os.environ[k] for k in ('PY','CAM','K9','K10')]
    sch = 'cad/GR86_Rev1.kicad_sch'
    run(sys.executable,'-B',HERE/'native.py',study,'sheet')
    run(k9,'sch','export','netlist','--format','kicadxml','-o','native.xml',sch)
    run(k9,'sch','erc','--severity-all','--format','json','-o','erc.json',sch)
    run(py,'-B',HERE/'native.py',study)
    run(py,'-B','extract.py')
    # KiCad 9 has already refilled this board in native.py.
    for k, out, opts in [(k9,'drc9',[]),
                         (k10,'drc10',['--refill-zones'])]:
        run(k,'pcb','drc','--severity-all','--schematic-parity','--all-track-errors',
            *opts,'--format','json','-o',out+'.json',PCB)
    run(cam,'-B',HERE/'readback.py',study,work)
    assert installed() == candidate
    print('Disposable',study,'completed at',work,'HOLD',flush=True)


if __name__ == '__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('study',choices=('oil','launch','bank','film'))
    ap.add_argument('work',type=Path)
    args=ap.parse_args()
    build(args.study,args.work)

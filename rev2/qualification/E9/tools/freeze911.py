"""Audit the entire E9.10 -> E9.11 Git delta, including modes and both inventories."""
import hashlib
from pathlib import Path
import re
import subprocess
import sys

E9 = Path(__file__).resolve().parents[1]
BASE_TREE = 'df57ad0b23aa43ac29aba136e0addc989c912bec'
BASE_LEDGER = '832f134d3cee25606b11ccd7a27b0af42d5a8f5ced49ba0a7d44a8ccade198fb'


def group(prefix, names):
    return {prefix+p for p in names.split()}


EDIT = group('', '''
    README.md REVISION.md SOFTWARE.md VERIFICATION.md SHA256SUMS changes.csv
    bench/results.txt tools/test.sh tools/revision.py
    display/dash/dash.h display/dash/dash.ino display/rate.py
    checks/builds.txt checks/host-tests.txt checks/images/dash.ino.bin checks/images/SHA256SUMS
''') | group('bench/first-article/', '''
    README.md CAPTURES.md ITP.md ATP.md ROUTINE.md SD-CAPTURE.md trace/README.md
    record.csv run-template.json tests.txt acquisitions.py box_capture.py box_runs.py
    box_test.py box_trace.py fixture99.py inspect_run.py loaded_test.py recovery_test.py
    review_test.py routine.py routine_test.py sd_start.py test.py traveler.py
    trace/GR86RX10-bench-only.bin trace/profile.json trace/stage.py
''')
ADD = group('', '''
    tools/freeze911.py tools/report911.py tools/verify911.sh
    display/expiry.py display/expiry.cpp display/check_build.py display/EXPIRY.md
''') | group('bench/first-article/', '''
    trace/OUTAGES.md outages.py outage_test.py sd_backoff.py backoff_test.py
''') | group('checks/240/', '''
    ACTIONS.csv baseline.txt build.txt issued.json display.csv display_controls.csv
    oil_stalls.csv rejoin.csv examples.json routine-example.json expiry-before.csv
    expiry.txt integrated.txt challenge.txt run.txt
''')


def git(*args):
    return subprocess.check_output(['git',*args],cwd=E9.parents[2])


def tree(name):
    out={}
    for line in git('ls-tree','-r','-z',name).split(b'\0'):
        if line:
            info,path=line.decode().split('\t')
            mode,kind,blob=info.split()
            assert (mode,kind)==('100644','blob'),(path,mode,kind)
            out[path]=blob
    return out


def inventory(directory, tracked):
    data=(directory/'SHA256SUMS').read_bytes()
    paths=set()
    for line in data.decode().splitlines():
        m=re.fullmatch(r'([a-f0-9]{64})  (.+)',line)
        assert m and m[2] in tracked and m[2] not in paths,line
        paths.add(m[2])
        path=directory/m[2]
        assert not path.is_symlink() and hashlib.sha256(path.read_bytes()).hexdigest()==m[1],path
    assert paths==set(tracked)-{'SHA256SUMS'},paths^set(tracked)
    return len(paths),hashlib.sha256(data).hexdigest()


def audit(old, new):
    assert set(new)==set(old)|ADD and not set(old)&ADD,sorted(set(new)^(set(old)|ADD))
    delta={path for path in old if old[path]!=new[path]}
    assert delta==EDIT,sorted(delta^EDIT)


def main():
    if not __debug__:
        raise SystemExit('enable assertions')
    original=Path(sys.argv[1])
    assert git('rev-parse','--show-toplevel').decode().strip()==str(E9.parents[2])
    old=tree(BASE_TREE)
    new=tree('HEAD:rev2/qualification/E9')
    assert inventory(original,old)==(1205,BASE_LEDGER)
    print('PASS E9.10 tree, manifest digest and all 1205 historical hashes')
    audit(old,new)
    n,digest=inventory(E9,new)
    print(f'PASS reviewed delta of {len(EDIT)} edits and {len(ADD)} additions, {n} hashes {digest}')
    for path in ('display/age.cpp','display/dash/other.h','checks/images/dash.ino.partitions.bin',
                 'checks/images/cca_telemetry.ino.bin','cad/GR86_Rev1.kicad_pcb',
                 'assembly/SMT.csv','checks/019/challenge.txt','tools/verify910.sh'):
        try:
            audit(old,dict(new,**{path:'unexpected'}))
        except AssertionError:
            continue
        raise AssertionError(path)
    print('PASS injected display, partition, logger, PCB, assembly, history and driver drift rejected')


if __name__=='__main__':
    main()

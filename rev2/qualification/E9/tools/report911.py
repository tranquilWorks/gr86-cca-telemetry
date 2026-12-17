"""Compare complete redirected host transcripts, including line order and endings."""
from collections import Counter
import difflib
from pathlib import Path
import re
import subprocess
import sys
import tempfile

DURATION = re.compile(rb'^(Ran [0-9]+ tests in )[0-9]+(?:\.[0-9]+)?s$', re.MULTILINE)


def normalized(raw):
    return DURATION.sub(rb'\1<elapsed>', raw)


def compare(archive, report, dest):
    expected=normalized(archive.read_bytes())
    actual=normalized(report.read_bytes())
    dest.write_bytes(actual)
    if actual!=expected:
        sys.stderr.buffer.writelines(difflib.diff_bytes(difflib.unified_diff,
            expected.splitlines(True),actual.splitlines(True),b'archive',b'candidate',n=2))
        raise SystemExit(1)


def inherited(host):
    # The 18-row ledger has its own order. The separate full comparison
    # above preserves the entire chronology, including every one of these rows.
    ledger=(Path(__file__).resolve().parents[1]/'checks/07b/after.txt').read_bytes().splitlines()
    lines=[row for row in host.read_bytes().splitlines() if row.startswith(b'PROBE | ')]
    if len(lines)!=18 or Counter(ledger)!=Counter(lines):
        raise SystemExit('inherited dispositions differ')


def evidence(host):
    raw=host.read_bytes()
    root=Path(__file__).resolve().parents[1]
    for path in ('bench/first-article/tests.txt','bench/results.txt','checks/240/expiry.txt'):
        if raw.count((root/path).read_bytes())!=1:
            raise SystemExit('embedded evidence differs '+path)


def challenge():
    """Introduce faults in the archived bytes and run the same public command."""
    archive=Path(__file__).resolve().parents[1]/'checks/host-tests.txt'
    raw=archive.read_bytes()
    assert len(DURATION.findall(raw))==2
    lines=raw.splitlines(True)
    first=next(i for i,x in enumerate(lines) if x.startswith(b'E911 | '))
    assert lines[first]!=lines[first+1]
    moved=lines.copy()
    moved[first],moved[first+1]=moved[first+1],moved[first]
    with tempfile.TemporaryDirectory() as d:
        src=Path(d)/'host'
        out=Path(d)/'normalized'
        for label,body,status in [
            ('duration only',DURATION.sub(rb'\g<1>42.900s',raw),0),
            ('adjacent swap',b''.join(moved),1),
            ('changed decision',raw.replace(b'REJECT',b'REVIEW',1),1),
            ('missing line',b''.join(lines[:first]+lines[first+1:]),1),
            ('extra line',raw+b'unexpected\n',1),
            ('missing final newline',raw.rstrip(b'\n'),1),
            ('invalid elapsed',DURATION.sub(rb'\g<1>...s',raw,count=1),1),
            ('changed test count',DURATION.sub(b'Ran 1 tests in 1.000s',raw,count=1),1)]:
            assert body!=raw
            src.write_bytes(body)
            p=subprocess.run([sys.executable,__file__,archive,src,out],capture_output=True)
            assert p.returncode==status and (not status or p.stderr.startswith(b'--- archive\n')),label
            print('E911 | report |',label,'|', 'REJECT' if status else 'MATCH')


if __name__=='__main__':
    if sys.argv[1:]==['--challenge']:
        challenge()
    elif len(sys.argv)==3 and sys.argv[1]=='--inherited':
        inherited(Path(sys.argv[2]))
    elif len(sys.argv)==3 and sys.argv[1]=='--evidence':
        evidence(Path(sys.argv[2]))
    elif len(sys.argv)==4:
        compare(*map(Path,sys.argv[1:]))
    else:
        raise SystemExit('supply archive, redirected report and normalized output path')

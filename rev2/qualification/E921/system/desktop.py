"""Run the independent GNSS/clock probes on the candidate reader and sketch in scratch."""
from pathlib import Path
import sys,shutil,tempfile,subprocess,os
P=Path(__file__).resolve().parents[1]
OLD=P.with_name('E9')/'desktop'
if not __debug__:raise SystemExit('assertions required')
with tempfile.TemporaryDirectory() as d:
    w=Path(d)
    for item in ('631','f45'):(w/'checks'/item).mkdir(parents=True)
    shutil.copytree(P/'desktop',w/'desktop')
    (w/'tools').mkdir()
    (w/'tools/challenge98.py').write_text((OLD.parent/'tools/challenge98.py').read_text().replace('E9.9','E9.21'))
    (w/'firmware-source').symlink_to(P/'firmware-source',target_is_directory=True)
    for p in [*OLD.glob('test_*.py'),OLD/'rmc_probe.py']:
        text=p.read_text().replace('E9.9','E9.21')
        if p.stem=='test_replay':
            # This older simulator repeats the last filename at end of
            # directory. First reject it, then use FileExchange's empty EOF.
            field='body=self.name+bytes(4)'
            query='    reader=Reader(Mock(first))'
            assert text.count(field)==text.count(query)==1
            text=text.replace(field,'body=bytes(16) if status and self.empty_end else self.name+bytes(4)')
            text=text.replace(query,"""    Mock.empty_end=False
    try:list(Reader(Mock(first)).names())
    except IOError as e:assert str(e)=='malformed directory reply'
    else:raise AssertionError('terminal name accepted')
    Mock.empty_end=True
"""+query)
        if p.stem=='test_stops':
            # Old fixture placed the rollover between GL1 and GV1. Keep
            # that exact case as an adverse split on both boots in all
            # 11 phases. Also run all original positive assertions just
            # across that boundary, where the E921 writer can roll.
            begin=text.index('            for row in idx:')
            end=text.index('    # Record boundary',begin)
            (w/'desktop/test_split.py').write_text(text[:begin]+"""
            for row in idx:
                meta=json.loads((out/row['folder']/'manifest.json').read_text())
                assert row['review'] and meta['gaps'] and len(meta['segments'])==1
                item=meta['segments'][0]
                assert item['tail_bytes']==64 and 'short RMC group' in item['diagnostics'][0]
                assert len(meta['unjoined'])==1
            print('REFUSED split',count,phase)
"""+text[end:])
            assert text.count('if j==52:')==1
            text=text.replace('if j==52:', 'if j==53:')
        (w/'desktop'/p.name).write_text(text)
    for test in ('split','stops','boots','loss','rate','replay','late','withdraw','queue','review','clock','clock --challenge'):
        name,*args=test.split()
        cmd=[sys.executable,'-B',f'desktop/test_{name}.py',*args,str(w)]
        p=subprocess.run(cmd,cwd=w,text=True,capture_output=True,timeout=90,
                         env={**os.environ,'PYTHONPATH':str(w/'desktop')})
        if p.returncode:raise RuntimeError((test,p.stderr[-570:],p.stdout[-275:]))
        print('PASS',test, len(p.stdout.splitlines()),flush=True)

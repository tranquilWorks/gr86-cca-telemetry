"""Retry incomplete issued cases without changing the input waveform or circuit."""
import argparse,csv,hashlib,itertools,re,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from issued import AWK,FIELDS


def test(job,a):
    row,variant=job
    deck=(a.original/row['deck_sha256']/'board.cir').read_text()
    if hashlib.sha256(deck.encode()).hexdigest()!=row['deck_sha256']:raise ValueError('original deck identity')
    stop=float(re.search(r'\.tran .25u (\S+)',deck)[1])
    clock=float(re.search(r'\*([\d.]+)\)\}',next(l for l in deck.splitlines() if l.startswith('Bim ')))[1])
    if variant=='backward-euler':deck=deck.replace('method=gear reltol=.0001','method=gear maxord=1 reltol=.0001')
    if variant=='trap-fine':deck=deck.replace('method=gear','method=trap maxord=2')
    if variant=='gear-loose':deck=deck.replace('reltol=.0001','reltol=.0008')
    deck=deck.replace('.tran .25u ','.tran .0625u ').replace(' 0 .75u uic',' 0 .1875u uic')
    dest=a.out/(row['source']+'-'+row['source_row']+'-'+variant);dest.mkdir(exist_ok=True,parents=True)
    (dest/'retry.cir').write_text(deck)
    try:r=subprocess.run([a.spice,'-b','retry.cir'],cwd=dest,capture_output=True,timeout=180)
    except subprocess.TimeoutExpired:return [row['source'],row['source_row'],row['bank'],variant,'timeout']
    log=r.stdout+r.stderr;(dest/'run.log').write_bytes(log)
    tag=[row['source'],row['source_row'],row['bank'],variant]
    if r.returncode or re.search(rb'aborted|^Error:|timestep too small',log,re.I|re.M):return [*tag,'incomplete']
    metrics=subprocess.check_output(['awk','-v',f'end={stop}','-v',f'clk={clock}',AWK,'wave.dat'],cwd=dest,text=True).split()
    return [*tag,'complete',*metrics]


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('original',type=Path);p.add_argument('out',type=Path)
    p.add_argument('--spice',default='ngspice');a=p.parse_args();a.out.mkdir(exist_ok=True,parents=True)
    rows=[r for r in csv.DictReader((a.original/'issued.csv').open()) if r['solve']!='complete']
    with ThreadPoolExecutor(3) as pool:results=list(pool.map(lambda job:test(job,a),itertools.product(rows,['backward-euler','trap-fine','gear-loose'])))
    fields=['source','source_row','bank','variant','solve',*FIELDS]
    with (a.out/'resolved.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(fields);w.writerows(r+['']*(len(fields)-len(r)) for r in results)

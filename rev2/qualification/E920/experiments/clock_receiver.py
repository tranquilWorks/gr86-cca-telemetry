"""Preserve the setup and hold witnesses when comparing clock damping."""
import argparse
from math import ceil,isclose
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from hashlib import sha256
from itertools import product
import csv
from pathlib import Path
import os
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from clock_cut import HERE,E,topology
import clock_return as driver
sys.path.insert(0,str(E/'design'))
import receive

# Original. Series-only relocations retain the old pads and inductance
# to isolate resistance. No permit to fit either a bridge or a split.
OPTIONS=((47.,0.),(.01,47.),(22.,27.),(33.,47.),(47.,15.),(47.,27.),
         (47.,39.),(47.,47.),(47.,56.),(47.,68.),(47.,82.),(47.,100.),
         (47.,120.))


@lru_cache(None)
def originals():
    topology()
    drives=list(driver.cases())
    assert len(drives)==256
    decks=driver.load('din-decks')
    score=receive.source()
    computed=[receive.score(row,receive.TRIALS[3]) for row in score
              if row['model']=='nominal-line' and row['edge']=='next' and row['skew_ns']==2.]
    assert len(computed)==36
    table=driver.load('din-aperture')
    witnesses=[]
    for col,slot,metric,n in (
            ('setup','late','clk_stable_ns',110),('hold','early','clk_depart_ns',33)):
        q=min(computed,key=lambda r:r[col+'_spare_ns'])
        active=table[q['record']]
        assert int(active['clock_'+slot+'_case'])==n
        p=drives[n]
        original,loads=driver.deck(driver.routes(),p)
        assert sha256(original.encode()).hexdigest()==decks[n]['deck']
        witnesses.append((col,n,q,metric,float(decks[n][metric]),p,loads))
    return witnesses


def isolated(raw):
    # The DIN launch fixture is block diagonal. Its independent CMD
    # source hit the trap time-step floor at ~19.92 ns, and gear stalled
    # at 16.72 ns on CMD with a 56 ohm clock variant. Check coupling before
    # solving the clock branch alone. All command, data, oscillator and
    # skew debits remain in the original aperture and its scoring.
    clk,rest=raw.split('Ccmd0a ',1)
    assert 'clk' not in rest.lower()
    assert all('cmd' not in s and 'dat' not in s for s in clk.splitlines()[1:])
    assert 'Bclk 0 clkhost' in clk
    assert clk.count('rail')==1 and 'Vcard rail 0' in clk
    transient=rest[rest.index('.tran '):]
    assert transient.strip().endswith('.end')
    return clk+transient


def ladder(raw,pitch):
    """A symmetric lossless line ladder preserving the exact L and C.

    Retain every sheet resistance, load, launch, contact and stub. Only
    change the delay-line realization. T-line interpolation in ngspice
    can exhaust the minimum timestep long after a high-impedance edge.
    Solve both cell densities with finer maximum integration steps.
    """
    block=[]
    sections=0
    for item in raw.splitlines():
        if not item.startswith('Tclk') and not re.match(r'T[012][ab] ',item):
            block.append(item)
            continue
        sections+=1
        tag,a,g,b,h,z,t=item.split()
        assert g==h=='0' and z.startswith('z0=') and t.startswith('td=') and t.endswith('p')
        z0=float(z[3:])
        duration=float(t[3:-1])
        m=max(2,ceil(duration/pitch))
        # Each cell has inductance in pH and capacitance in pF.
        l=duration*z0/m
        c=duration/z0/m
        assert isclose(m*m*l*c,duration**2) and isclose(l/c,z0**2)
        block.append(f'C{tag}start {a} 0 {c/2}p')
        for d in range(1,m+1):
            y=b if d==m else f'{tag}cell{d}'
            block.append(f'L{tag}p{d} {a} {y} {l}p')
            block.append(f'C{tag}p{d} {y} 0 {c/2 if d==m else c}p')
            a=y
    assert sections==6
    return '\n'.join(block)+'\n'


def simulate(raw):
    with TemporaryDirectory() as d:
        Path(d,'test.cir').write_text(raw)
        job=subprocess.run([os.environ['NGSPICE'],'-n','-b','test.cir'],cwd=d,
            stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=120)
    if job.returncode or 'aborted' in job.stdout:
        raise ValueError(job.stdout[-1150:])
    times={k+'_ns':float(v)*1e9-1. for k,v in re.findall(
        r'^(clk_[a-z]+)\s+=\s+([-+.0-9eE]+)',job.stdout,re.M)}
    assert set(times)=={'clk_depart_ns','clk_valid_ns','clk_stable_ns'}
    return times


def variant(source,damp,witness,mode,step):
    col,n,old,metric,prior,p,loads=originals()[witness]
    raw,extra=driver.deck(driver.routes(),dict(p,step_ps=step))
    assert extra==loads
    pad=.16 if damp else 0.
    card=loads['clk_media_pF']
    total=loads['clk_pF']
    tol=p['R807']/47.
    assert mode in ('as_loaded','same_total')
    if mode=='same_total':
        assert card>2*pad
        card-=2*pad
    else:
        total+=2*pad
    def change(prefix,new):
        nonlocal raw
        old,=[s for s in raw.splitlines() if s.startswith(prefix)]
        raw=raw.replace(old+'\n',new+'\n')
    change('R807 ',f'R807 clka clkar {source*tol}')
    change('Cclkcard ',f'Cclkcard clksocket 0 {card}p')
    if damp:
        change('Lclkswitch ','Lclkswitch clkbridge isol .65n')
        assert not p['heavy']
        change('Cclkout ','\n'.join(['Cclkout isol 0 3.75p',
                f'Cextra1 isol 0 {pad}p',f'Rextra isol lead {damp*tol}',
                'Lextra lead clkd .35n',f'Cextra2 clkd 0 {pad}p']))
    raw=ladder(isolated(raw),step*4.)
    assert raw.count('method=trap')==1
    raw=raw.replace('method=trap','method=gear maxord=2')
    try:
        actual=simulate(raw)
    except (ValueError,RuntimeError) as e:
        raise ValueError((source,damp,n,mode,step)) from e
    before=old[col+'_spare_ns']
    delta=actual[metric]-prior
    revised=before+delta*(-1. if col=='setup' else 1.)
    return dict(source_ohm=source,added_ohm=damp,loading=mode,check=col,
        case=n,position=old['record'],step_ps=step,card_pF=card,total_pF=total,
        former_ns=prior,now_ns=actual[metric],former_spare_ns=before,
        new_spare_ns=revised,deck=sha256(raw.encode()).hexdigest(),status='HOLD')


def cases():
    for source,damp in OPTIONS:
        modes=('as_loaded','same_total') if damp else ('as_loaded',)
        # Even isolated T sections stalled on some light loads for
        # 39, 47 and 68 ohm variants. Refine every row and its controls.
        for k,mode,step in product((0,1),modes,(2.5,1.25)):
            yield source,damp,k,mode,step


def write(rows):
    writer=csv.DictWriter(sys.stdout,list(rows[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--jobs',type=int,default=1)
    a=ap.parse_args()
    assert __debug__ and 1<=a.jobs<=4
    originals()
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        rows=list(pool.map(lambda x:variant(*x),cases()))
    write(rows)


if __name__=='__main__':
    main()

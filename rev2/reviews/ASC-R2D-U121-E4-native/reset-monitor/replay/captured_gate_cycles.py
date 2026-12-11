"""Replay six complete gate command cycles with prescribed winding current and compare the direct-drive control."""
import argparse,csv,hashlib,json,re,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np

def thin(t,y,tol):
    keep={0,len(t)-1};stack=[(0,len(t)-1)]
    while stack:
        lo,hi=stack.pop()
        if hi<=lo+1:continue
        expected=y[lo]+(y[hi]-y[lo])*(t[lo+1:hi]-t[lo])/(t[hi]-t[lo])
        err=np.abs(y[lo+1:hi]-expected);ix=int(err.argmax())
        if err[ix]>tol:
            k=lo+1+ix;keep.add(k);stack.extend([(lo,k),(k,hi)])
    idx=np.array(sorted(keep));assert np.max(np.abs(np.interp(t,t[idx],y[idx])-y))<=tol*1.00001
    return idx

def run(a):
    c=a.capture
    with (c/'closed.dat').open() as f:h=f.readline().split();x=np.loadtxt(f)
    raw=lambda n:x[:,h.index(n)]
    with (c/'cycles.csv').open() as f:cycles=list(csv.DictReader(f))[0:6]
    assert len(cycles)==6
    # Text captures round to one picosecond at these timestamps. Spread equal
    # printed times within that rounding bin and record the largest adjustment.
    t=raw('time').copy()
    unique,first,counts=np.unique(t,return_index=True,return_counts=True)
    assert np.all(np.diff(t)>=0) and np.min(np.diff(unique))>.9e-12
    repeated=counts>1
    for idx,n in zip(first[repeated],counts[repeated]):
        t[idx:idx+n]+=np.linspace(-.45e-12,.45e-12,n)
    assert np.all(np.diff(t)>0)
    start=float(cycles[0]['start_us'])*1e-6;end=float(cycles[-1]['start_us'])*1e-6+float(cycles[-1]['period_ns'])*1e-9
    take=(t>start-.25e-6)&(t<end+.06e-6);t0=t[take][0];local=t[take]-t0
    ls=raw('v(vin)')-raw('v(vin,sw)')-raw('v(sw,ls)')
    sources=[('Vhi','ho sw',raw('v(ho,sw)'),.004),('Vgate','lo 0',raw('v(lo,ls)')+ls,.004),
             ('Vinput','vin 0',raw('v(vin)'),.0005),('Iload','sw 0',raw('i(Lcoil)'),.00005)]
    lines=[];counts={}
    for name,pins,vector,tol in sources:
        y=vector[take];idx=thin(local,y,tol);counts[name]=[len(idx),tol]
        pairs=[f'{local[k]:.16g} {y[k]:.15g}' for k in idx]
        lines.extend([f'{name} {pins} PWL(',*['+ '+' '.join(pairs[i:i+4]) for i in range(0,len(pairs),4)],'+ )'])
    a.out.mkdir(exist_ok=True,parents=True);shared='\n'.join(lines)+'\n';(a.out/'commands.inc').write_text(shared)
    def metric(time,hi,lo,vh,vl,begin,finish):
        mask=(time>begin)&(time<finish);grid=np.r_[begin,time[mask],finish]
        amps=np.maximum(0,np.minimum(hi,lo))
        integral=np.trapezoid if hasattr(np,'trapezoid') else np.trapz
        avg=lambda vals:integral(np.interp(grid,time,vals),grid)/(finish-begin)
        return dict(pair_W=avg(hi*vh+lo*vl),simultaneous_W=avg(amps*(vh+vl)),peak_A=max(np.interp(grid,time,amps)))
    reference=metric(t,raw('@mupper[id]'),raw('@mlower[id]'),raw('v(vin,sw)'),raw('v(sw,ls)'),start,end)
    (a.out/'capture.json').write_text(json.dumps(dict(source=c.name,source_deck=hashlib.sha256((c/'trial.cir').read_bytes()).hexdigest(),capture_sha256=hashlib.sha256((c/'closed.dat').read_bytes()).hexdigest(),cycles=cycles,reference=reference,time_origin_s=t0,equal_timestamps_adjusted=int(repeated.sum()),maximum_time_adjustment_s=float(max(abs(t-raw('time')))),points_and_absolute_tolerance=counts),indent=2)+'\n')
    templates=[('direct',a.baseline),*[(p.parent.name,p) for p in a.trials]]
    def one(item):
        name,path=item;d=a.out/name;d.mkdir(exist_ok=True)
        original=path.read_text();base=original[original.index('Mupper '):original.index('.options ')]
        # Both fitted switches have distinct hot and cold drain resistances.
        # Use the same device cards as the run that supplied the command traces.
        origin=(c/'trial.cir').read_text()
        for which in ('upper_channel','lower_channel'):
            pattern=r'(?m)^\.model '+which+r' [^\n]+$'
            card,=re.findall(pattern,origin);base,n=re.subn(pattern,lambda _:card,base);assert n==1
        if a.bias is not None:base=re.sub(r'(?m)^Vbias_qual vcc ls \S+$',f'Vbias_qual vcc ls {a.bias:g}',base)
        net='Captured gate-command cycles\n.include ../commands.inc\n'+base
        stop=end-t0+.025e-6
        net+=f'.options method=trap reltol=.0003 abstol=1n gmin=1e-10\n.tran .3n {stop:.15g} 0 .3n\n'
        vectors='v(gh,sw) v(gl,ls) v(vin,sw) v(sw,ls) @mupper[id] @mlower[id]'
        net+='.save '+vectors+'\n.control\nset wr_singlescale\nset wr_vecnames\nrun\nwrdata cycle.dat '+vectors+'\nquit\n.endc\n.end\n'
        (d/'cycle.cir').write_text(net)
        with (d/'solver.log').open('wb') as f:r=subprocess.run([a.spice,'-b','cycle.cir'],cwd=d,stdout=f,stderr=subprocess.STDOUT)
        row=dict(profile=name,cycles=6,commands_sha256=hashlib.sha256(shared.encode()).hexdigest(),deck_sha256=hashlib.sha256(net.encode()).hexdigest(),solve='incomplete')
        if r.returncode or re.search(rb'(?im)timestep too small|aborted|^Error:',(d/'solver.log').read_bytes()):return row
        y=np.loadtxt(d/'cycle.dat',skiprows=1);assert y[-1,0]>stop-1e-12
        row.update(solve='measured',**metric(y[:,0],y[:,5],y[:,6],y[:,3],y[:,4],start-t0,end-t0))
        return row
    with ThreadPoolExecutor(3) as pool:rows=list(pool.map(one,templates))
    with (a.out/'cycles.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)),lineterminator='\n');w.writeheader();w.writerows(rows)
    print(reference,rows)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('capture','baseline','out'):p.add_argument(name,type=Path)
    p.add_argument('trials',type=Path,nargs='+')
    p.add_argument('--bias',type=float)
    p.add_argument('--spice',default='ngspice');run(p.parse_args())

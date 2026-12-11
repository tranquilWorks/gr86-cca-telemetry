"""Measure a gate filter over captured commutations with a matched unchanged-driver control."""
import argparse
import csv
import hashlib
import re
import subprocess
from pathlib import Path
import numpy as np


def run(a):
    with (a.capture/'closed.dat').open() as f:
        header=f.readline().split()
        data=np.loadtxt(f)
    def v(name):return data[:,header.index(name)]
    t=v('time')
    common=np.maximum(0,np.minimum(v('@mupper[id]'),v('@mlower[id]')))
    use=(t>t[0]+.2e-6)&(t<t[-1]-.2e-6)
    peak=np.where(use,common,-np.inf).argmax()
    rising=t[peak]
    # Start before the current overlap, with only the low side conducting.
    window=(t>=rising-.135e-6)&(t<=rising+.175e-6)
    start=t[window][0];ts=t[window]-start
    stop=ts[-1]-45e-9  # End before the last gate-command PWL breakpoint.
    compare=ts<=stop
    sw=v('v(vin)')-v('v(vin,sw)')
    ls=sw-v('v(sw,ls)')
    def stimulus(name,ports,values):
        grid=np.linspace(0,ts[-1],int(np.ceil(ts[-1]/.10e-9))+1)
        pairs=[f'{at:.15g} {at_v:.12g}' for at,at_v in zip(grid,np.interp(grid,ts,values[window]))]
        return name+' '+ports+' PWL(\n'+'\n'.join('+ '+' '.join(pairs[i:i+5]) for i in range(0,len(pairs),5))+'\n+ )'
    origin=(a.model or a.capture/'trial.cir').read_text()
    model=origin[origin.index('Mupper '):origin.index('Rlim ')]
    lines=[stimulus('Vhi','ho sw',v('v(ho,sw)')),stimulus('Vgate','lo 0',v('v(lo,ls)')+ls),stimulus('Vinput','vin 0',v('v(vin)')),stimulus('Iload','sw 0',v('i(Lcoil)'))]
    a.out.mkdir(exist_ok=True,parents=True)
    reference_i=common[window]
    reference_p=reference_i*(v('v(vin,sw)')+v('v(sw,ls)'))[window]
    integrate=getattr(np,'trapezoid',None)
    if integrate is None:integrate=np.trapz
    rows=[]
    for rise,cap in [(0,0),(4.7,0),(10,0),(15,0),(18,0),(22,0),(33,0),(47,0),(68,0),(100,0)]:
        tag=f'{rise:g}ohm-{cap}pF';dest=a.out/tag;dest.mkdir(exist_ok=True)
        net=model
        if rise:
            net=net.replace('Rgl lo gl ','Rgl pkg_gate gl ')
            net+=f'Rgate_rise lo pkg_gate {rise}\nDgate_fall pkg_gate lo diodeoff\n.model diodeoff D(Is=5n N=1.08 Rs=.5 Cjo=12p)\n'
            if cap:net+=f'Cexternal pkg_gate ls {cap}p\n'
        cir='External gate-command sensitivity from a captured commutation\n'+'\n'.join(lines)+'\n'+net+f'.options method=trap reltol=.0003 abstol=1n gmin=1e-10\n.tran .1n {stop:.13g} 0 .1n\n'
        cir+='.save v(gh,sw) v(gl,ls) v(vin,sw) v(sw,ls) @mupper[id] @mlower[id]\n.control\nset wr_singlescale\nset wr_vecnames\nrun\nwrdata edge.dat v(gh,sw) v(gl,ls) v(vin,sw) v(sw,ls) @mupper[id] @mlower[id]\nquit\n.endc\n.end\n'
        f=dest/'edge.cir';f.write_text(cir)
        result=subprocess.run([a.spice,'-b',f.name],cwd=dest,capture_output=True)
        log=result.stdout+result.stderr;(dest/'solver.log').write_bytes(log)
        measured=not result.returncode and not re.search(rb'timestep too small|aborted|^Error:',log,re.M|re.I) and (dest/'edge.dat').exists()
        row=dict(filter=tag,deck_sha256=hashlib.sha256(f.read_bytes()).hexdigest(),solve='incomplete',reference_overlap_nJ=1e9*integrate(reference_p[compare],ts[compare]),reference_peak_A=max(reference_i[compare]))
        if measured:
            x=np.loadtxt(dest/'edge.dat',skiprows=1)
            if x[-1,0]>=stop-.1e-9:
                amps=np.maximum(0,np.minimum(x[:,5],x[:,6]));p=amps*(x[:,3]+x[:,4])
                row.update(solve='measured',overlap_nJ=1e9*integrate(p,x[:,0]),peak_A=max(amps),max_low_Vgs_on_edge=max(x[(x[:,0]>rising-start-13e-9)&(x[:,0]<rising-start+10e-9),2]))
        rows.append(row)
    with (a.out/'edge.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for row in rows for k in row)),lineterminator='\n')
        w.writeheader();w.writerows(rows)
    print([(r['filter'],r['solve'],round(r.get('overlap_nJ',0),2)) for r in rows])
if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for n in ('capture','out'):cli.add_argument(n,type=Path)
    cli.add_argument('--model',type=Path);cli.add_argument('--spice',default='ngspice');run(cli.parse_args())

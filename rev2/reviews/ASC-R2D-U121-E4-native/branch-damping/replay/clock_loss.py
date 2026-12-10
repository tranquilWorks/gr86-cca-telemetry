"""Interrupt the externally divided clock at its two logic levels and measure TI gate transitions."""
import argparse,csv,gzip,itertools,re,shutil,subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor


def run(case,a):
    row,stuck,phase=case
    directory=a.out/f'{row}-{stuck}-{phase}';directory.mkdir(parents=True,exist_ok=True)
    base=a.clock/str(row)
    shutil.copyfile(base/'.spiceinit',directory/'.spiceinit')
    source=(base/'pulse.cir').read_text().replace('../dropout.lib','../vendor-dropout.lib')
    cut=12+phase*.30
    recovery=cut+14
    source=source.replace('Vsync sync 0','Vsync ideal_sync 0')
    ctrl=f'Vpresent present 0 PWL(0 1 {cut}u 1 {cut+.01}u 0 {recovery}u 0 {recovery+.01}u 1)\nBclock sync 0 V={{v(present)*v(ideal_sync)+(1-v(present))*{stuck*3.3}}}\n'
    source=source.replace('Rrt rt',ctrl+'Rrt rt').replace('24u 0','40u 0')
    (directory/'loss.cir').write_text(source)
    try:r=subprocess.run([a.spice,'-b','loss.cir'],cwd=directory,capture_output=True,timeout=a.timeout)
    except subprocess.TimeoutExpired:return [[*case,'all','timeout']]
    log=r.stdout+r.stderr;(directory/'run.log').write_bytes(log)
    if r.returncode or re.search(rb'aborted|^Error:|timestep too small',log,re.I|re.M):return [[*case,'all','incomplete']]
    with (directory/'pulse.dat').open() as f:
        next(f);data=[list(map(float,line.split())) for line in f]
    if data[-1][0]<39.997e-6:return [[*case,'all','truncated']]
    edges=[]
    for a0,b in zip(data,data[1:]):
        if a0[5]<2.4<=b[5]:
            edges.append(a0[0]+(b[0]-a0[0])*(2.4-a0[5])/(b[5]-a0[5]))
    output=[]
    for name,left,right in [('locked',5,cut),('lost',cut+3,recovery),('returned',recovery+3,40),('both_transitions',cut-2,recovery+3)]:
        times=[v for v in edges if left*1e-6<=v<right*1e-6]
        periods=[b-a for a,b in zip(times,times[1:])]
        output.append([*case,name,'measured' if periods else 'no_sequence',len(times),(len(times)-1)/(times[-1]-times[0]) if periods else '',1e9*min(periods) if periods else '',1e9*max(periods) if periods else ''])
    return output


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('clock',type=Path);p.add_argument('out',type=Path)
    p.add_argument('--rows',type=int,nargs='+',default=[1,130]);p.add_argument('--spice',default='ngspice');p.add_argument('--timeout',type=int,default=420)
    a=p.parse_args();a.out.mkdir(exist_ok=True,parents=True);shutil.copy(a.clock/'dropout.lib',a.out/'vendor-dropout.lib')
    cases=itertools.product(a.rows,[0,1],[0,1])
    with ThreadPoolExecutor(4) as pool:sets=list(pool.map(lambda case:run(case,a),cases))
    fields='issued_row held_logic phase_index window solve rising_edges measured_Hz shortest_period_ns longest_period_ns'.split()
    with (a.out/'clock-loss.csv').open('w') as out:
        w=csv.writer(out,lineterminator='\n');w.writerow(fields)
        for result in sets:w.writerows(r+['']*(len(fields)-len(r)) for r in result)

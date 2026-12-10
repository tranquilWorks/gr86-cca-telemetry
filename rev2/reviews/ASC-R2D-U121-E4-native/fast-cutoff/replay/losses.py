"""Measure input diode and branch currents and estimate CCM loss over the settled load plateau."""
import argparse,csv,hashlib,itertools,json,math,re,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from native import read,verify,value
from issued import fixture,HASHES


def run(job,parts,a):
    i,row=job
    src,stop,clock,_=fixture(parts,row)
    stop=.0079
    src=re.sub(r'(?m)^(\.tran \.25u) \S+',r'\1 7.9m',src)
    src=src.replace('Dblock sensed vin','Vdiode sensed anode 0\nDblock anode vin')
    src=src.replace('Rdamping rail polyfeed ', 'Vda rail damper_a 0\nRdamping damper_a polyfeed ')
    src=src.replace('Rdamping2 rail polyfeed2 ', 'Vdb rail damper_b 0\nRdamping2 damper_b polyfeed2 ')
    src=src.replace('v(zcurrent)','v(zcurrent) v(sensed,vin) i(Vdiode) i(Vda) i(Vdb)')
    d=a.out/str(i);d.mkdir(parents=True,exist_ok=True);(d/'test.cir').write_text(src)
    sim=subprocess.run([a.spice,'-b','test.cir'],cwd=d,capture_output=True,timeout=180)
    if sim.returncode or re.search(rb'aborted|^Error:|timestep too small',sim.stderr+sim.stdout,re.M|re.I):
        raise RuntimeError(i)
    with (d/'wave.dat').open() as f:
        next(f);rows=[list(map(float,l.split())) for l in f]
    if rows[-1][0]<stop-1e-6:raise ValueError('truncated')
    y=[r for r in rows if .007<=r[0]<.0078]
    n=len(y);v=lambda key:value(parts,key);rdc=.037*float(row['coil_DCR_ohm'])/.0165
    fet={.15:.04,.25:.07,.4:.16}[float(row['switch_ohm'])]
    dt= float(row['L_fraction'])*v('L121')*clock
    switch,coil,hs,ls=0,0,0,0;pk=0
    for r in y:
        rail,vin,il,duty=r[1],r[2],r[7],r[9]
        ripple=max(0,vin-rail)*duty/dt
        ms=il**2+ripple**2/12
        pk=max(pk,abs(il)+ripple/2)
        hs+=ms*fet*duty;ls+=ms*fet*(1-duty);coil+=ms*rdc
    damp1=v('R174')*sum(r[14]**2 for r in y)/n
    damp2=v('R175')*sum(r[15]**2 for r in y)/n
    return [i,row['source_V'],row['reference_V'],row['step_A'],min(r[2] for r in y),sum(r[12]*r[13] for r in y)/n,max(abs(r[13]) for r in rows),coil/n,hs/n,ls/n,pk,damp1,damp2]


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('xml','contract','main','out'):p.add_argument(k,type=Path)
    p.add_argument('--spice',default='ngspice');a=p.parse_args()
    if hashlib.sha256(a.main.read_bytes()).hexdigest()!=HASHES['main']:raise ValueError('main source identity')
    parts=read(a.xml);verify(parts,json.loads(a.contract.read_text()))
    g={}
    with a.main.open() as f:
        for i,row in enumerate(csv.DictReader(f),1):
            key=(row['source_V'],row['reference_V'],row['step_A'])
            if key not in g and row['bank_start']=='precharged' and row['model']=='constant_current':g[key]=(i,row)
    with ThreadPoolExecutor(3) as pool:rows=list(pool.map(lambda job:run(job,parts,a),g.values()))
    with (a.out/'losses.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow('source_row source_V reference_V load_A min_local_V diode_avg_W max_diode_A_through_7p9ms winding_copper_W high_side_conduction_W low_side_conduction_W estimated_peak_winding_A damper_A_avg_model_W damper_B_avg_model_W'.split());w.writerows(rows)

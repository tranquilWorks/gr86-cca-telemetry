"""Repeat limiting issued rows at four times the output and internal time resolution."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse,csv,subprocess,re
from audit import trace
from issued import FIELDS,AWK

def trial(row,a):
    name=row['source']+'-'+row['source_row'];d=a.out/name;d.mkdir(parents=True,exist_ok=True)
    src=(a.work/row['deck_sha256']/'board.cir').read_text()
    stop=float(re.search(r'\.tran .25u (\S+)',src)[1]);clk=float(re.search(r'\*([\d.]+)\)\}',next(l for l in src.splitlines() if l.startswith('Bim ')))[1])
    src=src.replace('.tran .25u','.tran .0625u').replace(' 0 .75u uic',' 0 .1875u uic')
    for variant,method in [('fine','gear'),('fine-trapezoidal','trap')]:
        filename=variant+'.cir'
        (d/filename).write_text(src.replace('method=gear','method='+method))
        r=subprocess.run([a.spice,'-b',filename],cwd=d,capture_output=True,timeout=240)
        log=r.stdout+r.stderr
        (d/(variant+'.log')).write_bytes(log)
        if not r.returncode and b'Data Rows' in log and not re.search(rb'aborted|timestep too small|^Error:',log,re.M|re.I):break
    else:raise ValueError(name+' did not complete either fine solve')
    (d/'accepted-integrator.txt').write_text(method+'\n')
    m=subprocess.check_output(['awk','-v',f'end={stop}','-v',f'clk={clk}',AWK,'wave.dat'],cwd=d,text=True).split()
    sample='NR>1{if($1>=.006&&(!lo||$2<lo)){lo=$2;tl=$1}if($2>hi){hi=$2;th=$1}}END{print tl,th}'
    centers=list(map(float,subprocess.check_output(['awk',sample,'wave.dat'],cwd=d,text=True).split()))
    trace(d/'wave.dat',a.out/(name+'.csv.gz'),centers)
    return [row['source'],row['source_row'],row['bank'],*m]
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('work',type=Path);p.add_argument('out',type=Path);p.add_argument('--spice',default='ngspice');p.add_argument('--resolved-controls',type=Path);a=p.parse_args()
    rows=list(csv.DictReader((a.work/'issued.csv').open()));missing=[r for r in rows if r['solve']!='complete']
    if missing:
        if not a.resolved_controls:raise ValueError('unresolved original simulations')
        with a.resolved_controls.open() as f: retries=list(csv.DictReader(f))
        for r in missing:
            ok=[v for v in retries if (v['source'],v['source_row'],v['bank'])==(r['source'],r['source_row'],'hard_connected') and v['solve']=='complete' and float(v['reg_min_V'])<4.9]
            if r['bank']!='hard_connected' or len({v['variant'] for v in ok})<2:raise ValueError('missing independently resolved control '+r['source_row'])
    rows=[r for r in rows if r['solve']=='complete']
    select={}
    for key in ['main','control','timing']:
        group=[r for r in rows if ('control' if r['bank']=='hard_connected' else r['source'])==key]
        for field,fn in [('reg_min_V',min),('whole_peak_V',max),('limited_clock_equivalents',max),('min_shunt_mA',min),('winding_max_A',max),('winding_min_A',min)]:
            row=fn(group,key=lambda r:float(r[field]));select[row['source'],row['source_row']]=row
    a.out.mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(3) as ex:out=list(ex.map(lambda r:trial(r,a),select.values()))
    with (a.out/'issued-refined.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['source','source_row','bank',*FIELDS]);w.writerows(out)

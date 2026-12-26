"""Re-extract opposed U502 returns on the candidate, include J705 in all four meshes."""
import csv,hashlib,io,json,os,subprocess,sys,tempfile
from pathlib import Path
import numpy as np

P=Path(__file__).resolve().parent
E=P.parent
B=E.with_name('E920')
H=B/'oil_study'
sys.path[:0]=[str(E/'design'),str(H),str(B/'auxiliary')]
from foil import mesh,solve

def compute(raw,pitch,work):
    # Preserve all earlier sites and include the display return on every mesh.
    with (H/'oil-ground-0.125.csv').open() as f:
        sites=[line[0] for line in list(csv.reader(f))[1:]]
    assert sites[:4]==['R512.2','R514.2','R522.2','R524.2'] and 'J705.2' in sites and sites[-1]=='U502.4'
    source=sites.pop()
    phase={.135:.17,.115:0.,.10:.31,.125:.23}[pitch]
    g=json.loads(raw)
    n,edges=mesh(g,'GND',source,sites,h=pitch,temp=125,corner=True,
                stack='7628B',offset=phase,track_width=.80)
    M,t=solve(work/'foil',n,edges,len(sites),runs=(*range(4),sites.index('J705.2')))
    ids=[*range(4),sites.index('J705.2')]
    # Independently drive the display return. Test all sampled reciprocity pairs.
    assert np.max(abs(M[:,ids]-M[:,ids].T))<5e-6
    assert np.min(np.linalg.eigvalsh(M[:,ids]))>0.
    folder=work/('oil-ground-'+str(pitch)+'.csv')
    with folder.open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['pickup',*sites[:4]])
        for name,values in zip(sites,M[:4,:].T,strict=True):w.writerow([name,*values])
        w.writerow([source]+[0.]*4)
    delta=M[:4,sites.index('J705.2')]-M[:4,sites.index('F1.1')]
    print(pitch,n,len(edges),'nodes,edges, J705.2-F1.1 at 1A uV',delta*1000,flush=True)


def summary(work,write):
    import ground as original,four_site
    assert Path(original.__file__)==H/'ground.py'
    original.P=work
    def emit(name,rows):
        if name not in ('four-ground','four-reserve'):return
        dest=P/(name+'-HOLD.csv')
        f=io.StringIO()
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        for r in rows:w.writerow({k:format(v,'.10g') if isinstance(v,float) else v for k,v in r.items()})
        if write:dest.write_text(f.getvalue())
        assert dest.read_text()==f.getvalue()
    four_site.compare(emit)
    rows=list(csv.DictReader((P/'four-reserve-HOLD.csv').open()))
    assert len(rows)==216
    for k in (60,65,85,125):
        main,=[r for r in rows if r['delta_K']==str(k) and r['TCR']=='2222' and r['start']=='floating'
               and r['n_sigma']=='3' and r['primary']=='True']
        print('Oil temperature, opposing noise, ppm',k,main['spare_ppm'],main['thermal_limit_K'])
    assert len(list(csv.DictReader((P/'four-ground-HOLD.csv').open())))==24


def main(work,raw,write):
    p=json.loads((E/'parts.json').read_bytes())
    assert all(p[f'R5{j}{k}']['MPN']==part for j in (1,2) for k,part in enumerate(
        ('RU73X2A20KLTDF','RNCF0603TKW499R','RNCF0805TKW16K0','RNCF0603TKW499R'),1))
    assert p['U502']['MPN']=='OPA2333AIDR' and p['U905']['MPN']=='ADS112C04IPWR'
    assert hashlib.sha256(raw).hexdigest()==json.loads((E/'checks/plated-HOLD.json').read_bytes())['native_extract_sha256']
    subprocess.run(['g++','-O3','-std=c++17','-ffp-contract=off',str(E/'design/foil.cpp'),'-o',work/'foil'],check=True)
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=min(4,int(os.environ.get('GR86_THREADS',4)))) as tp:
        list(tp.map(lambda h:compute(raw,h,work),(.1,.135,.115,.125)))
    summary(work,write)
    from dual import pairs
    pairs(work,write)


if __name__=='__main__':
    assert __debug__ and len(sys.argv)>=2
    with tempfile.TemporaryDirectory() as tmp:main(Path(tmp),Path(sys.argv[1]).read_bytes(),'--write' in sys.argv)

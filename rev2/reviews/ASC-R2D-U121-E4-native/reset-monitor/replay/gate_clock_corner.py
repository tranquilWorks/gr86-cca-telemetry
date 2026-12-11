"""Apply the matched, charge-calibrated switching stage to a particular released clock-loss case."""
import argparse,hashlib,json,re,shutil
from pathlib import Path

def bind(source,stage,res,cap,out):
    a=(source/'trial.cir').read_text();b=(stage/'trial.cir').read_text()
    assert a.count('Rparallel rail fb 69800.0')==b.count('Rparallel rail fb 69800.0')==1
    for name,ron in [('upper',.121),('lower',.34)]:
        match=re.search(r'(?m)^\.model '+name+r'_channel SW\(Ron=(\S+)',a);assert float(match[1])==ron
        m=re.search(r'(?m)^\.model '+name+r'_channel NMOS\(Level=1 VTO=(\S+) KP=(\S+) RD=(\S+)',b)
        vt,kp,rd=map(float,m.groups());drop=5-vt-((5-vt)**2-10/kp)**.5;assert abs(rd+drop/5-ron)<1e-9
    a=a[:a.index('Supper vin sw')]+b[b.index('Mupper vin gh'):b.index('Rsh ls')]+a[a.index('Rsh ls'):]
    gate=b[b.index('Rrise lo padgate'):b.index('.options ')];assert 'Clocal cap_contact ls 2200p' in gate and 'Rrise lo padgate 33' in gate
    gate=gate.replace(' 33\n',f' {res:g}\n').replace(' 2200p\n',f' {cap:g}p\n')
    a=a.replace('.options ',gate+'.options ')
    extension=' i(Vsense_diode) v(padgate,lo) v(padgate,ls) v(lo,ls) v(vcc)'
    a=re.sub(r'(?m)^\.save .*$',lambda m:next(l for l in b.splitlines() if l.startswith('.save '))+extension,a)
    a=re.sub(r'(?m)^wrdata .*$',lambda m:next(l for l in b.splitlines() if l.startswith('wrdata '))+extension,a)
    out.mkdir(parents=True,exist_ok=True);(out/'trial.cir').write_text(a);shutil.copyfile(source/'vendor.lib',out/'vendor.lib')
    (out/'binding.json').write_text(json.dumps({str(p):hashlib.sha256((p/'trial.cir').read_bytes()).hexdigest() for p in (source,stage,out)},indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('source','stage','out'):p.add_argument(name,type=Path)
    p.add_argument('--res',type=float,default=33);p.add_argument('--cap',type=float,default=2200);bind(**vars(p.parse_args()))

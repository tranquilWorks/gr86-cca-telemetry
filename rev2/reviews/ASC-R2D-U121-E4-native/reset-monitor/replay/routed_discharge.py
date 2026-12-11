"""Include the measured diode branch length in the powered gate model and retain both diode and pad voltages."""
import argparse,hashlib,json,re,shutil
from pathlib import Path

def build(src,out,ind_nh,res_ohm,charge,driver_pf):
    out.mkdir(parents=True,exist_ok=True);p=src/'trial.cir';s=p.read_text()
    if charge=='native':
        pat=r'(?m)^B(q\w+) 0 (\S+) I=\{200\*\(1e-3\*\(([^\n]+)\)-v\(\2\)\)\}\nC\1 \2 (\S+) 1n\nV\1 \4 0 0\nF\1 (\S+) (\S+) V\1 1$'
        def change(m):
            key,node,expression,probe,pos,neg=m.groups()
            return f"C{key} {pos} {neg} Q='1e-12*({expression})'"
        s,count=re.subn(pat,change,s);assert count==4,count
    if driver_pf:
        s=s.replace('Rrise lo padgate 47',f'Rdriverland lo drivertrace .15\nLdriverland drivertrace drivercap 1n\nCdriverpad drivercap 0 {driver_pf:g}p\nRrise lo padgate 47')
    assert s.count('Drelease padgate diode_k dout')==1
    if ind_nh:
        s=s.replace('Drelease padgate diode_k dout',f'Drelease padgate die_cathode dout\nLdischarge die_cathode discharge_land {ind_nh:g}n\nRdischarge discharge_land diode_k {res_ohm:g}')
        s='\n'.join(line+' v(padgate,die_cathode)' if line.startswith(('.save ','wrdata ')) else line for line in s.splitlines())+'\n'
    (out/'trial.cir').write_text(s);shutil.copyfile(src/'vendor.lib',out/'vendor.lib')
    (out/'binding.json').write_text(json.dumps(dict(parent_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),sha256=hashlib.sha256(s.encode()).hexdigest(),charge_form=charge,discharge_loop_nH=ind_nh,series_ohm=res_ohm,driver_pF=driver_pf),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('src','out'):p.add_argument(n,type=Path)
    for n in ('ind-nh','res-ohm','driver-pf'):p.add_argument('--'+n,type=float,required=True)
    p.add_argument('--charge',choices=['native','finite'],default='finite');build(**vars(p.parse_args()))

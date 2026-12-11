"""Screen an external high-side gate resistor with the same routed bootstrap and finite bias supply."""
import argparse,hashlib,json,re,shutil
from pathlib import Path
def bind(src,out,gate_ohm,target,local_nh):
    out.mkdir(parents=True,exist_ok=True)
    p=src/'trial.cir';s=p.read_text()
    s,k=re.subn(r'(?m)^Rgh ho gh (\S+)$',lambda m:f'Rexternal_high ho highgatepad {gate_ohm:g}\nRgh highgatepad gh {m[1]}',s);assert k==1
    s,k=re.subn(r'\([0-9.]+-v\(auxreg\)\)/\.5',f'({target:g}-v(auxreg))/.5',s);assert k==1
    s,k=re.subn(r'(?m)^(Cauxreserve auxreg 0 \S+ IC=)[0-9.]+$',lambda m:m[1]+str(target),s);assert k==1
    s,k=re.subn(r'(?m)^Lboot_damp damp_land damp_cap 3n$',f'Lboot_damp damp_land damp_cap {local_nh:g}n',s);assert k==1
    s='\n'.join(z+' v(highgatepad,sw)' if z.startswith(('.save ','wrdata ')) else z for z in s.splitlines())+'\n'
    (out/'trial.cir').write_text(s);shutil.copyfile(src/'vendor.lib',out/'vendor.lib')
    (out/'binding.json').write_text(json.dumps(dict(parent_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),sha256=hashlib.sha256(s.encode()).hexdigest(),high_gate_ohm=gate_ohm,local_branch_nH=local_nh,target_V=target),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['src','out']:p.add_argument(n,type=Path)
    for n in ['gate-ohm','target','local-nh']:p.add_argument('--'+n,type=float,required=True)
    bind(**vars(p.parse_args()))

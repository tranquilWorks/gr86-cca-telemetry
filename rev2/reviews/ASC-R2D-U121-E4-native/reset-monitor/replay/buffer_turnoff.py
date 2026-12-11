"""Screen separate high-side turn-off and low-side turn-on paths for the floating-driver circuit."""
import argparse,re,json,hashlib,shutil
from pathlib import Path
def bind(a):
 f=a.src/'trial.cir';s=f.read_text()
 replacements={'Rrise lo padgate 47':f'Rrise lo padgate {a.lower:g}'}
 if a.clamp:
  replacements['Cdrive_out drvout sw 15p']=f'Cdrive_out drvout sw 15p\nDgate_off highgatepad diodeoff dout\nLhigh_off diodeoff off_land 1.5n\nRhigh_off off_land drvout .22'
 if a.internal_only:
  replacements['Dexternal_boot vcc bst dout']='* Controller bootstrap uses its internal diode. The external driver retains its separate charging diode.'
 for old,new in replacements.items():
  assert s.count(old)==1;s=s.replace(old,new)
 s,n=re.subn(r'\([0-9.]+-v\(auxreg\)\)/\.5',f'({a.bias:g}-v(auxreg))/.5',s);assert n==1
 s,n=re.subn(r'^(Cauxreserve auxreg 0 \S+ IC=)[0-9.]+$',lambda m:m[1]+str(a.bias),s,flags=re.M);assert n==1
 a.out.mkdir(exist_ok=True,parents=True);(a.out/'trial.cir').write_text(s);shutil.copyfile(a.src/'vendor.lib',a.out/'vendor.lib')
 (a.out/'binding.json').write_text(json.dumps(dict(source_sha256=hashlib.sha256(f.read_bytes()).hexdigest(),deck_sha256=hashlib.sha256(s.encode()).hexdigest(),low_turnon_ohm=a.lower,upper_turnoff_diode=a.clamp,external_controller_boot_diode=not a.internal_only,aux_V=a.bias),indent=2)+'\n')
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for n in ('src','out'):p.add_argument(n,type=Path)
 p.add_argument('--bias',type=float,required=True);p.add_argument('--lower',type=float,required=True);p.add_argument('--clamp',action='store_true');p.add_argument('--internal-only',action='store_true');bind(p.parse_args())

"""Bound finite output capacitance and ESR damping of the auxiliary gate capacitor in the feedback-connected fixture."""
import argparse,hashlib,json,shutil
from pathlib import Path
def build(source,out,driver_pF,branch_ohm,clamps):
    out.mkdir(parents=True,exist_ok=True);p=source/'trial.cir';s=p.read_text()
    assert s.count('Rrise lo padgate 47')==1 and s.count('Rcap_land padgate cap_trace .12')==1 and s.count('Clocal cap_contact ls 1000p')==1
    s=s.replace('Rcap_land padgate cap_trace .12',f'Rcap_land padgate cap_trace {branch_ohm:g}')
    extra=[]
    if driver_pF:extra.append(f'Cdriver_lo lo 0 {driver_pF:g}p')
    if clamps:
        # Externally connected model sensitivity using the same measured part fit as the discharge diode.
        extra+=['Dpad_high lo vcc dout','Dpad_low 0 lo dout']
    s=s.replace('Rrise lo padgate 47','\n'.join(extra+['Rrise lo padgate 47']))
    (out/'trial.cir').write_text(s);shutil.copyfile(source/'vendor.lib',out/'vendor.lib')
    (out/'binding.json').write_text(json.dumps(dict(source_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),driver_pF=driver_pF,external_low_gate_C_series_ohm=branch_ohm,explicit_clamps=clamps,deck_sha256=hashlib.sha256(s.encode()).hexdigest()),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['source','out']:p.add_argument(n,type=Path)
    p.add_argument('--driver-pF',type=float,default=0);p.add_argument('--branch-ohm',type=float,default=.12);p.add_argument('--clamps',action='store_true');build(**vars(p.parse_args()))

"""Represent identified push-pull comparator outputs with finite propagation and output impedance."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

def bind(src,out,delay_ns,width_mv):
    filename='trial.cir'
    original=(src/filename).read_text()
    deck=original
    for prefix,upper,lower,output,positive,negative in [
      ('ilim','Sia clk ia filt thr cmp','Sialo ia 0 thr filt cmp','ia','filt','thr'),
      ('startup','Sstart clk startbias str ss cmp','Sstartlo startbias 0 ss str cmp','startbias','str','ss')]:
        checked=upper+'\n'+lower
        assert deck.count(checked)==1
        # The existing switch comparator has +/-2 mV hysteresis. Retain its
        # trip points by feeding the output state back into the differential input.
        raw='raw_'+prefix
        state='state_'+prefix
        level='level_'+prefix
        parts=[f'B{prefix}_d {raw} 0 V={{.5+.5*tanh((v({positive},{negative})+.002*(2*v({state})-1))/{width_mv*1e-3:g})}}',
          f'R{prefix}_prop {raw} {state} 1k',f'C{prefix}_prop {state} 0 {delay_ns/0.693147:g}p',
          f'B{prefix}_level {level} 0 V={{.5+.5*tanh((v({state})-.5)/.05)}}',
          f'B{prefix}_up clk {output} I={{v(clk,{output})*v({level})/75}}',
          f'B{prefix}_dn {output} 0 I={{v({output})*(1-v({level}))/75}}',f'C{prefix}_out {output} 0 5p']
        deck=deck.replace(checked,'\n'.join(parts))
    deck='\n'.join(line+' @dl[id] @dh[id] v(drvdd,drvout) i(Lexternal_boot)' if line.startswith(('.save ','wrdata ')) else line for line in deck.splitlines())+'\n'
    out.mkdir(parents=True,exist_ok=True);(out/filename).write_text(deck);shutil.copyfile(src/'vendor.lib',out/'vendor.lib')
    (out/'comparator.json').write_text(json.dumps(dict(parent_sha256=hashlib.sha256(original.encode()).hexdigest(),sha256=hashlib.sha256(deck.encode()).hexdigest(),delay_ns=delay_ns,width_mV=width_mv,threshold_feedback_mV=2,output_ohm=75,output_pF=5),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('src','out'):p.add_argument(n,type=Path)
    p.add_argument('delay_ns',type=float);p.add_argument('width_mv',type=float);bind(**vars(p.parse_args()))

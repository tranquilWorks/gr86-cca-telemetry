"""Bind extracted electric coupling to two routed analog monitor nets and retain comparator inputs."""
import argparse
import csv
import hashlib
import json
import shutil
from pathlib import Path

VICTIMS={'5V_COMP_MON':'sense','5V_IAMP':'amp_land'}
AGGRESSORS={'5V_SW':'sw','5V_HO':'ho','5V_BST':'bst','5V_LO':'lo','5V_LO_GATE':'padgate',
            '5V_SYNC':'sync','5V_SYNC_OUT':'syncout','CAN2_SCK':'can_sck','CAN2_MOSI':'can_mosi'}

def bind(src, field, out, factor, rout, fault):
    source=(src/'trial.cir').read_text()
    deck=source
    if deck.count('Rfilter amp2 filt ')!=1:raise ValueError('Unexpected current-amplifier output circuit')
    deck=deck.replace('Rfilter amp2 filt ',f'Eamp_load ao_drive 0 amp2 0 1\nRamp_load ao_drive amp_land {rout:g}\nRfilter amp_land filt ')
    rows=[]
    extra=['Vnoise_sck can_sck 0 PULSE(0 3.366 0 1n 1n 24n 50n)',
           'Vnoise_mosi can_mosi 0 PULSE(0 3.366 .3n 1n 1n 24n 50n)']
    for net,node in VICTIMS.items():
        groups=sorted(field.glob(net+'-*/mutual.csv'))
        if not groups:raise ValueError(net)
        caps={};grounds=[]
        for f in groups:
            report=json.loads((f.parent/'result.json').read_bytes())
            grounds.append(report['ground_pF'])
            for r in csv.DictReader(f.open()):
                n=r['source'];caps[n]=max(caps.get(n,0.),float(r['mutual_pF']))
        # The existing 100 pF monitor capacitor remains explicit in the fixture.
        extra.append(f'Ctrace_{node} {node} 0 {min(grounds):.9g}p')
        for source_net,c in sorted(caps.items()):
            if factor:
                extra.append(f'Cc_{node}_{AGGRESSORS[source_net]} {node} {AGGRESSORS[source_net]} {c*factor:.10g}p')
            rows.append(dict(victim=net,source=source_net,coefficient_pF=c,scale=factor))
    if fault:
        extra.append(f'Cfault sw sense {fault:g}p')
    deck=deck.replace('.options ', '\n'.join(extra)+'\n.options ')
    nodes=' v(sense) v(thresh) v(filt) v(thr) v(amp_land) v(amp2) v(syncout)'
    deck='\n'.join(line+nodes if line.startswith(('.save ','wrdata ')) else line for line in deck.splitlines())+'\n'
    out.mkdir(parents=True,exist_ok=True);(out/'trial.cir').write_text(deck);shutil.copyfile(src/'vendor.lib',out/'vendor.lib')
    (out/'pickup.json').write_text(json.dumps(dict(parent_sha256=hashlib.sha256(source.encode()).hexdigest(),deck_sha256=hashlib.sha256(deck.encode()).hexdigest(),couplings=rows,amp_output_ohm=rout,extra_fault_pF=fault),indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('src','field','out'):p.add_argument(k,type=Path)
    for k in ('factor','rout','fault'):p.add_argument(k,type=float)
    bind(**vars(p.parse_args()))

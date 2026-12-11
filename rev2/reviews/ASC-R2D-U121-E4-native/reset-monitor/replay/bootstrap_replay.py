"""Apply the two physical bootstrap trace resistances and a stated capacitance/inductance sensitivity to the matched startup fixture."""
import argparse
import csv
import json
import re
import shutil
from pathlib import Path


def prepare(template, candidate, paths, out, capacitance_nf, loop_nh):
    from native import read
    parts=read(candidate)
    if parts['C124']!=('100n /50V X7R','GCM155R71H104KE02D',{'1':'5V_BST','2':'5V_SW'}):
        raise ValueError('unexpected fitted bootstrap capacitor')
    with paths.open() as source:
        rows=list(csv.DictReader(source))
    pairs=[('U121.17','C124.1'),('C124.2','U121.19')]
    resistance=[]
    for pair in pairs:
        row,=[r for r in rows if (r['source'],r['destination'])==pair and r['connected']=='True']
        resistance.append(float(row['hot_path_mohm'])/1000)
    if capacitance_nf<=0 or loop_nh<=0:raise ValueError('positive capacitance and loop inductance required')
    deck=(template/'cold.cir').read_text()
    branch='\n'.join([f'Rbst_trace bst bst_trace {resistance[0]:.12g}',f'Lbst_loop bst_trace bst_pad {loop_nh:g}n',
                      f'Cbootstrap bst_pad sw_pad {capacitance_nf:g}n',f'Rsw_trace sw_pad sw {resistance[1]:.12g}'])
    deck,changes=re.subn(r'(?m)^Cbootstrap bst sw \S+$',branch,deck)
    if changes!=1 or '.control' in deck or not deck.rstrip().endswith('.end'):raise ValueError('unexpected baseline deck')
    out.mkdir(exist_ok=True,parents=True)
    (out/'cold.cir').write_text(deck.rstrip()[:-4]+'.control\nset filetype=binary\nrun stream.raw\nquit\n.endc\n.end\n')
    shutil.copyfile(template/'controller.lib',out/'controller.lib')
    (out/'bounds.json').write_text(json.dumps(dict(capacitance_nF=capacitance_nf,assumed_loop_nH=loop_nh,hot_trace_ohms=resistance),indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('template','candidate','paths','out'):p.add_argument(name,type=Path)
    p.add_argument('--cap-nf',type=float,required=True);p.add_argument('--loop-nh',type=float,required=True)
    a=p.parse_args();prepare(a.template,a.candidate,a.paths,a.out,a.cap_nf,a.loop_nh)

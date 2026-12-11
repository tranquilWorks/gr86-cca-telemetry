"""Replay the two global limiting AC corners on a separate, 4097-frequency grid."""
import argparse,csv,itertools,json,hashlib
from pathlib import Path
from native import read,verify,value
from refine_loop import trial

def run(a):
    parts=read(a.cad/'candidate.xml');verify(parts,json.loads((a.cad/'contract.json').read_text()))
    a.out.mkdir(parents=True,exist_ok=True)
    summaries={p:json.loads((p/'summary.json').read_text()) for p in a.sweeps}
    variations=list(itertools.product([.9775,1.0225],[.65,1.25],[.95,1.25],[.945,1.055],[.9775,1.0225]))
    assert sum(s['total'] for s in summaries.values())==204472320
    result={}
    for tag,global_key,corner_key,col in [('phase','minimum_phase_deg','phase_deg','min_phase_deg'),('gain','minimum_gain_dB','gain_dB','min_gain_dB')]:
        p,s=min(summaries.items(),key=lambda item:item[1][global_key]);corner=min(s['corners'],key=lambda r:r[corner_key])
        stage=p/str(corner['index'])/'stages.csv'
        assert hashlib.sha256(stage.read_bytes()).hexdigest()==corner['stage_table_sha256']
        with stage.open() as f:row=min(csv.DictReader(f),key=lambda r:float(r[col]))
        assert abs(float(row[col])-corner[corner_key])<1e-6
        scales=variations[int(row[tag+'_profile'])]
        injection=[value(parts,r)*k for r,k in zip(('R184','C183','C184','R185'),corner['passive_scales'])]+['syncout']
        modifier=float(s['channel_and_gain_arguments'][-1])
        fine=trial(parts,row,scales,0,a.out,tag+'-bode',injection,modifier)
        result[tag]=dict(gain_scale=modifier,coarse_value=float(row[col]),compensation_scales=scales,
                         injection_scales=corner['passive_scales'],output_stage=row,
                         **dict(zip(('crossings','unity_Hz','phase_deg','gain_dB'),fine)))
    (a.out/'refined.json').write_text(json.dumps(result,indent=2)+'\n')
    print([(k,result[k]['phase_deg'],result[k]['gain_dB']) for k in result])
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('cad',type=Path);p.add_argument('out',type=Path)
    p.add_argument('sweeps',nargs='+',type=Path);run(p.parse_args())

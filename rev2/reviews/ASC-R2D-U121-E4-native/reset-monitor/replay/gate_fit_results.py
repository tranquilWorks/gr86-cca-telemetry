"""Summarize channel dissipation and gate timing only in completed calibrated KLU windows."""
import argparse,csv,json
from pathlib import Path
from window_audit import audit
from channel_energy import measure
HEAD='start_us period_ns high_ns low_ns local_VIN_min_V TP122_min_V TP122_max_V FB_mVpp BST_min_V peak_winding_A'.split()
def run(a):
    rec=[]
    for j in sorted(a.root.glob('*/*/*/result.json')):
        p=j.parent;data=json.loads(j.read_text());case=p.name
        row=dict(group=p.parent.name,case=case,run=p.parent.parent.name,step_ns=data['max_step_ns'],method=data['method'],solve=data['solve'],deck_sha256=data['deck_sha256'],diagnostic=' | '.join(data['errors']))
        if data['solve']=='measured':
            cyc=audit(p)
            with (p/'cycles.csv').open('w') as f:
                w=csv.writer(f,lineterminator='\n');w.writerow(HEAD);w.writerows(cyc)
            power=list(measure(p));dt=sum(float(e[3]) for e in power);avg=[sum(float(e[3])*e[i] for e in power)/dt for i in (5,6,7)]
            row.update(cycles=len(cyc),frequency_kHz=1e6*len(cyc)/sum(v[1] for v in cyc),min_on_ns=min(v[2] for v in cyc),max_on_ns=max(v[2] for v in cyc),min_off_ns=min(v[3] for v in cyc),TP122_min_V=min(v[5] for v in cyc),TP122_max_V=max(v[6] for v in cyc),min_FB_mVpp=min(v[7] for v in cyc),min_BST_V=min(v[8] for v in cyc),winding_abs_peak_A=max(v[9] for v in cyc),Q121_channel_W=avg[0],Q122_channel_W=avg[1],winding_copper_W=avg[2],combined_channel_W=avg[0]+avg[1])
            with (p/'cycle-power.csv').open('w') as f:
                w=csv.writer(f,lineterminator='\n');w.writerow('group case start_us period_ns winding_R_ohm Q121_W Q122_W winding_W'.split());w.writerows(power)
        rec.append(row)
    with a.out.open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for row in rec for k in row)),lineterminator='\n');w.writeheader();w.writerows(rec)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('root',type=Path);p.add_argument('out',type=Path);run(p.parse_args())

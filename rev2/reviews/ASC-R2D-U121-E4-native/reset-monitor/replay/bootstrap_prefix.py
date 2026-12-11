"""Audit the local BST-to-SW pin voltage at accepted samples in a completed or partially generated raw file."""
import argparse,csv,hashlib,json
from pathlib import Path
import numpy as np

def analyze(p,stop_s,out):
    out.mkdir(parents=True,exist_ok=True)
    f=p/'stream.raw'
    with f.open('rb') as h:
        fields=[]
        while True:
            line=h.readline()
            if line==b'Binary:\n':break
            if not line:raise ValueError('incomplete header')
            if line.startswith(b'\t'):fields.append(line.split()[1].decode())
        offset=h.tell();n=(h.seek(0,2)-offset)//(8*len(fields))
    a=np.memmap(f,mode='r',dtype='d',offset=offset,shape=(n,len(fields)))
    t=a[:,fields.index('time')]
    if t[-1]<stop_s:raise ValueError(('short prefix',t[-1],stop_s))
    selected=int(np.searchsorted(t,stop_s,side='right'));q=a[:selected]
    t=q[:,0];pin=q[:,fields.index('v(bst)')]-q[:,fields.index('v(sw)')];high=pin>14;low=pin<-.3
    j=int(np.argmax(high|low)) if np.any(high|low) else None
    r=dict(deck_sha256=hashlib.sha256((p/'cold.cir').read_bytes()).hexdigest(),controller_sha256=hashlib.sha256((p/'controller.lib').read_bytes()).hexdigest(),
        stop_requested_s=stop_s,last_sample_s=t[-1],accepted_samples=selected,min_pin_V=pin.min(),max_pin_V=pin.max(),
        first_outside_s=t[j] if j is not None else None,max_at_s=t[pin.argmax()],min_at_s=t[pin.argmin()],
        above_14V_samples=int(high.sum()),below_minus_0p3V_samples=int(low.sum()))
    dt=np.diff(t)
    for label,test in [('high',high),('low',low)]:
        r[label+'_time_s_left_rectangle']=np.sum(dt*test[:-1])
    (out/'prefix.json').write_text(json.dumps(r,indent=2)+'\n')
    kk=set()
    for ix in [j,int(pin.argmax()),int(pin.argmin())]:
        if ix is not None:kk.update(range(max(0,ix-30),min(len(t),ix+31)))
    with (out/'pin-samples.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['sample','t_s','BST_V','SW_V','BST_minus_SW_V','TP122_V'])
        for i in sorted(kk):w.writerow([i,t[i],q[i,fields.index('v(bst)')],q[i,fields.index('v(sw)')],pin[i],q[i,fields.index('v(rail)')]])
    print(p.parent.name,selected,r['min_pin_V'],r['max_pin_V'],r['first_outside_s'])
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('p',type=Path);p.add_argument('stop_s',type=float);p.add_argument('out',type=Path)
    analyze(**vars(p.parse_args()))

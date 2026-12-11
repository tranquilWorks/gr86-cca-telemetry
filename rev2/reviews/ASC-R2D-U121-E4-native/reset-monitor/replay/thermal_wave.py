"""Recover the two body-diode losses from accepted voltages and apply the CAD thermal-resistance matrix."""
import argparse,csv,json,math,re
from pathlib import Path
import numpy as np
from scipy.special import wrightomega

def rows(path):
    with path.open() as f:return list(csv.DictReader(f))
def solve(paths,matrices,out,replays):
    replay = {r["source_deck_sha256"]:r for f in replays for r in [json.loads(f.read_text())]}
    power=[];heat=[]
    for path in paths:
        r=json.loads((path/'result.json').read_text());assert r['solve']=='measured'
        deck=(path/'trial.cir').read_text()
        assert '.model body D(Is=1n Rs=.035 N=1.15)' in deck and '.temp ' not in deck.lower()
        assert all(s in deck for s in ('Dh sw vin body','Dl ls sw body','Mupper vin gh sw sw','Mlower sw gl ls ls'))
        with (path/'closed.dat').open() as f:
            names=next(f).split();wv=np.loadtxt(f)
        t=wv[:,0];cy=rows(path/'cycles.csv');start=float(cy[0]['start_us'])*1e-6
        end=float(cy[-1]['start_us'])*1e-6+float(cy[-1]['period_ns'])*1e-9
        inside=(t>start)&(t<end);grid=np.r_[start,t[inside],end]
        def avg(y):return np.trapezoid(np.interp(grid,t,y),grid)/(end-start)
        def v(k):return wv[:,names.index(k)]
        label=path.parent.name;case=path.name
        def body(vak):
            scale=.035/(1.15*8.617333262e-5*300.15);bias=1e-9*scale
            return wrightomega(np.log(bias)+bias+vak*scale/.035)/scale-1e-9
        ph=[]
        for part,vd,ch in [('Q121',v('v(vin,sw)'),v('@mupper[id]')),('Q122',v('v(sw,ls)'),v('@mlower[id]'))]:
            vak=-vd;idb=body(vak);channel=avg(vd*ch);diode=avg(vak*idb)
            gate=None
            if part=='Q121':rg=3.;gate=avg((v('v(ho,sw)')-v('v(gh,sw)'))**2/rg)
            elif 'Rgl lo gl 4.0' in deck:gate=avg((v('v(lo,ls)')-v('v(gl,ls)'))**2/4)
            elif 'v(padgate,ls)' in names:gate=avg((v('v(padgate,ls)')-v('v(gl,ls)'))**2/4)
            else:gate=replay[r['deck_sha256']]['internal_gate_W']
            total=channel+diode+gate;ph.append(total)
            assert min(diode,channel)>-1e-6 and np.all(np.isfinite(idb))
            power.append(dict(profile=label,case=case,part=part,cycles=len(cy),duration_us=(end-start)*1e6,channel_W=channel,body_diode_W=diode,
                              internal_gate_ohm_loss_W=gate,modeled_device_W=total,deck_sha256=r['deck_sha256']))
        for f in matrices:
            data=rows(f);hs=sorted(set(float(q['surface_h_W_m2K']) for q in data));pitch=float(data[0]['pitch_mm'])
            for h in hs:
                for i,(part,rth) in enumerate([('Q121',2.),('Q122',3.4)]):
                    obs={q['unit_heat_source']:float(q['pad_rise_K_per_W']) for q in data if q['observed_pad']==part and float(q['surface_h_W_m2K'])==h}
                    pad=obs['Q121']*ph[0]+obs['Q122']*ph[1]
                    heat.append(dict(profile=label,case=case,pitch_mm=pitch,surface_h_W_m2K=h,part=part,pad_rise_K=pad,
                                     package_R_jmb_max_K_W=rth,junction_rise_K=pad+ph[i]*rth))
    out.mkdir(parents=True,exist_ok=True)
    for n,rr in [('device-power',power),('temperature-rise',heat)]:
        with (out/(n+'.csv')).open('w') as f:
            w=csv.DictWriter(f,fieldnames=list(rr[0]),lineterminator='\n');w.writeheader();w.writerows(rr)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('out',type=Path)
    p.add_argument('--paths',nargs='+',type=Path,required=True);p.add_argument('--matrices',nargs='+',type=Path,required=True)
    p.add_argument('--gate-replays',nargs='*',type=Path,default=[])
    a=p.parse_args();solve(a.paths,a.matrices,a.out,a.gate_replays)

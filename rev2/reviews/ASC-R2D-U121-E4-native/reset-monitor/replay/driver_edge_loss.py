"""Identify which switching transition dissipates power during simultaneous channel current."""
import argparse,csv,json
from pathlib import Path
import numpy as np
def run(d):
    rows=[]
    for f in sorted(d.glob('*/solved/result.json')):
        j=json.loads(f.read_text())
        if j['solve']!='measured':continue
        with (f.parent/'closed.dat').open() as inp:keys=next(inp).lower().split();vals=np.loadtxt(inp)
        t=vals[:,0];w=vals[t>t[-1]-23e-6];v=lambda k:w[:,keys.index(k)]
        time=w[:,0];gate=v('v(drvout,sw)');ho=v('v(ho,sw)');swp=v('v(sw,ls)');drive=v('v(duty_gate)');on=np.minimum(v('@mupper[id]'),v('@mlower[id]'));imax=on.argmax();edges=np.where((drive[:-1]>.5)!=(drive[1:]>.5))[0]+1
        pre=edges[edges<=imax];post=edges[edges>imax];ix=min([*pre[-1:],*post[:1]],key=lambda x:abs(time[x]-time[imax]))
        delta=(time[imax]-time[ix])*1e9;idx=[r for r in edges if time[0]+120e-9<time[r]<time[-1]-120e-9]
        by={}
        for up in (True,False):
            peaks=[];energy=[]
            for e in idx:
                if (drive[e]>.5)!=up:continue
                ii=np.where(abs(time-time[e])<110e-9)[0];peaks.append(on[ii].max());energy.append(np.trapezoid(np.maximum(0,on[ii])*(v('v(vin,sw)')[ii]+swp[ii]),time[ii])*1e9)
            if peaks:by.update({('on' if up else 'off')+'_overlap_A':max(peaks),('on' if up else 'off')+'_max_overlap_nJ':max(energy)})
        rows.append(dict(case=f.parent.parent.name,peak_CCI_A=on[imax],nearest_driver_edge='rise' if drive[ix]>.5 else 'fall',relative_ns=delta,HO_V=ho[imax],driver_out_V=gate[imax],upper_die_V=v('v(gh,sw)')[imax],lower_die_V=v('v(gl,ls)')[imax],driver_supply_min_V=v('v(drvdd,sw)').min(),driver_supply_max_V=v('v(drvdd,sw)').max(),**by))
    if rows:
        with (d/'driver-edges.csv').open('w') as o:
            wr=csv.DictWriter(o,rows[0],lineterminator='\n');wr.writeheader();wr.writerows(rows)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('d',type=Path);run(p.parse_args().d)

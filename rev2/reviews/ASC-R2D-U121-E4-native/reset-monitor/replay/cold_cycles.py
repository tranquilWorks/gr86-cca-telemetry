"""Measure every complete high-side gate cycle from 7 to 8 ms on a discharged TI replay."""
import argparse,csv,gzip,json
from pathlib import Path
from stream_cold import raw_records

def measure(raw,dest):
    dest.mkdir(parents=True,exist_ok=True)
    prev=None;rise=fall=None;lo=hi=None;cycles=[];edges=0;min6=float('inf');max6=float('-inf')
    peak=imax=0.;end=0.;bad=[];shunt=None;enable_starts=enable_stops=0;was_enabled=False
    for r in raw_records(raw):
        t=r['time'];rv=r['v(rail)'];fb=r['v(fb)'];current=r['i(lpower)']
        if t<end:raise ValueError('time reversed')
        end=t;imax=max(imax,abs(current))
        enabled=r['v(en)']>1.2
        enable_starts+=int(enabled and not was_enabled);enable_stops+=int(was_enabled and not enabled);was_enabled=enabled
        if t>=.006 and 'v(zcurrent)' in r:
            observed=r['v(zcurrent)']*1000;shunt=observed if shunt is None else min(shunt,observed)
        if t<.006:peak=max(peak,rv)
        else:min6=min(min6,rv);max6=max(max6,rv)
        if t<.00699:continue
        sw=r['v(sw)'];boot=r['v(bst)']-sw;gate=r['v(ho)']-sw-.5*boot
        v=(fb,rv,boot,r['v(vin)'],current)
        if prev is not None:
            pt,pg,pv=prev
            if (pg<0)!=(gate<0):
                frac=-pg/(gate-pg);tc=pt+frac*(t-pt)
                cross=tuple(x+frac*(y-x) for x,y in zip(pv,v))
                if gate>=0:
                    if .007<=tc<.008:edges+=1
                    if rise is not None and .007<=rise and tc<=.008:
                        if fall is None:bad.append(rise)
                        else:
                            for k,y in enumerate(cross):lo[k]=min(lo[k],y);hi[k]=max(hi[k],y)
                            cycles.append([rise,tc-rise,fall-rise,tc-fall,(hi[0]-lo[0])*1000,lo[1],hi[1],lo[2],lo[3],max(abs(hi[4]),abs(lo[4]))])
                    rise=tc;fall=None;lo=list(cross);hi=list(cross)
                elif rise is not None:fall=tc
        if lo is not None:
            for k,y in enumerate(v):lo[k]=min(lo[k],y);hi[k]=max(hi[k],y)
        prev=t,gate,v
    if end<.008 or len(cycles)<2 or bad:raise ValueError(f'incomplete waveform or malformed cycles: end={end}, cycles={len(cycles)}, missing falling edges={len(bad)}')
    with (dest/'gate-cycles.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow('rise_s period_s high_s low_s FB_mVpp rail_min_V rail_max_V bootstrap_min_V local_VIN_min_V max_abs_winding_A'.split());w.writerows(cycles)
    hz=len(cycles)/sum(row[1] for row in cycles)
    res=dict(last_accepted_s=end,rising_edges_in_window=edges,complete_cycles=len(cycles),frequency_Hz=hz,shortest_period_ns=min(v[1] for v in cycles)*1e9,
             minimum_on_ns=min(v[2] for v in cycles)*1e9,maximum_on_ns=max(v[2] for v in cycles)*1e9,minimum_off_ns=min(v[3] for v in cycles)*1e9,
             minimum_FB_mVpp=min(v[4] for v in cycles),maximum_FB_mVpp=max(v[4] for v in cycles),minimum_bootstrap_V=min(v[7] for v in cycles),
             minimum_local_VIN_V=min(v[8] for v in cycles),peak_abs_winding_A=imax,startup_peak_V=peak,regulated_min_V=min6,regulated_max_V=max6)
    res.update(minimum_regulated_shunt_mA=shunt,enable_starts=enable_starts,enable_stops=enable_stops,
               TI_7V_bootstrap_condition_met=res['minimum_bootstrap_V']>=7)
    res['measured_cycle_and_rail_limits_pass']=bool(res['minimum_off_ns']>=200 and res['minimum_bootstrap_V']>0 and hz<=1e6 and res['minimum_on_ns']>50 and res['maximum_on_ns']<=1000 and res['minimum_FB_mVpp']>=12 and imax<3.7 and peak<=5.10 and 4.90<=min6<=max6<=5.10)
    res['issued_numeric_limits_pass']=None if shunt is None else bool(res['measured_cycle_and_rail_limits_pass'] and shunt>=.120 and enable_starts==1 and enable_stops==0)
    (dest/'cycle-summary.json').write_text(json.dumps(res,indent=2)+'\n')
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('raw',type=Path);ap.add_argument('dest',type=Path);a=ap.parse_args();measure(a.raw,a.dest)

"""Predict the EN threshold crossing of the fitted RC after an input sag or power removal."""
import argparse
import csv
from itertools import product
import math
from pathlib import Path
from xml.etree import ElementTree

def crossing(initial, final, duration, tau, trip):
    # Exact RC response to a linear ramp followed by a constant input.
    def sensor(t):
        if duration==0:
            return final+(initial-final)*math.exp(-t/tau)
        r=min(t,duration)
        partial=initial+(final-initial)/duration*(r+tau*math.expm1(-r/tau))
        return partial if t<=duration else final+(partial-final)*math.exp(-(t-duration)/tau)
    lo=0.;hi=duration+40*tau
    if not initial>trip>final or sensor(hi)>trip:
        raise ValueError("Input event does not cross threshold")
    for _ in range(65):
        mid=(lo+hi)/2
        if sensor(mid)>trip:lo=mid
        else:hi=mid
    ideal=duration*(initial-trip)/(initial-final)
    return hi,hi-ideal

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("netlist",type=Path);p.add_argument("csv",type=Path);args=p.parse_args()
    parts=ElementTree.parse(args.netlist)
    for ref,mpn in (("R125","CRCW1206100KFKEA"),("R126","TNPW060327K4BEEA"),("C132","GRM1885C1H103FA01D")):
        if parts.find(f"components/comp[@ref='{ref}']").findtext("fields/field[@name='MPN']")!=mpn:
            raise ValueError("Unexpected component "+ref)
    rows=[]
    for top,base,cap,bias,pin,initial,final,ramp in product((98000,102000),(27400*.9965,27400*1.0035),
          (9.8,10.2),(-100,100),(1.35,1.47),(8.,16.),(0.,6.),(0.,.001,.010)):
        tau=cap*1e-9*top*base/(top+base)
        trip=pin*(1+top/base)+bias*1e-9*top
        time,delay=crossing(initial,final,ramp,tau,trip)
        rows.append(dict(start_V=initial,end_V=final,ramp_ms=ramp*1000,top_ohm=top,bottom_ohm=base,C_nF=cap,
                         pin_bias_nA=bias,pin_fall_V=pin,input_trip_V=trip,RC_us=tau*1e6,
                         trip_after_event_us=time*1e6,delay_from_static_crossing_us=delay*1e6))
    with args.csv.open("w",newline="") as f:
        w=csv.DictWriter(f,rows[0].keys(),lineterminator="\n");w.writeheader();w.writerows(rows)
    for end in (0,6):
        print(end,"V step, max delay us",max(r["trip_after_event_us"] for r in rows if r["ramp_ms"]==0 and r["end_V"]==end))

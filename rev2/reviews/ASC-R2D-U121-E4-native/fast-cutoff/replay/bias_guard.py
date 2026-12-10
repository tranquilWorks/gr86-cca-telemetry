"""Bound enable during a floating supervisor output at auxiliary supply power-up."""
import argparse,csv,itertools,json,math
from pathlib import Path
from native import read,value,verify

def rows(parts):
    # Solve resistive sense and enable nodes analytically for each bias-capacitor voltage.
    # Neglect the small EN capacitance; an increasing EN is then slightly faster.
    for sign in itertools.product((-1,1),repeat=6):
        ra,rb,rh,rp,rg,rs=[value(parts,k)*(1+.004125*x) for k,x in zip(('R125','R126','R176','R177','R178','R179'),sign)]
        source_r=1/(1/ra+1/rb)
        gs=1/(rh+source_r)
        # Both open drains float, VIN is at maximum, both comparator bias currents have the adverse polarity.
        source=20.395*rb/(ra+rb)+50e-9*source_r
        gen=gs+1/rg+1/rp
        offset=(source*gs+11e-6)/gen
        transfer=1/rp/gen
        gbias=1/rs+(1-transfer)/rp
        bias=lambda supply:(supply/rs+offset/rp)/gbias
        final=bias(3.366)
        for label,start,cap_scale in [('cold',0,.946),('steady_at_1p8V',bias(1.8),.946),('one_bias_cap_open',bias(1.8),.473),('brief_bias_brownout',final,.946)]:
            tau=(value(parts,'C132')+value(parts,'C181'))*cap_scale/gbias
            at450=(final+(start-final)*math.exp(-450e-6/tau))*transfer+offset
            limit=(1.164-offset)/transfer
            cross=0 if start>=limit else -tau*math.log((final-limit)/(final-start))
            yield [' '.join(map(str,sign)),label,at450,1e6*cross,int(at450<1.164)]
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('xml','contract','output'):p.add_argument(k,type=Path)
    a=p.parse_args();parts=read(a.xml);verify(parts,json.loads(a.contract.read_text()))
    with a.output.open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['signs_R125_R126_R176_R177_R178_R179','initial_condition','upper_EN_at_450us_V','earliest_EN_crossing_us','held_below_minimum_EN']);w.writerows(rows(parts))

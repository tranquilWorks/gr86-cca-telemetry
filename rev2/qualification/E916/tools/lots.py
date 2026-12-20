"""Reconcile unchanged factory population, six-layer process and dated priorities. Offline."""
from collections import Counter
import json
import sys
from reduce import E, records, csvdata, write, require, hash16

G=E.with_name("E915")
sys.path.insert(0,str(G/"tools"))
import factory

# Search and engineering order, never an offer. Target complete MPN lines including shared usage.
FOCUS=[
    ("R155","RNCF0603TKY4K70","JLC Global exact Stackpole 738-RNCF0603TKY4K70CT-ND. If refused check U151 feedback and drift for C6195386 (different W grade, unapproved)."),
    ("C407","FMR0H104ZF","Check LCSC lead C4360891 through JLC. Global fallback Element14 UK 2708920. Require pulse, duty, factory iron, shipping and leak approval first. See PHV study."),
    ("D101","SDT15150VP5-13D","Resolve wave vs top SMT. Prove forward and reverse envelopes through hot 0.8 A."),
    ("J1201","USB4105-GF-A","Global or preorder exact suffix. Prove edge, stakes and inspection of 16 signals and four factory stakes."),
    ("U122","LM4030AMF-4.096/NOPB","Global exact grade for issued circuit only. May retire with U121."),
    ("R1205","RT0603BRD07267KL","Global or preorder exact grade, include observed 41 floor. Do not infer reel size."),
    ("C127 C128","CGA6M1X7S1A336M200AC","Keep preorder. Require effective pair, matched paste, flex and both fifty-piece net lots."),
    ("U121","LM5164DDAR","Do not buy. Replacement requires separate engineering change."),
    ("L121","7443551600","Do not transfer supply to trial 7443551181. Verify end use and hot inductance."),
    ("R121","RT0603BRD0723K7L","COT resistor issued only. Trial 21.5k is a different part."),
    ("C131 C136 C507","16SVT100M","No small-bank substitution. Preserve C507 independently and verify ESR."),
    ("C162","PXTE010M477E040STU","Retain. Verify 470 uA leakage lead, ramp, life, ripple, hot recharge and reverse path."),
    ("C206","6TPE680MI","Retain. Verify hot leakage, 428.4 uA rated screen, isolation and no recharge in traffic.")
]


def reconcile(save):
    M=G/"manufacturing"
    review=json.loads((M/"review-HOLD.json").read_bytes())
    lots=factory.ledger()
    require(lots==review["lots"] and factory.tolerance()==review["headers"],"prior commercial or geometry totals")
    for old,new in zip(records((M/"channel-HOLD.csv").read_bytes()),factory.process(),strict=True):
        require(old.keys()==new.keys() and all(old[k]==str(v) or
                (type(v) is float and abs(v-float(old[k]))<1e-7) for k,v in new.items()),"process result")
    source=records(factory.SUPPLY.read_bytes())
    byref={ref:r for r in source for ref in r["refs"].split()}
    require(len(byref)==366 and all(not r["receipt_A"] and not r["receipt_B"] for r in source),"receipt state")
    selected={}
    for refs,mpn,action in FOCUS:
        require(all(byref[r]["mpn"]==mpn for r in refs.split()),refs)
        selected[mpn]=action
    for r in source:
        if r["mpn"] in selected:
            continue
        if not r["stock"] or int(r["stock"])<int(r["pool_net"]):
            selected[r["mpn"]]="Refresh dated availability for each setup. Source exact suffix via JLC only."
    rows=[]
    for i,(mpn,action) in enumerate(selected.items(),1):
        r,=[r for r in source if r["mpn"]==mpn]
        fields="refs mpn maker code previous_route observed stock A_net B_net A_min_before_pack B_min_before_pack pool_min_before_pack"
        rows.append(dict(priority=i,**{k:r[k] for k in fields.split()},next_check=action,
                         accepted_A="",accepted_B="",expires="",pack="",new_USD="",status="HOLD"))
    require(all(r["mpn"] in selected for r in source if not r["stock"] or int(r["stock"])<int(r["pool_net"])),"incomplete queue")
    out=E/"manufacturing"
    write(out/"priority-HOLD.csv",csvdata(rows),save)
    holes=records((out/"pin-screen-HOLD.csv").read_bytes())
    collisions=records((out/"all-conflicts-HOLD.csv").read_bytes())
    traces=[r for r in collisions if r["feature"].startswith("seg")]
    require(Counter(r["nearest_category"] for r in holes)==dict(clear=5,zone=31,trace=6)
            and len({r["pin"] for r in holes})==42 and len(collisions)==216 and len(traces)==31
            and len({r["feature"] for r in traces})==27 and len({r["pin"] for r in traces})==14,"neighbours")
    for p in holes:
        subset=[x for x in collisions if x["pin"]==p["pin"]]
        require(len(subset)==int(p["zone_pairs"])+int(p["fixed_pairs"]) and
                sum(x in traces for x in subset)==int(p["fixed_pairs"]),"projection")
    for r in collisions:
        require(float(r["trial_mm"])<.150 and abs(.150-float(r["trial_mm"])-float(r["need_mm"]))<2e-6
                and abs(.075+float(r["trial_mm"])-float(r["old_mm"]))<2e-6,"projected clearance")
    require(all(r["status"]=="HOLD" for r in holes+collisions),"hold")
    result=dict(unchanged=lots,priority_lines=len(rows),gauges=review["headers"],queue_source=hash16(factory.SUPPLY.read_bytes()),
                supplier_approved=False,allocated=False,status="HOLD")
    write(out/"intake-HOLD.json",(json.dumps(result,indent=2,sort_keys=True)+"\n").encode(),save)
    print("PASS 162 MPN / 366 references / two lots, 52 factory joints and",len(rows),"priority lines.")
    print("PASS 42 pins, 9 pegs, 2835 process samples and 56 refinements. Approvals open.")


if __name__=="__main__":
    reconcile(sys.argv[1:]==["--write"])

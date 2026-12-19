"""Reopen the held order package, reconcile process and lot evidence and expose missing terms."""
from collections import Counter
from decimal import Decimal
import json
import sys

from power_report import HOME, F, read, emit, check, digest, near
import package

D=F.with_name("E912")
M=HOME/"manufacturing"
ORDER=F/"preferred-25-HOLD.zip"
FAB=F/"package/fabrication/E913-Gerber-NC-HOLD.zip"
SUPPLY=F/"sourcing/preferred-lots-HOLD.csv"
REVIEW=F/"package/review"


def process():
    loc=D/"checks/lines"
    sections=read(loc/"process.csv")
    mesh=read(loc/"mesh.csv")
    results=[]
    for limit in read(loc/"process-gates.csv"):
        tag=limit["section"]
        mode=limit["tolerance"]
        def selected(rows):
            return [r for r in rows if r["section"]==tag and r["variant"]==mode]
        points=selected(sections)
        finer=selected(mesh)
        spread=max(abs(float(r["mesh3"])-float(r["Zdiff"])) for r in finer)
        z=[float(r["Zdiff"]) for r in points]+[float(r["mesh3"]) for r in finer]
        a,b=min(z),max(z)
        margin=min(a-81,99-b)
        bad=sum(not 81<=x<=99 for x in z)
        check(len(points)==int(limit["sections"]) and len(finer)==4 and near(spread,limit["max_change_ohm"])
              and near(a,limit["minimum_ohm"]) and near(b,limit["maximum_ohm"]) and bad==int(limit["rejections"])
              and str(not bad)==limit["within_model"] and spread<.50,(tag,mode))
        row=dict(section=tag,process=mode,layer=points[0]["layer"],held_width=limit["width_held"],
                 points=len(points),refinements=len(finer),outside=bad,min_ohm=a,max_ohm=b,
                 low_spare=a-81,high_spare=99-b,min_spare=margin,mesh_change=spread,
                 extra_mesh_stress=margin-spread,status="HOLD")
        for k in ("width","gap","core","t","Dk"):
            sample=[float(p[k]) for p in points]
            row.update({k+"_min":min(sample),k+"_max":max(sample)})
        results.append(row)
    check(len(sections)==2835 and len(mesh)==56 and
          {(r["section"],r["process"]) for r in results if r["outside"]}==
          {("top","request"),("203um-unchanged","precision")},"adverse controls")
    return results


def tolerance():
    rows=read(M/"bores-HOLD.csv")
    pins=[r for r in rows if r["process"]=="PTH"]
    pegs=[r for r in rows if r["process"]=="NPTH"]
    hdr=read(M/"headers-HOLD.csv")
    dims=read(M/"dimensions-HOLD.csv")
    check(len(pins)==42 and len(pegs)==9 and len(hdr)==7 and len(rows)==51 and
          len({(r["ref"],r["feature"]) for r in rows})==51,"gauge count")
    for k,measures in (("pins",pins),("latches",pegs)):
        check(Counter(r["ref"] for r in measures)=={r["ref"]:int(r[k]) for r in hdr},k)
    def low(rows,k):
        return min(float(r[k]) for r in rows)
    check(all(r["status"]=="HOLD" for r in rows+hdr+dims) and low(pins,"pad_gap_mm")>=.15
          and low(rows,"controlled_stress_mm")>0 and low(dims,"proposed_15um_radial_mm")>0,"gauge scope")
    sign=lambda items,column:sum(float(r[column])<0 for r in items)
    return dict(pins=len(pins),latches=len(pegs),
        min_land_gap_mm=low(pins,"pad_gap_mm"),
        min_expanded_land_gap_mm=low(pins,"expanded_1p70_fixed_copper_mm"),
        expanded_below_150um=sum(float(p["expanded_1p70_fixed_copper_mm"])<.15 for p in pins),
        nominal_PTH_guide_mm=low(pins,"nominal_slack_mm"),nominal_NPTH_guide_mm=low(pegs,"nominal_slack_mm"),
        general_PTH_guide_mm=low(pins,"general_axis_stress_mm"),general_NPTH_guide_mm=low(pegs,"general_axis_stress_mm"),
        general_PTH_negative=sign(pins,"general_axis_stress_mm"),general_NPTH_negative=sign(pegs,"general_axis_stress_mm"),
        proposed_PTH_guide_mm=low(pins,"controlled_stress_mm"),proposed_NPTH_guide_mm=low(pegs,"controlled_stress_mm"),
        nominal_diagonal_mm=round(.64*2**.5,9),drawing_min_centered_mm=round(.97-.64*2**.5,9),
        proposed_diametral_mm=round(.980-.910-2*(.015+.015),6),
        proposed_ring_spare_mm=round(.775-.500-.015-.005-.254,6),
        CNC_spare_mm=low(hdr,"regular_CNC_slack_mm"),scored_spare_mm=low(hdr,"scored_slack_mm"),
        courtyard_spare_mm=low(hdr,"court_pair_150um_mm"),physical_fit=None)


def ledger():
    sites=read(F/"audit/preferred-HOLD.csv")
    ledger=read(SUPPLY)
    factory={r["ref"]:r["mpn"] for r in sites if r["process"]!="owner"}
    check(len(ledger)==len({r["mpn"] for r in ledger})==162 and
          len(factory)==366 and len(sites)==367 and {r["ref"] for r in sites}-factory.keys()=={"U401"}
          and sum(r["process"].startswith("SMT") for r in sites)==356,"assembly split")
    retained={"R155":"RNCF0603TKY4K70","C407":"FMR0H104ZF","L121":"7443551600","R121":"RT0603BRD0723K7L",
              "D101":"SDT15150VP5-13D","J1201":"USB4105-GF-A","C127":"CGA6M1X7S1A336M200AC",
              "C128":"CGA6M1X7S1A336M200AC",**dict.fromkeys(("C131","C136","C507"),"16SVT100M")}
    check(retained.items()<=factory.items(),"wrong population")
    rider=read(F/"package/factory/manual-joints-HOLD.csv")
    check(len(rider)==52 and sum(r["ref"]=="J1201" for r in rider)==4 and
          all(r["MPN"]==factory[r["ref"]] for r in rider),"joint list")
    demand={}
    part=[]
    for r in ledger:
        q=r["refs"].split()
        check(r["status"]=="HOLD" and len(q)==len(set(q)) and demand.keys().isdisjoint(q) and
              not any(r[k] for k in ("pack","buy_A","buy_B","buy_pool","receipt_A","receipt_B","reserve_month_6")),
              r["mpn"])
        demand.update(dict.fromkeys(q,r["mpn"]))
        n=len(q)*25
        check(n==int(r["A_net"])==int(r["B_net"]) and 2*n==int(r["pool_net"]),"net")
        floor=max(n+int(r["loss_each"] or 0),int(r["assembly_min_each"] or 0))
        moq=int(r["observed_moq"] or 0)
        check(max(floor,moq)==int(r["A_min_before_pack"])==int(r["B_min_before_pack"]) and
              max(2*floor,moq)==int(r["pool_min_before_pack"]),r["refs"])
        stock=int(r["stock"]) if r["stock"] else None
        if stock is not None:
            check(stock-n==int(r["stock_minus_A_net"]) and stock-2*n==int(r["stock_minus_pool_net"]),r["refs"])
        part.append((n,floor,max(floor,moq),max(2*floor,moq)))
    check(demand==factory,"lot / factory")
    def missing(field):
        return sum(not r[field] for r in ledger)
    net,floor,minimum,pool=map(sum,zip(*part))
    def deficit(k):
        return [(r["refs"],-int(r[k])) for r in ledger if int(r[k] or 0)<0]
    shortage=deficit("stock_minus_A_net")
    pooled=deficit("stock_minus_pool_net")
    price=sum(Decimal(r["ever_priced_partial_USD"] or 0) for r in ledger)
    totals=json.loads((F/"sourcing/rollup-HOLD.json").read_text())["preferred"]
    check(net==9150 and 2*floor==totals["min_after_known_losses"] and pool==totals["min_before_pack_pool"] and
          2*minimum==totals["min_before_pack_AplusB"] and price==Decimal(totals["partial_historical_USD"])
          and sorted(dict(shortage))==totals["short25"] and totals["live_receipts"]==0,"lot arithmetic")
    return dict(preferred_ledger=digest(SUPPLY),factory_MPN=len(ledger),net_each=net,known_floor_each=floor,
        known_moq_floor_each=minimum,two_setup_floor=2*minimum,pooled_floor=pool,missing_pack=missing("pack"),
        missing_loss=missing("loss_each"),missing_moq=missing("observed_moq"),missing_price=missing("ever_priced_partial_USD"),
        missing_stock=missing("stock"),historical_short_net25=dict(shortage),historical_short_net50=dict(pooled),
        short25=sum(dict(shortage).values()),short50=sum(dict(pooled).values()),partial_50_USD=str(price),
        live_receipts=0,landed_USD=None,orders=None)


def special():
    via=Counter(r["action"] for r in read(REVIEW/"via-openings.csv"))
    check(via=={"filled and copper capped":47,"check tent registration or cap":35},"via process")
    mask=read(REVIEW/"fine-pitch.csv")
    check(Counter(r["ref"] for r in mask)=={"U1301":7,"U1401":2}
          and all(float(r["copper_mm"])==.150 and
                  (float(r["mask_mm"]),float(r["stencil_mm"]))==((0,.185) if r["ref"]=="U1301" else (.25,.25))
                  for r in mask),"mask process")
    paste=json.loads((F/"audit/paste.json").read_text())
    check(sum(r["regions"] for r in paste.values())==1070 and all(r["unmatched"]==0 for r in paste.values()),"paste")
    t,=[r for r in read(REVIEW/"parallel.csv") if r["net_first"].endswith("USB_DM")]
    lines=D/"checks/power"
    initial=read(lines/"FMR-surge.csv")
    repetitive=[x for x in read(lines/"FMR-cycles.csv") if float(x["on_s"])==300 and float(x["off_s"])==10]
    check(len(repetitive)==len(initial)==2560,"C407 campaigns")
    bad=sum(float(r["charge_mean_uA"])>150 for r in repetitive)
    check(bad==512 and all(float(r["average300_uA"])>150 for r in initial),"duty")
    sites={x["ref"]:x for x in read(F.with_name("E913")/"checks/lands.csv")}
    for k in ("C131","C136","C507"):
        site=sites[k]
        check(site["MPN"]=="16SVT100M" and
              [float(site[x]) for x in ("gap_mm","length_mm","width_mm")]==[2.1,(9.1-2.1)/2,1.6],k)
    r=sites["R121"]
    check(r["MPN"]=="RT0603BRD0723K7L" and
          [float(r[x]) for x in ("gap_mm","length_mm","width_mm")]==[.85,.8,.95],"0603 lands")
    return dict(vias=via,paste=paste,mask_pairs=len(mask),tee=t,charge_300_10_above_150uA=bad,
                C6_and_C65_gap_length_width_mm=[2.1,3.5,1.6],R121_gap_length_width_mm=[.85,.8,.95],
                empty_average_range_uA=[op(float(r["average300_uA"]) for r in initial) for op in (min,max)],
                empty_initial_max_mA=max(float(r["initial_mA"]) for r in initial),
                empty_rms_max_mA=max(float(r["rms300_mA"]) for r in initial))


def main(write=False):
    check(__debug__ and digest(ORDER)=="835ea0dba9e1f5492a1632689fced7099fd87a1a55992becd88219dc9834a7f3" and
          digest(FAB)=="b2bdd61c8b79e77604c823f2919817cc9d675d52c8597371109aae01f0e07aaf" and
          digest(SUPPLY)=="9ef13dc5a019f38e5416ae1aae2ac76edebb160a8cce31e05178e8f94d362997","held inputs")
    package.main()
    emit(M/"channel-HOLD.csv",process(),write)
    summary=dict(status="HOLD",order=digest(ORDER),fab=digest(FAB),headers=tolerance(),lots=ledger(),features=special())
    path=M/"review-HOLD.json"
    text=json.dumps(summary,indent=2,allow_nan=False)+"\n"
    if write:
        path.write_text(text)
    check(path.read_text()==text,"factory result")
    print("PASS held assembly, 51 bores, 2835 sections and 56 refinements, 162 exact factory MPNs. No approvals.")


if __name__=="__main__":
    check(sys.argv[1:] in ([],["--write"]),"usage")
    main(bool(sys.argv[1:]))

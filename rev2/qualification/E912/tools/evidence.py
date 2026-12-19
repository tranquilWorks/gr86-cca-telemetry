"""Join every offered and installed position to issued CAD, raw film and dated supply evidence.

No external access. Empty supplier fields stay unknown. Optical and electrical
limits require an actual process return and measurement, even on retained sites.
"""
from collections import defaultdict,Counter
from decimal import Decimal
import json
from pathlib import Path
from results import HOME,BASE,fitted,read,table,output,require,sha
from selection import REVIEW,OFFERS,PROTECTED,inputs,select,check_links

def index(seq,key):
    data={}
    for row in seq:
        name=row[key]
        require(name and name not in data,name)
        data[name]=row
    return data

def grouped(path,key):
    result=defaultdict(list)
    for row in read(HOME/path):
        result[row[key]].append(row)
    return result

def record(path,key):
    return index(read(HOME/path),key)

def matrix():
    parts,pins=fitted()
    planned,factory,changes=select()
    old,offered,requested=inputs()
    prior=json.loads((BASE/"parts.json").read_text())
    require(parts==planned and changes==requested,"population or change set")
    active=set(factory)|{"U401"}
    require(active=={r for r,q in parts.items() if not q["dnp"] and q.get("Assembly","").startswith(("FACTORY","OWNER"))}
            and active-set(old)=={"U401","C168","U154"} and set(offered)-active=={"C165","R180"},"composition")
    papers=record("tools/documents.csv","id")
    doc={}
    for key,t in papers.items():
        refs=t["refs"].split()
        require(refs and t["document"] and t["published_or_engineering_limits"] and t["acceptance_to_close"],key)
        require(set(t["mpns"].split())=={parts[r]["MPN"] for r in refs},key)
        for ref in refs:
            require(ref in active and ref not in doc and parts[ref]["Datasheet"]==t["source"],(ref,key))
            doc[ref]=key
    require(len(papers)==108 and set(doc)==active,"document coverage")
    available=record("sourcing/availability-HOLD.csv","mpn")
    require(len(available)==163 and set(available)=={parts[r]["MPN"]for r in active},"market")
    plan=record("sourcing/preferred/schedule-HOLD.csv","mpn")
    require(set(available)==set(plan) and plan["PA1616D"]["installer"]=="owner","schedule")
    for m,u in available.items():
        sites={r for r in active if parts[r]["MPN"]==m}
        forecast=plan.get(m,{})
        fitted25=25*len(sites)
        used25=int(forecast.get("need_25") or fitted25)
        require(used25>=fitted25 and int(forecast.get("fitted25",fitted25))==fitted25 and
                int(forecast.get("fitted50",2*fitted25))==2*fitted25 and
                int(forecast.get("need_pool") or 2*fitted25)==2*used25,m)
        require(sorted(u["refs"].split())==sorted(sites) and u["status"]=="HOLD" and
                u["firm_quote"]==u["allocation"]=="none" and
                (int(u["per"]),int(u["year"]))==(used25,2*used25),m)
    native=record("checks/fit.csv","reference")
    stamps=record("assembly/models.csv","reference")
    bodies=record("checks/solids.csv","reference")
    require(set(bodies)==active,"meshed coverage")
    poses=record("assembly/contact-landmarks.csv","reference")
    cart=record("assembly/CPL.csv","Designator")
    smt=record("assembly/SMT.csv","Designator")
    alt=record("assembly/fallback/CPL.csv","Designator")
    metals=grouped("checks/pad-audit.csv","reference")
    pads=grouped("checks/pin-map.csv","ref")
    two=record("checks/lands.csv","ref")
    require(set(metals)==set(smt) and len(smt)==356 and set(poses)==set(cart)==set(factory) and
            set(alt)==set(cart)-{"C407"} and set(native)==active|{"J201"} and len(two)==103,
            "site tables")
    rows=[]
    for ref in sorted(active):
        q=parts[ref]
        m=q["MPN"]
        market=available[m]
        a=native[ref]
        pose=poses.get(ref)
        film=metals.get(ref,[])
        land=two.get(ref,{})
        require(q["LCSC"]==market["code"] and m==a["mpn"]==q["SupplierMPN"] and
            q["Manufacturer"]==market["maker"] and "HOLD" in q["Qualification"] and
            not q["dnp"] and pads[ref] and pins[ref],("identity",ref))
        require({(z["pad"],z["net"]) for z in pads[ref]}==set(pins[ref].items()),("pin map",ref))
        if ref in cart:
            check_links(ref,q)
            if ref in alt:require(alt[ref]==cart[ref],("split",ref))
            c=cart[ref]
            require(pose["side"]==c["Layer"]==a["side"] and
                    abs(float(pose["center_x_mm"])-float(a["x_mm"]))<.000002 and
                    abs(float(pose["center_y_mm"])+float(a["y_mm"]))<.000002 and
                    Decimal(pose["center_x_mm"])==Decimal(c["Mid X"].removesuffix("mm")) and
                    Decimal(pose["center_y_mm"])==Decimal(c["Mid Y"].removesuffix("mm")) and
                    (Decimal(pose["native_degrees"])-Decimal(c["Rotation"]))%360==0 and
                    pins[ref][pose["contact"]]==pose["contact_net"],("CPL transform",ref))
            axis=pose["contact"]+" "+pose["contact_net"]
        else:
            require(ref=="U401" and pins[ref]["1"]=="GPS_3V3" and q["Assembly"]=="OWNER","owner")
            axis="1 GPS_3V3"
        if film:
            require(all(float(z["exposed_paste_mm2"])>0 and z["net"]==pins[ref][z["pad"]]
                        and z["side"]==a["side"] for z in film),("film",ref))
        if ref in PROTECTED:
            require(old[ref]["MPN"]==offered[ref]["MPN"]==m==PROTECTED[ref],ref)
        was=prior.get(ref,{}).get("MPN","")
        offer=offered.get(ref,{}).get("MPN","PA1616D" if ref=="U401" else "")
        kind=("new position" if not was else "as offered" if ref in changes and m==offer else
              "revised offer" if ref in changes else "preserved" if ref in PROTECTED else
              "related change" if m!=was else "retained")
        rows.append(dict(ref=ref,relation=kind,baseline=was,offer17=offer,selected=m,maker=q["Manufacturer"],
          code=q["LCSC"],value=q["Value"],doc_id=doc[ref],datasheet=q["Datasheet"],
          package=q["Footprint"],side=a["side"],board_X_mm=a["x_mm"],board_Y_mm=a["y_mm"],
          rotation_deg=a["rotation_deg"],contact=axis,numbered_pads=len(pads[ref]),
          nets=" / ".join(f"{k}={v}"for k,v in sorted(pins[ref].items())),
          installation=q["Assembly"],if_approved_fallback="OWNER" if ref=="C407" else q["Assembly"],
          mask_and_paste_groups=len(film),paste_within_open_land_mm2=round(sum(float(z["exposed_paste_mm2"])for z in film),6),
          terminal_gap_mm=land.get("gap_mm",""),land_length_mm=land.get("length_mm",""),land_width_mm=land.get("width_mm",""),
          nearest=a["nearest_court"],court_mm=a["court_gap_mm"],body_to_next_court_mm=a["body_to_nearest_court_mm"],
          height_bound=q.get("Height")or a["body_H_mm"]or "require actual dimensions",
          model_class=stamps[ref]["class"],mesh_use=bodies[ref]["model"],
          review_height_mm=bodies[ref]["H_mm"],model_gap_mm=bodies[ref]["gap_mm"],
          closest_model=bodies[ref]["nearest"],drawing_and_reel="HOLD confirm approved issue, actual reel index, machine preview and matched process",
          fitted_lot_same_mpn=plan.get(m,{}).get("fitted25",25),fitted_year_same_mpn=plan.get(m,{}).get("fitted50",50),
          loss_per_lot=plan.get(m,{}).get("loss_25",""),purchase_minimum=plan.get(m,{}).get("buy_minimum",""),
          screen_lot_same_mpn=market["per"],screen_year_same_mpn=market["year"],route=market["first"],
          availability16=market["public16"],library17=market["library17"],preorder17=market["orderable17"],
          via_JLC17=market["via_JLC17"],index18=market["dec18_public"],quote=market["firm_quote"],
          allocated=market["allocation"],lifecycle=market["lifecycle"],gate=papers[doc[ref]]["acceptance_to_close"]))
    distribution=Counter(r["relation"]for r in rows)
    counts=dict(positions=len(rows),papers=len(papers),factory=len(cart),owner=len(active)-len(cart),
        manufacturer_numbers=len(available),splits=[len(cart),len(alt)],numeric_pad_records=sum(r["numbered_pads"] for r in rows),
        printed_groups=sum(r["mask_and_paste_groups"]for r in rows),two_terminal_land_checks=len(two),
        offer_sites=len(changes),offer_distinct=len({offered[r]["MPN"]for r in changes}),
        different_from_baseline=sum(r["baseline"]!="" and r["baseline"]!=r["selected"] for r in rows),
        different_from_offer=sum(r["offer17"]!="" and r["offer17"]!=r["selected"] for r in rows),
        classification=distribution)
    require(distribution["as offered"]==14 and distribution["revised offer"]==15 and
            counts["offer_distinct"]==22 and counts["different_from_baseline"]==79 and
            counts["different_from_offer"]==66 and counts["printed_groups"]==1020,counts)
    table("checks/population.csv",rows)
    output("checks/population.json",counts)
    print("Reconciled",counts)
    return index(rows,"ref")

def artifacts(text):
    entries=text.split()
    require(len(entries)>=2 and len(set(entries))==len(entries),text)
    for name in entries:
        dest=HOME/"checks"/name
        require(dest.is_relative_to(HOME/"checks") and ".." not in dest.parts and
                dest.is_file() and not dest.is_symlink() and dest.stat().st_size>20,dest)

def observed_values():
    # Tie decisions about the revised network to the latest combined build.
    def data(name):
        return json.loads((HOME/"checks"/name).read_text())
    g=data("regulator/summary.json")["fullCap"]
    t=data("regulator/split-summary.json")["series"]
    f=data("protection/D101.json")
    plant=t["prior tap"]
    coil=read(HOME/"checks/power/L151.csv")
    pair,=[r for r in read(HOME/"checks/regulator/before-after.csv") if r["suite"]=="main" and
           r["line"]=="1331" and r["trial_R137"]=="120" and r["dt_ns"]=="5" and r["corner"]=="fast"]
    require(pair["pilot_pass"]=="False" and pair["candidate_pass"]=="True" and
            len(coil)==600 and all(r["screen"]=="True" for r in coil) and
            plant["samples"]==t["upper"]["samples"]==224 and not t["upper"]["faults"],"paired evidence")
    return dict(paired=float(pair["candidate_max_V"]),low=g["lower_mV"],high=g["upper_mV"],
        imax=g["max_shunt_mA"],imin=g["min_shunt_mA"],continuous=f["sustained_F101_A"],
        peak=f["peak_including_error_A"],pg=f["earliest_PG_to_full_margin_ms"],
        count=len(coil),max_coil=max(float(r["peak_A"])for r in coil),pp=max(float(r["ripple_A"])for r in coil),
        earlier=plant["hiP"],misses=plant["by_reason"]["P"],total=plant["samples"],retest=t["upper"]["hiP"])


def suite(pop):
    parts,pins=fitted()
    prior=json.loads((BASE/"parts.json").read_text())
    was=json.loads((BASE/"checks/pins.json").read_text())
    procurement=json.loads((REVIEW/"selection.json").read_text())["changes"]
    overlay=json.loads((REVIEW/"overlay.json").read_text())
    groups=record("tools/dispositions.csv","review")
    readings=observed_values()
    for g in groups.values():
        g["selection_and_margin"]=g["selection_and_margin"].format_map(readings)
    history=grouped("sourcing/alternatives-HOLD.csv","review")
    offered=inputs()[1]
    approved={"C1401":{"1":"5V_SOURCE","2":"GND"},
              "U152":dict(was["U152"],**{"7":"/Power_3V3/ISO_PG"}),
              "R156":{"1":"3V3_FB_ADJ","2":"GND"},
              "R159":{"1":"/Power_3V3/RUN","2":"3V3_ENABLE"},
              "U403":dict(was["U403"],**{"3":"3V3_VIN"}),
              "C168":{"1":"3V3_ISO_ENABLE","2":"GND"},
              "U154":{"1":"GND","2":"/Power_3V3/RUN","3":"/Power_3V3/ISO_PG","4":"3V3_ISO_IN"}}
    require(parts["R306"]["dnp"] and parts["SJ301"]["Assembly"]=="BARE_PCB" and
            all(was[r]==pins[r] for r in ("R306","SJ301")),"termination options")
    was={r:v for r,v in was.items() if r not in ("R306","SJ301")}
    retired={"R180","C165"}
    require(set(was)-set(pop)==retired and set(was)|set(approved)==set(pop)|retired and
            retired.isdisjoint(parts) and retired.isdisjoint(pins),"retired and new")
    for ref in sorted(pop):
        require(pins[ref]==approved.get(ref,was.get(ref)),("circuit change",ref))
    require(len(procurement)==len(groups)==44 and set(groups)==set(history) and len(overlay)==57,"issue count")
    studied=set()
    lines=[]
    sites=[]
    for i,h in enumerate(procurement,1):
        key=f"G{i:02}"
        g=groups[key]
        refs=g["refs"].split()
        selected=[pop[r]["selected"] for r in refs]
        require(g["selected_per_ref"].split()==selected and refs==h["refs"] and
                studied.isdisjoint(refs) and len(set(refs))==len(refs),key)
        studied.update(refs)
        artifacts(g["checks"])
        for ref in refs:
            o=overlay[ref]
            q=pop[ref]
            require(prior[ref]["MPN"]==h["original"]==o["expected_mpn"]==q["baseline"] and
                    o["proposed_mpn"]==h["mpn"] and was[ref]==o["pins"] and
                    o["existing_footprint"]==prior[ref]["Footprint"] and
                    q["offer17"]==offered[ref]["MPN"] and
                    (q["side"]==o["side"] if ref!="C1401" else (o["side"],q["side"])==("Top","Bottom")) and
                    q["installation"]==o["assembly"] and o["status"]=="HOLD",ref)
            status=("retained original" if q["baseline"]==q["selected"] else
                    "accepted for prototype analysis" if q["offer17"]==q["selected"] else "revised candidate")
            sites.append(dict(review=key,ref=ref,domain=g["domain"],original=q["baseline"],
                    early=o["proposed_mpn"],offer17=q["offer17"],selected=q["selected"],
                    disposition=status,document=q["doc_id"],prior_land=o["existing_footprint"],
                    candidate_land=q["package"],old_side=o["side"],new_side=q["side"],native_pin_change=ref in approved,pin_map=q["nets"],
                    evidence=g["checks"],basis=g["selection_and_margin"],remaining=g["acceptance_to_close"],
                    authorization="HOLD"))
        options=index(history[key],"mpn")
        expect={h["original"],h["mpn"],*selected,*(row["mpn"] for row in h["other_leads"])}
        expect.update({"G09":["GRM32ER71A476KE15L","CL32B226KAJNNNE"],
                       "G11":["CL21B475KOFNNNE"],"G22":["THVD2410DRBR"]}.get(key,[]))
        require(set(options)==expect and {pop[r]["offer17"] for r in refs}<=expect,key)
        for m,opt in options.items():
            used=[r for r in refs if pop[r]["selected"]==m]
            omitted=[r for r in refs if r not in used]
            require(used==opt["E912_sites_in_group"].split() and opt["refs"]==g["refs"] and
                    opt["quote"]=="none" and opt["detail"]=="checks/decisions.csv",(key,m))
            status=("rejected in this group" if not used else
                    "retained original" if m==h["original"] else
                    "accepted for prototype analysis" if all(m==pop[r]["offer17"] for r in used)
                    else "revised candidate")
            lines.append(dict(review=key,domain=g["domain"],refs=g["refs"],option=m,role=opt["role"],
                    disposition=status,selected_here=" ".join(used),not_selected_here=" ".join(omitted),
                    candidate=" ".join(r+"="+pop[r]["selected"] for r in refs),
                    before_or_rejection=g["prior_or_rejected"],after=g["selection_and_margin"],
                    evidence=g["checks"],closing_measurement=g["acceptance_to_close"],
                    stock_16Dec=opt["public16"],library_17Dec=opt["library17"],orderable_17Dec=opt["orderable17"],
                    global_17Dec=opt["supplier_qty17"],index_seen_18Dec=opt["dec18_public"],
                    catalog_seen_18Dec=opt["dec18_catalog"],see="../sourcing/alternatives-HOLD.csv",
                    quote=opt["quote"],authorization="HOLD"))
    require(studied==set(overlay) and len(lines)==104 and len(sites)==57,"historical coverage")
    related=[]
    extra=read(HOME/"tools/related.csv")
    for i,g in enumerate(extra,1):
        artifacts(g["checks"])
        require(set(g["reviews"].split())<=set(groups) and g["checks"] and
                g["acceptance_to_close"] and g["reason_and_margin"],i)
        for ref in g["refs"].split():
            require(ref not in studied and ref in (set(pop)|retired),ref)
            q=pop.get(ref,{})
            related.append(dict(change=f"E{i:02}",ref=ref,affected_reviews=g["reviews"],domain=g["domain"],
                    previous=prior.get(ref,{}).get("MPN",""),selected=q.get("selected",""),
                    disposition="retired" if ref in retired else "added" if ref not in prior else "revised candidate",
                    prior_pins=" / ".join(f"{k}={v}" for k,v in sorted(was.get(ref,{}).items())),
                    pins=q.get("nets",""),document=q.get("doc_id",""),reason=g["reason_and_margin"],
                    evidence=g["checks"],remaining=g["acceptance_to_close"],authorization="HOLD"))
    changed={r for r,q in pop.items() if q["baseline"]!=q["selected"]}
    require(len(related)==51 and len(extra)==20 and len(index(related,"ref"))==51 and
            set(index(related,"ref"))==(changed|retired)-studied,"secondary changes")
    table("checks/decisions.csv",lines)
    table("checks/positions.csv",sites)
    table("checks/related.csv",related)
    print("PASS 44 decisions, 57 prior positions, 104 alternatives, 51 related records and 9 circuit deltas")

if __name__=="__main__":
    suite(matrix())

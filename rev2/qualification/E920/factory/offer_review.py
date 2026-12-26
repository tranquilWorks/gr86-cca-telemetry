"""E9.20 offline route comparisons. Never transfer terms between MPNs or routes."""
from collections import Counter
from decimal import Decimal


def index(rows):
    out={r["mpn"]:r for r in rows}
    assert len(rows)==len(out) and all(k==k.strip() and k for k in out)
    return out


def review(e,read,save,parts,old):
    base=e.parent.parent/"reviews/B3-E9/3e4f6ba/jlc/offers"
    library=index(read(base/"library.csv"))
    global_offers=index(read(base/"global.csv"))
    routes=[]
    totals=Counter()
    alternative=[]
    for r in sorted(parts,key=lambda rec:rec["mpn"]):
        mpn=r["mpn"]
        qty=r["A_net"]
        assert r["B_net"]==qty and qty==25*r["per_start"]
        hist=old.get(mpn,{})
        lib=library.get(mpn,{})
        gs=global_offers.get(mpn,{})
        if lib:
            assert lib["code"]==r["catalog_lead"],(mpn,"library alias")
            assert lib["stock"]==r["historical_stock"],(mpn,"stock transcription")
        orderable=lib.get("orderable_now",hist.get("orderable",""))
        a=int(orderable)-r["A_floor"] if orderable else ""
        p=int(orderable)-r["pool_floor"] if orderable else ""
        previous=r["route_lead"]
        statuses=[]
        if not r["catalog_lead"]:
            statuses.append("request exact Global intake")
        elif not r["historical_stock"]:
            statuses.append("verify catalog identity and both balances")
        elif int(r["historical_stock"])<r["A_floor"]:
            statuses.append("below one setup")
        elif int(r["historical_stock"])<r["pool_floor"]:
            statuses.append("below both setups")
        else:
            statuses.append("historical stock only")
        if a!="" and a<0:
            statuses.append("orderable below A")
        elif p!="" and p<0:
            statuses.append("orderable below pool")
        # Keep the larger frozen allowance at a site even where one
        # historical channel estimated lower placement attrition.
        used=max(int(r["historical_setup_floor"] or 0),
                 int(lib.get("assembly_min") or 0),int(gs.get("assembly_min") or 0),
                 qty+max(int(lib.get("loss_25") or 0),int(gs.get("est_loss") or 0),
                     int(r["historical_loss_each"] or 0)))
        line=dict(mpn=mpn,refs=r["refs"],maker=r["maker"],catalog_lead=r["catalog_lead"],
            historical_route=previous,orderable_then=orderable,orderable_minus_A=a,
            orderable_minus_pool=p,qty_per_setup_including_loss_floor=used,
            historical_observation=r["observation_date"],dated_risk=" | ".join(statuses),
            intake_path="verify library / preorder then Global" if r["catalog_lead"] else "Global intake only",
            global_20261217_sku=gs.get("supplier_part",""),global_channel=gs.get("distributor",""),
            global_package=gs.get("package",""),global_days=gs.get("lead_business_days",""))
        options=[]
        for label,source,moq_key,price_key in (
                ("library",lib,"minimum","display_usd"),("global",gs,"moq","extended_usd")):
            amount=source.get(price_key,"")
            minimum=source.get(moq_key,"")
            observed=source.get("qty_priced","")
            each=max(int(minimum or 0),used) if source else ""
            pool=max(int(minimum or 0),2*used) if source else ""
            subtotal=(Decimal(amount)+Decimal(source.get("shown_extra_usd") or 0)) if amount else ""
            match=bool(subtotal!="" and observed and int(observed)==pool)
            line.update({label+"_MOQ":minimum,label+"_A_floor":each,label+"_pool_floor":pool,
                label+"_quoted_units":observed,label+"_historical_USD":subtotal,
                label+"_same_qty":match})
            if match:
                options.append((subtotal,label,pool))
                totals[label]+=1
        line.update(current_verified_UTC="",date_A="",date_B="",supplier_evidence="",
            A_pack="",B_pack="",attrition_A="",attrition_B="",orderable_A="",orderable_B="",
            intake_ID_A="",intake_ID_B="",lot_code_A="",lot_code_B="",
            warranty_to_B="",allocation_ref_A="",allocation_ref_B="",landed_USD_A="",landed_USD_B="",
            status="HOLD")
        routes.append(line)
        if options:
            best=min(options)
            alternative.append(dict(mpn=mpn,refs=r["refs"],dated_comparison=best[1],
                dated_units=best[2],dated_USD=best[0],other_route=max(options)[1] if len(options)>1 else "",
                other_units=max(options)[2] if len(options)>1 else "",
                other_historical_USD=max(options)[0] if len(options)>1 else "",
                requires_fresh_quote=True,status="HOLD"))
    assert len(routes)==215 and len({r["mpn"] for r in routes})==215
    assert {r["refs"] for r in routes if r["orderable_minus_A"]!="" and r["orderable_minus_A"]<0}=={"R165 R184"}
    assert {r["refs"] for r in routes if r["orderable_minus_pool"]!="" and r["orderable_minus_pool"]<0}=={"R165 R184","R503","F101"}
    assert all(r["mpn"] not in {"FMR0H104ZF","CPF1206B590KE1","LM4030AMF-4.096/NOPB"}
               for r in alternative)
    assert not any(r["mpn"] in ("RNCF0603TKW2K00","RNCF0603TKW4K70","PHV-5R4V474-R")
                   and r["global_20261217_sku"] for r in routes)
    assert totals=={"library":12,"global":10} and len(alternative)==12
    assert sum(r["dated_USD"] for r in alternative)==Decimal("1178.85")
    assert next(r["dated_units"] for r in alternative if r["mpn"]=="HVCB0603FDD20M0")==100
    assert not any(r["mpn"]=="CRM2512-FX-4R70ELF" for r in alternative)
    assert not any(r["mpn"]=="TNPW060336K5BEEA" for r in alternative)
    assert next(r["dated_units"] for r in alternative if r["mpn"]=="WSLP0603R0330FEA")==100
    assert sum(bool(r["orderable_then"]) for r in routes)==10
    assert {r["refs"]:r["orderable_minus_pool"] for r in routes if r["orderable_minus_pool"]!="" and r["orderable_minus_pool"]<0}=={
        "R165 R184":-77, "R503":-33, "F101":-18}
    save("routes-HOLD.csv",routes)
    save("dated-prices-HOLD.csv",alternative)
    print("Matched historical priced MPNs",len(alternative),"route counts",dict(totals),
          "partial USD",sum(r["dated_USD"] for r in alternative))

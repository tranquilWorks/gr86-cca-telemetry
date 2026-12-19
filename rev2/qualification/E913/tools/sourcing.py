"""Consolidate the two native populations. Prepare local, unsigned JLCPCB planning records only."""
from collections import defaultdict
from decimal import Decimal as D
import json
from results import BASE, HOME, REVIEW, fitted, output, read, require, table
from selection import GLOBAL_INTAKE, OBSERVED, OFFERS, check_population, expand, inputs, select

LOTS=(("A",25,0),("B",25,6),("pool",50,0))
SERVICES=("pcb smt manual fixture_amortization test calibration owner_labor housing_if_included "
          "harness_if_included programming yield_and_rework freight_and_duty tax_and_fees").split()
OUTPUT=HOME/"sourcing"
HOLD="HOLD"
BUYERS={"JLC_PREORDER":"preorder","JLC_LIBRARY":"library",
        "JLC_GLOBAL":"global","JLC_LIBRARY_RECHECK":"refresh-library","LOCAL_INSTALL":"owner"}
JLC="https://jlcpcb.com/partdetail/"
DIRECT="https://jlcpcb.com/user-center/smtPrivateLibrary/orderParts/?global=1"


def index(rows,key):
    result={r[key]:r for r in rows}
    require(len(result)==len(rows) and "" not in result,key)
    return result


def catalog():
    path=REVIEW/"jlc"
    return (index(read(OFFERS/"schedule-HOLD.csv"),"mpn"),index(read(OFFERS/"library.csv"),"mpn"),
            index(read(OFFERS/"global.csv"),"mpn"), index(read(path/"catalog.csv"),"mpn"),
            index(read(BASE/"assembly/sourcing.csv"),"MPN"))


def population(fallback):
    path=HOME/"assembly"/("fallback" if fallback else "")
    parts,_=fitted()
    expected,_,_=select()
    require(parts==expected,"component snapshot")
    factory=expand(read(path/"BOM.csv"))
    check_population(parts,factory)
    cpl=index(read(path/"CPL.csv"),"Designator")
    smt=index(read(path/"SMT.csv"),"Designator")
    manual=index(read(path/"manual.csv"),"Designator")
    owner=index(read(path/"owner.csv"),"Designator")
    require(set(owner)==({"U401","C407"} if fallback else {"U401"}),"owner scope")
    require(len(smt)==356 and len(manual)==10-fallback and not manual.keys()&smt.keys()
            and manual|smt==cpl and cpl.keys()==factory.keys() and not factory.keys()&owner.keys(),"counts")
    require(len([r for r in manual.values() if r["Layer"]=="Top"])==9,"top through hole")
    by_mpn=defaultdict(list)
    for ref in sorted(set(factory)|set(owner)):
        r=parts[ref]
        require(not r["dnp"] and r["SupplierMPN"]==r["MPN"],ref)
        if ref in factory:
            b=factory[ref]
            for item,key in (("MPN","MPN"),("LCSC Part #","LCSC"),("Manufacturer","Manufacturer"),
                             ("Comment","Value"),("Footprint","Footprint")):
                require(b[item]==r[key],(ref,item,b[item],r[key]))
            require(r["ProcurementRoute"] in BUYERS and r["ProcurementRoute"]!="LOCAL_INSTALL",ref)
            if ref in GLOBAL_INTAKE:
                require(not r["LCSC"] and r["MPN"]==GLOBAL_INTAKE[ref] and r["ProcurementRoute"]=="JLC_GLOBAL",ref)
            else:
                require(bool(r["LCSC"]),ref)
        else:
            require(owner[ref]["MPN"]==r["MPN"] and owner[ref]["Footprint"]==r["Footprint"],ref)
        by_mpn[r["MPN"]].append(ref)
    materials=[]
    codes={}
    for mpn,refs in sorted(by_mpn.items()):
        rows=[parts[r] for r in refs]
        for attr in ("LCSC","ProcurementRoute"):
            require(len({r[attr] for r in rows})==1,(refs,attr))
        names=sorted({r["Manufacturer"] for r in rows})
        require(len(names)==1 or (names==["Vishay","Vishay Intertech"] and mpn=="CRCW060322K0FKEA"),refs)
        code=rows[0]["LCSC"]
        if code:
            require(codes.setdefault(code,mpn)==mpn,code)
        who={"owner" if r in owner else "JLCPCB" for r in refs}
        require(len(who)==1,refs)
        buyer=who.pop()
        mode="owner" if buyer=="owner" else BUYERS[rows[0]["ProcurementRoute"]]
        require((buyer=="owner")== (mode=="owner"),refs)
        materials.append(dict(refs=" ".join(refs),mpn=mpn,maker=names[0],native_alias=" | ".join(names[1:]),
                      code=code,sites=len(refs),fitted25=25*len(refs),fitted50=50*len(refs),
                      SMT=sum(r in smt for r in refs),THT=sum(r in manual for r in refs),
                      sides=" ".join(sorted({cpl[r]["Layer"] for r in refs if r in cpl})),
                      installer=buyer,check_first=mode,exact_link=(OBSERVED[refs[0]]["public_url"] if refs[0] in OBSERVED else JLC+code if code else DIRECT)
                      if buyer=="JLCPCB" else rows[0]["Datasheet"]))
    require(sum(r["fitted50"] for r in materials)==18350,"starts")
    require(sum(r["sites"] for r in materials if r["installer"]=="JLCPCB")==366-fallback,"factory")
    return materials


def historical(m,old):
    if not old or not old["historical_tiers_USD"] or old["code"]!=m["code"]:
        return {}
    require(old["MPN"]==m["mpn"],m)
    qty=m["fitted25"]+int(old["historical_feeder25"])
    tiers=json.loads(old["historical_tiers_USD"])
    def cost(n):
        # A tier is used only inside its published interval. Never extrapolate
        # or call a public display a quote or blend it with a 17 Dec balance.
        choices=[D(t["unit_usd"])*n for t in tiers
                 if int(t["minimum"])<=n and (t["maximum"]==-1 or n<=int(t["maximum"]))]
        require(len(choices)<=1,(n,m["refs"]))
        return choices[0] if choices else ""
    return dict(legacy_date=old["historical_date"],legacy_stock=old["historical_stock"],
                legacy_loss25=old["historical_feeder25"],legacy_qty25=qty,legacy_qty_pool=2*qty,
                legacy_25_usd=cost(qty),legacy_pool_usd=cost(2*qty))


def plan(m,books):
    schedule,library,global_,public,old=books
    mpn=m["mpn"]
    l,g=library.get(mpn,{}),global_.get(mpn,{})
    o,c=schedule.get(mpn,{}),public.get(mpn,{})
    who=m["installer"]
    r=dict(**m,review_refs=o.get("refs",""),review_delta=m["fitted25"]-int(o.get("net25",0)),
           status=HOLD,allocation="unconfirmed",lifecycle="confirm exact suffix and PCN",quote="required",
           pack_increment="unknown",loss_25="",assembly_min="",need_25="",need_pool="",
           buy_minimum="",buy_A_floor="",buy_B_floor="",buy_pool_floor="",pool_display_usd="",
           date="",stock="",orderable="",triple_fitted50=3*m["fitted50"],screen="",global_screen="")
    if who=="owner":
        r.update(screen="owner source separately",alternate="none",review_delta="")
        return r
    require(all(row.get("code",m["code"])==m["code"] for row in (l,o,c)),mpn)
    r.update(alternate="JLCPCB exact match inquiry only" if not l and not g else
             "JLCPCB Global" if g and r["check_first"]!="global" else
             "JLCPCB "+l["mode"] if l and r["check_first"]=="global" else "exact part request")
    if l or g:
        r["date"]="2026-12-17"
        loss=max(int(l.get("loss_25",0)),int(g.get("est_loss",0)))
        minimum=max(int(z.get("assembly_min",0)) for z in (l,g))
        per=max(minimum,m["fitted25"]+loss)
        pooled=2*per
        r.update(loss_25=loss,assembly_min=minimum,need_25=per,need_pool=pooled,
                 library_loss=l.get("loss_25",""),global_loss=g.get("est_loss",""))
        if o:
            require((int(o["loss25"]),int(o["minimum_assembly"]))==(loss,minimum),mpn)
            if not r["review_delta"]:
                require((int(o["plan25"]),int(o["plan25x2"]))==(per,pooled),mpn)
        choices={}
        if l:
            r.update(stock=l["stock"],orderable=l["orderable_now"],library_mode=l["mode"],
                     library_MOQ=l["minimum"],library_priced=l["qty_priced"],library_usd=l["display_usd"])
            choices[l["mode"]]=(int(l["minimum"]),l["qty_priced"],l["display_usd"])
        if g:
            gross=D(g["extended_usd"])+D(g["shown_extra_usd"])
            r.update(global_via_JLC=g["distributor"],supplier_id_only=g["supplier_part"],
                     global_pack=g["package"],global_stock=g["stock"],global_MOQ=g["moq"],
                     global_days=g["lead_business_days"],global_priced=g["qty_priced"],
                     global_usd=g["extended_usd"],global_extra=g["shown_extra_usd"],global_total_usd=gross)
            require(int(g["stock"])>=max(int(g["moq"]),pooled),mpn)
            r["global_screen"]="3x" if int(g["stock"])>=3*pooled else "under 3x"
            choices["global"]=(int(g["moq"]),g["qty_priced"],gross)
        mode=r["check_first"]
        require(mode in choices,mpn)
        moq,priced,amount=choices[mode]
        r.update(buy_minimum=moq,buy_A_floor=max(per,moq),buy_B_floor=max(per,moq),buy_pool_floor=max(pooled,moq))
        if mode=="library":
            require(int(r["orderable"])>=pooled,mpn)
        elif str(priced)==str(r["buy_pool_floor"]) and amount:
            r["pool_display_usd"]=D(amount)
            if o:require(D(o["estimate_usd"])==D(amount),mpn)
            for other_moq,quantity,price in choices.values():
                if price and int(quantity)==max(pooled,other_moq):
                    require(D(price)>=D(amount),mpn)
        if r["orderable"]:
            q=int(r["orderable"])
            r["screen"]="3x need" if q>=3*pooled else "both under 3x" if q>=pooled else "A only" if q>=per else "short A"
        else:
            r["screen"]="orderable unknown"
    else:
        if c:
            r.update(date=c["screen"],stock=c["available"])
            require(not o or o["stock"]==c["available"],mpn)
        r["screen"]=("public 3x net" if int(r["stock"])>=3*m["fitted50"] else "public under 3x net") if r["stock"] else "new inquiry"
    observed=OBSERVED.get(m["refs"].split()[0])
    if observed:
        require((mpn,m["refs"],m["code"],m["check_first"],m["SMT"]) ==
                (observed["mpn"],observed["refs"],observed["code"],observed["first"],m["sites"]), mpn)
        require(not (l or g or o or c), "different dates must remain separate")
        # Public stock is not an orderable quantity. The only known minima
        # are preorder minima. Never infer loss, pack or allocation from stock.
        stock=int(observed["stock"])
        floor=int(observed["minimum"] or 0)
        r.update(date=observed["observed"],stock=stock,orderable="",buy_minimum=observed["minimum"],
                 buy_A_floor=max(m["fitted25"],floor), buy_B_floor=max(m["fitted25"],floor),
                 buy_pool_floor=max(m["fitted50"],floor), package=observed["package"],
                 process=observed["process"],catalog_status=observed["verification"],
                 basis="net and observed MOQ only. Loss and pack unknown",
                 alternate="JLCPCB Global exact suffix and separate intake ID",
                 screen="preorder, receipt required" if not stock else
                        "public 3x net" if stock>=r["triple_fitted50"] else "under 3x net",
                 public_surplus_vs_net=stock-m["fitted50"])
    if mpn in GLOBAL_INTAKE.values():
        r["catalog_status"]="no ID. Authenticate Global intake before order"
    r.update(historical(m,old.get(mpn)))
    return r


# A priced comparison cannot silently become an accepted commercial return.
RETURN_FIELDS=("issuer supplier_id quote_id quote_date valid_through lifecycle pcn channel incoming_code packaging "
               "moq increment loss_per_25 assembly_min allocation_id split_id allocated confirmed_qty buy excess_qty "
               "excess_owner unit_usd fees_usd lead_days receipt_date reserve_through shelf_life service_scope "
               "signed_source_file signed_source_sha256").split()


def requests(rows,label,n,offset):
    require((label,n,offset) in LOTS,(label,n,offset))
    lines=[]
    for r in rows:
        recent = OBSERVED.get(r["refs"].split()[0])
        channels=("owner" if r["installer"]=="owner" else
                  recent["first"]+"|global" if recent else
                  "global" if not r["code"] else "library|preorder|global")
        lines.append(dict(refs=r["refs"],maker=r["maker"],mpn=r["mpn"],lcsc=r["code"],
             check_first=r["check_first"],observed_moq=r["buy_minimum"],observed_orderable=r["orderable"],
             required=r["sites"]*n,installer=r["installer"],permitted_channels=channels,
             need_per_25_screen=r["need_25"]))
    for service in SERVICES:
        lines.append(dict(refs="LOT",maker="",mpn=service,lcsc="",required=1,installer="service",
                          check_first="service",observed_moq="",observed_orderable="",
                          permitted_channels="service",need_per_25_screen=""))
    return [dict(status=HOLD,schedule=label,starts=n,need_month=offset,currency="USD",**line,
                 **dict.fromkeys(RETURN_FIELDS,"")) for line in lines]


def economics(rows):
    factory=[r for r in rows if r["installer"]=="JLCPCB"]
    priced=[r for r in factory if r["pool_display_usd"]!=""]
    shadow=[r for r in factory if r not in priced and r.get("legacy_pool_usd","")!=""]
    old25=[r for r in factory if r.get("legacy_25_usd","")!=""]
    exposed=[r for r in factory if r not in priced and r not in shadow]
    total=sum(r["pool_display_usd"] for r in priced)
    exact=sum(r["legacy_pool_usd"] for r in shadow)
    partial=total+exact
    require(len(priced)+len(shadow)+len(exposed)==len(factory),"overlap")
    allowance=[]
    for saleable in (46,48,50):
        for price in (100,125,150):
            budget=min(D(96)*50,(D(price)*D(".70")-5)*saleable)
            allowance.append(dict(retail_USD=price,sold_of_50=saleable,gross_goal="30%",reserve_per_sale_usd=5,
                    all_in_budget=budget,Dec17_partial=total,Dec09_additional_sensitivity=exact,
                    missing_factory_lines=len(exposed),owner_lines=len(rows)-len(factory),missing_services=len(SERVICES),
                    remaining_per_start_for_all_omissions=(budget-partial)/50,disposition="HOLD incomplete"))
    return dict(factory_groups=len(factory),factory_placements=sum(r["sites"] for r in factory),
                owner_placements=sum(r["sites"] for r in rows if r["installer"]=="owner"),
                SMT=sum(r["SMT"] for r in rows),THT=sum(r["THT"] for r in rows),
                observed_loss_groups=sum(r["need_25"]!="" for r in factory),
                display_17Dec_groups=len(priced),display_17Dec_pool_usd=str(total),
                extra_09Dec_groups=len(shadow),extra_09Dec_pool_usd=str(exact),
                mixed_date_partial_usd=str(partial),
                old_only_single_25_sensitivity_groups=len(old25),
                old_only_single_25_sensitivity_usd=str(sum(r["legacy_25_usd"] for r in old25)),
                unpriced_even_in_mixed_screen=[r["mpn"] for r in exposed],complete_landed_cost=None,
                payment_authorized=False,allocation_confirmed=False),allowance


def generate():
    books=catalog()
    schedule,library,global_,_,_=books
    base,preferred,changes=inputs()
    results={}
    for fallback,tag in enumerate(("preferred","contingency")):
        rows=[plan(m,books) for m in population(fallback)]
        data=index(rows,"mpn")
        key=data["CGA6M1X7S1A336M200AC"]
        require((key["refs"],key["code"],key["stock"],key["buy_minimum"],key["need_25"],
                 key["need_pool"],key["buy_pool_floor"],key["pool_display_usd"])==
                ("C127 C128","C3833292","0",17,50,100,100,D("55.79")),key)
        require({m for m,r in data.items() if not r["code"] and r["installer"]=="JLCPCB"}==
                ({"RNCF0603TKY4K70"} if fallback else set(GLOBAL_INTAKE.values())), "unassigned codes")
        for lead in OBSERVED.values():
            item=data[lead["mpn"]]
            require(item["stock"]==int(lead["stock"]) and item["orderable"]==item["need_25"]=="" and
                    item["buy_pool_floor"]==item["fitted50"] and not item["pool_display_usd"],item)
        require(data["WSL1206R1500FEA"]["public_surplus_vs_net"]==6, "R151 reserve")
        cap=data["FMR0H104ZF"]
        require(cap["maker"]=="KEMET" and cap["refs"]=="C407" and not cap["code"],"C407")
        if fallback:
            require(cap["installer"]=="owner" and not cap["pool_display_usd"] and
                    not cap.get("global_via_JLC"),"C407 owner cannot use JLC stock")
        else:
            require((cap["installer"],cap["check_first"],cap["pool_display_usd"])==
                    ("JLCPCB","global",D("230.37")),"factory capacitor")
        table(OUTPUT/tag/"schedule-HOLD.csv",rows)
        for label,n,offset in LOTS:
            req=requests(rows,label,n,offset)
            require(sum(r["required"] for r in req if r["refs"]!="LOT")==367*n,"lot coverage")
            table(OUTPUT/tag/(label+"-request-HOLD.csv"),req)
        summary,costs=economics(rows)
        table(OUTPUT/tag/"economics-HOLD.csv",costs)
        results[tag]=summary
        print(tag, {k:summary[k] for k in ("factory_placements","factory_groups","display_17Dec_pool_usd",
                                            "extra_09Dec_groups","mixed_date_partial_usd")})
    output(OUTPUT/"totals-HOLD.json",results)
    preferred_rows=[plan(m,books) for m in population(False)]
    active=index(preferred_rows,"mpn")
    # Account for *every* offered line. A retained old MPN only inherits its own evidence.
    compared=[]
    for mpn in sorted(set(schedule)|set(active)|set(library)|set(global_)):
        review=schedule.get(mpn,{})
        selected=active.get(mpn,{})
        refs=review.get("refs","")
        delta=set(selected.get("refs","").split())^set(refs.split())
        compared.append(dict(mpn=mpn,review=refs,now=selected.get("refs",""),changed_sites=" ".join(sorted(delta)),
                    decision=("removed" if review else "comparison only") if not selected else
                             "no site change" if not delta else "recount" if refs else "new to schedule",
                    review25=review.get("net25",""),new25=selected.get("fitted25",""),
                    review_route=review.get("compare_first",""),check_first=selected.get("check_first",""),
                    review_usd=review.get("estimate_usd",""),final_display_usd=selected.get("pool_display_usd",""),
                    dec17_library_code=library.get(mpn,{}).get("code",""),library_code=selected.get("code",""),global_via_JLC=global_.get(mpn,{}).get("distributor",""),
                    status=HOLD))
    require(sum(len(r["review"].split()) for r in compared)==366,"review reconciliation")
    require(sum(len(r["now"].split()) for r in compared)==367,"native reconciliation")
    table(OUTPUT/"reconciliation.csv",compared)


if __name__=="__main__":
    generate()

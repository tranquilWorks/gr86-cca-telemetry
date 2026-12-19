"""Screen availability without summing sources, accepting substitutions or treating leads as offers."""
import json
from collections import Counter
from decimal import Decimal as D, ROUND_CEILING
from results import HOME, REVIEW, output, read, require, table
from sourcing import OBSERVED, OUTPUT, catalog, index

NOW="2026-12-18"


def screen(q,per,pooled):
    if q=="":
        return "unknown"
    q=int(q)
    return ("3x" if q>=pooled*3 else "under 3x" if q>=pooled else
            "one batch" if q>=per else "short")


def sources():
    j=index(read(HOME/"tools/portal-index.csv"),"mpn")
    k=index(read(HOME/"tools/catalog-leads.csv"),"mpn")
    require((len(j),len(k))==(63,100),"source coverage")
    # Extend in memory. The 63 older rows remain a distinct, frozen snapshot.
    latest={p["mpn"]:p for p in OBSERVED.values()}
    require(len(latest)==5 and not set(j)&set(latest),"dated evidence collision")
    for m,p in latest.items():
        j[m]=dict(p,listed_code=p["code"],listing_mpn=m,listing_maker=p["maker"],
                  date=p["observed"],index_age="assignment snapshot",orderable="")
    for m,p in j.items():
        require(p["listed_code"]==p["code"] and p["date"]==NOW and
                p["public_url"].startswith("https://jlcpcb.com/partdetail/") and
                p["public_url"].split("/")[-1]==p["code"] and
                p["listing_mpn"]==("430450402" if m=="0430450402" else m),p)
        if p["orderable"]:
            require(0<=int(p["orderable"])<=int(p["stock"]),p)
    for p in k.values():
        require(p["accessed"]==NOW and p["index_age"] and p["public_url"].startswith("https://")
                and p["catalog_qty"].isdigit(),p)
        if p["mpn"] in ("SMCJ24A","SMCJ24CA"):
            require("littelfuse" in p["public_url"],p)
    return j,k


def status(m,books,j,k,per,pooled):
    # The older public data are additional context, never used to raise the 17 Dec figures.
    _,lib,glob,pub,_=books
    l,g,p,q,c=lib.get(m,{}),glob.get(m,{}),j.get(m,{}),k.get(m,{}),pub.get(m,{})
    amounts=[("Dec16",c.get("available","")),("Dec17",l.get("orderable_now","")),
             ("Global",g.get("stock","")),("index",p.get("orderable") or p.get("stock","")),
             ("lead",q.get("catalog_qty",""))]
    screens={tag:screen(x,per,pooled) for tag,x in amounts}
    if p and p["listing_mpn"]!=m:
        screens["index"]="identity review"
    return dict(public16=c.get("available",""),library17=l.get("stock",""),
                orderable17=l.get("orderable_now",""),minimum17=l.get("minimum",""),
                via_JLC17=g.get("distributor",""),supplier_qty17=g.get("stock",""),
                supplier_pack17=g.get("package",""),supplier_moq17=g.get("moq",""),
                supplier_business_days17=g.get("lead_business_days",""),
                supplier_priced17=g.get("qty_priced",""),supplier_gross17=(
                    D(g["extended_usd"])+D(g["shown_extra_usd"]) if g else ""),
                dec18_public=p.get("stock",""),dec18_orderable=p.get("orderable",""),
                public_min=p.get("minimum",""),public_age=p.get("index_age",""),
                public_link=p.get("public_url",""),public_listing=p.get("listing_mpn",""),
                public_maker=p.get("listing_maker",""),dec18_catalog=q.get("catalog_qty",""),
                catalog_age=q.get("index_age",""),catalog_link=q.get("public_url",""),
                catalog_status_only=q.get("catalog_status",""),caveat=q.get("note",""),
                **{key+"_screen":val for key,val in screens.items()})


def review_record(row,books,j,k):
    m=row["mpn"]
    net=int(row["fitted50"])
    per,pooled=int(row["need_25"] or row["fitted25"]),int(row["need_pool"] or net)
    require(per*2==pooled and pooled>=net,m)
    data=status(m,books,j,k,per,pooled)
    first=row["check_first"]
    request=("owner PA1616D" if first=="owner" else
             "match order code at JLCPCB Global, verify intake ID" if not row["code"] else
             "refresh exact library, preorder and JLCPCB Global in parallel")
    auth=data["Global_screen"] if first=="global" else data["Dec17_screen"]
    concerns=[]
    if first!="owner":
        if auth!="3x":concerns.append("Dec17 "+auth)
        if first=="preorder":concerns.append("confirm receipt date")
        if not row["need_25"]:concerns.append("loss and assembly minimum unknown")
        if not row["code"]:concerns.append("intake ID required")
        if data["index_screen"] not in ("unknown","3x"):concerns.append("public "+data["index_screen"])
        if data["Dec16_screen"] not in ("unknown","3x"):concerns.append("Dec16 "+data["Dec16_screen"])
        if data["public_min"] and int(data["public_min"])>pooled:concerns.append("public MOQ exceeds year")
        if row["refs"]=="R151":
            concerns.append("only 6 over 50 before attrition. Seek Global backup for both lots")
        if m in j and j[m].get("observed"):
            concerns.append("authenticate JLC package, reflow, reel, orderable quantity and dates")
        if row["refs"]=="R155":concerns.append("Global inquiry only. 738-RNCF0603TKY4K70CT-ND. No 4.99k")
        if row["refs"]=="D101":concerns.append("C7310058 indexed for wave. Require PowerDI5 SMT and MSL confirmation.")
        if row["refs"]=="C407":concerns.append("bottom manual process and shipping")
        if row["refs"]=="C127 C128":concerns.append("priority 1, confirm C3833292 production lot")
    amount=row["pool_display_usd"] or row["legacy_pool_usd"]
    date="2026-12-17" if row["pool_display_usd"] else row["legacy_date"] if amount else ""
    if m in j:require(row["code"]==j[m]["code"],m)
    return dict(mpn=m,maker=row["maker"],refs=row["refs"],code=row["code"],
                installer=row["installer"],first=first,next_step=request,
                expedite=" | ".join(concerns),screen_basis="incl observed loss" if row["need_25"] else "net only",
                per=per,year=pooled,three_times_annual=3*pooled,
                **data,package=row["package"],process=row["process"],alternate=row["alternate"],amount_date=date,pool_display_usd=amount,per_start_display_usd=D(amount)/50 if amount else "",
                allocation="none",firm_quote="none",lifecycle="manufacturer refresh required",status="HOLD")


def history(rows,books,j,k):
    decisions=json.loads((REVIEW/"selection.json").read_text())["changes"]
    require(len(decisions)==44,"historical selection")
    now={site:r["mpn"] for r in rows for site in r["refs"].split()}
    for i,t in enumerate(decisions,1):
        leads={t["original"]:["incumbent"]}
        leads.setdefault(t["mpn"],[]).append("early trial")
        for item in t["other_leads"]:
            leads.setdefault(item["mpn"],[]).append("lead")
        for r in t["refs"]:
            leads.setdefault(now[r],[]).append("E913")
        if t["refs"][0]=="C127":
            for m in ("GRM32ER71A476KE15L","CL32B226KAJNNNE"):
                leads.setdefault(m,[]).append("conditional pair only")
        if t["refs"][0]=="C907":
            leads["CL21B475KOFNNNE"]=["NRND"]
        if t["refs"][0]=="U1102":
            leads["THVD2410DRBR"]=["different package"]
        for m,why in leads.items():
            p=next((a for a in t["other_leads"] if a["mpn"]==m),{})
            this=" ".join(r for r in t["refs"] if now[r]==m)
            # Counterfactual demand at the reviewed sites, separate from the actual rolled up schedule.
            n=25*(1 if "conditional pair only" in why else len(t["refs"]))
            yield dict(review=f"G{i:02}",refs=" ".join(t["refs"]),mpn=m,role=" / ".join(dict.fromkeys(why)),
                       E913_sites_in_group=this,disposition="engineering HOLD" if this else "not fitted here",
                       earlier_source=p.get("source") or (t["source"] if m==t["mpn"] else ""),
                       earlier_shown=p.get("stock",t["stock"] if m==t["mpn"] else ""),
                       earlier_url=p.get("url") or (t["url"] if m==t["mpn"] else ""),
                       trial_lot_net=n,trial_year_net=2*n,**status(m,books,j,k,n,2*n),
                       factory_route="JLCPCB only, exact MPN and maker",
                       quote="none",detail="rev2/qualification/E912/checks/decisions.csv")


def generate():
    books=catalog()
    j,k=sources()
    sheets=read(OUTPUT/"preferred/schedule-HOLD.csv")
    matrix=[review_record(r,books,j,k) for r in sheets]
    require(len(matrix)==163 and len(index(matrix,"mpn"))==163,"coverage")
    require({r["refs"] for r in matrix if r["installer"]=="owner"}=={"U401"},"owner")
    require(set(j)-set(index(matrix,"mpn"))=={"PTFR0603B11K8N9","PTFR0603Q4K70N9","RT0603BRD078K66L"} and
            {"WSLP0603R0500FEA","RNCF0603TKY4K70","RNCF0603TKY2K00","WSL1206R1500FEA","RT0603BRD078K45L"}<=set(k),"JLC mismatch")
    table(OUTPUT/"availability-HOLD.csv",matrix)
    choices=list(history(sheets,books,j,k))
    require(any(t["review"]=="G27" and t["mpn"]=="PTFR0603B11K8N9" and not t["E913_sites_in_group"]
                for t in choices),"retain historical 11.8k evidence")
    table(OUTPUT/"alternatives-HOLD.csv",choices)
    totals=json.loads((OUTPUT/"totals-HOLD.json").read_text())["preferred"]
    ranked=sorted((r for r in matrix if r["pool_display_usd"]),key=lambda r:-r["per_start_display_usd"])
    total=sum(D(r["pool_display_usd"]) for r in ranked)
    require(total==D(totals["mixed_date_partial_usd"]),"pool subtotal")
    table(OUTPUT/"ranked-exposure-HOLD.csv",[
        dict(rank=i,**{key:r[key] for key in ("mpn","refs","amount_date","pool_display_usd","per_start_display_usd")},
             running_pool_usd=sum(D(x["pool_display_usd"]) for x in ranked[:i]),
             percent_of_mixed_partial=round(D(r["pool_display_usd"])*100/total,2),firm_quote="none")
        for i,r in enumerate(ranked,1)])
    output(OUTPUT/"coverage-HOLD.json",dict(indexed_JLC=len(j),public_stock=sum(bool(p["stock"]) for p in j.values()),
           provisional_identities=sum(p["mpn"]!=p["listing_mpn"] for p in j.values()),
           catalog_leads=len(k),historical_options=len(choices),
           priority_factory_groups=sum(bool(p["expedite"]) for p in matrix),
           check_first=dict(Counter(p["first"] for p in matrix)),
           ceiling_for_all_costs_per_start_at_48_sales_150_USD="96.00",
           mixed_partial_per_start_USD=str(total/50),unfunded_before_unknowns_at_48_USD=str(total-D(4800)),
           price_for_partial_only_48_sales_30pct_5_reserve_USD=str(
               ((total/48+5)/D(".70")).quantize(D(".01"),rounding=ROUND_CEILING)),
           full_cost=None,authorized=False))
    print("PASS market",len(matrix),len(choices),len(ranked),total)


if __name__=="__main__":
    generate()

"""Offline checks for a controlled quote return. No supplier calls or order authorization."""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
import re
import sys
from results import BASE, require, sha
from sourcing import LOTS, RETURN_FIELDS, catalog, plan, population, requests

# Reuse sealed calendar, file integrity and supplier-key controls. The old
# assembly population and owner exceptions are never used for E9.13 orders.
sys.path.insert(0,str(BASE/"bench/procurement"))
from lots import approved_calendar, canonical, registry, reviewed_csv, second_receipt, verify_source
from signature import verify


def money(s):
    require(re.fullmatch(r"(0|[1-9]\d{0,8})(\.\d{1,8})?",s,re.ASCII), "invalid dollar amount")
    return Decimal(s)


def count(s):
    require(re.fullmatch(r"0|[1-9][0-9]{0,8}",s),"invalid count")
    return int(s)


def check_terms(r,want,today,need,end):
    require(r.keys()==want.keys(),"column mismatch")
    for k in want:
        if k not in RETURN_FIELDS:
            require(r[k]==str(want[k]),(r["mpn"],k))
        elif k not in ("split_id","incoming_code"):
            require(r[k].strip(),(r["mpn"],k))
    require(r["channel"] in want["permitted_channels"].split("|"),"wrong channel")
    if r["installer"]=="JLCPCB":
        require(r["supplier_id"]=="JLCPCB","factory must buy via JLCPCB")
        require(re.fullmatch("C[1-9][0-9]+",r["incoming_code"]),"warehouse code")
        if r["lcsc"] and r["channel"]!="global":
            require(r["incoming_code"]==r["lcsc"],"library code mismatch")
    else:
        require(not r["incoming_code"],"unexpected library stock")
        if r["installer"]=="owner":
            require(r["supplier_id"]!="JLCPCB","no loose owner parts from assembly order")
    require(date.fromisoformat(r["quote_date"])<=today<=date.fromisoformat(r["valid_through"]),
            "invalid or expired offer")
    receipt=date.fromisoformat(r["receipt_date"])
    require(today+timedelta(days=count(r["lead_days"]))<=receipt<=need and
            date.fromisoformat(r["reserve_through"])>=end,"availability")
    qty,minimum,increment,moq,loss,excess,allocated,confirmed=map(lambda k:count(r[k]),
         ("buy","assembly_min","increment","moq","loss_per_25","excess_qty","allocated","confirmed_qty"))
    unit,fee=money(r["unit_usd"]),money(r["fees_usd"])
    if r["refs"]=="LOT":
        require((qty,minimum,moq,increment,loss,excess)==(1,0,1,1,0,0),"service scope")
    else:
        require(date.fromisoformat(r["shelf_life"])>=end and r["lifecycle"]=="active" and unit>0,
                "shelf life, lifecycle or price")
        runs=want["starts"]//25
        net=want["required"]
        per=max(minimum,net//runs+loss)
        require(per>=int(want["need_per_25_screen"] or 0),"reconcile reduced allowance first")
        # A new lower preorder minimum requires explicit reconciliation.
        if r["channel"]=="preorder" and want["check_first"]=="preorder" and want["observed_moq"]:
            require(moq>=int(want["observed_moq"]), "review revised preorder minimum")
        require(increment>0 and moq>0 and qty%increment==0 and qty>=max(runs*per,moq)
                and excess==qty-net-runs*loss,"loss, minimum, pack, or balance")
    require(confirmed>=allocated==qty,"allocation")
    require(re.fullmatch("[A-Za-z0-9][A-Za-z0-9_.:/-]*",r["allocation_id"]),"ambiguous reservation")
    return unit*qty+fee


def verify_split(folder,calendar):
    path=folder/"C407.csv"
    require(path.is_file() and not path.is_symlink(),"C407 disposition file")
    evidence=reviewed_csv(path,calendar,"C407")
    require(len(evidence)==1,"one C407 disposition")
    e=evidence[0]
    require(e["ref"]=="C407" and e["mpn"]=="FMR0H104ZF" and e["approved_by"].strip()
            and e["reason"] in {"supply","assembly","shipment"},"exception scope")
    for kind in ("failure","approval"):
        p=verify_source(folder/"C407.csv",{"signed_source_file":e[kind],
                       "signed_source_sha256":e[kind+"_sha256"]})
        require(sha(p)==e[kind+"_sha256"].lower(),kind)
    require(e["failure_sha256"].lower()!=e["approval_sha256"].lower(),"separate approval required")


def audit(folder,control,first,fallback=False):
    today=date.today()
    dates=(first,second_receipt(first),first)
    a,b=folder.resolve(),control.resolve()
    require(not folder.is_symlink() and not control.is_symlink() and a.is_dir() and b.is_dir()
            and not (a.is_relative_to(b) or b.is_relative_to(a)),"keep approval records outside returns")
    approved=control/"suppliers.csv"
    calendar=approved_calendar(approved,dates)
    suppliers=registry(approved)
    if fallback:
        verify_split(folder,calendar)
    books=catalog()
    materials=[plan(m,books) for m in population(fallback)]
    documents={}
    collisions={}
    # A Global line must never claim a library ID already assigned to a
    # different manufacturer number, even when both are booked via Global.
    keys={m["code"]:m["mpn"] for m in materials if m["code"]}
    amounts=[]
    used=defaultdict(list)
    checked=set()
    for lot,need in zip(LOTS,dates,strict=True):
        label=lot[0]
        file=folder/(label+".csv")
        require(file.is_file() and not file.is_symlink(),label)
        rows=reviewed_csv(file,calendar,label)
        total=Decimal(0)
        for r,want in zip(rows,requests(materials,*lot),strict=True):
            total+=check_terms(r,want,today,need,dates[1] if label=="pool" else need)
            sid,pub=suppliers[canonical(r["issuer"])]
            require(sid==r["supplier_id"],"issuer alias")
            incoming=r["incoming_code"]
            if incoming:
                require(keys.setdefault(incoming,r["mpn"])==r["mpn"],"warehouse code reused")
            source=verify_source(file,r)
            key=sid,r["allocation_id"].casefold()
            digest=r["signed_source_sha256"].lower()
            if (source,pub,digest) not in checked:
                verify(source,pub)
                checked.add((source,pub,digest))
            require(documents.setdefault(digest,key)==key,"relabelled source")
            require(collisions.setdefault(key,(digest,label=="pool"))==(digest,label=="pool"),
                    "conflicting source or pooled reservation reused")
            used[key+(r["mpn"],)].append(r)
        amounts.append(total)
    for key in collisions:
        related=[rows for k,rows in used.items() if k[:2]==key]
        scopes={r['schedule'] for group in related for r in group}
        require(len(scopes)==1 or any(len(group)==2 for group in related),"cross-lot source without split")
    for group in used.values():
        a=group[0]
        if len(group)==1:
            require(not a["split_id"] and a["confirmed_qty"]==a["allocated"],"orphan or excess")
            continue
        require([r["schedule"] for r in group]==["A","B"],"reused reservation")
        b=group[1]
        require(re.fullmatch("[A-Z0-9_-]+",a["split_id"]) and
                all(a[k]==b[k] for k in ("allocation_id","split_id","confirmed_qty","quote_id","channel","incoming_code"))
                and count(a["confirmed_qty"])==sum(count(r["allocated"]) for r in group),"unapproved split")
    return amounts


if __name__=="__main__":
    import argparse
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("returns",type=Path)
    ap.add_argument("controlled_directory",type=Path)
    ap.add_argument("receipt_A",type=date.fromisoformat)
    ap.add_argument("--contingency",action="store_true")
    args=ap.parse_args()
    a,b,pool=audit(args.returns,args.controlled_directory,args.receipt_A,args.contingency)
    print("Fields only. Independently reconcile originals, scope and costs. HOLD.")
    print("USD, A + B",a+b,"pool",pool)

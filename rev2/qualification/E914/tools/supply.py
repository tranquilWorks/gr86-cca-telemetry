"""Offline lot and exact-route audit. Never convert a public lead to allocation."""
from collections import Counter
import csv
from decimal import Decimal as D
import json
from pathlib import Path

E=Path(__file__).resolve().parents[1]
B=E.with_name("E913")
OUT=E/"sourcing"
R=E.parents[1]/"reviews/B3-E9/66abbcd"
GLOBAL="https://jlcpcb.com/user-center/smtPrivateLibrary/orderParts/?global=1"


def read(path):
    with path.open(newline="",encoding="utf-8") as f:
        parsed=csv.DictReader(f)
        assert len(set(parsed.fieldnames))==len(parsed.fieldnames)
        rows=list(parsed)
        assert rows and all(None not in r and None not in r.values() for r in rows)
    return rows


def table(path,rows):
    with path.open("w",newline="") as f:
        w=csv.DictWriter(f,rows[0],lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def index(rows,k):
    d={v[k]:v for v in rows}
    assert len(rows)==len(d)
    return d


def floor(net,loss,minimum):
    if loss=="" or minimum=="":
        return None
    return max(net+int(loss),int(minimum))


def buy(need,moq,pack):
    if None in (need,moq,pack):
        return None
    if min(need,moq,pack)<1 or any(type(x) is not int for x in (need,moq,pack)):
        raise ValueError("purchase terms")
    return ((max(need,moq)+pack-1)//pack)*pack


def purchases(net,a,b,pool):
    n1,n2=(floor(net,*t[:2]) for t in (a,b))
    return (buy(n1,*a[2:]),buy(n2,*b[2:]),
            buy(None if n1 is None or n2 is None else n1+n2,*pool))


def main():
    assert __debug__
    # Synthetic arithmetic checks include asymmetric feeder losses, assembly floors and packs.
    assert purchases(25,(2,0,40,10),(3,30,40,10),(40,10))==(40,40,60)
    assert purchases(25,(16,20,1,1),(16,20,1,1),(1,1))==(41,41,82)
    assert purchases(25,("",0,1,1),(0,0,1,1),(1,1))==(None,25,None)
    assert purchases(25,(0,0,1,None),(0,0,1,None),(1,None))==(None,None,None)
    pri=index(read(R/"supply-priorities-HOLD.csv"),"mpn")
    public=index(read(OUT/"public-check-HOLD.csv"),"exact_mpn")
    catalog=index(read(B/"sourcing/availability-HOLD.csv"),"mpn")
    rmap=index(read(B/"sourcing/reconciliation.csv"),"mpn")
    assert pri.keys()==public.keys() and len(pri)==47
    summary={}
    for tag,expected in (("preferred",162),("contingency",161)):
        base=B/"sourcing"/tag
        group=index(read(base/"schedule-HOLD.csv"),"mpn")
        factory={k:r for k,r in group.items() if r["installer"]=="JLCPCB"}
        assert len(factory)==expected
        plans={}
        for label in ("A","B","pool"):
            plans[label]=index([r for r in read(base/(label+"-request-HOLD.csv")) if r["refs"]!="LOT"],"mpn")
            assert plans[label].keys()==group.keys()
        rows=[]
        partial=D(0)
        shortage=set()
        preorder=set()
        for mpn,x in factory.items():
            refs=x["refs"]
            net=int(x["sites"])*25
            assert net==int(x["fitted25"]) and 2*net==int(x["fitted50"])
            lead=pri.get(mpn,{})
            av=catalog[mpn]
            if tag=="preferred":
                assert rmap[mpn]["now"]==refs and av["refs"]==refs and av["code"]==x["code"]
                if lead:
                    for a,b in (("refs","refs"),("stock","dated_stock"),("loss_25","known_loss_per_lot"),
                                ("date","stock_date"),("fitted25","net25"),("code","catalog_lead"),
                                ("check_first","route_to_check")):
                        assert x[a]==lead[b],(refs,a)
                    assert public[mpn]["refs"]==refs and public[mpn]["catalog"]==x["code"]
            for label,plan in plans.items():
                p=plan[mpn]
                assert int(p["required"])==net*(2 if label=="pool" else 1)
                assert (p["refs"],p["lcsc"],p["installer"])==(refs,x["code"],"JLCPCB")
                assert all(not p[key] for key in ("allocation_id","confirmed_qty","buy","receipt_date","valid_through"))
            loss=x["loss_25"]
            minimum=x["assembly_min"]
            n=floor(net,loss,minimum)
            two=n*2 if n is not None else None
            moq=int(x["buy_minimum"]) if x["buy_minimum"] else None
            assert x["need_25"]==("" if n is None else str(n)) and x["need_pool"]==("" if two is None else str(two))
            pack=None if x["pack_increment"] in ("unknown","") else int(x["pack_increment"])
            terms=(loss,minimum,moq,pack)
            a,b,pool=purchases(net,terms,terms,(moq,pack))
            assert a is b is pool is None,"new terms require review"
            old=int(x["stock"]) if x["stock"] else None
            if old is not None and old<net:
                shortage.add(refs)
            if x["check_first"]=="preorder":
                preorder.add(refs)
            offer=x["pool_display_usd"] or x["legacy_pool_usd"]
            if offer:
                partial+=D(offer)
            via=x["global_via_JLC"]
            key=x["supplier_id_only"]
            if refs=="R155":
                via,key="DigiKey","738-RNCF0603TKY4K70CT-ND"
            if refs=="L121":
                via,key="DigiKey","732-7443551600CT-ND"
            alt=(via+" / "+key if via and key else "manufacturer MPN / "+mpn)
            url=public.get(mpn,{}).get("reference") or av["public_link"] or x["exact_link"]
            rows.append(dict(priority=lead.get("issue","ordinary refresh"),refs=refs,mpn=mpn,
                maker=x["maker"],code=x["code"],previous_route=x["check_first"],identity_lead=url,
                parallel_exact_Global_search=alt,global_intake=GLOBAL,secondary_identity=av["catalog_link"],
                observed=x["date"],stock=old,orderable=x["orderable"],
                A_net=net,B_net=net,pool_net=2*net,loss_each=loss,assembly_min_each=minimum,
                after_loss_A=n,after_loss_B=n,after_two_setups=two,observed_moq=moq,
                A_min_before_pack=max(n or net,moq or 0),B_min_before_pack=max(n or net,moq or 0),
                pool_min_before_pack=max(two or 2*net,moq or 0),pack=pack,
                buy_A=a,buy_B=b,buy_pool=pool,stock_minus_A_net=None if old is None else old-net,
                stock_minus_pool_net=None if old is None else old-2*net,
                ever_priced_partial_USD=offer,price_source_date=av["amount_date"] if offer else "",
                receipt_A="",receipt_B="",reserve_month_6="",shelf_life="",quote_expiry="",status="HOLD"))
        assert len(shortage)==len(preorder)==13 and shortage-preorder=={"J1201","U122","R1205"}
        assert preorder-shortage=={"F101","D101","R503"}
        assert sum(x["pool_net"] for x in rows)==(18300 if tag=="preferred" else 18250)
        assert partial==(D("4870.2686") if tag=="preferred" else D("4639.8986")),partial
        rows.sort(key=lambda x:(x["priority"]=="ordinary refresh",x["code"]!="",
                                x["refs"] not in shortage,x["mpn"]))
        table(OUT/(tag+"-lots-HOLD.csv"),rows)
        known=sum(x["after_two_setups"] or x["pool_net"] for x in rows)
        summary[tag]=dict(factory_lines=len(rows),known_loss_lines=sum(x["loss_each"]!="" for x in rows),
            missing_prices=sum(not x["ever_priced_partial_USD"] for x in rows),short25=sorted(shortage),
            preorder=sorted(preorder),short_only=sorted(shortage-preorder),preorder_only=sorted(preorder-shortage),
            partial_historical_USD=str(partial),min_after_known_losses=known,
            min_before_pack_pool=sum(x["pool_min_before_pack"] for x in rows),
            min_before_pack_AplusB=sum(x["A_min_before_pack"]+x["B_min_before_pack"] for x in rows),
            exact_buy_qty=None,landed_per_start_USD=None,landed_per_good_USD=None,live_receipts=0)
    summary["historical_schedule_vs_E913"]=dict(Counter(x["decision"] for x in rmap.values()))
    summary["observations"]=dict(Counter(x["evidence"] for x in public.values()))
    (OUT/"rollup-HOLD.json").write_text(json.dumps(summary,indent=2)+"\n")
    print(summary["preferred"])


if __name__=="__main__":
    main()

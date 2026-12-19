"""Exercise purchase controls with ephemeral keys and synthetic schedules. Never copy fixtures to engineering evidence."""
import copy
import csv
from datetime import date,timedelta
from pathlib import Path
import subprocess
import tempfile
import sys
from receipts import audit,second_receipt,check_terms
from results import read,require,sha,table
from sourcing import LOTS, OUTPUT, catalog, plan, population, requests


def rejects(reason,call):
    try:
        call()
    except (ValueError,KeyError):
        return 1
    raise AssertionError("accepted "+reason)


def exercise(fallback):
    books=catalog()
    materials=[plan(m,books) for m in population(fallback)]
    folder=OUTPUT/("contingency" if fallback else "preferred")
    today=date.today()
    first=today+timedelta(days=45)
    end=second_receipt(first)
    calendar=dict(approved_by="fixture",date_A=first,date_B=end)
    negative=0
    with tempfile.TemporaryDirectory() as tmp:
        top=Path(tmp)
        source=top/"returned"
        control=top/"independent"
        source.mkdir()
        control.mkdir()
        def ssl(*args):
            subprocess.run(["openssl",*args],cwd=control,check=True,capture_output=True)
        def review():
            table(control/"purchase-calendar.csv",[calendar])
            return audit(source,control,first,fallback)
        def store(label,data):
            # Include the changed digest so malformed fixtures reach field checks.
            path=source/(label+".csv")
            table(path,data)
            calendar[label+"_sha256"]=sha(path)
        suppliers=[]
        for firm in ("JLCPCB","OWNER"):
            suppliers.append(dict(supplier_id=firm,approved_issuer=firm,public_key=firm+".pem"))
            ssl("genpkey","-algorithm","Ed25519","-out",firm)
            ssl("pkey","-in",firm,"-pubout","-out",firm+".pem")
        table(control/"suppliers.csv",suppliers)
        fixture={}
        for label,n,offset in LOTS:
            path=folder/(label+"-request-HOLD.csv")
            rows=read(path)
            expected=requests(materials,label,n,offset)
            require([{k:str(v) for k,v in r.items()} for r in expected]==rows,label)
            for firm in ("JLCPCB","OWNER"):
                file=source/(label+"-"+firm+".txt")
                file.write_text("Synthetic only "+file.name)
                ssl("pkeyutl","-sign","-inkey",firm,"-rawin","-in",file,"-out",str(file)+".sig")
                for i,r in enumerate(rows):
                    if (r["installer"]=="owner")!=(firm=="OWNER"):
                        continue
                    net=int(r["required"])
                    count=max(int(r["need_per_25_screen"] or 0)*(n//25),net)
                    loss=(count-net)//(n//25)
                    r.update(supplier_id=firm,issuer=firm,allocation_id="S-"+label,quote_id="Q",
                             quote_date=today.isoformat(),valid_through=end.isoformat(),
                             lifecycle="active",pcn="checked",channel=r["permitted_channels"].split("|")[0],
                             incoming_code=r["lcsc"] or ("C999"+str(i) if r["installer"]=="JLCPCB" else ""),
                             packaging="example",moq="1",increment="1",loss_per_25=str(loss),assembly_min="0",
                             allocated=str(count),buy=str(count),confirmed_qty=str(count),excess_qty="0",
                             unit_usd="1.125",fees_usd="0",lead_days="4",excess_owner="test",
                             service_scope="fixture",reserve_through=end.isoformat(),shelf_life=end.isoformat(),
                             signed_source_file=file.name,signed_source_sha256=sha(file).upper())
            store(label,rows)
            fixture[label]=rows
        if fallback:
            calendar["C407_sha256"]="0"*64
            exception=dict(ref="C407",mpn="FMR0H104ZF",reason="shipment",approved_by="fixture")
            for k in ("failure","approval"):
                file=source/(k+".txt")
                file.write_text("test "+k)
                exception[k]=file.name
                exception[k+"_sha256"]=sha(file)
            store("C407",[{**exception,"reason":"convenience"}])
            negative+=rejects("wrong exception",review)
            store("C407",[exception])
        amounts=review()
        require(len(amounts)==3 and all(amounts) and amounts[0]==amounts[1],"receipts")
        call=[sys.executable,"-B",str(Path(__file__).with_name("receipts.py")),
              str(source),str(control),first.isoformat()]
        if fallback:call.append("--contingency")
        message=subprocess.check_output(call,text=True)
        require("HOLD" in message and ("A + B "+str(amounts[0]+amounts[1])+" pool "+str(amounts[2])) in message,
                "quote checker command")
        # Exercise the actual return boundary with the complete valid return.
        import shutil
        nested=source/"keys"
        shutil.copytree(control,nested)
        negative+=rejects("nested approvals",lambda:audit(source,nested,first,fallback))
        if fallback:
            path=source/"C407.csv"
            saved=path.rename(source/"identical.csv")
            path.symlink_to(saved)
            negative+=rejects("linked approval",review)
            path.unlink()
            saved.rename(path)
            same=copy.deepcopy(exception)
            same.update(approval=same["failure"],approval_sha256=same["failure_sha256"])
            store("C407",[same])
            negative+=rejects("failure offered as approval",review)
            store("C407",[exception])
        def bad(label,ref,changes):
            edited=copy.deepcopy(fixture[label])
            entry=next(r for r in edited if ref in r["refs"].split())
            entry.update(changes)
            store(label,edited)
            result=rejects(str(changes),review)
            store(label,fixture[label])
            return result
        for ref,data in (
             ("C127",dict(lcsc="C3833293")),("R122",dict(installer="owner")),
             ("R123",dict(channel="consignment")),("U401",dict(channel="global")),
             ("C407",dict(channel="global" if fallback else "owner")),("C407",dict(maker="TOKIN")),
             ("C127",dict(incoming_code="C3833293")),("C127",dict(moq="120")),
             ("C127",dict(increment="17")),("C127",dict(unit_usd="NaN")),
             ("C127",dict(fees_usd="-1")),("R1205",dict(buy="80",allocated="80")),
             ("C127",dict(loss_per_25="1")),("C127",dict(assembly_min="51")),
             ("C127",dict(shelf_life=first.isoformat())),("C127",dict(reserve_through=first.isoformat())),
             ("C127",dict(allocation_id=" S-pool ")),("C127",dict(allocation_id="s-a")),
             ("C127",dict(signed_source_sha256="0"*64)),("C127",dict(excess_qty="3")),
             ("C127",dict(lead_days="46")),("U122",dict(lifecycle="NRND")),
             ("C127",dict(signed_source_file="../fake")),("C127",dict(channel="direct")),
             ("C127",dict(split_id="UNPAIRED")),("C127",dict(quote_date=(today+timedelta(days=1)).isoformat())),
             ("C127",dict(valid_through=(today-timedelta(days=1)).isoformat())),("C127",dict(currency="EUR")),
             ("C127",dict(allocated="49")),("C127",dict(confirmed_qty="101")),("C127",dict(required="99")),
             ("C127",dict(packaging=" ")),("C127",dict(quote_id="")),("U401",dict(supplier_id="JLCPCB")),
             ("L121",dict(channel="library")),("R151",dict(channel="preorder")),
             ("C127",dict(supplier_id="OWNER",issuer="OWNER")),("LOT",dict(buy="2")),("LOT",dict(service_scope=" "))):
            negative+=bad("pool",ref,data)
        a=next(r for r in fixture["A"] if "C127" in r["refs"])
        change=dict(signed_source_sha256=a["signed_source_sha256"].lower(),signed_source_file=a["signed_source_file"])
        negative+=bad("B","C127",change)
        negative+=bad("B","C127",dict(change,allocation_id="s-a"))
        # A genuine split has a common original and disjoint, fully confirmed quantities.
        for label in ("A","B"):
            rows=copy.deepcopy(fixture[label])
            r=next(r for r in rows if "C127" in r["refs"])
            r.update(change,allocation_id=a["allocation_id"],split_id="SPLIT",confirmed_qty="100")
            store(label,rows)
        require(review()==amounts,"split")
        b=read(source/"B.csv")
        c=next(r for r in b if "C127" in r["refs"])
        for key,value in (("split_id","OTHER"),("confirmed_qty","101"),("quote_id","OTHER")):
            saved=c[key]
            c[key]=value
            store("B",b)
            negative+=rejects("mismatched split "+key,review)
            c[key]=saved
        # Vacating a known code on every incoming schedule cannot make it
        # available to a different MPN. Both rows are valid Global routes.
        for label,_,_ in LOTS:
            rows=copy.deepcopy(fixture[label])
            t=next(r for r in rows if "C127" in r["refs"])
            w=next(r for r in rows if r["refs"]=="L121")
            t.update(channel="global",incoming_code="C99999123")
            w.update(channel="global",incoming_code=t["lcsc"])
            store(label,rows)
        negative+=rejects("other known warehouse code",review)
        for label in ("A","B"):
            store(label,fixture[label])
        with (source/"pool.csv").open("ab") as f:
            f.write(b"\n")
        negative+=rejects("unapproved bytes",review)
        store("pool",fixture["pool"])
        (source/"pool-JLCPCB.txt.sig").write_bytes(b"fake")
        negative+=rejects("signature",review)
    return negative


if __name__=="__main__":
    print("PASS preferred and contingent synthetic returns, independent and split allocations,",
          sum(exercise(k) for k in (False,True)),"rejections")

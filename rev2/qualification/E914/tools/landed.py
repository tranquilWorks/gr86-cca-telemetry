"""Extend the sealed return checker with itemized scopes and per-good arithmetic.
No signed inputs are supplied here. Output is always a cost review, never a PO.
"""
import argparse
from datetime import date
from decimal import Decimal as D
from pathlib import Path
import sys
import inspect
import subprocess
from supply import B, read


ALLOCATION={
    "pcb":"PCB | six-layer compensation | coupons | TDR",
    "smt":"assembly | stencil | setup | feeder | AOI | X-ray",
    "manual":"headers | shell | C407",
    "fixture_amortization":"fixture | gauges",
    "test":"inspection | ATP",
    "calibration":"calibration",
    "owner_labor":"GPS labor | handling",
    "housing_if_included":"housing",
    "harness_if_included":"harness",
    "programming":"programming | readback",
    "yield_and_rework":"yield | scrap | warranty",
    "freight_and_duty":"freight | duty | storage",
    "tax_and_fees":"tax | fees",
}


def costs(totals,good_a,good_b):
    if any(type(g) is not int or not 1<=g<=25 for g in (good_a,good_b)):
        raise ValueError("expected 1 to 25 good units per lot")
    if len(totals)!=3 or any(not isinstance(t,D) or not t.is_finite() or t<=0 for t in totals):
        raise ValueError("complete signed prices required")
    a,b,p=totals
    return [dict(option=label,total_USD=t,starts=s,good=n,USD_per_start=t/s,USD_per_good=t/n)
            for label,t,s,n in [("A",a,25,good_a),("B",b,25,good_b),
                                ("A+B",a+b,50,good_a+good_b),("pool",p,50,good_a+good_b)]]


def validate_scope(rows,label,contingency):
    services={r["mpn"]:r["service_scope"] for r in rows if r["refs"]=="LOT"}
    if services.keys()!=ALLOCATION.keys():
        raise ValueError("service omissions")
    for service,items in ALLOCATION.items():
        scope=services[service].casefold()
        if label=="pool" and not ("lot a" in scope and "lot b" in scope):
            raise ValueError("pool must cover both lot A and lot B on "+service)
        for item in items.split(" | "):
            if item.casefold() not in scope:
                raise ValueError("scope missing "+item)
    if contingency and "c407" not in services["owner_labor"].casefold():
        raise ValueError("include owner C407 labor, supplies and inspection")


def test():
    rows=costs([D(3000),D(3300),D(6000)],24,24)
    assert rows[-1]["USD_per_good"]==125 and rows[-2]["USD_per_start"]==126
    services=[dict(mpn=k,refs="LOT",service_scope="Lot A and lot B "+v) for k,v in ALLOCATION.items()]
    validate_scope(services,"pool",False)
    for fn in [lambda: costs([D(10)]*3,0,24),lambda: costs([D(10)]*3,26,24),
               lambda: costs([None]*3,25,25),lambda: validate_scope(services[:-1],"pool",False),
               lambda: validate_scope(services,"pool",True),
               lambda: validate_scope([dict(x,service_scope=x["service_scope"].replace("lot B","")) for x in services],"pool",False),
               lambda: validate_scope([dict(x,service_scope=x["service_scope"].replace("stencil","")) for x in services],"A",False)]:
        try:
            fn()
        except ValueError:
            continue
        raise RuntimeError("expected refusal")
    signed_fixture()
    print("Arithmetic and scope tests passed on synthetic inputs. Actual landed cost unknown.")


def signed_fixture():
    """Use just the ephemeral signed fixture factory. Every file lives in TemporaryDirectory."""
    sys.path.insert(0,str(B/"tools"))
    import test_sourcing as source
    original=inspect.getsource(source.exercise)
    prefix,delimiter,_=original.partition("        amounts=review()")
    assert delimiter and prefix.count('service_scope="fixture"')==1
    prefix=prefix.replace('service_scope="fixture"',
        'service_scope=("Lot A and Lot B "+ALLOCATION.get(r["mpn"],"part")+" C407")')
    scenario=prefix+"""
        amounts=review()
        result=costs(amounts,24,23)
        args=[sys.executable,"-B",command,source,control,first.isoformat(),"24","23"]
        if fallback:args.append("--contingency")
        out=subprocess.run(args,text=True,capture_output=True,check=True).stdout
        for row in result:
            assert row["option"]+" "+str(row["total_USD"])+" USD" in out
        # Revalidating the control calendar cannot replace an omitted service.
        edited=copy.deepcopy(fixture["pool"])
        record=next(x for x in edited if x["mpn"]=="smt")
        record["service_scope"]=record["service_scope"].replace("X-ray","")
        store("pool",edited)
        assert review()==amounts
        refusal=subprocess.run(args,text=True,capture_output=True)
        assert refusal.returncode and "scope missing X-ray" in refusal.stderr
"""
    env=dict(vars(source),ALLOCATION=ALLOCATION,costs=costs,command=Path(__file__).resolve())
    exec(compile(scenario,"synthetic-quote","exec"),env)
    for split in (False,True):
        env["exercise"](split)
    print("PASS both synthetic signed CLI paths, refused missing X-ray in both pooled schedules")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("returns",type=Path)
    p.add_argument("controlled",type=Path)
    p.add_argument("date_a",type=date.fromisoformat)
    p.add_argument("good_a",type=int)
    p.add_argument("good_b",type=int)
    p.add_argument("--contingency",action="store_true")
    a=p.parse_args()
    sys.path.insert(0,str(B/"tools"))
    from receipts import audit
    amounts=audit(a.returns,a.controlled,a.date_a,a.contingency)
    for label in ("A","B","pool"):
        validate_scope(read(a.returns/(label+".csv")),label,a.contingency)
    for r in costs(amounts,a.good_a,a.good_b):
        print(r["option"],r["total_USD"],"USD",round(r["USD_per_start"],2),"per start",
              round(r["USD_per_good"],2),"per good at",r["good"],"good units. HOLD.")


if __name__=="__main__":
    if sys.argv[1:]==["--test"]:
        test()
    else:
        main()

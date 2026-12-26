"""RUN_DIV shunt capacitor loading and explicit short-source holdover tests."""
import csv
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
from report import HERE,require
from run_monitor import evaluate,make,vectors,LOW


def trials():
    # Repeat ALL resistor vertices, both opposing input/power/leakage
    # directions and weak and stiff U154 drive with the highest combined
    # capacitive burden. This supplements the original 5/25/50 pF controls.
    for row in vectors():
        if row[0]=="full":
            yield ("installed-pressure",)+row[1:4]+(78.5,)+row[5:]
    # Six exposure challenges on the Yageo RT pull exceed the 2.5%
    # threshold pressure point. Repeat the earliest loss and pickup
    # vertices at 3.5% and 5% in addition to all 2.5% cases.
    for (v,y,d,m),age,cap in product((
                    ((1,1,1,-1),5.1,1,2.),((1,1,1,1),5.1,1,2.),
                    ((1,1,-1,-1),3.3,-1,.8),((-1,-1,-1,-1),3.3,-1,.8)),
                    (.035,.05),(26.46,52.54,53.54,78.5)):
        yield ("bias-age",v,y,LOW,cap,d,1.,50.,m,.0125,age)
    # Cross min and max added C with the most sensitive prior and
    # opposed vertices for enable DC acquisition and late withdrawal.
    for cap,(v,y,d,drive) in product((15.68,26.46,27.54,42.,52.54,53.54,54.,66.8),(
        ((1,1,1,-1),5.1,1,2.),((1,1,1,-1),5.1,-1,2.),
        ((1,1,-1,-1),3.3,1,.8),((-1,-1,-1,-1),3.3,-1,.8))):
        yield ("lower-cap",v,y,LOW,cap,d,1.,50.,drive,.0125,.025)


def extra(emit,spice,write,jobs=2):
    grid=list(trials())
    name="RUN-filter"
    if spice:
        total=[]
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            for idx,rows in enumerate(pool.map(evaluate,grid),1):
                total.extend(rows)
                if idx%16==0:print(name,idx,len(grid),flush=True)
        emit(name,total)
    with (HERE/(name+"-HOLD.csv")).open() as f: rows=list(csv.DictReader(f))
    require(len(rows)==384 and len(rows)==2*len(grid),"RUN filter count")
    for r,(job,open_) in zip(rows,product(grid,(False,True)),strict=True):
        text,blocks=make(job)
        require(r["deck"]==sha256(text.encode()).hexdigest() and r["group"]==job[0]
            and r["vertex"]==" ".join(map(str,job[1])) and r["open"]==str(open_)
            and int(r["count"])==len(blocks)//2 and float(r["C_pF"])==job[4] and float(r["R831_drift"])==job[10],
            "RUN terminal sensitivity")
        require(abs(float(r["guard20_us"])+float(r["early_to_OD_us"])-13.90)<1e-6,
                "total RUN allowance")
    small=lambda key:min(float(r[key]) for r in rows)
    large=lambda key:max(float(r[key]) for r in rows)
    require(all(small(k)>v for k,v in (("EN_high_V",1.65),("high_V",.61),
              ("gate_high_V",2.5),("earliest_min_V",0.),("guard20_us",0.))) and
            all(large(k)<v for k,v in (("strong_us",150.),("EN_low_us",15.),("raw_end_V",.30),
              ("RUN300_us",50.),("RUN70_to_300_us",60.),("rising_overlap_us",.1),
              ("falling_overlap_us",.1))),"filtered RUN timing")
    print("RUN loaded",len(rows)*32,"guard20_us",small("guard20_us"),
         "EN high",small("EN_high_V"),"RUN300, EN low, shunt us",
         large("RUN300_us"),large("EN_low_us"),large("strong_us"))

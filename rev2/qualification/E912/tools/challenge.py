"""Read back finished native, purchasing and electrical products without importing their generators.

Every fault below is injected in memory. No alteration of a manufacturing file.
"""
import csv
from collections import Counter
from decimal import Decimal as D
import gzip
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as XML
from zipfile import ZipFile

root=Path(__file__).resolve().parents[1]
off=root.parents[1]/"reviews/B3-E9/3e4f6ba/jlc/offers"
e6=root.parents[1]/"reviews/ASC-R2D-B3-E6-engineering/power/issued"
VERIFIED=[]
def check(ok,why):
    if not ok:raise ValueError(why)
def altered(why,fn,*args):
    try:fn(*args)
    except ValueError as ex:
        if str(ex)!=why:raise
    else:raise AssertionError("Escaped "+why)
    VERIFIED.append(why)
def read(p):
    with (root/p).open(newline="",encoding="utf-8-sig") as f:return list(csv.DictReader(f))
def keyed(rows,k):
    v={r[k]:r for r in rows}
    check(len(v)==len(rows),"duplicate record")
    return v
def expand(rows):
    lookup={}
    for row in rows:
        for key in row["Designator"].split(","):
            check(re.fullmatch(r"[A-Z]+\d+",key) and key not in lookup,"noncanonical or duplicate site")
            lookup[key]=row
    return lookup
def field(c,k):
    return c.findtext('fields/field[@name="'+k+'"]',"")
xml=XML.parse(root/"checks/native.xml")
components=xml.findall("components/comp")
byref={c.attrib["ref"]:c for c in components}
check(len(components)==len(byref)==414,"schematic refs")
factory={k for k,c in byref.items() if field(c,"Assembly") in {"FACTORY_SMT","FACTORY_THT"}}
check(len(factory)==366 and [k for k,c in byref.items() if field(c,"Assembly")=="OWNER"]==["U401"],"native factory")
incumbent=expand(read("../E9/assembly/BOM.csv"))
preferred=expand(read(off/"one-owner-BOM-HOLD.csv"))
diff={r for r in incumbent if incumbent[r]["MPN"]!=preferred[r]["MPN"]}
check(len(diff)==29 and len({preferred[r]["MPN"] for r in diff})==22,"supplier overlay")
protected="R110 R160 R503 R131 R136 R1205 L151 J1201 U1102 R165 C127 C128".split()
expected=dict(L151="XGL6030-682MEC",J1201="USB4105-GF-A",U1102="THVD2410DR",R165="CRM2512-FX-4R70ELF",
    C127="CGA6M1X7S1A336M200AC",C128="CGA6M1X7S1A336M200AC",U101="LTC4367HMS8#TRPBF",U1103="LTC4367HMS8#TRPBF",
    U122="LM4030AMF-4.096/NOPB",F101="0885001.DR",F1101="08851.25DR",U401="PA1616D",
    C407="FMR0H104ZF",R128="WSL1206R0200FEA",R151="WSL1206R1500FEA",R124="RT0603BRD078K45L",R153="WSLP0603R0500FEA",D101="SDT15150VP5-13D",D1111="S5JHE3_A/H")
for k in protected:
    check(incumbent[k]["MPN"]==preferred[k]["MPN"]==field(byref[k],"MPN"),"kept "+k)
for k,m in expected.items():
    check(field(byref[k],"SupplierMPN")==m==field(byref[k],"MPN"),"required "+k)
def verify_part(r,row):
    c=byref[r]
    check(row["MPN"]==field(c,"MPN")==field(c,"SupplierMPN"),"manufacturer suffix")
    check(row["LCSC Part #"]==field(c,"LCSC") and (r not in ("C127","C128") or
          row["LCSC Part #"]=="C3833292"),"source identity")
    check(row["Comment"]==c.findtext("value") and row["Footprint"]==c.findtext("footprint")
          and row["Manufacturer"]==field(c,"Manufacturer"),"value or package")
def pose(native,row):
    check(native["Side"].title()==row["Layer"],"face")
    check(all(row["Mid "+k].endswith("mm") and D(native["Pos"+k])==D(row["Mid "+k][:-2])
              for k in "XY"),"translation")
    check((D(row["Rotation"])-D(native["Rot"]))%360==0,"angle")
def source(r,row):
    check(row["installer"]=="JLCPCB" and row["status"]=="HOLD" and row["allocation"]=="unconfirmed"
          and row["quote"]=="required","route or release")
    check(field(byref[r],"MPN")==row["mpn"] and field(byref[r],"LCSC")==row["code"],"schedule identity")
    n=len(row["refs"].split())
    check((int(row["fitted25"]),int(row["fitted50"]))==(n*25,n*50),"lot demand")
    if row["need_pool"]:
        qty=max(n*25+int(row["loss_25"]),int(row["assembly_min"]))
        check((int(row["need_25"]),int(row["need_pool"]))==(qty,qty*2),"loss demand")
def owners(rows,fallback):
    refs={q["Designator"]for q in rows}
    check(len(refs)==len(rows) and refs==({"U401","C407"} if fallback else {"U401"}),"owner list")
def assembly(more=False):
    for fallback in (False,True):
        base=Path("assembly")/("fallback" if fallback else "")
        planned=factory-({"C407"} if fallback else set())
        owner=read(base/"owner.csv")
        owners(owner,fallback)
        for q in owner:check(q["MPN"]==field(byref[q["Designator"]],"MPN"),"owner identity")
        bom=expand(read(base/"BOM.csv"))
        cpl=keyed(read(base/"CPL.csv"),"Designator")
        pos=keyed(read(base/"placements.csv"),"Ref")
        man=keyed(read(base/"manual.csv"),"Designator")
        smt=keyed(read(base/"SMT.csv"),"Designator")
        check(len(smt)==356 and len(man)==10-int(fallback) and not set(man)&set(smt) and
              set(bom)==set(cpl)==set(pos)==set(man)|set(smt)==planned,"assembly split")
        check({r for r in man if cpl[r]["Layer"]=="Bottom"}==(set() if fallback else {"C407"}),"THT sides")
        schedule=read("sourcing/"+("contingency" if fallback else "preferred")+"/schedule-HOLD.csv")
        check(len(keyed(schedule,"mpn"))==163 and
              {q["refs"]:q["mpn"] for q in schedule if q["installer"]=="owner"}==
              {q["Designator"]:q["MPN"] for q in owner},"scheduled owner")
        schedule=[q for q in schedule if q["installer"]=="JLCPCB"]
        lines=[(k,q)for q in schedule for k in q["refs"].split()]
        check(len(lines)==len(planned) and planned=={k for k,q in lines} and
              len(keyed(schedule,"mpn"))==162-int(fallback),"schedule population")
        for k,q in lines:source(k,q)
        for r in sorted(planned):
            verify_part(r,bom[r])
            pose(pos[r],cpl[r])
            check(cpl[r]==(smt|man)[r],"split mismatch")
            if more:
                altered("manufacturer suffix",verify_part,r,dict(bom[r],MPN=bom[r]["MPN"]+"-1"))
                altered("angle",pose,pos[r],dict(cpl[r],Rotation=str(D(pos[r]["Rot"])+180)))
        if not fallback:
            check(sum(bom[r]["MPN"]==preferred[r]["MPN"] for r in diff)==14,"offered")
            for r in protected:
                altered("manufacturer suffix",verify_part,r,dict(bom[r],MPN="SUB"))
            altered("source identity",verify_part,"C127",dict(bom["C127"],**{"LCSC Part #":"C84494"}))
            altered("value or package",verify_part,"C128",dict(bom["C128"],Footprint=incumbent["C128"]["Footprint"]))
        altered("owner list",owners,owner+[{"Designator":"R122"}],fallback)
        altered("owner list",owners,owner+[{"Designator":"R123"}],fallback)
        altered("face",pose,pos["U154"],dict(cpl["U154"],Layer="Top"))
        altered("translation",pose,pos["F1"],dict(cpl["F1"],**{"Mid Y":"-23.51mm"}))
        altered("route or release",source,"C127",dict(schedule[0],installer="consigned"))
        for bad in ["C127,C127","C127,c127","C127, C128","C127,"]:
            altered("noncanonical or duplicate site",expand,[{"Designator":bad}])
        t,=[q for q in schedule if q["code"]=="C3833292"]
        altered("lot demand",source,"C127",dict(t,fitted25="49"))
        altered("loss demand",source,"C127",dict(t,need_pool="99"))
        if more:
            for k,q in lines:
                altered("schedule identity",source,k,dict(q,mpn=q["mpn"]+" "))
                altered("lot demand",source,k,dict(q,fitted50=str(int(q["fitted50"])-1)))
    print("Both independent XML/BOM/CPL and schedule joins agree")

def numbers(row,*keys):
    values=[D(row[k]) for k in keys]
    check(all(d.is_finite() for d in values),"non-finite reading")
    return values

def tdk(pads):
    check(len(pads)==2 and [p["pad"] for p in pads]==["1","2"] and
          [p["net"] for p in pads]==["5V_SOURCE","GND"],"TDK contacts")
    a,b=pads
    length,width=numbers(a,"size_x_mm","size_y_mm")
    check(numbers(b,"size_x_mm","size_y_mm")==[length,width] and
          numbers(a,"y_mm")==numbers(b,"y_mm")==[D(38)] and
          all(p["side"]=="Top" for p in pads),"TDK matching pair")
    gap=D(b["x_mm"])-D(a["x_mm"])-length
    check(2<=gap<=D("2.4") and 1<=length<=D("1.2") and D("1.9")<=width<=D("2.5"),"outside CGA6 land")
    check(gap==D("2.08") and length==D("1.08") and width==D("2.30"),"unexpected CGA6 revision")
def mechanics():
    pins=read("checks/pin-map.csv")
    for ref in ("C127","C128"):
        v=sorted((r for r in pins if r["ref"]==ref),key=lambda r:r["pad"])
        tdk(v)
        for w in ("2.7","1.89","2.51"):
            altered("outside CGA6 land",tdk,[dict(r,size_y_mm=w) for r in v])
        for gap in ("1.80","1.999","2.401","2.40"):
            altered("unexpected CGA6 revision" if gap=="2.40" else "outside CGA6 land",tdk,
                    [v[0],dict(v[1],x_mm=str(D(v[0]["x_mm"])+D(gap)+D(v[0]["size_x_mm"])))])
        altered("TDK contacts",tdk,[v[0],dict(v[1],net="5V_SOURCE")])
    v=read("checks/FMR-fit.csv")
    before=[D(r["reserve_mm"])for r in v if r["option"]=="E911"]
    after=[D(r["reserve_mm"])for r in v if r["option"]=="E912"]
    check(len(v)==1056 and len(before)==len(after)==264 and max(before)<0<min(after),"slot controls")
    solids=read("checks/solids.csv")
    check(len(solids)==367 and sum(int(r["solids"]) for r in solids)>=377 and
          all(D(r["gap_mm"])>0 and r["seated"]==r["court_covers"]=="True" for r in solids),"mesh")
    with ZipFile(root/"checks/plots-HOLD.zip") as z:
        names=z.namelist()
        check(len(names)==len(set(names))==15 and all(k.startswith("HOLD/") for k in names)
              and sum(k.endswith(".drl") for k in names)==2 and not z.testzip(),"film archive")
    check(all(r["result"]=="BLOCKED" and not r["measured"] and not r["sign_date"]
              for r in read("bench/first-article/record.csv")),"invented bench result")
def guard(v,hard):
    lo,hi,early,pre=numbers(v,"min_V","max_V","pre_min_V","pre_max_V")
    a,b=min(lo,early),max(hi,pre)
    if hard:
        check((a<D("4.90") or b>D("5.10")) and v["pass"]==v["expected"]=="False","negative control")
        return
    check(D("4.9005")<=a<=b<=D("5.0995"),"5V regulation")
    check(v["pass"]==v["expected"]=="True" and not v["reason"],"verdict")
    ripple,rate,ns,dt,slack=numbers(v,"ripple_mV","settled_max_Hz","short_ns","step_ns","regulated_off_slack_ns")
    check(ripple>=13 and 0<rate<=1000000 and ns>=1001+2*dt and slack>0,"timing or ripple")
    amps,cut,sat,rms,winding=numbers(v,"whole_peak_A","delayed_peak_ceiling_A","winding_Isat_A","loaded_rms_A","winding_Irms_A")
    check(0<amps<=cut<sat==14 and 0<rms<winding==12,"current")
    return a,b
def grid(mode):
    cases={}
    for s in ("timing","main","uvlo"):
        for i,t in enumerate(read(e6/(s+".csv")),2):
            for k in ("hot","fast"):cases[(s,str(i),k)]=(t["bank_start"]=="hard_connected",D(t["dt_ns"]))
    metrics=[]
    for job in ("fullIssued","fullHalf","fullCap"):
        seen=set()
        with gzip.open(root/"checks/regulator"/(job+".csv.gz"),"rt") as src:
            stops=0
            lowest,highest=D(10),D(0)
            for t in csv.DictReader(src):
                k=(t["suite"],t["line"],t["corner"])
                check(k in cases and k not in seen,"missing or duplicate corner")
                seen.add(k)
                hard,dt=cases[k]
                check(D(t["step_ns"])*(2 if job=="fullHalf" else 1)==dt and D(t["shift_ns"])==0,"step")
                span=guard(t,hard)
                if not span:
                    stops+=1
                    neg=t
                else:
                    if span[0]<lowest:low=t
                    if span[1]>highest:high=t
                    lowest=min(span[0],lowest)
                    highest=max(span[1],highest)
            check(seen==cases.keys() and len(seen)==13664 and stops==32,"case inventory")
            report=json.loads((root/"checks/regulator/summary.json").read_text(),parse_float=D)[job]
            error=max(abs(report["lower_mV"]-(lowest-D("4.9"))*1000),
                      abs(report["upper_mV"]-(D("5.1")-highest)*1000))
            check(error<D("0.0000001"),"reserve calculation")
            metrics.append((job,str(lowest),str(highest),stops))
            altered("5V regulation",guard,dict(high,max_V="5.100001"),False)
            altered("5V regulation",guard,dict(low,pre_min_V="4.899999"),False)
            altered("timing or ripple",guard,dict(low,ripple_mV="12.999999"),False)
            altered("timing or ripple",guard,dict(high,regulated_off_slack_ns="-0.0001"),False)
            altered("current",guard,dict(high,whole_peak_A="2.90"),False)
            altered("non-finite reading",guard,dict(high,max_V="NaN"),False)
            altered("negative control",guard,dict(neg,**{"pass":"True"}),True)
    with gzip.open(root/"checks/regulator/remote.csv.gz","rt") as trace:
        rows=list(csv.DictReader(trace))
    count=Counter((t["layout"],t["passage"]) for t in rows)
    check(count=={("local","True"):4384,("local","False"):18,
                  ("8k25","True"):104,("8k25","False"):10,("8k66","True"):109,("8k66","False"):5,("remote","True"):1170,
                  ("remote","False"):6,("zero","False"):41,("zero","True"):73},"distributed controls")
    check(all(t["passage"]=="True" and D("4.9")<D(t["low_V"])<=D(t["high_V"])<D("5.1")
              for t in rows if t["layout"]=="local" and D(t["C1401_uF"])>=D("7.7")),"distributed guard")
    print("Independent rail extrema and negative controls",metrics,count)


def port_guard(row):
    check(row["installed"]=="True" and D(row["R124_nominal"])==8450 and
          D(row["series_mOhm"]) in (142,170,209),"installed network")
    check(row["group"]=="coupled challenge" and not row["flags"],"verdict or classification")
    for node in "PATS":
        low,high=numbers(row,"lo"+node,"hi"+node)
        check(D("4.9005")<=low<=high<=D("5.0995"),"probe voltage")
    check(max(numbers(row,"cold_P","cold_T","cold_C127","cold_peak_V"))<=D("5.0995"),"cold excursion")
    for node,low,high in [("Z","4.53","5.67"),("W","4.53","5.67"),
                          ("X","3.53","35.97"),("Y","3.53","5.67")]:
        a,b=numbers(row,"lo"+node,"hi"+node)
        check(D(low)<=a<=b<=D(high),"pin voltage")
    x,y= numbers(row,"dcXmin","dcXmax")
    check(D("4.58")<=x<=y<=D("5.07") and
          (D(row["pwm_Hz"])>0 or D(row["loX"])>=D("4.58")),"U151 input")
    oil,gps,low,high=numbers(row,"loO","loG","low_V","high_V")
    check(oil>=D("4.68") and gps>=D("4.83") and D("4.9005")<=low<=high<=D("5.0995"),"load voltage")
    a,b,e=numbers(row,"rmsR128","rmsR151","residual")
    check(23*a*a<D("162.5") and 159*b*b<D("162.5") and 0<=e<D("1e-7"),"heating or KCL")
    ripple,measured,dt,clock,slack=numbers(row,"ripple_mV","short_ns","dt_ns","settled_max_Hz","regulated_off_slack_ns")
    check(ripple>=13 and measured>=1001+2*dt and 0<clock<=1000000 and slack>=D("-.0001"),"buck cycle")
    a,b,c,s,t=numbers(row,"whole_peak_A","delayed_peak_ceiling_A","loaded_rms_A","min_shunt_mA","max_shunt_mA")
    check(0<a<=b<14 and 0<c<12 and D(".13")<=s<=t<=30,"current or reference")
    check(row["pass"]==row["screen"]=="True" and not row["reason"] and
          D(row["resets"])==0 and D(row["enables"])==1 and D(row["cycles"])>=3,"COT verdict")


def ports(mode):
    with gzip.open(root/"checks/regulator/split.csv.gz","rt") as trace:
        data=list(csv.DictReader(trace))
    summary=json.loads((root/"checks/regulator/split-summary.json").read_text(),parse_float=D)
    counts=Counter(t["series"] for t in data)
    check(counts=={"archive":72,"link":140,"jumper":300,"damper":336,"prior tap":224,
         "core":528,"junction":584,"edges":864,"foil":3465,"move":252,"steps":288,
         "driven":600,"sim":300,"transient":348,"frequency":164,"opp":528,"mixed":960,
         "coarse":336,"upper":224,"refined":48},"coupled series")
    active=[]
    for t in data:
        if t["series"] in {"archive","link","jumper","damper","prior tap"}:
            check(t["group"]=="earlier model","history")
        elif D(t["move_ns"])<15:
            check(t["series"]=="move" and t["group"]=="fast precharge control","precharge control")
        elif D(t["edge_ns"])<10:
            check(t["series"] in ("core","steps") and t["group"]=="fast step control","step control")
        else:
            port_guard(t)
            active.append(t)
    check(len(active)==summary["operating"]["samples"]==9213,"active count")
    # Match the old and new pilot cases, including the phase, rather
    # than comparing unpaired extrema.
    cols="line cf dt_ns profile pwm_ns pwm_Hz pwm_V phase".split()
    def records(series):
        pairs={tuple(t[k] for k in cols):t for t in data if t["series"]==series}
        check(len(pairs)==224,"nonunique probe point")
        return pairs
    before,after=records("prior tap"),records("upper")
    check(before.keys()==after.keys() and sum(D(t["hiP"])>D("5.0995") for t in before.values())==26,
          "unpaired probe regression")
    k=max(before,key=lambda z:D(before[z]["hiP"]))
    check(D(before[k]["hiP"])>D("5.1") and D(before[k]["hiA"])<D("5.0995") and
          D(after[k]["hiP"])<=D("5.0995"),"blind point")
    row=max(active,key=lambda t:D(t["hiP"]))
    for col,fn in [("hiP",max),("loP",min),("hiA",max),("ripple_mV",min),("loZ",min),
                   ("dcXmin",min),("rmsR151",max),("whole_peak_A",max)]:
        check(abs(fn(D(t[col]) for t in active)-summary["operating"][col])<D("1e-9"),"split extrema")
    for key,value,why in [
        ("installed","False","installed network"),("series_mOhm","18","installed network"),
        ("group","earlier model","verdict or classification"),("rmsR151","1.02","heating or KCL"),
        ("residual",".0005","heating or KCL"),("ripple_mV","12.999","buck cycle"),
        ("loZ","4.52999","pin voltage"),("hiW","5.68","pin voltage"),("cold_T","5.11","cold excursion"),
        ("hiP","5.09951","probe voltage"),("loS","4.899","probe voltage"),
        ("dcXmin","4.57","U151 input"),("loO","4.679","load voltage"),
        ("max_shunt_mA","30.1","current or reference"),("resets","1","COT verdict")]:
        altered(why,port_guard,dict(row,**{key:value}))
    if mode=="challenge":
        for key in "loP hiT loX loZ hiW rmsR151 residual ripple_mV".split():
            altered("non-finite reading",port_guard,dict(row,**{key:"NaN"}))
    power=read("checks/regulator/PWM.csv")
    check(len(power)==1764 and Counter(D(t["f"]) for t in power)=={360000:588,400000:588,440000:588},
          "PWM coverage")
    check(0<max(D(t["X_Vus"]) for t in power)<D(".040"),"PWM area")
    ac=read("checks/regulator/terminals.csv")
    error=max(D(t["max_error_mOhm"]) for t in ac if D(t["h_ns"])==D(".3125") and D(t["kHz"])<=950)
    check(len(ac)==4752 and error<D(".2"),"AC kernel")
    phase=read("checks/regulator/ramp-phase.csv")
    check(len(phase)==130 and Counter((D(t["nominal_R124"]),t["pass"]) for t in phase)==
          {(8250,"False"):3,(8250,"True"):62,(8450,"True"):65},"R124 regression")
    print("Coupled",len(active),"operating samples. Old peak",before[k]["hiP"],"paired",after[k]["hiP"])


def charge_segment(a,b):
    # Simpson quadrature integrates both C and V*C exactly on each
    # piecewise-linear section, independently of the inverse Q(V) kernel.
    x,y=numbers(a,"voltage_V")[0],numbers(b,"voltage_V")[0]
    ca,cb=numbers(a,"pair_uF")[0],numbers(b,"pair_uF")[0]
    qa,ea=numbers(a,"charge_uC","energy_uJ")
    qb,eb=numbers(b,"charge_uC","energy_uJ")
    dq=(y-x)*(ca+cb)/2
    de=(y-x)*(x*ca+(x+y)*(ca+cb)+y*cb)/6
    check(y>x and ca>0 and cb>0 and max(abs(dq+qa-qb),abs(de+ea-eb))<D("1e-9"),"Q and energy")


def nonlinear():
    # Absolute control points include 5.1 V inside the 5.0–6.3 V segment.
    charts={D(r["volts"]):D(r["approx_delta_pct"])/100
            for r in read("checks/power/TDK-chart.csv") if r["chart"]=="DC_only" and D(r["volts"])<=D("6.3")}
    check(len(charts)==8 and charts[5]==D("-.15"),"TDK chart")
    for v in (D("4.9"),D("5.1")):
        x,y=max(i for i in charts if i<v),min(i for i in charts if i>v)
        charts[v]=charts[x]+(v-x)*(charts[y]-charts[x])/(y-x)
    n=(1,0)
    hi=(D("1.2"),D(".27"))
    lo=(D(".64"),D("-.32"))
    old=(D(".64"),0)
    new=(D("1.2"),0)
    profiles={"room estimate":(n,n),"both low":(lo,lo),"both high":(hi,hi),
              "C127 low":(lo,hi),"C128 low":(hi,lo),"matched T, C127 aged":(old,new),
              "matched T, C128 aged":(new,old)}
    raw=read("checks/power/TDK-charge.csv")
    check(len(raw)==70 and {r["law"] for r in raw}==profiles.keys(),"pair laws")
    tangents={}
    for label,pair in profiles.items():
        grid={D(t["voltage_V"]):t for t in raw if t["law"]==label}
        check(grid.keys()==charts.keys() and numbers(grid[0],"charge_uC","energy_uJ")==[0,0],"voltage grid")
        for v in sorted(grid):
            t=grid[v]
            c,d,net,f=numbers(t,"C127_uF","C128_uF","pair_uF","C127_fraction")
            first,second=[33*k*(1+charts[v]+a) for k,a in pair]
            check(max(abs(c-first),abs(d-second),abs(net-c-d),abs(f*net-c))<D("1e-10")
                and D("13.2")<=net<=D("102.96"),"C(V) sharing")
            if v:charge_segment(prev,t)
            prev=t
        t=grid[5]
        tangents[label]=(D(t["pair_uF"])/66,D(t["C127_fraction"]))
        altered("Q and energy",charge_segment,t,dict(grid[D("5.1")],energy_uJ=t["energy_uJ"]))
        altered("Q and energy",charge_segment,t,dict(grid[D("5.1")],charge_uC=t["charge_uC"]))
    tested=set()
    for row in read("checks/power/TDK-dynamic.csv"):
        port_guard(row)
        tag=row["curve"]
        cf,ratio,clk,h=numbers(row,"cf","ratio","pwm_Hz","dt_ns")
        alpha,frac=tangents[tag]
        check(max(abs(alpha-cf),abs(frac-ratio))<D("1e-10"),"tangent assignment")
        test=(tag,int(row["line"]),clk,h,row["profile"])
        check(test not in tested,"repeated dynamic case")
        tested.add(test)
    check(tested=={(tag,k,f,h,m) for tag in profiles for k in (230,231,1328,1457)
                  for f in (360000,400000,440000) for h in (D("1.25"),D(".3125") if k==231 else 5)
                  for m in ("fast","reactive")},"nonlinear coverage")
    print("Independent DC curve, charge, energy, assignment and ripple",len(tested))


def loaded(t,other):
    # Solve KVL from the recorded loaded value back to the source.
    v,ds,dg,r,wire,source,sig,leak,total,guard=numbers(t,"exc_V","plus_V","ground_V","ratio",
        "wire_ohm","source_ohm","loaded_signal_V","leak_uA","ratio_installed","conservative")
    check(v in (D("4.9"),D("5.1")) and r in (D(".06"),D(".94")) and abs(leak)==1,"sensor stimulus")
    i=leak/D(1000000)+sig/D("13672.6")
    err=sig+(wire+source)*i-(dg+r*(v-ds-dg))
    check(abs(err)<D("1e-11"),"source voltage")
    top=max(abs((1-a)*dg-a*ds) for a in (D(".06"),D(".94")))
    bound=(top+D(".00038")*(wire+source))/D("4.9")+other
    check(abs(abs(sig/v-r)+other-total)<D("1e-12") and abs(guard-bound)<D("1e-12") and
          guard>=total and t["guard_ok"]==str(guard<=D(".0057")) and
          t["within_span076"]==str(total<=D(".0057")),"wired uncertainty")


def pressure():
    offset,=[D(r["allocated_ratio"]) for r in read("checks/sensors/thermal-ratio.csv")
            if r["network"]=="E912" and r["case"]=="drift" and r["endurance_stress"]=="False" and r["delta_K"]=="60"]
    drive=read("checks/sensors/drive.csv")
    check(len(drive)==4032,"installed tests")
    for t in drive:loaded(t,offset)
    use=[t for t in drive if D(t["area_mm2"])==D(".518")]
    support=[t for t in use if D(t["source_ohm"])<=10]
    stress=[t for t in use if D(t["source_ohm"])==22]
    check(len(support)==432 and max(D(t["conservative"]) for t in support)<D(".005316") and
          len(stress)==144 and sum(D(t["ratio_installed"])>D(".0057") for t in stress)==72,"pressure controls")
    altered("wired uncertainty",loaded,dict(stress[0],conservative="0"),offset)
    altered("source voltage",loaded,dict(support[0],source_ohm="22"),offset)
    altered("sensor stimulus",loaded,dict(support[0],leak_uA="0"),offset)
    print("Wired signal, reference load, 60 K error and controls",len(drive))

if __name__=="__main__":
    mode,=sys.argv[1:]
    check(mode in ("integrated","challenge"),"mode")
    mechanics()
    assembly(mode=="challenge")
    grid(mode)
    ports(mode)
    nonlinear()
    pressure()
    print("PASS",mode,len(VERIFIED),"in-memory mutations rejected",sorted(Counter(VERIFIED).items()))

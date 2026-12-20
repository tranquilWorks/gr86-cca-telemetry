"""Separate catalog leads from qualified procurement. Check the U151 feedback fallback."""
from itertools import product
import sys
import xml.etree.ElementTree as ET
from reduce import E,records,require,write,csvdata

M=E/"manufacturing"
ISSUED="RNCF0603TKY4K70"
FALLBACK="RNCF0603TKW4K70"


def feedback():
    pins={n.get("name"):{x.get("ref")+"."+x.get("pin") for x in n.findall("node")}
          for n in ET.parse(E.with_name("E913")/"checks/native.xml").findall(".//nets/net")}
    require(pins["3V3_FB_ADJ"]=={"U151.9","R155.2","R156.1"} and "R155.1" in pins["3V3_SOURCE"]
            and "R156.2" in pins["GND"] and {"C407.1","R412.1"}<=pins["/GPS/GPS_STORE"],"topology")
    ledger=records((E.with_name("E914")/"sourcing/preferred-lots-HOLD.csv").read_bytes())
    source={ref:r["mpn"] for r in ledger for ref in r["refs"].split()}
    require(all(source[r]==mpn for r,mpn in dict(R155=ISSUED,R156="RNCF0603TKY2K00",
                U151="LM63625DQPWPRQ1",C407="FMR0H104ZF").items()),"issued MPN")
    d=E.with_name("E912")/"checks/power"
    known={(r["case"],int(r["sign"])):float(r["source_DC_V"]) for r in records((d/"feedback.csv").read_bytes())}
    sense=records((d/"sense.csv").read_bytes())
    require(len(sense)==112,"inherited distribution")
    for r in sense:
        require(abs(sum(float(r[k+"_mV"]) for k in ("common","shared","ripple","return","threshold"))
                    -float(r["required_source_mV"]))<1e-6,"distance and error")
    for upper,lower,label in ((.0005,.0005,"RNCF pair"),(.001,.001,"RNCF pair doubled drift"),
                              (.005,.002,"RNCF pair high drift"),(.005,.005,"additional adverse")):
        for mpn,ppm in ((ISSUED,5),(FALLBACK,2)):
            volts=[]
            powers=[]
            for st,sb,sbip,sref in product((-1,1),repeat=4):
                rt=4700*(1+st*(.0001+125*ppm*1e-6+upper))+st*.05
                rb=2000*(1+sb*(.0001+125*5e-6+lower))+sb*.05
                ref=1+sref*.015
                top_current=ref/rb+sbip*150e-9
                volts.append(ref+rt*top_current)
                powers.append(1000*rt*top_current**2)
            lo,hi=min(volts),max(volts)
            if ppm==5 and label!="additional adverse":
                require(abs(lo-known[label,-1])+abs(hi-known[label,1])<1e-12,"baseline mismatch")
            signed=[lo*1000-float(r["required_source_mV"]) for r in sense]
            yield dict(profile=label,upper_MPN=mpn,upper_ppm=ppm,top_drift=upper,lower_drift=lower,
                       temperature_delta_K=125,corners=len(volts),low_V=lo,high_V=hi,high_with_ripple_V=hi+.03,
                       low_spare_mV=(lo-3.28)*1000,high_spare_mV=(3.46-hi-.03)*1000,
                       top_mW=max(powers),inherited_U202_min_mV=min(signed),
                       inherited_U202_checks=len(signed),status="ENGINEERING HOLD")


def leads():
    for part,mpn,code,location,role in [
        ("R155",ISSUED,"","https://www.digikey.at/en/products/detail/stackpole-electronics-inc/RNCF0603TKY4K70/16500330","Issued. JLC Global quote only"),
        ("R155",FALLBACK,"C6195386","https://item.szlcsc.com/7140455.html","Alternate. W grade requires independent approval"),
        ("C407","FMR0H104ZF","C4360891","https://item.szlcsc.com/4931801.html","Issued. Verify duty and shipping before intake"),
        ("C407","PHV-5R4V474-R","C2620686","https://item.szlcsc.com/2712583.html","New mechanical and electrical design only"),
        ("store LDO","TPS70936DBVR","C92247","https://www.lcsc.com/product-detail/Low-Dropout-Regulators-LDO_TI_TPS70936DBVR_TPS70936DBVR_C92247.html","PHV experiment only"),
        ("U121","LM76002QRNPRQ1","C2868071","https://jlcpcb.com/partdetail/TexasInstruments-LM76002QRNPRQ1/C2868071","Replacement study only")]:
        yield dict(ref=part,mpn=mpn,catalog_lead=code,public_reference=location,reviewed="2026-12-20",
                   scope=role,confirmed_JLC_intake="",stock="",MOQ="",lot_A="",lot_B="",price="",status="HOLD")


def main(save):
    rows=list(feedback())
    require(len(rows)==8 and rows[0]["low_spare_mV"]>0 and rows[1]["low_spare_mV"]>rows[0]["low_spare_mV"]
            and rows[1]["high_spare_mV"]>rows[0]["high_spare_mV"] and rows[4]["low_spare_mV"]<0
            and rows[-1]["low_spare_mV"]<0,"lost control")
    write(M/"feedback-alternate-HOLD.csv",csvdata(rows),save)
    write(M/"catalog-leads-HOLD.csv",csvdata(list(leads())),save)
    print("PASS 128 U151 feedback corners, 112 prior U202 paths, 6 catalog leads. No allocations.")


if __name__=="__main__":
    main(sys.argv[1:]==["--write"])

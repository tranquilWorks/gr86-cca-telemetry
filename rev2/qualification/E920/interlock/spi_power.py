"""Incremental CAN2 switching charge while the SD interlock is active."""
from argparse import ArgumentParser
import csv
from hashlib import sha256
from itertools import product
import json
from math import dist,prod
from os import environ
from pathlib import Path
from shutil import copy2
import subprocess
from tempfile import TemporaryDirectory
from xml.etree.ElementTree import parse
from check import BASE, require, save
from veto import RMIN,R
from copper import cf
from clock_route import CREDIT,apply as compare_clock
from board_readback import native

E=BASE.parent
OLD=E/"controls/117"
CAN=E/"firmware-source/firmware/rev1/cca_telemetry/src/can2.cpp"
BOARD=Path("cad/GR86_Rev1.kicad_pcb")
PATHS={
    "SCK":  ("R1008","/ESP32/SCK_OUT","U201.20","U1001.10"),
    "MOSI": ("R1007","/ESP32/MOSI_OUT","U201.19","U1001.11"),
    "MISO": ("R1009","/Expansion_CAN/SDO_OUT","U1001.12","U201.21"),
    "CS_N": ("R1010","/ESP32/CS_OUT_N","U201.33","U1001.13"),
}


def baseline():
    # Only the series SPI paths, no fills or CURRENT assumptions, come
    # from the archived control. Use exactly the same K9 read operation.
    src=(E.parents[1]/"reviews/ASC-R2D-B3-E6-engineering/tools/extract.py").read_text()
    key="k.In2_Cu,k.B_Cu"
    require(src.count(key)==1,"baseline exporter")
    with TemporaryDirectory() as t:
        d=Path(t)
        (d/"evidence").mkdir()
        (d/"cad").mkdir()
        for ext in ("kicad_pro","kicad_pcb","kicad_dru"):
            copy2(OLD/"cad"/("GR86_Rev1."+ext),d/"cad")
        copy2(OLD/"checks/native.xml",d)
        (d/"extract.py").write_text(src.replace(key,"k.In2_Cu,k.In3_Cu,k.In4_Cu,k.B_Cu"))
        subprocess.run([environ["PY"],"-B","extract.py"],cwd=t,timeout=180,check=True)
        return json.loads((d/"evidence/board.json").read_text())


def stamp():
    digest=lambda path:sha256(path.read_bytes()).hexdigest()
    before=digest(OLD/BOARD)
    require(before=="f2f08690b45dc6c98c9b0c0ea7343e271a301d5869c8cb60dd1bdfffa0ce4af6",
            "117 continuity")
    xml=parse(E/"checks/native.xml")
    nets={n.get("name"):{v.get("ref")+"."+v.get("pin") for v in n.iter("node")}
          for n in xml.iter("net")}
    require("U1402.3" in nets["RUN_OK"] and "U1402.1" in nets["SENSOR_GOOD"] and
            "U1402.6" in nets["+3V3"] and "U809.4" in nets["CORE_RAILS_GOOD"],"supervision separated from PG")
    for label,(ref,extra,source,dest) in PATHS.items():
        comp=xml.find(".//comp[@ref='"+ref+"']")
        one,two=(ref+".2",ref+".1") if label=="MISO" else (ref+".1",ref+".2")
        tap={"R1003.2"} if label=="CS_N" else set()
        require(nets[extra]=={source,one} and nets["CAN2_"+label]=={dest,two}|tap and
                comp.findtext("value")=="56R /1%" and
                comp.findtext("footprint")=="RevB:E920_CRCW0402" and
                comp.findtext("./fields/field[@name='MPN']")=="CRCW040256R0FKED" and
                comp.findtext("./fields/field[@name='LCSC']")=="C482209",ref)
    code=CAN.read_text()
    transaction=code.split("void exchange(",1)[1].split("bus.endTransaction();",1)[0]
    require(code.count("SPISettings(")==1 and
            "SPISettings(4000000,MSBFIRST,SPI_MODE0)" in transaction and
            transaction.split("for (",1)[0].count("bus.transfer(")==2 and
            transaction.count("delayMicroseconds(1);")==3 and
            transaction.count("digitalWrite(board::can2Cs,")==2 and
            "GPIO_DRIVE_CAP_1" in code,"CAN2 transaction contract")
    return dict(board=digest(E/BOARD),old=before,driver=digest(CAN),
                estimator=digest(BASE/"copper.py"),protocol=digest(Path(__file__)))


def elements(d,nets):
    wires=[p for p in d["t"] if p["n"] in nets]
    pads=[p for p in d["p"] if p["n"] in nets]
    vias=[p for p in d["v"] if p["n"] in nets]
    require(wires and pads and vias,"SPI path")
    line=sum(dist(p["a"],p["b"])*cf(p["w"],p["l"]) for p in wires)
    plate=.00885419*4.4/.203*sum(p["size"][0]*p["size"][1] for p in pads)
    return line,plate,len(vias)


def capture(emit):
    tag=stamp()
    a,b=baseline(),native()
    rows=[]
    for name,(ref,extra,source,dest) in PATHS.items():
        p,t,v=elements(a,["CAN2_"+name])
        r,s,u=elements(b,["CAN2_"+name,extra])
        rows.append(dict(net=name,ref=ref,old_line_pF=p,old_pad_pF=t,old_vias=v,
                         new_line_pF=r,new_pad_pF=s,new_vias=u,**tag))
    emit("spi-routes",rows)


def derive(emit):
    tag=stamp()
    compare_clock(emit)
    with open(BASE/"spi-routes-HOLD.csv") as f:
        records=list(csv.DictReader(f))
    require([r["net"] for r in records]==list(PATHS) and
            all(all(r[k]==v for k,v in tag.items()) and r["ref"]==PATHS[r["net"]][0]
                for r in records),"SPI readback")
    # Reapply every term in standby.py and supervisor.py. In particular
    # keep both U805 inputs nonrail, R1405 grounded and C810 cold.
    v=3.46
    pull=v*1.e6/(22600*.9875)
    veto=v*1.e6/RMIN
    # ERA3V performance table discloses eight separate 0.1% tests.
    # Also combine them with the reference tolerance and TCR stress.
    shifts=[.001,.003125]+[.001]*8
    upper=prod(1+d for d in shifts)-1
    lower=1-prod(1-d for d in shifts)
    require(max(upper,lower)<.0125,"Panasonic stack")
    # Reconstruct the low MR witness independently at the pin, with
    # R1405 grounded, .020 V loss on the rail and .010 V ground error.
    def mr_floor(rail):
        return ((rail-.020)/4855.1-18.85e-6)/(1/4855.1+1/22317.5+1/173700)-.010
    require(mr_floor(3.)>2.297 and mr_floor(3.11605)>2.3895,"U1402 MR")
    fixed_without_ON=(pull+v*1.e6/(33200*.996875+10000*.99765-.20)+
                      1010.+179.+9.05+3.25+v*1.e6/173700.)
    rows=[]
    for (r810,tol),case,parasitic,f,sd,mr in product(
            ((6800,.033),(7150,.0125),(7500,.01),(7500,.0125),(7680,.0125),(7680,.025)),("coherent","boundary","uncorrelated","absolute","all_rises"),
            (1.,2.,5.),(4.02,8.),(10.05,20.10),(0.,2.10,2.297,2.3895)):
        fixed=fixed_without_ON+v*1.e6/(r810*(1-tol))
        caps=[]
        for d in records:
            p,t,z,r,s,u=(float(d[k]) for k in ("old_line_pF","old_pad_pF","old_vias",
                                             "new_line_pF","new_pad_pF","new_vias"))
            # No credit for shorter copper canceling extra pad charge.
            c=2*(max(0.,r-p)+max(0.,s-t))+max(0.,u-z)
            if case=="absolute":
                c=2*(r+s)+u
            elif case=="uncorrelated":
                c=2*(r+s)-p-t+max(0.,u-z)
            caps.append(c+parasitic)
        # NRZ data needs a fall before every subsequent rise. Allow
        # another positive edge per 16 clocks on each bus boundary.
        # Ignore CS dead time and keep a double-edge control as well.
        edge=.625 if case=="boundary" else .5625
        weight=(1.,)*4 if case=="all_rises" else (1.,edge,edge,1/16)
        i=v*f*sum(x*y for x,y in zip(caps,weight,strict=True))
        q=v*sum(caps)
        # During sustained transfers MR must be HIGH at U1402. Preserve
        # a separate MR-low control and require >=45 kOhm equivalent.
        active=fixed+i+1.e6*(v-mr)/45000.
        # Both U802 data paths at 6 pF, half of the cycles rising
        # per path. U806 clock path at 7.5 pF and one rise per cycle.
        no_credit=(6.+7.5)*sd*v+.55*pull
        bus=no_credit-CREDIT*sd*v
        clock=active+bus
        static=active+veto+pull
        transient=clock+veto
        rows.append(dict(model=case,R810_ohm=r810,tol_percent=tol*100,
            life_upper_percent=upper*100 if r810==7500 else "",
            life_lower_percent=lower*100 if r810==7500 else "",
            per_part_pF=parasitic,SPI_MHz=f,SD_MHz=sd,MR_min_V=mr,
            SCK_pF=caps[0],MOSI_pF=caps[1],MISO_pF=caps[2],CS_pF=caps[3],
            increment_uA=i,edge_pC=q,edge_35nF_mV=q/35.,edge_1uF_mV=q/1000.,
            launch_extra_pF=sum(caps),
            launch_headroom_pF=(232.456-232.4550072)*1.e6-470*1.56-sum(caps),
            earlier_route_no_credit_uA=no_credit,without_route_spare_uA=3000-active-no_credit,
            SD_active_uA=bus,run_spare_uA=3000-clock,static_veto_spare_uA=3000-static,
            veto_with_clock_spare_uA=3000-transient,overlap_4mA_spare_uA=4000-transient,
            extra_pF_per_part=min(3000-static,3000-clock)/(v*f*sum(weight))))
    emit("spi-demand",rows)
    selected=[r for r in rows if r["model"]=="coherent" and r["SPI_MHz"]<=4.02 and
              r["per_part_pF"]<=2. and r["R810_ohm"]==7500]
    normal=[r for r in selected if r["MR_min_V"]>=2.3895]
    minimum=lambda k,group:min(r[k] for r in group)
    require(minimum("run_spare_uA",normal)>20 and minimum("without_route_spare_uA",normal)<0 and minimum("static_veto_spare_uA",normal)>20 and
            minimum("launch_headroom_pF",rows)>0 and
            minimum("run_spare_uA",selected)<0 and minimum("veto_with_clock_spare_uA",selected)<0
            and minimum("overlap_4mA_spare_uA",selected)>0 and
            any(r["model"]=="coherent" and r["per_part_pF"]==2. and r["SPI_MHz"]==4.02 and
                r["MR_min_V"]>2.38 and r["R810_ohm"]==6800 and r["run_spare_uA"]<0
                for r in rows),"SPI pressure controls")
    trade=[]
    for nominal,tol in ((4700,.033),(4640,.0125),(4640,.025),(4530,.0125),(4530,.025),(4420,.0125),(4420,.025),(4320,.0125)):
        cost=v*1.e6/(nominal*(1-tol))-veto
        for pg in (2.297,2.3895):
            for rate in (10.05,20.10):
                tests=[x for x in selected if x["MR_min_V"]>=pg and x["SD_MHz"]==rate and
                            x["per_part_pF"]==2.]
                trade.append(dict(R811_ohm=nominal,fraction=tol,MR_min_V=pg,SD_MHz=rate,
                     SPI_MHz=4.02,increment_uA=cost,count=len(tests),
                     enabled_spare_uA=minimum("run_spare_uA",tests),
                     static_spare_uA=minimum("static_veto_spare_uA",tests)-cost,
                     forced_spare_uA=minimum("veto_with_clock_spare_uA",tests)-cost,
                     overlap_4mA_uA=minimum("overlap_4mA_spare_uA",tests)-cost))
    emit("veto-demand",trade)
    active=[x for x in trade if x["R811_ohm"]==R and x["MR_min_V"]>=2.3895]
    require(len(active)==4 and min(r["static_spare_uA"] for r in active if
         r["fraction"]==.0125)>20 and min(r["static_spare_uA"] for r in active)>0 and
         min(r["overlap_4mA_uA"] for r in trade)>0 and
         min(r["static_spare_uA"] for r in trade)<0,"R811 current controls")
    print("CAN2 active, static, recovery, forced overlap, extra 1 mA, parasitic",
          minimum("run_spare_uA",normal),minimum("static_veto_spare_uA",normal),
          minimum("run_spare_uA",[r for r in normal if r["SD_MHz"]<11]),
          minimum("veto_with_clock_spare_uA",selected),minimum("overlap_4mA_spare_uA",selected),
          minimum("extra_pF_per_part",normal))


if __name__=="__main__":
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    args=parser.parse_args()
    sink=lambda name,rows:save(name,rows,args.write)
    capture(sink)
    derive(sink)

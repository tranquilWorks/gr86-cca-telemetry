"""Retain the first zero-open board's endpoint failures and challenge the reroute."""
import argparse
from csv import DictReader
from hashlib import sha256
from pathlib import Path
from report import HERE,require,table
from limits import LINK_MAX

ORIGIN="301d53cb28bb234bb66b922fb9fb557712174ccd45ecb08b6769df8dbe9efde9"
ORIGINAL={"source":"c823094409e8577631cbcd701336087aa495390e6fc4edca801f19b4838f4f51",
         "return":"c303780e3bd50dd0b1370bd02f9500779b852d2a3350eea174b9674581f27a08"}


SECOND="60ee11d9138950bc2764391f1403b16a30d892803cf076d773d7fcab812d8ca2"
WING={'source': '8fda1df5361a9f6efcd49018af53d84128899bacacbab9c3f65eb2bf6945bf61', 'return': 'b42d1f980b71e138dea02c03a228f60ec5d8e997e6ffd55026b5d4dfa3705fd4'}


THIRD="2bdd49626b481022bbc64214a9462b51773cc6461023d256099b3c4bd6b89e56"
CUT={"source":"040d1c554b8969a3492e4c7c253a4202c70fe221c8d4cb481f9c105e6e0ee57d",
     "return":"94abe58f1f1a1e82b2f386e49019854be0152f1acd09dfb0de59993427a39f08"}


def compare(write):
    # Demand 717 mA from a single storage endpoint, then redistribute the
    # non-processor 230 mA independently to the largest positive and return
    # terms seen by the comparator reference. This deliberately challenges
    # routing harder than the actual high-impedance Kelvin load.
    board=sha256((HERE.parent/"cad/GR86_Rev1.kicad_pcb").read_bytes()).hexdigest()
    out=[]
    for name,identity in (("rejected",ORIGIN),("222",SECOND),("236",THIRD),("issued",board)):
        files={}
        archived={"236":CUT,"222":WING}.get(name,ORIGINAL)
        prefix="route"+(name if name in ("222","236") else "75")+"-"
        for side,expected in archived.items():
            old=HERE/"controls"/(prefix+side+"-HOLD.csv")
            require(sha256(old.read_bytes()).hexdigest()==expected,prefix+side)
            fp=old if name!="issued" else HERE/(side+"-mesh-HOLD.csv")
            with fp.open() as stream:
                files[side]=list(DictReader(stream))
        source=files["source"]
        trunk=max(float(r["mOhm"]) for r in source if r["net"]=="3V3_SOURCE" and
                     r["port1"]==r["port2"]=="R153.1")
        for pin,ground in (("C801.1","C801.2"),("R814.1","R815.2")):
            positive={x["port2"]:float(x["mOhm"]) for x in source
                      if x["net"]=="+3V3" and x["port1"]==pin}
            negative={x["port2"]:float(x["mOhm"]) for x in files["return"]
                      if float(x["mesh_mm"])==(.12 if name=="rejected" else .10) and x["port1"]==ground}
            for pg in (("U151.15","U151.16") if name=="rejected" else ("U151.3","U151.4","U151.17")):
                if pin=="C801.1":
                    pos=.717*positive[pin]
                    neg=.717*(negative[ground]-negative[pg])
                else:
                    pos=sum(current*positive[port] for current,port in
                       ((.240,"U201.2"),(.244,"U801.1"),(.003,"U804.8")))+.230*max(positive.values())
                    dest=("U201.1","U202.2","U801.2","R815.2","U804.4","U803.2","U805.2",
                          "C801.2","C201.2","C204.2")
                    neg=sum(current*negative[port] for current,port in
                       ((.240,"U201.1"),(.244,"J801.6"),(.003,"U804.4")))
                    neg+=.230*max(negative[p] for p in dest)-.717*negative[pg]
                remaining=3250.-5.-3116.05-.717*(LINK_MAX*1e3+1.1*trunk)
                spare=remaining-1.1*(pos+max(0.,neg))
                out.append(dict(board=name,pcb_sha256=identity,pin=pin,return_to=pg,
                        source_mOhm=trunk,upper_link_mOhm=LINK_MAX*1e3,branch_mV=1.1*pos,
                        return_mV=1.1*neg,remaining_mV=remaining,terminal_spare_mV=spare))
    table("reroute",out,write)
    for pin,expected in (("C801.1",-1.98061831),("R814.1",-1.89735533)):
        a,b=(min(r["terminal_spare_mV"] for r in out if r["board"]==version and r["pin"]==pin)
             for version in ("rejected","issued"))
        adverse=min(r["terminal_spare_mV"] for r in out if r["board"]=="222" and r["pin"]==pin)
        cut=min(r["terminal_spare_mV"] for r in out if r["board"]=="236" and r["pin"]==pin)
        print(pin,"first routed vs 222 vs 236 vs issued reserve, mV",a,adverse,cut,b)
        require(cut<0.,"lost 236 severed bridge challenge")
        require(abs(adverse-(-1.41501281 if pin=="C801.1" else -.236342143))<1e-6,"lost 222 distribution miss")
        require(abs(a-expected)<1.e-6,"lost first zero-open failure "+pin)
        require(b>0,"issued board still misses "+pin)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write",action="store_true")
    compare(p.parse_args().write)

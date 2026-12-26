"""Price and fit sensitivity for two existing 1 kΩ positions only."""
from csv import DictReader
from decimal import Decimal
from hashlib import sha256
from itertools import product
import json
from math import cos, radians, sin
from pathlib import Path
import sys
from xml.etree import ElementTree

E = Path(__file__).resolve().parents[2]
F = E/"factory"
sys.path.insert(0,str(F))

# Existing lead reference, exact ordering code, initial ppm and ppm/K.
GRADES = {
    "RNCF": ("R203","RNCF0603TKW1K00","C2601959",100,2),
    "PTFR": ("R163","PTFR0603Q1K00N9","C23067434",200,10),
    "TNPW": ("R914","TNPW06031K00BEEA","C844891",1000,25),
    "CRCW": ("R154","CRCW06031K00FKEA","C844920",10000,100),
}


def index(path, field):
    with path.open() as f:
        rows = list(DictReader(f))
    by = {r[field]:r for r in rows}
    assert len(rows)==len(by) and all(r["status"]=="HOLD" for r in rows)
    return by


def pins():
    assert sha256((E/"cad/GR86_Rev1.kicad_pcb").read_bytes()).hexdigest()=="5c426d5f8c85fff5d4ab8ab5b727fef362f31f945de74b2f69ad2d18c52bb7c0"
    xml = ElementTree.parse(E/"checks/native.xml")
    nets = {n.get("name").split("/")[-1]:{p.get("ref")+"."+p.get("pin") for p in n}
            for n in xml.findall(".//net")}
    assert nets["DUMP_RELEASE"]=={"R1407.1","U1403.4"}
    assert nets["SENSOR_INVERT"]=={"Q1401.1","R1407.2"}
    assert nets["SUP_RESET_RAW"]=={"R203.1","U202.6","U406.3","U802.1"}
    assert nets["ESP_EN"]=={"C203.1","J201.2","J202.1","R201.2","R203.2","TP201.1","U201.3"}
    parts = json.loads((E/"parts.json").read_text())
    for ref in ("R203","R1407"):
        assert parts[ref]["Footprint"]=="RevB:R_0603_1608Metric"
        assert parts[ref]["MPN"]==GRADES["RNCF"][1]
    return parts


def screen():
    """Re-use the inscribed rectangles independently checked on each actual pad."""
    with (E/"checks/contact-HOLD.csv").open() as f:
        contacts = {(r["ref"],r["pin"]):r for r in DictReader(f)}
    angle = radians(2)
    rows = []
    for ref,grade,pin in product(("R203","R1407"),GRADES,("1","2")):
        example,mpn,code,initial,ppm = GRADES[grade]
        donor,site = contacts[example,pin],contacts[ref,pin]
        assert donor["MPN"]==mpn and site["MPN"]==GRADES["RNCF"][1]
        lo,hi,width,t = (float(donor[k]) for k in ("Lmin","Lmax","Wmin","wrap_min"))
        assert width>=.1 and t>=.075
        gap,length,height,inset = (float(site[k]) for k in ("gap","length","height","inset"))
        assert (gap,length)==(.85,.80)
        left,right = gap/2+inset,gap/2+length-inset
        dx = hi/2*(1-cos(angle))+.05*sin(angle)
        dy = hi/2*sin(angle)
        x = min(lo/2-left-.075,right-hi/2+t-.075,(right-left-.075)/2)-dx
        y = height/2-.05-dy
        if grade=="RNCF":
            assert abs(min(x,y)-float(site["combined_limit"]))<1e-6
        # Debit a further micron for finite precision of the CSV and offsets.
        limit = min(x,y)-.001
        assert limit>.100
        if grade=="PTFR":
            assert float(donor["margin_125um"])<0 and float(donor["margin_175um"])<0
        allowed = 5000 if ref=="R203" else 33000
        # Initial and temperature terms compounded, identically to both signs
        # using the larger positive cross-term. Installed bounds are absolute.
        exposure = initial+ppm*125*(1+initial/1e6)
        residual = allowed-exposure
        if ref=="R203":
            assert (residual<0)==(grade=="CRCW")
        rows.append(dict(ref=ref,pin=pin,option=grade,mpn=mpn,example=example,code=code,
                        allowance_ppm=allowed,initial_ppm=initial,ppm_K=ppm,
                        initial_plus125K_ppm=exposure,spare_for_other_ppm=residual,
                        length_min_mm=lo,length_max_mm=hi,wrap_min_mm=t,
                        pad_axial_mm=x,pad_transverse_mm=y,guarded_limit_mm=limit,
                        margin_100um_mm=limit-.100,margin_125um_mm=limit-.125,
                        margin_175um_mm=limit-.175,status="HOLD"))
    return rows


def costs():
    """Treat A and B as autonomous 25-board lots. Pooled pricing remains hypothetical."""
    from catalogue import tiers
    parts = pins()
    lots = index(F/"lots-HOLD.csv","mpn")
    public = index(F/"public-20261226-HOLD.csv","code")
    intake = index(F/"intake-20261226-HOLD.csv","mpn")
    precision = index(F/"precision-HOLD.csv","mpn")
    units = {}
    for grade,(example,mpn,code,initial,tcr) in GRADES.items():
        issue,part,quote = lots[mpn],intake[mpn],public[code]
        locations = {ref for ref,r in parts.items() if r.get("MPN")==mpn}
        assert locations==set(part["refs"].split())==set(issue["refs"].split()) and example in locations
        assert issue["catalog_lead"]==part["CAD_code"]==code and quote["listed_mpn"]==mpn
        assert quote["package"]=="0603" and issue["assembly"]=="FACTORY_SMT"
        assert not part["confirmed_intake"] and not part["reserved"]
        assert not any(issue[k] for k in ("historical_moq","historical_setup_floor","historical_loss_each"))
        if grade!="CRCW":
            assert Decimal(precision[mpn]["tolerance_pct"])*10000==initial
            assert Decimal(precision[mpn]["TCR_ppm_K"])==tcr
        units[grade] = len(locations)
    assert units=={"RNCF":7,"PTFR":1,"TNPW":4,"CRCW":17}
    assert public["C2601959"]["canPresaleNumber"]=="0"
    rows = []
    # Require both codes in the same four-SKU basket for each variant.
    # This avoids omitting the original destination quantity at a tier break.
    for reset,gate in product(GRADES,GRADES):
        count = dict(units)
        count["RNCF"] -= 2
        count[reset] += 1
        count[gate] += 1
        assert sum(count.values())==29 and count["RNCF"]>=5
        total = [Decimal(0)]*4
        trial = {}
        for grade,qty in count.items():
            _,mpn,code,_,_ = GRADES[grade]
            r = public[code]
            net = qty*25
            need = max(net+int(r["lossNumber"]),int(r["leastPatchNumber"]))
            minimum = int(r["preMinPurchaseNum"])
            demand = [net,2*net,max(need,minimum),max(2*need,minimum)]
            price = tiers(r)
            extended = [n*price(n) for n in demand]
            if reset==gate=="RNCF":
                issued = intake[mpn]
                assert demand==[int(issued[k]) for k in ("net_each","net_annual","per_setup_trial","pool_trial")]
                assert extended==[Decimal(issued[k]) for k in ("USD_at_net","USD_at_annual_net","USD_at_trial","USD_at_pool")]
            trial.update(zip((grade+"_"+k for k in ("net25","trial25","trial_pool","net25_USD")),
                             (net,*demand[2:],extended[0]),strict=True))
            total = [a+b for a,b in zip(total,extended,strict=True)]
        if not rows:
            assert reset==gate=="RNCF" and total[0]==Decimal("453.815")
            base = total
        diff = [x-y for x,y in zip(base,total,strict=True)]
        fields = ["net25","net50","trial25","trial_pool"]
        rows.append(dict(R203=reset,R1407=gate,
                         R203_I02="initial alone too wide" if reset=="CRCW" else "require installed verification",
                         **trial,**{k+"_USD":t for k,t in zip(fields,total)},
                         **{k+"_delta_USD":d for k,d in zip(fields,diff)},
                         two_separate_net_delta_USD=2*diff[0],two_separate_trial_delta_USD=2*diff[2],
                         status="HOLD"))
    return rows


def reject_substitutions():
    """Check the real station against six unapproved part records in memory."""
    from importlib.util import module_from_spec, spec_from_file_location
    from unittest.mock import Mock, patch
    spec = spec_from_file_location("issued_product", E/"operator/product.py")
    station = module_from_spec(spec)
    spec.loader.exec_module(station)
    assert len(station.design()[0])==498
    issued = json.loads(station.PARTS.read_bytes())
    for ref,candidate in product(("R203","R1407"),("PTFR","TNPW","CRCW")):
        trial = dict(issued)
        trial[ref] = dict(issued[ref],MPN=GRADES[candidate][1],LCSC=GRADES[candidate][2])
        data = Mock()
        data.read_bytes.return_value = json.dumps(trial).encode()
        with patch.object(station,"PARTS",data):
            try:
                station.design()
            except ValueError as exc:
                assert str(exc)=="wrong power or GNSS design",exc
            else:
                raise AssertionError((ref,candidate,"unapproved substitution"))

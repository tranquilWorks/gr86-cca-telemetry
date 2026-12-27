"""Exercise two-build sourcing constraints. No network, price assumptions or automatic release."""
from collections import Counter
from calendar import monthrange
from datetime import date,timedelta,datetime,timezone
from decimal import Decimal
from hashlib import sha256
import csv
from pathlib import Path
import re
import sys
import unicodedata

from ledger import F,read,save

ROUTES={"JLC_INVENTORY","JLC_PREORDER","JLC_GLOBAL"}
# These are possible exact search keys for JLC's own Global intake. A
# distributor listing establishes no JLC acceptance, price or reservation.
KEYS={
    "TLV4041R5DBVR":("296-TLV4041R5DBVRCT-ND","https://www.digikey.com/en/products/detail/texas-instruments/TLV4041R5DBVR/13174019"),
    "TNPW06037K68BEEA":("541-3710-1-ND","https://www.digikey.com/en/products/detail/vishay-dale/TNPW06037K68BEEA/7355070"),
    "TNPW060368K1BEEA":("541-3702-1-ND","https://www.digikey.com/en/products/detail/vishay-dale/TNPW060368K1BEEA/7355062"),
    "TNPW060319K6BEEA":("541-3601-1-ND","https://www.digikey.com/en/products/detail/vishay-dale/TNPW060319K6BEEA/7354961"),
    "RT0603BRD07470KL":("YAG4560CT-ND","https://www.digikey.com/en/products/detail/yageo/RT0603BRD07470KL/5927958"),
    "TNPW0603110KBEEA":("65AK0192 / 541-1989-1-ND","https://www.newark.com/vishay/tnpw0603110kbeea/res-110k-0-1-0-125w-0603-thin/dp/65AK0192"),
    "TNPW060333K2BEEA":("541-2018-1-ND","https://www.digikey.com/en/products/detail/vishay-dale/TNPW060333K2BEEA/4869152"),
    "CRCW08053R30FKEAHP":("541-3.30TCT-ND","https://www.digikey.com/en/products/detail/vishay-dale/CRCW08053R30FKEAHP/2226691"),
    "74AUP1G97GW,125":("1727-6844-1-ND","https://www.digikey.com/en/products/detail/nexperia-usa-inc/74AUP1G97GW-125/1300771"),
    "RT0603BRD0747KL":("YAG1667CT-ND",
        "https://www.digikey.com/en/products/detail/yageo/RT0603BRD0747KL/1072543"),
    "CRCW120620R0FKEAHP":("541-20.0UCT-ND",
        "https://www.digikey.com/en/products/detail/vishay-dale/CRCW120620R0FKEAHP/2227566"),
    "CRCW0603220RFKEAHP":("541-220SCT-ND",
        "https://www.digikey.com/en/products/detail/vishay-dale/CRCW0603220RFKEAHP/2226103"),
    "TNPW06034K42BEEA":("541-3686-1-ND",
        "https://www.digikey.com/en/products/detail/vishay-dale/TNPW06034K42BEEA/1606840"),
    "TNPW0603619RBEEA":("541-TNPW0603619RBEEACT-ND",
        "https://www.digikey.com/en/products/detail/vishay-dale/TNPW0603619RBEEA/1606743"),
    "TNPW06032K32BEEA":("TNP2.32KAACT-ND",
        "https://www.digikey.com/en/products/detail/vishay-dale/TNPW06032K32BEEA/1606806"),
    "TNPW06031K13BEEA":("541-3604-1-ND",
        "https://www.digikey.com/en/products/detail/vishay-dale/TNPW06031K13BEEA/1606772"),
    "TNPW060353K6BEEA":("541-TNPW060353K6BEEACT-ND",
        "https://www.digikey.com/en/products/detail/vishay-dale/TNPW060353K6BEEA/1606964"),
    "TNPW060312K0BEEA":("TNP12.0KAACT-ND",
        "https://www.digikey.com/en/products/detail/vishay-dale/TNPW060312K0BEEA/1606889"),
    "TNPW0603180KBEEA":("541-3596-1-ND",
        "https://www.digikey.com/en/products/detail/vishay-dale/TNPW0603180KBEEA/7354956"),
    "TNPW060390K9BEEA":("541-3197-1-ND",
        "https://www.digikey.com/en/products/detail/vishay-dale/TNPW060390K9BEEA/1606990"),
    "RNCF0603TKW4K99":("738-RNCF0603TKW4K99CT-ND",
        "https://www.digikey.com/en/products/detail/stackpole-electronics-inc/RNCF0603TKW4K99/12806811"),
    "RT0603WRB0714R3L":("Yageo RT0603WRB0714R3L. Require WRB, 14.3 ohm 0.05% 10 ppm/K and mounted drift.",
        "https://jlcpcb.com/partdetail/C3946734"),
    "RU73X2A20KLTDF":("TE RU73X2A20KLTDF. Require 2 ppm/K, 0.01%, 2A and TDF.",
        "https://jlcpcb.com/partdetail/C4047073"),
    "RNCF0603TKW499R":("Stackpole RNCF0603TKW499R. Require 499 ohm 2 ppm/K 0.01%, no substitution with 499k.",
        "https://jlcpcb.com/partdetail/C2601957"),
    "RNCF0805TKW16K0":("Stackpole RNCF0805TKW16K0. Require 16k 2 ppm/K and 0.01%.",
        "https://jlcpcb.com/partdetail/C7293491"),
    "GCM1885C2A270FA16D":("490-16411-1-ND",
        "https://www.digikey.com/en/products/detail/murata-electronics/GCM1885C2A270FA16D/7363393"),
    "GCM1885C2A151FA16D":("GCM1885C2A151FA16D",
        "https://www.digikey.com/en/products/detail/murata-electronics/GCM1885C2A151FA16D/7363159"),
    "GCM1885C2A330FA16J":("490-GCM1885C2A330FA16JCT-ND",
        "https://www.digikey.com/en/products/detail/murata-electronics/GCM1885C2A330FA16J/19560705"),
    "C1210C224J3GACAUTO":("399-20348-1-ND",
        "https://www.digikey.com/en/products/detail/kemet/C1210C224J3GACAUTO/9925790"),
    "74AUP1G17GW,125":("1727-3188-1-ND",
        "https://www.digikey.com/en/products/detail/nexperia-usa-inc/74AUP1G17GW-125/1022837"),
    "DMG2302UKQ-7":("Mouser 621-DMG2302UKQ-7",
        "https://www.mouser.com/en/ProductDetail/Diodes-Incorporated/DMG2302UKQ-7?qs=qSfuJ%252Bfl%2Fd4nL5iHhLXGjg%3D%3D"),
    "GCM31C5C1H823FA16L":("Mouser 81-GCM31C5C1H823FA6L",
        "https://br.mouser.com/ProductDetail/Murata-Electronics/GCM31C5C1H823FA16L?qs=d0WKAl%252BL4KaTvLozJJBNFQ%3D%3D"),
    "TPS389025QDSERQ1":("Mouser 595-TPS389025QDSERQ1",
        "https://www.mouser.com/en/ProductDetail/Texas-Instruments/TPS389025QDSERQ1?qs=AQlKX63v8RsE6nuOIAD3xQ%3D%3D"),
    "74AUP2G17GW,125":("Mouser 771-AUP2G17GW125",
        "https://www.mouser.com/es/ProductDetail/Nexperia/74AUP2G17GW125?qs=P62ublwmbi9ZjemB0O1EMA%3D%3D"),
    "74AUP1G06GW,125":("1727-3178-1-ND",
        "https://www.digikey.com/en/products/detail/nexperia-usa-inc/74AUP1G06GW-125/1022827"),
    "TNPW060322K6BEEA":("541-TNPW060322K6BEEACT-ND",
        "https://www.digikey.com/en/products/detail/vishay-dale/TNPW060322K6BEEA/1606919"),
    "74AUP1G175GW,125":("1727-6027-1-ND",
        "https://www.digikey.com/en/products/detail/nexperia-usa-inc/74AUP1G175GW-125/2753863"),
    "74AUP1G14GW,125":("1727-3186-1-ND",
        "https://www.digikey.com/en/products/detail/nexperia-usa-inc/74AUP1G14GW-125/1022835"),
    "CRCW060347R0FKEA":("541-47.0HCT-ND",
        "https://www.digikey.com/en/products/detail/vishay-dale/CRCW060347R0FKEA/1179657"),
    "TS3USB221AQRSERQ1":("Mouser 595-S3USB221AQRSERQ1",
        "https://www.mouser.com/en/ProductDetail/Texas-Instruments/TS3USB221AQRSERQ1?qs=0zjllh%252Bnl7aR1p0hCAkrQg%3D%3D"),
    "TNPW06031K05BEEA":("541-TNPW06031K05BEEACT-ND",
        "https://www.digikey.com/en/products/detail/vishay-dale/TNPW06031K05BEEA/1606769"),
    "CRCW0603150RFKEAHP":("541-150SCT-ND / 541-150SDKR-ND",
        "https://www.digikey.com/en/products/detail/vishay-dale/CRCW0603150RFKEAHP/2226085"),
    "GCM1885C2A471FA16D":("GCM1885C2A471FA16D",
        "https://www.digikey.com/en/products/detail/murata-electronics/GCM1885C2A471FA16D/11618802"),
    "HVCB0603FDD20M0":("HVCB0603FDD20M0CT-ND / HVCB0603FDD20M0DKR-ND",
        "https://www.digikey.com/en/products/detail/stackpole-electronics-inc/HVCB0603FDD20M0/2619792"),
    "TNPW0603100KBEEA":("TNP100KAACT-ND / TNP100KAADKR-ND",
        "https://www.digikey.com/en/products/detail/vishay-dale/TNPW0603100KBEEA/1857055"),
    "CRCW060310K0FKEA":("541-10.0KHCT-ND / 541-10.0KHDKR-ND",
        "https://www.digikey.com/en/products/detail/vishay-dale/CRCW060310K0FKEA/1179924"),
    "PLTU0805U1003LST5":("Mouser 71-PLTU0805U1003LST5. Confirm accepted split reel and application. Do not use unavailable DigiKey 541-3076-1-ND.",
        "https://www.vishay.com/docs/60131/pltu.pdf"),
    "RN73H1JTTD3322A05":("KOA RN73H1JTTD3322A05",
        "https://www.mouser.co.uk/en/ProductDetail/KOA-Speer/RN73H1JTTD3322A05?qs=sGAEpiMZZMtlubZbdhIBIK0%2FU7HatbkZrv2RJRgbf7M%3D"),
    "RNCF0603TKW10K0":("RNCF0603TKW10K0CT-ND / RNCF0603TKW10K0DKR-ND",
        "https://www.digikey.com/en/products/detail/stackpole-electronics-inc/RNCF0603TKW10K0/10290270"),
    "TNPW06034K53BEEA":("Vishay TNPW06034K53BEEA. Verify ±0.1% 25 ppm/K, 125mW planning limit and installed drift.",
        "https://www.digikey.com/en/products/detail/vishay-dale/TNPW06034K53BEEA/1606841"),
    "RN73H1JTTD4072A05":("KOA Speer RN73H1JTTD4072A05. Require TCR and drift over full service including cold. Verify authorized 1J TD tape. Reject A10 and RN73R.",
        "https://www.koaspeer.com/pdfs/RN73H.pdf"),
    "GCM1885C2A160FA16D":("Murata GCM1885C2A160FA16D",
        "https://www.newark.com/murata/gcm1885c2a160fa16d/cap-mlcc-16pf-c0g-np0-100v-0603/dp/51AM7774"),
    "TMUX1511PWR":("296-53442-1-ND / 296-53442-6-ND",
        "https://www.digikey.com/en/products/detail/texas-instruments/tmux1511pwr/9954222"),
    "TLV9022QDRQ1":("296-TLV9022QDRQ1CT-ND / 296-TLV9022QDRQ1DKR-ND",
        "https://www.digikey.com/en/products/detail/texas-instruments/TLV9022QDRQ1/13687808"),
    "SN74LVC2G17DBVR":("296-SN74LVC2G17DBVRCT-ND / 296-SN74LVC2G17DBVRDKR-ND",
        "https://www.digikey.com/en/products/detail/texas-instruments/SN74LVC2G17DBVR/479734"),
    "74LVC1G175GV,125":("1727-6068-1-ND / 1727-6068-6-ND",
        "https://www.digikey.com/en/products/detail/nexperia-usa-inc/74LVC1G175GV-125/1231442"),
    "BAV170,215":("1727-4830-1-ND / 1727-4830-6-ND",
        "https://www.digikey.com/en/products/detail/nexperia-usa-inc/BAV170-215/2531316"),
    "CRCW06032K00FKEA":("541-2.00KHCT-ND / 541-2.00KHDKR-ND",
        "https://www.digikey.com/en/products/detail/vishay-dale/CRCW06032K00FKEA/1179841"),
    "WSL1206R0390FEA":("Mouser 71-WSL1206R0390FEA",
        "https://www.mouser.co.uk/en/ProductDetail/Vishay-Dale/WSL1206R0390FEA?qs=f1l5vAGoKguA%2FYkCRt7OYQ%3D%3D"),
    "WSLP0603R0470FEA":("541-WSLP0603R0470FEACT-ND / 541-WSLP0603R0470FEADKR-ND",
                        "https://www.digikey.co.uk/en/products/detail/vishay-dale/WSLP0603R0470FEA/9758295"),
    "7443551221":("732-2183-1-ND / 732-2183-6-ND",
                   "https://www.digikey.co.uk/en/products/detail/w%C3%BCrth-elektronik/7443551221/2175599"),
    "BZT52H-A24-QX":("1727-BZT52H-A24-QXCT-ND / 1727-BZT52H-A24-QXDKR-ND",
                      "https://www.digikey.dk/en/products/detail/nexperia-usa-inc/BZT52H-A24-QX/17295473"),
    "RT0603BRD0736K5L":("YAG1644CT-ND",
                        "https://www.digikey.com/en/products/detail/yageo/RT0603BRD0736K5L/1072484"),
    "RN73C2A6K34BTDF":("RN73C2A6K34BTDF",
                        "https://www.newark.com/holsworthy-te-connectivity/rn73c2a6k34btdf/res-6k34-0-1-0-1w-0805-thin-film/dp/99W9286"),
}


def quantity(s):
    if type(s) is not str or not re.fullmatch('0|[1-9][0-9]{0,11}',s):
        raise ValueError("unsigned integral quantity required")
    return int(s)


def round_pack(net,loss,floor,minimum,pack):
    if pack<=0:
        raise ValueError("missing pack multiple")
    used=max(net+loss,floor)
    return ((max(used,minimum)+pack-1)//pack)*pack


def key(value):
    # Identifiers are compared conservatively, while the manufacturer
    # number and supplier mapping must match their exact spelling.
    clean=unicodedata.normalize("NFKC",value).casefold()
    if any(unicodedata.category(c).startswith("C") for c in clean):
        raise ValueError("hidden characters in allocation")
    token=''.join(c for c in clean if c.isalnum())
    if not token:
        raise ValueError("allocation missing")
    return token


def allocation_key(value):
    # Normalize decimal scripts and zero padding. Non-Latin lookalikes
    # cannot be identified by punctuation stripping or case folding.
    token=key(value)
    token=''.join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in token)
    if not token.isascii():
        raise ValueError("ambiguous identifier characters")
    return re.sub("[0-9]+",lambda m:m.group().lstrip("0") or "0",token)


def trace_value(value):
    """A nonempty planning placeholder is not an identifier or a package."""
    if type(value) is not str or key(value) in {
            "unknown","tbd","tbc","pending","none","na","null","unconfirmed",
            "unverified","unavailable","unallocated","notassigned","notavailable",
            "tobeconfirmed","tobedetermined","awaitingconfirmation","placeholder"}:
        raise ValueError("placeholder in supply record")
    return value


def allocation_signatures(value):
    # Before folding separators, drop leading zeros on *each* decimal
    # field as well. e.g. BATCH-14-003 and batch 14.3 previously mapped
    # to batch14003 and batch143 and could consume a balance twice.
    compact=allocation_key(value)
    fields=re.sub(r"\d+",lambda m:str(int(m.group())),unicodedata.normalize("NFKC",value))
    return {compact,allocation_key(fields)}


def need(ok,msg):
    if not ok:raise ValueError(msg)


def blank(lot):
    mpn=lot["mpn"]
    return dict(mpn=mpn,manufacturer=lot["maker"],candidate_code=lot["catalog_lead"],
        route="",verified_date="",expiry="",intake_id="",assembly_approval="",lifecycle="",
        sku="",package="",stock="",orderable="",moq="",pack="",storage_loss="",
        mode="",evidence_sha256="",**{k+"_"+suffix:"" for suffix in ("A","B")for k in
        ("build_date","purchase_date","loss","setup_min","date_code","lot","usable_through","allocation",
         "quantity","landed_USD")})


def month_six(first):
    """Earliest month-six setup, clipping a missing day to the end of its month."""
    year,month=divmod(first.year*12+first.month-1+6,12)
    return date(year,month+1,min(first.day,monthrange(year,month+1)[1]))


def evaluate(lots,received,today):
    """Check an optional single priced scenario for engineering review.

    Pooling reserves two independent setups and storage allowance in a
    single purchase. Separately priced builds each cover their own MOQ and
    quantity pack. Splitting one balance never creates new inventory.
    """
    expected={l["mpn"]:l for l in lots}
    need(len(expected)==len(lots)==len(received),"missing or additional line")
    mapping={allocation_key(x["catalog_lead"]):x["mpn"]for x in lots if x["catalog_lead"]}
    need(len(mapping)==sum(bool(x["catalog_lead"])for x in lots),"conflicting candidate mappings")
    used=set()
    catalog=set()
    totals=Counter()
    dates={}
    for src in received:
        mpn=src["mpn"]
        need(mpn in expected,"unapproved or duplicate MPN")
        lot=expected.pop(mpn)
        need(set(src)==blank(lot).keys(),"quote schema")
        for field in ("intake_id","package","sku","date_code_A","date_code_B",
                      "lot_A","lot_B","allocation_A","allocation_B"):
            trace_value(src[field])
        need(src["manufacturer"]==lot["maker"] and src["candidate_code"]==lot["catalog_lead"],"wrong maker or mapping")
        need(src["route"] in ROUTES and (lot["catalog_lead"] or src["route"]=="JLC_GLOBAL"),"unsupported intake")
        need(src["mode"] in ("SEPARATE","POOLED"),"select one scenario")
        need(src["assembly_approval"]=="CONFIRMED" and
             src["lifecycle"]=="IN_PRODUCTION" and all(key(src[k]) for k in ("intake_id","sku","package")),
             "missing acceptance, lifecycle or exact SKU")
        # Inventory and preorder use the exact JLC library C number.
        # For Global this field records the actual accepted supply SKU.
        # The quote, intake reference and C number are separate evidence.
        if src["route"]!="JLC_GLOBAL":
            need(re.fullmatch(r"C[1-9][0-9]+",src["sku"]) and src["sku"]==lot["catalog_lead"],
                 "wrong JLC library SKU")
        tokens=allocation_signatures(src["sku"])
        need(all(mapping.get(t,mpn)==mpn for t in tokens),"SKU shadows a different candidate code")
        need(catalog.isdisjoint(tokens),"one SKU mapped to multiple MPNs")
        catalog.update(tokens)
        need(re.fullmatch("[a-f0-9]{64}",src["evidence_sha256"]) and int(src["evidence_sha256"],16),"missing receipt digest")
        need(date.fromisoformat(src["verified_date"])<=today<=date.fromisoformat(src["expiry"]),"quote age")
        stock,orderable,minimum,pack,storage=(quantity(src[k]) for k in ("stock","orderable","moq","pack","storage_loss"))
        need(orderable<=stock and pack>0,"unavailable balance or pack")
        committed=[]
        purchased={}
        for tag in ("A","B"):
            row={k[:-2]:v for k,v in src.items() if k.endswith("_"+tag)}
            build=date.fromisoformat(row["build_date"])
            need(dates.setdefault(tag,build)==build and today<=build<=date.fromisoformat(row["usable_through"]),
                 "missing shelf life at intended build")
            purchased[tag]=date.fromisoformat(row["purchase_date"])
            need(today<=purchased[tag]<=min(build,date.fromisoformat(src["expiry"])),
                 "purchase outside quote or after build")
            need(key(row["date_code"]) and key(row["lot"]),"missing lot trace")
            refs=allocation_signatures(row["allocation"])
            need(used.isdisjoint(refs),"duplicate allocation")
            used.update(refs)
            qty,loss,setup=(quantity(row[k])for k in ("quantity","loss","setup_min"))
            actual=round_pack(int(lot[tag+"_net"]),loss,setup,0,1)
            # The B allocation itself carries the month-six allowance.
            # Excess allocated to the first build is not a second reservation.
            required=actual+(storage if tag=="B" else 0)
            if src["mode"]=="SEPARATE":
                required=round_pack(actual,storage if tag=="B" else 0,0,minimum,pack)
                need(qty%pack==0,"unpacked buy")
            need(qty>=required,"insufficient allocation")
            committed.append((qty,actual))
            amount=row["landed_USD"]
            need(re.fullmatch(r"(?:0|[1-9]\d{0,11})(?:\.\d{1,6})?",amount,re.ASCII) and Decimal(amount)>0,"unpriced lot")
            totals[tag]+=Decimal(amount)
        need(dates["B"]>dates["A"],"reversed builds")
        need(dates["B"]>=month_six(dates["A"]),"second setup before month six")
        total=sum(q for q,_ in committed)
        if src["mode"]=="POOLED":
            need(purchased["A"]==purchased["B"],"pool purchase date mismatch")
            required=round_pack(sum(a for _,a in committed),storage,0,minimum,pack)
            need(total>=required and total%pack==0,"pool floor or pack")
        need(total<=orderable,"overcommitted balance")
    need(not expected,"incomplete scenario")
    return totals


def challenge(lots):
    # Synthetic fields never enter the issued tables. Independent of the
    # workstation wall clock and all real supplier identities.
    today=date(2026,12,21)
    def s(days):
        return (today+timedelta(days=days)).isoformat()
    # Exercise the unmapped single-site Global case first and then
    # require the mapped inductor to pass only its own library SKU.
    assert lots[0]["mpn"]=="7443551221" and lots[0]["catalog_lead"]=="C1331247"
    lots=sorted(lots,key=lambda r:r["mpn"]!="PLTU0805U1003LST5")
    trials=[]
    for i,lot in enumerate(lots):
        item=blank(lot)
        item.update(route="JLC_GLOBAL",verified_date=s(0),expiry=s(1),intake_id=f"mock{i}",assembly_approval="CONFIRMED",
            lifecycle="IN_PRODUCTION",sku=f"mock{i}",package="mock reel",stock="10000",orderable="9000",
            moq="13",pack="10",storage_loss="1",mode="POOLED",evidence_sha256=sha256(b"host test").hexdigest())
        for tag,days in (("A",7),("B",190)):
            item.update({"build_date_"+tag:s(days),"purchase_date_"+tag:s(1),"loss_"+tag:"2","setup_min_"+tag:"3",
                "date_code_"+tag:"mock","lot_"+tag:"mock","usable_through_"+tag:s(days),
                "allocation_"+tag:f"AL-{i}-{tag}","quantity_"+tag:"1500","landed_USD_"+tag:"1.25"})
        trials.append(item)
    for mode in ("POOLED","SEPARATE"):
        totals=evaluate(lots,[dict(t,mode=mode)for t in trials],today)
        assert totals["A"]==totals["B"]==len(lots)*Decimal("1.25")
    assert trials[0]["mpn"]=="PLTU0805U1003LST5" and trials[0]["candidate_code"]==""
    assert round_pack(25,16,20,1,10)==50
    assert round_pack(25,0,1,26,1)==26 and round_pack(50,0,1,26,1)==50
    assert round_pack(25,0,65,26,10)==70
    assert round_pack(82,0,0,396,10)==400
    for mode,qty in (("POOLED",("27","33")),("SEPARATE",("30","30"))):
        assert evaluate(lots,[dict(trials[0],quantity_A=qty[0],quantity_B=qty[1],mode=mode)]+trials[1:],today)==totals
    mutations=[
        {"allocation_B":"  a L.0  a "},{"allocation_B":"ＡＬ－０－Ａ"},{"allocation_B":"AL-1-A"},
        {"allocation_A":"Batch-14-003","allocation_B":"  bATCH 14.3 "},
        {"allocation_A":"Roll-152.0001-B","allocation_B":"ROLL 152 1 B"},
        {"allocation_A":"Box-١٣-٠٠３","allocation_B":"BOX-13/3"},
        {"sku":next(t["candidate_code"]for t in trials if t["candidate_code"])},
        {"mode":"SEPARATE","purchase_date_B":s(2)},
        {"purchase_date_A":s(-1)},{"purchase_date_A":s(0)},
        {"purchase_date_A":s(8),"purchase_date_B":s(8),"expiry":s(8)},
        {"landed_USD_B":"1234567890123.234567"},
        {"allocation_B":"AL-000-A"},{"allocation_B":"AL-\u0660-A"},{"allocation_B":"\u0410L-0-A"},
        {"quantity_A":"33","quantity_B":"27","storage_loss":"1"},{"landed_USD_A":"1.\u0663"},
        {"allocation_B":"AL\u200b-0-B"},{"allocation_B":" --- "},{"allocation_B":""},{"mode":"DOUBLE"},
        {"quantity_A":"0"},{"quantity_A":"-1"},{"quantity_B":"2e4"},{"quantity_A":"29.5"},
        {"quantity_A":"24"},{"loss_A":""},{"loss_A":"1476"},{"setup_min_B":"1501"},{"pack":"0"},
        {"moq":"3001"},{"orderable":"2999"},{"stock":"2999"},{"quantity_A":"1501"},
        {"quantity_A":"27","quantity_B":"33","storage_loss":"7"},
        {"mode":"SEPARATE","quantity_A":"27","quantity_B":"33"},{"mode":"SEPARATE","moq":"1501"},
        {"sku":""},{"sku":"mo CK--1"},{"sku":"---"},{"intake_id":"#"},{"lifecycle":"OBSOLETE"},{"package":"\u200b"},{"lot_A":"."},{"manufacturer":"Other"},{"candidate_code":"C0"},{"mpn":"7443551181"},
        {"route":"JLC_INVENTORY"},{"route":"DIRECT"},{"assembly_approval":""},{"lifecycle":""},
        {"expiry":s(-1)},{"verified_date":s(1)},{"usable_through_B":s(189)},
        {"build_date_B":s(2)},{"lot_A":""},{"date_code_B":""},{"package":""},
        {"landed_USD_A":"nan"},{"landed_USD_B":"-1"},{"evidence_sha256":"0"*64}]
    for mutation in mutations:
        try:evaluate(lots,[dict(trials[0],**mutation)]+trials[1:],today)
        except ValueError:continue
        raise AssertionError(mutation)
    for bad in (trials[:-1],trials+[trials[0]],trials[:1]*len(trials)):
        try:evaluate(lots,bad,today)
        except ValueError:continue
        raise AssertionError("duplicate or missing quote")
    mapped=next(i for i,t in enumerate(trials) if t["candidate_code"])
    code=trials[mapped]["candidate_code"]
    other=next(t["candidate_code"] for t in trials if t["candidate_code"] and t["candidate_code"]!=code)
    def altered(changes):
        return [dict(t,**changes.get(i,{})) for i,t in enumerate(trials)]
    assert evaluate(lots,altered({0:dict(mode="SEPARATE",expiry=s(187),purchase_date_B=s(187))}),today)==totals
    count=0
    for route in ("JLC_INVENTORY","JLC_PREORDER"):
        assert evaluate(lots,altered({mapped:dict(route=route,sku=code)}),today)==totals
        for bad in (other,"unrelated","0000","C0"+code[1:]):
            try:evaluate(lots,altered({mapped:dict(route=route,sku=bad)}),today)
            except ValueError as exc:
                assert str(exc)=="wrong JLC library SKU"
                count+=1
                continue
            raise AssertionError(("accepted wrong SKU",bad))
    for changes in ({0:dict(sku="mock0001")},{0:dict(sku="mOcK٠١")},{0:dict(sku="МOCK1")},
                    {0:dict(sku="C00999998"),1:dict(sku="C999998")},
                    {0:dict(sku="SKU-5050-00017"),1:dict(sku="sku5050.17")}):
        try:evaluate(lots,altered(changes),today)
        except ValueError as exc:
            assert str(exc) in ("ambiguous identifier characters","one SKU mapped to multiple MPNs")
            count+=1
            continue
        raise AssertionError(("accepted duplicate or ambiguous SKU",changes))
    assert count==13
    # Priority 1 changed from a missing mapping to C1331247.
    # Retain the original unmapped challenge as a separate fixture.
    assert trials[mapped]["mpn"]=="7443551221" and code=="C1331247"
    old=[dict(lot,catalog_lead="") if i==mapped else lot for i,lot in enumerate(lots)]
    original=altered({mapped:dict(candidate_code="")})
    assert evaluate(old,original,today)==totals
    for lookup,reply in [(old,[dict(r,route="JLC_PREORDER",sku=code) if i==mapped else r
                               for i,r in enumerate(original)]),
                         (lots,original),(lots,altered({mapped:dict(mpn="7443551181")})),
                         (lots,altered({mapped:dict(route="JLC_INVENTORY",sku=other)}))]:
        try:evaluate(lookup,reply,today)
        except ValueError:count+=1
        else:raise AssertionError("unmapped or old inductor accepted")
    assert count==17
    # No Global-only line may borrow a code from a mapped component.
    # Both programmed allocations must be independent even for identical
    # quantities, assembly dates and quote evidence.
    missing={r["mpn"]:i for i,r in enumerate(trials) if not r["candidate_code"]}
    assert set(missing)=={"RNCF0603TKW4K99","PLTU0805U1003LST5","C1210C224J3GACAUTO","74AUP1G97GW,125","TNPW06031K13BEEA","TNPW0603619RBEEA","TNPW06032K32BEEA","TNPW060368K1BEEA","TNPW060319K6BEEA"}
    for mpn,i in missing.items():
        for route in ("JLC_INVENTORY","JLC_PREORDER"):
            try:evaluate(lots,altered({i:dict(route=route,sku=code)}),today)
            except ValueError as exc:assert str(exc)=="unsupported intake"
            else:raise AssertionError((mpn,"unsupported route"))
            count+=1
        other=next(j for j in missing.values() if i!=j)
        for fault in (dict(sku=code),dict(sku=trials[other]["sku"]),dict(allocation_B=trials[other]["allocation_A"]),
                      dict(candidate_code=code)):
            try:evaluate(lots,altered({i:fault}),today)
            except ValueError:count+=1
            else:raise AssertionError((mpn,"accepted misdirected Global quote",fault))
    assert count==71
    # Preserve the outgoing 14 ohm Global-only route as a separate control.
    old_i=next(i for i,r in enumerate(trials) if r["mpn"]=="RT0603WRB0714R3L")
    archived=[dict(lot,catalog_lead="",mpn="RT0603BRD0714RL") if i==old_i else lot
              for i,lot in enumerate(lots)]
    old_trim=altered({old_i:dict(candidate_code="",mpn="RT0603BRD0714RL")})
    assert evaluate(archived,old_trim,today)==totals
    for fault in (dict(route="JLC_INVENTORY",sku=code),dict(route="JLC_PREORDER",sku=code),
                  dict(sku=code),dict(sku=trials[0]["sku"]),dict(candidate_code=code),
                  dict(allocation_B=trials[0]["allocation_A"])):
        bad=list(old_trim)
        bad[old_i]=dict(bad[old_i],**fault)
        try:evaluate(archived,bad,today)
        except ValueError:count+=1
        else:raise AssertionError(("obsolete Global",fault))
    assert count==77
    for mpn,wrong in [("RT0603WRB0714R3L","C861136"),("RT0603WRB0714R3L","C1696796"),
                      ("RU73X2A20KLTDF","C4231814"),("RNCF0805TKW16K0","C4161841"),
                      ("RNCF0603TKW499R","C2601959")]:
        i=next(i for i,r in enumerate(trials) if r["mpn"]==mpn)
        for route in ("JLC_INVENTORY","JLC_PREORDER"):
            try:evaluate(lots,altered({i:dict(route=route,sku=wrong)}),today)
            except ValueError as exc:
                assert str(exc)=="wrong JLC library SKU"
                count+=1
            else:raise AssertionError((mpn,route,wrong))
    assert count==87
    # A valid-looking complete quote cannot establish availability in
    # month six if both setups consume the stock this week.
    for first,second in (("2027-01-05","2027-07-05"),("2027-08-31","2028-02-29"),
                         ("2028-08-31","2029-02-28"),("2027-12-31","2028-06-30")):
        a,b=map(date.fromisoformat,(first,second))
        assert month_six(a)==b
        for mode in ("SEPARATE","POOLED"):
            def shifted(end):
                return [dict(r,build_date_A=first,usable_through_A=first,build_date_B=end,
                             usable_through_B=end,mode=mode) for r in trials]
            assert evaluate(lots,shifted(second),today)==totals
            for bad_date in (a+timedelta(days=1),b-timedelta(days=1)):
                try:evaluate(lots,shifted(bad_date.isoformat()),today)
                except ValueError as exc:
                    assert str(exc)=="second setup before month six"
                    count+=1
                else:raise AssertionError("premature second build accepted")
    assert count==103
    print("PASS separate and pooled synthetic setups and",len(mutations)+3+count,"adverse intake cases")


def main():
    lots=read(F/"lots-HOLD.csv")
    assert len(lots)==len({r["mpn"]for r in lots})==217
    if len(sys.argv)==3 and sys.argv[1]=="--review":
        with Path(sys.argv[2]).open(encoding="utf-8-sig",newline='') as fp:
            reader=csv.DictReader(fp)
            need(reader.fieldnames==list(blank(lots[0])),"missing, duplicate or unexpected column")
            totals=evaluate(lots,list(reader),datetime.now(timezone.utc).date())
        print("HOLD. Arithmetic only. Verify original evidence, allocations and all excluded costs.",dict(totals))
        return
    if sys.argv[1:] not in ([],["--write"]):raise SystemExit("Use --write or --review FILE")
    challenge(lots)
    save("response-template-HOLD.csv",[blank(r)for r in lots])
    prior={r["mpn"]:r for r in read(F.parent.with_name("E914")/"sourcing/preferred-lots-HOLD.csv")}
    output=[]
    for lot in lots:
        m=lot["mpn"]
        h=prior.get(m,{})
        sku,link=KEYS.get(m,(h.get("parallel_exact_Global_search") or m,
                            lot["public_identity"] or lot["source"]))
        output.append(dict(priority=lot["rank"],refs=lot["refs"],mpn=m,maker=lot["maker"],code=lot["catalog_lead"],
            JLC_primary="Global" if not lot["catalog_lead"] else "review inventory and preorder",
            JLC_Global_search_text=sku,identity_source=link,A_net=lot["A_net"],B_net=lot["B_net"],
            A_historical_floor=lot["A_floor"],B_historical_floor=lot["B_floor"],
            pool_historical_floor=lot["pool_floor"],question=lot["next_check"],
            JLC_verified="",reserved="",status="HOLD"))
    assert all(x["identity_source"].startswith("https://") for x in output)
    save("requests-HOLD.csv",output)
    print("HOLD. No live confirmation, receipt, reservation or manufacturing approval.")


if __name__=="__main__":
    if not __debug__:raise SystemExit("Assertions required")
    main()

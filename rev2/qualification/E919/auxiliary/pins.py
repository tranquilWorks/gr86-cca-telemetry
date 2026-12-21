"""Bind the auxiliary calculation to the E919 and its frozen E917 predecessor exported from the edited sheets."""
from xml.etree.ElementTree import parse
from report import HERE, require
from limits import CT_MPN


def check(emit):
    root=parse(HERE.parent/"checks/native.xml")
    actual = {a.get("ref"):a.findtext("./fields/field[@name='MPN']") for a in root.iter("comp")}
    parts = {
        "U151":"LM63625DQPWPRQ1","L151":"XGL6030-682MEC","R153":"WSLP0603R0500FEA",
        "Q152":"DMG2302UKQ-7","Q153":"DMN2056U-7","Q154":"DMN2056U-7","Q155":"DMG2305UX-7",
        "Q156":"DMN2056U-7","R173":"CRM2512-FX-4R70ELF","R164":"CRCW06036K80FKEA",
        "C162":"PXTE010M477E040STU","R154":"CRCW06031K00FKEA",
        "R165":"CRM2512-FX-4R70ELF","R158":"CRM2512-FX-4R70ELF","R159":"CRCW06031K00FKEA",
        "R166":"CRCW06032K20FKEA","R167":"CRCW06034K70FKEA","R168":"RNCF0603TKW1K00",
        "R169":"RT0603BRD073K01L","R170":"PTFR0603Q1K00N9","R171":"CRCW0603330RFKEA",
        "R172":"CRCW0603100KFKEA","C166":"C3216C0G2A683JT000E","C206":"6TPE680MI",
        "U155":"TPS3808EG33DBVRQ1","C169":"GCM188R71H104KA57D","U153":"TPS22953DQCR","U154":"MAX811MEUS+T","U202":"TPS3808EG33DBVRQ1",
        "R201":"CRCW060310K0FKEA","R203":"CRCW06031K00FKEA","U401":"PA1616D",
        "C407":"PHV-5R4V474-R","U405":"TPS70936DBVR","C408":"GCM188R71C105KA64D",
        "C409":"CS2012X7R475K250NRE","R413":"RC1206FR-07180RL","R412":"CRCW0603330RFKEA"}
    from report import PRE, rows
    old=parse(PRE.parent/"checks/native.xml")
    prior={a.get("ref"):a.findtext("./fields/field[@name='MPN']") for a in old.iter("comp")}
    removed=set("U153 U155 Q154 Q155 Q156 C166 C167 C169 C206 R158 R168 R169 R170 R171 R172 R173".split())
    require(not removed.intersection(actual) and removed<=prior.keys(),"branch restored")
    for ref,mpn in parts.items():
        require(prior.get(ref)==mpn,(ref,"E917"))
    parts={k:v for k,v in parts.items() if k not in removed}
    parts.update(R155="RNCF0603TKW4K70",R156="RNCF0603TKY2K00",
         R135="CRCW06031M50FKEA",R174="TNPW08051M00BEEA",C170="C0603C471J5GACTU",C803="MCAST32MSB7226KPNA01",
         C802="C0603C102F5GACAUTO",C805="C0603C152F5GACAUTO",C804="GCM188R71H104KA57D",R809="CRCW06031K00FKEA",
         R801="CRCW060310K0FKEA",R802="CRCW060310K0FKEA",R808="CRCW0603100KFKEA",
         U801="TPS22917DBVR",R508="CRCW06034K70FKEA",R509="CRCW060322K0FKEA")
    parts.update(R153="WSLP0603R1000FEA",R156="RNCF0603TKW2K00",
         C170="C0603C331F5GACAUTO",C802=CT_MPN,C805=CT_MPN,
         C151="MCAST32MSB7226KPNA01",C152="GCM188R71H224KA64D",
         R160="RN73C2A6K34BTDF",R161="RT0603BRD07931RL",R510="CRCW06031K00FKEA",
         R806="CRCW060310K0FKEA",R807="CRCW060322R0FKEA")
    for row in rows("U151-capacitors.csv"):
        ref=row["ref"]
        if ref in removed:
            continue
        parts[ref]="MCAST32MSB7226KPNA01" if ref in ("C156","C204") else row["MPN"]

    def membership(tree):
        return {n.get("name"):{a.get("ref")+"."+a.get("pin") for a in n.iter("node")}
               for n in tree.iter("net")}
    before=membership(old)
    current=membership(root)
    expected={}
    delta=[]
    # Include all shared pads, even global grounds, at every excision.
    # Do not constrain the separate U121 schematic's unrelated grounds.
    watched=removed|set(parts)|set("C802 C803 C804 R509 R510 R808".split())
    for net,pads in before.items():
        remains={pad for pad in pads if pad.split(".")[0] not in removed}
        if remains!=pads:
            delta.append(dict(net=net,was=len(pads),cut=" ".join(sorted(pads-remains)),
                              kept_before_other_changes=len(remains),final=len(current.get(net,[]))))
        if net=="GND":
            remains={p for p in remains if p.split(".")[0] in watched}
        if remains and (net in ("+3V3","3V3_SOURCE","GND","CORE_RAILS_GOOD") or
                        any(p.split(".")[0] in watched-{"R135"} for p in remains)):
            expected[net]=remains
    expected["GND"].add("R174.1")
    expected["3V3_SOURCE"].add("C170.1")
    expected["3V3_FB_ADJ"].add("C170.2")
    expected["3V3_FB_ADJ"].add("R174.2")
    expected["3V3_BUCK_ENABLE"].remove("U405.3")
    expected["CORE_RAILS_GOOD"].add("U405.3")
    expected["GND"].remove("C802.2")
    expected["+3V3"].update({"C802.2","C805.2"})
    expected["SD_SLEW"].add("C805.1")
    expected["GND"].add("R809.1")
    del expected["SD_QOD"]
    require(any(v=={"U801.5"} and k.startswith("unconnected-") for k,v in current.items()),"QOD")
    require("SD_QOD" not in current and not any("3V3_BULK" in n for n in current),"stale power net")

    def test(components,nets):
        for ref,mpn in parts.items():
            require(components.get(ref)==mpn,(ref,mpn,components.get(ref)))
        require(not set(components).intersection(removed),"restored")
        for net,want in expected.items():
            got=nets.get(net,set())
            if net=="GND":
                got={p for p in got if p.split(".")[0] in watched}
            require(got==want,(net,want-got,got-want))
    test(actual,current)
    for edits,nets in [({"U153":prior["U153"]},{}),({"R174":"CRCW06031K00FKEA"},{}),
                       ({"R153":"WSLP0603R0500FEA"},{}),({"R156":"RNCF0603TKY2K00"},{}),
                       ({"C170":"C0603C471J5GACTU"},{}),({"C170":"C0603C331J5GACTU"},{}),({"C805":"C0603C152F5GACAUTO"},{}),
                       ({},{"SD_SLEW":current["SD_SLEW"]-{"U801.4"}}),
                       ({},{"3V3_FB_ADJ":current["3V3_FB_ADJ"]-{"R174.2"}})]:
        try:
            test(actual|edits,current|nets)
        except ValueError:
            continue
        raise ValueError("identity mutation accepted")
    emit("prune",delta)
    from interlock import binding
    binding(emit,root)
    print("Native auxiliary model",len(expected),"nets,",len(parts),"MPNs and nine mutation controls")

"""Bind E920 calculations to the edited native export and frozen E917 predecessor."""
from xml.etree.ElementTree import parse
from report import HERE, require
from limits import CT_MPN,R175_K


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
         C802="C0603C102F5GACAUTO",C805="C0603C152F5GACAUTO",C804="GCM188R71H104KA57D",R809="RNCF0603TKW1K00",
         R801="CRCW060310K0FKEA",R802="CRCW060310K0FKEA",R808="CRCW0603100KFKEA",
         U801="TPS22917DBVR",R508="CRCW06034K70FKEA",R509="CRCW060322K0FKEA")
    parts.update(R153="WSLP0603R1000FEA",R156="RNCF0603TKW2K00",
         C170="C0603C331F5GACAUTO",C802=CT_MPN,C805=CT_MPN,
         C151="MCAST32MSB7226KPNA01",C152="GCM188R71H224KA64D",
         R160="RN73C2A6K34BTDF",R161="RT0603BRD07931RL",R510="CRCW06031K00FKEA",
         R806="CRCW060310K0FKEA",R807="CRCW060322R0FKEA")

    parts.update(R175="RT0603BRD0725K5L",R414="TNPW08051M00BEEA",
         C175="MCAST32MSB7226KPNA01",R176="WSLP0603R0330FEA",R177="WSLP0603R0330FEA",
         U802="TMUX1511PWR",U803="74LVC1G175GV,125",U804="TLV9022QDRQ1",
         U805="SN74LVC2G17DBVR",D802="BAV170,215",C809="GCM188R71H104KA57D",
         C806="GCM188R71H104KA57D",C807="GCM188R71H104KA57D",C808="GCM188R71H104KA57D",
         R808="CRCW060322K0FKEA",R810="CRCW06036K80FKEA",R818="CRCW060322K0FKEA",R811="CRCW06034K70FKEA",
         R812="TNPW0603182KBEEA",R813="RNCF0603TKW10K0",R814="TNPW060336K5BEEA",
         R815="RNCF0603TKW4K70",R816="TNPW060336K5BEEA",R817="RNCF0603TKY4K99")
    parts.update(U156="LTC6990HS6#TRMPBF",R178="AT0603BRD0780K6L",R179="CRCW06032K20FKEA",
                 R180="CRCW060310K0FKEA",R181="CRCW0603330RFKEA",R182="TNPW0603100KBEEA",
                 C176="GCM188R71H104KA57D",C1410="GCM188R71H104KA57D",U1402="TPS3808EG33DBVRQ1",
                 R1405="RT0603BRB07180KL",R1406="RT0603BRB07180KL")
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

    # Fitted E920 changes. Preserve every unedited pad on these nets.
    expected["3V3_VCC_INTERNAL"].remove("U151.5")
    expected["3V3_VCC_INTERNAL"].remove("U151.7")
    expected["3V3_VIN"].add("R181.1")
    expected["3V3_SYNC"]={"U151.7","R179.2","R180.1","R182.2"}
    expected["CLOCK_VIN"]={"U156.1","U156.5","C176.1","R181.2","R182.1"}
    expected["CLOCK_SET"]={"U156.3","R178.1"}
    expected["CLOCK_OUT"]={"U156.6","R179.1"}
    expected["GND"].update("U156.2 U156.4 R178.2 R180.2 C176.2 C1410.2 U1402.2 R1406.2".split())
    expected["+3V3"].update({"C1410.1","U1402.5","U1402.6"})
    expected["CORE_RAILS_GOOD"].remove("U1401.14")
    expected["CORE_RAILS_GOOD"].update({"R1405.1","U1402.3"})
    expected["SENSOR_ENABLE"]={"R1405.2","R1406.1","U1401.14","U1402.1"}
    expected["unconnected-(U1402-CT-Pad4)"]={"U1402.4"}
    expected["+3V3"].remove("R153.2")
    expected["+3V3"].add("R177.2")
    expected["3V3_SERIES"]={"R153.2","R177.1"}
    expected["3V3_RT"]={"U151.5","R175.1"}
    expected["GPS_CHARGE_3V6"].add("R414.1")
    expected["3V3_VIN"].add("C175.1")
    expected["C175_RETURN"]={"C175.2","R176.1"}
    expected["GND"].update("R175.2 R414.2 R176.2 R810.2 R818.2 R813.2 R815.2 R817.2 C806.2 C807.2 C808.2 U802.7 U803.2 U804.4 U805.2 C809.2".split())
    expected["+3V3"].update("D802.1 U803.5 U803.3 U804.8 U805.5 C807.1 C808.1 C809.1 R814.1".split())
    expected["CORE_RAILS_GOOD"].update({"U804.1","U805.1"})
    expected["SD_3V3"].update({"R816.1","D802.2"})
    expected["SD_POWER_EN"].remove("U801.3")
    expected["SD_POWER_EN"].update({"U805.3","U802.13"})
    for net,pads in {
        "SD_MUX_VDD":"U802.14 C806.1 D802.3", "SD_CLOCK_REQ":"U805.4 U803.1",
        "SD_CLEAR_N":"U805.6 U803.6",
        "CARD_MON":"R817.1 R816.2 U804.5","INPUT_MON":"R812.2 R813.1 U804.3",
        "SD_REF":"R814.2 R815.1 U804.2 U804.6","SD_ARM":"U802.12 U803.4",
        "SD_BUS_ON":"U802.1 U802.4 U802.10 R811.2 U804.7",
        "SD_SWITCH_ON":"R810.1 R811.1 U801.3 U802.11",
        "SD_CLK_LINK":"R807.2 U802.2","SD_CLK":"D801.1 J801.5 R818.1 U802.3",
        "SD_CMD":"U201.31 U802.5","SD_CMD_CARD":"R801.2 D801.2 J801.3 U802.6",
        "SD_DAT0":"U201.34 U802.9","SD_DAT0_CARD":"R802.2 D801.5 J801.7 U802.8"}.items():
        expected[net]=set(pads.split())

    def test(components,nets):
        require("R812.1" in nets["5V_VIN"],"upstream warning")
        for ref,mpn in parts.items():
            require(components.get(ref)==mpn,(ref,mpn,components.get(ref)))
        require(not set(components).intersection(removed),"restored")
        for net,want in expected.items():
            got=nets.get(net,set())
            if net=="GND":
                got={p for p in got if p.split(".")[0] in watched}
            require(got==want,(net,want-got,got-want))
    test(actual,current)
    rt=root.find("./components/comp[@ref='R175']")
    require(rt is not None and rt.findtext("value")==f"{R175_K:g}k /0.1%" and
            rt.findtext("footprint")=="RevB:R_0603_1608Metric","RT implementation")
    for key,value in {"Manufacturer":"YAGEO","SupplierMPN":parts["R175"],"LCSC":"C861257",
                      "Assembly":"FACTORY_SMT"}.items():
        require(rt.findtext(f"./fields/field[@name='{key}']")==value,("RT identity",key))
    components={c.get("ref"):c for c in root.iter("comp")}
    for p,stock in (("U156","C689907"),("R178","C855970"),("R179","C844925"),
                    ("R180","C844918"),("R181","C844926"),("R182","C844888"),
                    ("C176","C85864"),("R808","C844758"),("U1402","C34172507"),
                    ("R1405","C860161"),("R1406","C860161"),("C1410","C85864")):
        c=components[p]
        require(c.findtext("./fields/field[@name='LCSC']")==stock and
                c.findtext("./fields/field[@name='Assembly']")=="FACTORY_SMT",("factory source",p))
    require(actual["U1401"]=="TPS63070RNMR","sensor supply")
    functions={a.get("ref")+"."+a.get("pin"):a.get("pinfunction") for a in root.iter("node")}
    for ref,labels in (("U156","OE GND SET DIV V+ OUT"),("U1402","RESET GND MR CT SENSE VDD")):
        for n,label in enumerate(labels.split(),1):
            require(functions[f"{ref}.{n}"]==label,(ref,n,label))
    require(functions["U1401.14"]=="EN","sensor enable")
    controls=[({"R178":"RT0603BRB07180KL"},{}),({"U156":"DNP"},{}),
              ({"R808":"RT0603BRD0714K7L"},{}),({"R182":"DNP"},{}),
              ({"R1405":"TNPW0603100KBEEA"},{}),({"R1406":"DNP"},{}),({"C1410":"DNP"},{}),
              ({},{"3V3_SYNC":current["3V3_SYNC"]-{"R182.2"}}),
              ({},{"3V3_VCC_INTERNAL":current["3V3_VCC_INTERNAL"]|{"U151.7"}}),
              ({},{"CLOCK_SET":{"U156.3"}}),({},{"CLOCK_OUT":{"U156.6"}}),
              ({},{"CLOCK_VIN":current["CLOCK_VIN"]-{"U156.1"}}),
              ({},{"CORE_RAILS_GOOD":current["CORE_RAILS_GOOD"]|{"U1401.14"}}),
              ({},{"SENSOR_ENABLE":current["SENSOR_ENABLE"]-{"U1402.1"}}),
              ({},{"+3V3":current["+3V3"]|{"U1402.4"}}),
              ({"R175":"RT0603BRD0727K4L"},{}),({"R177":"WSLP0603R0470FEA"},{}),
              ({},{"+3V3":current["+3V3"]|{"R153.2"}}),
              ({},{"3V3_SERIES":{"R153.2"}}),({"R812":"RT0603BRB07180KL"},{}),({"R818":"CRCW0603100KFKEA"},{}),({"R810":"CRCW060310K0FKEA"},{}),
              ({"R808":"CRCW060310K0FKEA"},{}),({},{"SD_CLK":current["SD_CLK"]-{"R818.1"}}),
              ({"R814":"RT0603BRD0736K5L"},{}),({"R816":"RT0603BRD0736K5L"},{}),({"R809":"CRCW06031K00FKEA"},{}),({"R812":"TNPW0603100KBEEA"},{}),
              ({"R817":"RT0603BRD0727K4L"},{}),({"D802":"BAV199,215"},{}),({"R811":"CRCW06032K20FKEA"},{}),
                       ({},{"SD_CLEAR_N":{"U805.6"}}),
                       ({},{"SD_MUX_VDD":current["SD_MUX_VDD"]-{"D802.3"}}),
                       ({"R175":"RT0603BRD073K01L"},{}),({"R414":"DNP"},{}),
                       ({"R176":"WSLP0603R0500FEA"},{}),({"R808":"CRCW0603100KFKEA"},{}),
                       ({},{"3V3_VCC_INTERNAL":current["3V3_VCC_INTERNAL"]|{"U151.5"}}),
                       ({},{"3V3_RT":{"R175.1"}}),
                       ({},{"GPS_CHARGE_3V6":current["GPS_CHARGE_3V6"]-{"R414.1"}}),
                       ({},{"C175_RETURN":{"R176.1"}}),
                       ({},{"SD_POWER_EN":current["SD_POWER_EN"]|{"U801.3"}}),
                       ({},{"SD_DAT0":current["SD_DAT0"]|{"J801.7"}}),
                       ({},{"5V_VIN":current["5V_VIN"]-{"R812.1"}}),
                       ({"U153":prior["U153"]},{}),({"R174":"CRCW06031K00FKEA"},{}),
                       ({"R153":"WSLP0603R0500FEA"},{}),({"R156":"RNCF0603TKY2K00"},{}),
                       ({"C170":"C0603C471J5GACTU"},{}),({"C170":"C0603C331J5GACTU"},{}),({"C805":"C0603C152F5GACAUTO"},{}),
                       ({},{"SD_SLEW":current["SD_SLEW"]-{"U801.4"}}),
                       ({},{"3V3_FB_ADJ":current["3V3_FB_ADJ"]-{"R174.2"}})]
    for edits,nets in controls:
        try:
            test(actual|edits,current|nets)
        except ValueError:
            continue
        raise ValueError("identity mutation accepted")
    emit("prune",delta)
    from interlock import binding
    binding(emit,root)
    print("Native auxiliary model",len(expected),"nets,",len(parts),"MPNs and",len(controls),"mutation controls")

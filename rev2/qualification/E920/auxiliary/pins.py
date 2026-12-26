"""Bind E920 calculations to the edited native export and frozen E917 predecessor."""
from xml.etree.ElementTree import parse
from report import HERE, require
from limits import CT_MPN,R175_K,DIRECT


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
    removed=set("U153 U155 Q154 Q155 Q156 C505 C506 C166 C167 C169 C206 R158 R168 R169 R170 R171 R172 R173".split())
    require(not removed.intersection(actual) and removed<=prior.keys(),"branch restored")
    for ref,mpn in parts.items():
        require(prior.get(ref)==mpn,(ref,"E917"))
    parts={k:v for k,v in parts.items() if k not in removed}
    parts.update(R201="TNPW060312K0BEEA",R203="RNCF0603TKW1K00",R155="RNCF0603TKW4K70",R156="RNCF0603TKY2K00",
         R135="RTT032005FTP",R174="TNPW08051M00BEEA",C170="C0603C471J5GACTU",C803="MCAST32MSB7226KPNA01",
         C802="C0603C102F5GACAUTO",C805="C0603C152F5GACAUTO",C804="GCM188R71H104KA57D",R809="RNCF0603TKW1K00",
         R801="CRCW060310K0FKEA",R802="CRCW060310K0FKEA",R808="CRCW0603100KFKEA",
         U801="TPS22917DBVR",R508="CRCW06034K70FKEA",R509="CRCW060322K0FKEA")
    parts.update(R153="WSLP0603R1000FEA",R156="RNCF0603TKW2K00",
         C170="C0603C331F5GACAUTO",C802=CT_MPN,C805=CT_MPN,
         C151="MCAST32MSB7226KPNA01",C152="GCM188R71H224KA64D",
         R160="RN73C2A6K34BTDF",R161="RT0603BRD07931RL",R510="CRCW06031K00FKEA",
         R806="CRCW060310K0FKEA",R807="CRCW060347R0FKEA")

    parts.update(R175="RT0603BRD0725K5L",R414="TNPW08051M00BEEA",
         C175="MCAST32MSB7226KPNA01",R176="WSLP0603R0330FEA",R177="WSLP0603R0330FEA",
         U802="TMUX1511PWR",U803="74LVC1G175GV,125",U804="TLV9022QDRQ1",
         U805="SN74LVC2G17DBVR",D802="BAV170,215",C809="GCM188R71H104KA57D",
         C806="GCM188R71H104KA57D",C807="GCM188R71H104KA57D",C808="GCM188R71H104KA57D",
         R808="CRCW060322K0FKEA",R810="TNPW06037K68BEEA",R818="CRCW060322K0FKEA",R811="TNPW06034K53BEEA",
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

    retired=set("U156 R178 R179 R180 R181 R182 C176".split())
    for name in retired:
        parts.pop(name)
    removed.update(retired)
    parts.update(U807="74AUP1G175GW,125",U808="74AUP1G14GW,125",
                 R509="TNPW060322K6BEEA",R808="TNPW060322K6BEEA",R818="TNPW060322K6BEEA",
                 C813="GCM188R71H104KA57D",C814="GCM188R71H104KA57D",U809="74AUP1G06GW,125",C815="GCM188R71H104KA57D")
    parts.update(U806="TS3USB221AQRSERQ1",C812="GCM188R71H104KA57D",R807="CRCW060347R0FKEA",
                 R809="TNPW06031K05BEEA",R822="CRCW0603150RFKEAHP")
    parts.update(C811="GCM1885C2A160FA16D",C810="GCM1885C2A471FA16D",U151="TPS57112CQRTERQ1",R155="RNCF0805TKY12K7",R157="RNCF0805TKY12K7",
            R184="CRM2512-FX-4R70ELF",R174="AR05BTCW4003",R175="RT0805BRD07232KL",R183="RT0603BRD0719K1L",
            R159="CRCW06031K30FKEA",R164="CRCW06034K70FKEA",R166="CRCW0603680RFKEA",
            R167="CRCW06032K70FKEA",C153="GRM1885C1H103JA01D",C154="GCM188R71H104KA57D",
            C170="C0603C221F5GACAUTO",C177="GCM1885C1H182FA16J",C178="C0603C750F1GACTU",
            C179="MCAST32MSB7226KPNA01", R812="PLTU0805U1003LST5",R813="RNCF0603TKW10K0",
            R814="RN73H1JTTD3322A05",R815="RNCF0603TKW10K0",R816="RN73H1JTTD4072A05",
            R817="RNCF0603TKW10K0",R819="RNCF0603TKW10K0",R820="RNCF0603TKW10K0",R821="CPF0603B14R3E1")

    parts.update(U805="74AUP2G17GW,125",U202="TPS389025QDSERQ1",
                 U1403="74AUP1G17GW,125",Q1401="BSS123Q-7",Q1402="DMG2302UKQ-7",
                 R808="TNPW060353K6BEEA",R826="TNPW060333K2BEEA",
                 R827="TNPW06031K00BEEA",R828="CRCW0603220RFKEAHP",
                 R159="TNPW06031K13BEEA",R166="TNPW0603619RBEEA",R167="TNPW06032K32BEEA",R164="TNPW06034K42BEEA",
                 R204="TNPW060312K0BEEA",R1405="TNPW0603180KBEEA",R1406="TNPW060390K9BEEA",
                 R1407="RNCF0603TKW1K00",R1408="RT0603BRD0747KL",R1409="CRCW120620R0FKEAHP",
                 C816="GCM1885C2A270FA16D",C1411="C0603C152F5GACAUTO",
                 C1412="GCM1885C2A330FA16J",C1413="GCM188R71H104KA57D")
    for ref in ("C210","C211","C212"):
        parts[ref]="GCM31C5C1H823FA16L"

    parts.update(U406="74AUP1G97GW,125",C408="MCAST32MSB7226KPNA01",C411="MCAST32MSB7226KPNA01",
        C410="GCM188R71H104KA57D",R415="CRCW08053R30FKEAHP",R416="TNPW0603110KBEEA")
    parts.update(U1404="TLV4041R5DBVR",C1415="GCM1885C2A270FA16D",C1414="GCM188R71H104KA57D",
        R829="TNPW060368K1BEEA",R830="TNPW060319K6BEEA",R831="RT0603BRD07470KL")
    parts.update(U501="TPS26600PWPR",R506="CRCW060310K0FKEA",R531="RT0603BRD0727K4L",
       R532="TNPW060322K6BEEA",R501="RT0603BRD0727K4L",R502="TNPW060310K0BEEA",
       C501="C0805C106J8RACAUTO",C533="CS2012X7R475K250NRE")
    parts.update(C502="GCM188R71E474KA64D",C503="CS2012X7R475K250NRE",C504="CL32B106KBJNNNE",
         C532="GRM1885C1H103JA01D",C507="16SVT100M",R1218="CRCW0603100KFKEA",
         C511="GCM188R71C105KA64D",C521="GCM188R71C105KA64D",U502="OPA2333AIDR",
         R511="RU73X2A20KLTDF",R512="RNCF0603TKW499R",R521="RU73X2A20KLTDF",
         R522="RNCF0603TKW499R",R906="CRCW06031R00FKEA",
         R507="WSL2512R0200FEA",D501="ESD752DBZR",D502="SS16HE3_B/H",
         D1203="BAS116,215",R1217="PHPA1206E1002BST1")
    parts.update(R513="RNCF0805TKW16K0",R523="RNCF0805TKW16K0",
        R514="RNCF0603TKW499R",R524="RNCF0603TKW499R",
        R515="CRCW0603100RFKEA",R525="CRCW0603100RFKEA",
        C513="GRM1885C1H472JA01D",C523="GRM1885C1H472JA01D",
        U905="ADS112C04IPWR")
    parts.update(R1401="RNCF0603TKW4K99",R1402="PTFR0603B360RN9",
                 R1403="RNCF0603TKW1K00",R1404="RT0603WRB0714R3L",
                 C1409="C1210C224J3GACAUTO")
    ports=("C534","C535","C536","C537")
    for ref in ports:
        parts[ref]="GCM188R71C105KA64D"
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
    expected["3V3_SOURCE"].update(("C170.1","R184.1"))
    expected["3V3_DISCHARGE_DRAIN"].add("R184.2")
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
    # TPS57112C-Q1 has independent AGND and three power ground pins.
    # Strip the old package before checking every new connection.
    for name,pads in list(expected.items()):
        pads.difference_update(p for p in list(pads) if p.startswith(("U151.","R157.")) or p=="C153.1")
        if not pads:
            del expected[name]
    for pin,net in enumerate(("3V3_VIN 3V3_VIN GND GND GND 3V3_FB_ADJ 3V3_COMP 3V3_RT "
            "3V3_SS 3V3_SW 3V3_SW 3V3_SW 3V3_BOOT CORE_RAILS_GOOD 3V3_BUCK_ENABLE 3V3_VIN GND").split(),1):
        expected.setdefault(net,set()).add(f"U151.{pin}")
    expected["3V3_SOURCE"].update({"C179.1","R157.1"})
    expected["3V3_FB_ADJ"].add("R157.2")
    expected["3V3_SS"].add("C153.1")
    expected["3V3_COMP"].update({"R183.1","C178.1"})
    expected["/Power_3V3/3V3_COMP_ZERO"]={"R183.2","C177.1"}
    expected["GND"].update("C177.2 C178.2 C179.2 C1410.2 U1402.2 R1406.2".split())
    expected["+3V3"].update({"C1410.1","U1402.5","U1402.6"})
    expected["CORE_RAILS_GOOD"].remove("U1401.14")
    expected["+3V3"].difference_update(("U202.3","U202.5","U202.6"))
    expected["+3V3"].update("U202.1 U202.4 U1403.5 C1413.1".split())
    expected["SUP_RESET_RAW"]={"R203.1","U202.6","U802.1"}
    expected["SUP_RESET_DELAY"]={"U202.5","C210.1","C211.1","C212.1"}
    expected["SENSOR_GOOD"]={"R1405.1","R204.2","U202.3","U1402.1","U1403.2"}
    expected["SENSOR_REG"]=before["SENSOR_REG"]|{"R1409.1"}
    expected["RUN_OK"]={"U1402.3","U1404.5"}
    expected["RUN_SENSE"]={"R827.2","R829.1"}
    expected["RUN_DIV"]={"C1415.1","R829.2","R830.1","R831.2","U1404.4"}
    expected["unconnected-(U1404-NC-Pad3)"]={"U1404.3"}
    expected["GND"].update(("C1415.2","R830.2","U1404.2","C1414.2"))
    expected["+3V3"].update(("U1404.1","R831.1","C1414.1"))
    expected["RUN"]=expected.pop("/Power_3V3/RUN")|{"R827.1"}
    expected["DUMP_RELEASE"]={"R1407.1","U1403.4"}
    expected["unconnected-(U1403-NC-Pad1)"]={"U1403.1"}
    expected["/Sensor_Supply/Sensor_Recovery/SENSOR_BLEED"]={"Q1402.3","R1409.2"}
    expected["/Sensor_Supply/Sensor_Recovery/SENSOR_DUMP"]={"Q1402.1","Q1401.3","R1408.2","C1411.1"}
    expected["/Sensor_Supply/Sensor_Recovery/SENSOR_INVERT"]={"Q1401.1","R1407.2"}
    expected["GND"].update("U1403.3 Q1401.2 Q1402.2 R826.2 C1411.2 C1412.2 C1413.2 C816.2 C210.2 C211.2 C212.2".split())
    expected["SENSOR_ENABLE"]={"R1405.2","R1406.1","U1401.14","C1412.1"}
    expected["unconnected-(U1402-CT-Pad4)"]={"U1402.4"}
    expected["+3V3"].remove("R153.2")
    expected["+3V3"].add("R177.2")
    expected["3V3_SERIES"]={"R153.2","R177.1"}
    expected["3V3_RT"].add("R175.1")
    expected["GPS_CHARGE_3V6"].add("R414.1")
    expected["3V3_VIN"].add("C175.1")
    expected["C175_RETURN"]={"C175.2","R176.1"}
    expected["GND"].update("R175.2 R414.2 R176.2 R810.2 R818.2 R821.2 R815.2 R817.2 C810.2 C811.2 C806.2 C807.2 C808.2 U802.7 U803.2 U804.4 U805.2 C809.2".split())
    expected["+3V3"].update("D802.1 U803.5 U803.3 U804.8 U805.5 C807.1 C808.1 C809.1 R814.1".split())
    expected["CORE_RAILS_GOOD"].update({"U804.1","U805.1"})
    expected["SD_3V3"].update({"R816.1","D802.2","U806.10","C812.1"})
    expected["GND"].update("U809.3 C815.2 U807.2 U808.3 C813.2 C814.2 U806.5 U806.6 C812.2 R822.2".split())
    expected["+3V3"].update("U807.3 U807.5 U808.5 C813.1 C814.1 U809.5 C815.1".split())
    expected["CORE_RAILS_GOOD"].add("U809.4")
    expected["SD_POWER_EN"].remove("U801.3")
    expected["SD_POWER_EN"].update({"U805.3","R828.1"})
    for net,pads in {
        "SD_MUX_VDD":"U802.14 C806.1 D802.3", "SD_CLOCK_REQ":"U805.4 U803.1 U807.6",
        "SD_CLEAR_N":"U805.6 U803.6",
        "CARD_MON":"R817.1 R816.2 U804.5","INPUT_MON":"R819.2 R813.1 U804.3 C811.1",
        "/Storage/SD_Interlock/INPUT_MON_MID":"R812.2 R819.1",
        "/Storage/SD_Interlock/MON_RETURN":"R813.2 R821.1",
        "/Storage/SD_Interlock/SD_REF_MID":"R814.2 R820.1",
        "SD_REF":"R820.2 R815.1 U804.2 U804.6 C810.1","SD_ARM":"U802.12 U803.4",
        "SD_BUS_ON":"U806.9 U808.2 U802.4 U802.10 R811.2 U804.7",
        "SD_SWITCH_ON":"R810.1 R811.1 U801.3 U802.11",
        "SD_GATE_DROP":"U807.1 U808.4","SD_CARD_TRIP":"U807.4 U809.2",
        "SD_PERMIT_SRC":"R828.2 U802.2","SD_PERMISSION":"C816.1 R826.1 U802.3 U802.13",
        "unconnected-(U809-NC-Pad1)":"U809.1","unconnected-(U808-NC-Pad1)":"U808.1",
        "unconnected-(U806-1D--Pad2)":"U806.2","unconnected-(U806-2D--Pad4)":"U806.4",
        "unconnected-(U806-D--Pad7)":"U806.7","SD_CLK_SINK":"U806.1 R822.1",
        "SD_CLK_LINK":"R807.2 U806.3","SD_CLK":"D801.1 J801.5 R818.1 U806.8",
        "SD_CMD":"U201.31 U802.5","SD_CMD_CARD":"R801.2 D801.2 J801.3 U802.6",
        "SD_DAT0":"U201.34 U802.9","SD_DAT0_CARD":"R802.2 D801.5 J801.7 U802.8"}.items():
        expected[net]=set(pads.split())

    expected["3V3_VIN"].difference_update(("U405.1","C408.1"))
    expected["3V3_VIN"].add("R415.1")
    expected["GND"].update("U406.1 U406.2 C410.2 C411.2 R416.2".split())
    expected["+3V3"].update(("C410.1","U406.5"))
    expected["CORE_RAILS_GOOD"].remove("U405.3")
    expected["CORE_RAILS_GOOD"].add("U406.6")
    expected["SUP_RESET_RAW"].add("U406.3")
    expected["CORE_RAILS_GOOD"].remove("U501.7")
    expected["SENSOR_REG"].add("R531.1")
    expected["+5V"].add("R1408.1")
    expected["OIL_ON"]={"U501.7","R531.2","R532.1"}
    expected["OIL_EFUSE_RTN"].update(("C533.2","R532.2"))
    expected["OIL_DVDT"].add("C533.1")
    expected["OIL_5V"].update(ref+".1" for ref in ports)
    expected["GND"].update(ref+".2" for ref in ports)
    expected["GPS_VIN"]={"R415.2","C408.1","C411.1","U405.1"}
    expected["GPS_EN"]={"R416.1","U406.4","U405.3"}

    require({r+".1" for r in DIRECT}<=expected["+3V3"] and
         "C806.1" in expected["SD_MUX_VDD"] and
         all(parts[r]=="GCM188R71H104KA57D" for r in (*DIRECT,"C806")),
         "direct bypass set, including the steering diode reservoir")

    def test(components,nets):
        require(not {"3V3_SYNC","CLOCK_VIN","CLOCK_SET","CLOCK_OUT","3V3_VCC_INTERNAL",
               "3V3_VSEL_ADJ"}.intersection(nets),"stale clock net")
        require("R1408.1" in nets["+5V"],"sensor pullup")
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
    filt=root.find("./components/comp[@ref='C1415']")
    require(filt is not None and filt.findtext("value")=="27p /100V C0G 1%" and
            filt.findtext("footprint")=="RevB:E920_GCM18_C0G","RUN_DIV shunt")
    rt=root.find("./components/comp[@ref='R175']")
    require(rt is not None and rt.findtext("value")==f"{R175_K:g}k /0.1% 25ppm" and
            rt.findtext("footprint")=="RevB:R_0805_2012Metric","RT implementation")
    for key,value in {"Manufacturer":"YAGEO","SupplierMPN":parts["R175"],"LCSC":"C865315",
                      "Assembly":"FACTORY_SMT"}.items():
        require(rt.findtext(f"./fields/field[@name='{key}']")==value,("RT identity",key))
    components={c.get("ref"):c for c in root.iter("comp")}
    for pair,maker,value in (("R1401","SEI(Stackpole Elec)","4.99k /0.01% 2ppm"),
                              ("R1404","Yageo","14.3R /0.05% 10ppm")):
        require(components[pair].findtext("value")==value,("Oil feedback trim",pair))
        route,code=("JLC_GLOBAL","") if pair=="R1401" else ("JLC_LIBRARY_RECHECK","C3946734")
        for key,want in (("ProcurementRoute",route),("LCSC",code),
                        ("Assembly","FACTORY_SMT"),("SupplierMPN",parts[pair]),
                        ("Manufacturer",maker)):
            require(components[pair].findtext(f"./fields/field[@name='{key}']")==want,
                    ("Oil trim assembly",pair,key))
    for side in ("R51","R52"):
        for j,(label,footprint) in enumerate((
             ("20k /0.01% 2ppm","E920_RU73X_2A"),("499R /0.01% 2ppm","R_0603_1608Metric"),
             ("16k /0.01% 2ppm","R_0805_2012Metric"),("499R /0.01% 2ppm","R_0603_1608Metric")),1):
            p=side+str(j)
            c=components[p]
            require(c.findtext("value")==label and c.findtext("footprint")=="RevB:"+footprint and
                    c.findtext("./fields/field[@name='SupplierMPN']")==parts[p],
                    ("fitted oil divider",p))
    for p,stock in (("R1402","C2692831"),("R1403","C2601959"),("C1409",""),
                    ("R511","C4047073"),("R521","C4047073"),
                    ("R513","C7293491"),("R523","C7293491"),
                    ("R512","C2601957"),("R522","C2601957"),
                    ("R514","C2601957"),("R524","C2601957"),
                    ("R515","C844917"),("R525","C844917"),
                    ("C513","C85980"),("C523","C85980"),("U905","C701615"),
                    ("C534","C161212"),("C535","C161212"),("C536","C161212"),("C537","C161212"),
                    ("C502","C161219"),("C503","C513766"),("C504","C138687"),("C532","C85973"),
                    ("C511","C161212"),("C521","C161212"),("U502","C38732"),("R1218","C844916"),
                    ("C501","C599861"),("C533","C513766"),("U501","C544399"),("R531","C861274"),
                    ("R532","C1870359"),("R501","C861274"),("R502","C844890"),("R506","C844918"),
                    ("C411","C5372271"),("C408","C5372271"),("R415","C313912"),("R416","C2075212"),("C410","C85864"),("C810","C882573"),("R165","C1694255"),("R184","C1694255"),("U151","C1855839"),("R155","C4231814"),("R157","C4231814"),
                    ("R174","C3013969"),("R183","C861184"),("C177","C17323569"),
                    ("C178","C2347797"),("C179","C5372271"),("C170","C1864732"),
                    ("C153","C85973"),("C154","C85864"),("R159",""),("R164","C2075687"),
                    ("R166",""),("R167",""),("R808","C1854563"),("R818","C1870359"),("R509","C1870359"),("U808","C545594"),("U809","C554919"),("C815","C85864"),("U807","C545618"),("U1402","C34172507"),
                    ("R1405","C2075825"),("R1406","C4100135"),("R826","C2075328"),("R827","C844891"),
                    ("R828","C313707"),("C816","C2176861"),("R204","C844057"),("R201","C844057"),("U202","C2066931"),
                    ("R810","C2075625"),("R829",""),("R830",""),
                    ("C1415","C2176861"),("R831","C705778"),("U1404","C2873273"),("C1414","C85864"),
                    ("U805","C546099"),("U1403","C545626"),("C1413","C85864"),("C1412","C1864649"),
                    ("C210","C17220368"),("C211","C17220368"),("C212","C17220368"),("C1410","C85864")):
        c=components[p]
        require(c.findtext("./fields/field[@name='LCSC']")==stock and
                c.findtext("./fields/field[@name='Assembly']")=="FACTORY_SMT",("factory source",p))
    for key,value in (("ProcurementRoute","JLC_GLOBAL"),("LCSC",""),("Assembly","FACTORY_SMT"),
                      ("SupplierMPN","74AUP1G97GW,125"),("Manufacturer","Nexperia")):
        require(components["U406"].findtext(f"./fields/field[@name='{key}']")==value,
                ("U406 route or identity",key))
    for pair in ("R159","R166","R167","R829","R830"):
        for key,value in (("ProcurementRoute","JLC_GLOBAL"),("LCSC",""),("Assembly","FACTORY_SMT"),
                         ("SupplierMPN",parts[pair]),("Manufacturer","Vishay")):
            require(components[pair].findtext(f"./fields/field[@name='{key}']")==value,
                    (pair+" route or identity",key))
    require(actual["U1401"]=="TPS63070RNMR","sensor supply")
    functions={a.get("ref")+"."+a.get("pin"):a.get("pinfunction") for a in root.iter("node")}
    for ref,labels in (("U151","VIN VIN GND GND AGND VSENSE COMP RT/CLK SS/TR PH PH PH BOOT PWRGD EN VIN EP_/_GND"),("U1402","RESET GND MR CT SENSE VDD"),
                       ("U202","SENSE GND ~{MR} VDD CT ~{RESET}"),("U1403","NC A GND Y VCC"),
                       ("U1404","V+ V- NC IN OUT"),("U406","B GND A Y VCC C"),("Q1401","G S D"),("Q1402","G S D")):
        for n,label in enumerate(labels.split(),1):
            require(functions[f"{ref}.{n}"]==label,(ref,n,label))
    require(functions["U1401.14"]=="EN","sensor enable")
    controls=[({"C1415":"DNP"},{}),({"C1415":"GCM1885C2A160FA16D"},{}),({"R159":"TNPW06031K24BEEA"},{}),({"R166":"TNPW0603681RBEEA"},{}),
              ({"R167":"TNPW06032K55BEEA"},{}),({"R810":"ERA-3VEB7501V"},{}),({"R416":"TNPW0603100KBEEA"},{}),
              ({"R829":"TNPW0603110KBEEA"},{}),({"R831":"RT0603BRD07750KL"},{}),
              ({"R830":"TNPW060331K6BEEA"},{}),({"R830":"TNPW060333K2BEEA"},{}),({},{ "RUN_OK":{"R827.2","U1402.3"}}),
              ({"R159":"TNPW06031K30BEEA"},{}),({"R166":"CRCW0603680RFKEA"},{}),
              ({"R167":"CRCW06032K70FKEA"},{}),({"R827":"TNPW06034K53BEEA"},{}),
              ({"C810":"GCM1885C1H471FA16D"},{}),({"C811":"GCM1885C1H160FA16J"},{}),({"C816":"GCM1885C1H270FA16D"},{}),({"R826":"TNPW060324K9BEEA"},{}),({"C816":"GCM1885C1H220FA16J"},{}),
              ({"C408":"GCM188R71C105KA64D"},{}),({},{"CORE_RAILS_GOOD":current["CORE_RAILS_GOOD"]|{"U405.3"}}),
              ({"R178":"RT0603BRB07180KL"},{}),({"U156":"DNP"},{}),
              ({"R808":"RT0603BRD0714K7L"},{}),({"R182":"DNP"},{}),
              ({"R1405":"TNPW0603100KBEEA"},{}),({"R1406":"DNP"},{}),({"C1410":"DNP"},{}),
              ({},{"3V3_SYNC":{"U151.7"}}),({"R166":"CRCW0603620RFKEA"},{}),
              ({"U151":"LM63625DQPWPRQ1"},{}),({"R183":"RT0603BRD0715KL"},{}),({"R183":"RT0603BRD0716K5L"},{}),
              ({"C177":"GCM1885C1H332FA16D"},{}),({"C179":"DNP"},{}),({"C810":"DNP"},{}),({"C810":"GCM1885C1H151FA16D"},{}),
              ({},{"3V3_COMP":{"U151.7","R183.1"}}),
              ({},{"CORE_RAILS_GOOD":current["CORE_RAILS_GOOD"]|{"U1401.14"}}),
              ({},{"SENSOR_ENABLE":current["SENSOR_ENABLE"]|{"U1402.1"}}),
              ({},{"+3V3":current["+3V3"]|{"U1402.4"}}),
              ({"R175":"RT0603BRD0727K4L"},{}),({"R175":"AR05BTCW4003"},{}),({"R135":"CRCW06031M50FKEA"},{}),
              ({},{"3V3_SOURCE":current["3V3_SOURCE"]-{"R184.1"}}),({"R184":"DNP"},{}),({"R177":"WSLP0603R0470FEA"},{}),
              ({},{"+3V3":current["+3V3"]|{"R153.2"}}),
              ({},{"3V3_SERIES":{"R153.2"}}),({"R812":"RT0603BRB07180KL"},{}),({"R818":"CRCW0603100KFKEA"},{}),({"R810":"CRCW060310K0FKEA"},{}),({"R810":"CRCW06036K80FKEA"},{}),({"R810":"ERA-3VEB7151V"},{}),
              ({"R807":"CRCW060322R0FKEA"},{}),({"R807":"CRCW060310R0FKEA"},{}),({"R809":"RNCF0603TKW1K00"},{}),
              ({"U809":"DNP"},{}),({"C815":"DNP"},{}),({},{"SD_GATE_DROP":{"U807.1"}}),({"C813":"DNP"},{}),({"C814":"DNP"},{}),
              ({"R509":"CRCW060322K0FKEA"},{}),({"U807":"74LVC1G175GW,125"},{}),({"U808":"SN74LVC1G14DBVR"},{}),
              ({"R822":"CRCW060310R0FKEA"},{}),({},{"SD_CLK_SINK":{"U806.1"}}),
              ({"R808":"CRCW060310K0FKEA"},{}),({},{"SD_CLK":current["SD_CLK"]-{"R818.1"}}),
              ({"R812":"RNCF0805TKY100K"},{}),({"R819":"RNCF0603TKY9K09"},{}),({"R821":"DNP"},{}),({"C811":"DNP"},{}),({"C802":"GRM1885C1H472JA01D"},{}),({"R820":"RNCF0603TKY9K09"},{}),
              ({"R814":"RNCF0603TKY43K2"},{}),({"R816":"TNPW060336K5BEEA"},{}),({"R816":"TNPW060340K2BEEA"},{}),({"R816":"RN73H1JTTD4072A10"},{}),({"R814":"RT0603BRD0736K5L"},{}),({"R816":"RT0603BRD0736K5L"},{}),({"R809":"CRCW06031K00FKEA"},{}),({"R812":"TNPW0603100KBEEA"},{}),
              ({"R817":"RT0603BRD0727K4L"},{}),({"D802":"BAV199,215"},{}),({"R811":"CRCW06032K20FKEA"},{}),({"R811":"CRCW06034K70FKEA"},{}),({"R811":"TNPW06034K64BEEA"},{}),
                       ({},{"SD_CLEAR_N":{"U805.6"}}),
                       ({},{"SD_MUX_VDD":current["SD_MUX_VDD"]-{"D802.3"}}),
                       ({"R175":"RT0603BRD073K01L"},{}),({"R414":"DNP"},{}),
                       ({"R176":"WSLP0603R0500FEA"},{}),({"R808":"CRCW0603100KFKEA"},{}),
                       ({},{"3V3_VCC_INTERNAL":{"U151.5"}}),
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
    # Check every inventoried part, including a missing second top
    # resistor, and a fault on each individual TPS57112C-Q1 pin.
    controls.append(({"R1404":"RT0603BRD0714RL"},{}))
    for side in ("R51","R52"):
        for j,old in enumerate(("RNCF0805TKY12K7","RNCF0603TKW1K00",
                                "RNCF0805TKW10K0","RNCF0603TKW1K00"),1):
            controls.append(({side+str(j):old},{}))
    controls.extend((({"R1401":"RNCF0603TKY4K99"},{}),({"R1404":"RT0603BRD0713R3L"},{}),
                     ({"C502":"GCM188R71H104KA57D"},{}),
                     ({"C505":parts["C504"]},{}),({"C506":parts["C504"]},{}),
                     ({"C501":"GRM32ER71A476KE15L"},{}),
                     ({"R531":parts["R532"],"R532":parts["R531"]},{}),
                     ({},{"CORE_RAILS_GOOD":current["CORE_RAILS_GOOD"]|{"U501.7"},
                          "OIL_ON":current["OIL_ON"]-{"U501.7"}})))
    controls.extend(({key:"WRONG"}, {}) for key in sorted(parts))
    for name,pads in sorted(expected.items()):
        controls.extend(({}, {name:pads-{pin}}) for pin in sorted(pads) if
                        pin.startswith(("R1401.","R1402.","R1403.","R1404.","C1409.","C534.","C535.","C536.","C537.","C502.","C504.","C507.","U502.","U905.","R513.","R514.","R515.","R523.","R524.","R525.","C513.","C523.","R1218.","R521.","R522.","R511.","R512.","C521.","C511.","U501.","R531.","R532.","R506.","C501.","C533.","R501.","R502.","U1404.","R829.","R830.","R831.","C1414.","C1415.","U151.","C810.","C179.","R155.","R157.","R174.","U1402.","U202.","U1403.","R828.","R827.","U802.","U406.","U405.","R415.","C408.","C411.","C410.","R416.")))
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

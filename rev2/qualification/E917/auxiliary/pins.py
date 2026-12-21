"""Bind the auxiliary calculation to the E917 netlist exported from the edited sheets."""
from xml.etree.ElementTree import parse
from report import HERE, require


def check():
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
    pinlist = {n.get("name"):{a.get("ref")+"."+a.get("pin") for a in n.iter("node")}
               for n in root.iter("net")}
    for k,v in parts.items():
        require(actual.get(k)==v, (k,v,actual.get(k)))
    expect = {
        "/Power_3V3/RUN":"U154.2 R159.1",
        "3V3_ENABLE":"Q154.1 Q153.1 R159.2 R166.1",
        "3V3_BULK_ARM":"Q154.3 R169.2",
        "3V3_BULK_ENABLE":"Q154.2 R170.1 U153.4",
        "3V3_BULK_CT":"C166.1 U153.6",
        "3V3_BULK_SWITCHED":"U153.9 U153.10 R158.1",
        "3V3_BULK_DAMPED":"Q155.2 R158.2 R168.1 R171.1 U155.5",
        "3V3_BULK_RESERVOIR":"Q155.3 R171.2 C206.1 R173.1",
        "3V3_BULK_DISCHARGE":"R173.2 Q156.3",
        "3V3_DISCHARGE_GATE":"R164.2 Q153.3 Q152.1 Q156.1",
        "3V3_BULK_GATE":"Q155.1 R172.2 U155.1",
        "SUP_RESET_RAW":"U202.1 R203.1",
        "GPS_CHARGE_3V6":"U405.5 C409.1 R413.1",
        "/GPS/GPS_STORE":"C407.1 R412.1 R413.2",
        "/GPS/VBACKUP":"R412.2 C406.1 U401.4"}
    for net,pins in expect.items():
        require(pinlist[net]==set(pins.split()),(net,pinlist[net]))
    for net,pins in {
        "GND":"Q156.2 Q153.2 Q152.2 C162.2 R154.2 C169.2 U155.2 R170.2 C166.2 U153.7 U153.5 U153.11 R168.2 C206.2 U405.2 C407.2 C408.2 C409.2",
        "3V3_BUCK_ENABLE":"U405.3 R166.2 R167.1 U151.11",
        "3V3_VIN":"R164.1 C162.1 C408.1 U405.1",
        "+3V3":"R154.1 C169.1 U155.3 U155.6 R172.1 R169.1 U153.1 U153.2 U153.3 U153.8 R153.2 U202.5",
        "3V3_SOURCE":"R153.1 R165.1 L151.2",
        "3V3_DISCHARGE_DRAIN":"Q152.3 R165.2",
    }.items():
        require(set(pins.split())<=pinlist[net],net)
    require(any(net.startswith("unconnected-") and pins=={"U155.4"} for net,pins in pinlist.items()),"CT not open")
    print("Native auxiliary model pins and",len(parts),"MPNs match")

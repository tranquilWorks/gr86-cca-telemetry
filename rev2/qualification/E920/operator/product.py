"""Bind inspection to the native candidate. No order files or physical authority."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import io
import json
import math
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
HERE=ROOT/"inspection"
BOARD=ROOT/"cad/GR86_Rev1.kicad_pcb"
PARTS=ROOT/"parts.json"
NETS=ROOT/"checks/native.xml"
BOM=HERE/"population-HOLD.csv"
BIND=HERE/"binding-HOLD.json"
STENCIL=HERE/"stencil-input-HOLD.json"
FW=ART=ROOT/"images"
TREE=ROOT/"firmware-source"
MANIFEST=TREE/"firmware/rev1/SOURCE_MANIFEST.json"
LEGACY_SOURCE="62b57247ef3fe8c1566e8d8e53f30a2c0c52ad33cd846ee0b0284f5d52b8ef86"
LEGACY_APP="ff24673c4ff4c20aa6a100d4c1d3ace6d12bc125a50dc995a060addcade2c255"
CANDIDATE_SOURCE="c95b3acbc4a154d9a13fc4919a28727ddd2d1af176c1d1ef65fd0cd231c66d62"
CANDIDATE_APP="dda26cd0e7219539c896e5860ed8b5509c2430d88c002e6c739f9e4f46501416"
FACTORY=ROOT/"factory"
MODELS=ROOT/"cad/models"
COUNTS={"FACTORY_SMT":399,"FACTORY_THT":10,"OWNER":1,"DNP":5,"BARE_PCB":42}
TABLES=("spi","lots","positions","landmarks","stencil","process","via-drills","via-delta","bores","requests","precision","priority","routes","contact-pattern","pad-process","contact-gauges","header-setback")
RETIRED=set("U153 U155 Q154 Q155 Q156 C166 C167 C169 C206 R158 R168 R169 R170 R171 R172 R173 U156 R178 R179 R180 R181 R182 C176".split())
BOARD_ONLY=set("MH901 MH902 MH903 MH904 MH1401 MH1402".split())
IMAGE_IDS={"logger":"cca_telemetry.ino.bin","display":"dash.ino.bin"}


def require(ok,message):
    if not ok:
        raise ValueError(message)


def pin(file):
    return sha256(file.read_bytes()).hexdigest()


def serial(data):
    return (json.dumps(data,sort_keys=True,indent=2)+"\n").encode()


def unique(items):
    require(len(items)==len(dict(items)),"duplicate identity")
    return dict(items)


def design():
    parts=json.loads(PARTS.read_bytes(),object_pairs_hook=unique)
    net=ET.parse(NETS)
    components=unique([(r.get("ref"),r) for r in net.iterfind("components/comp")])
    require(set(parts)==set(components),"native reference mismatch")
    layout=BOARD.read_text()
    require(re.search(r'\(rev "B3-E9\.20 / ENGINEERING HOLD"\)',layout) and
            layout.count('(gr_text "GR86 R2D E9.20"')==1,"wrong candidate marking")
    footprints={}
    board_pins={}
    for land,raw in re.findall(r'^\t\(footprint "([^"]+)"\n(.*?)^\t\)',layout,re.M|re.S):
        props=unique(re.findall(r'\(property "(\w+)" "([^"]*)"',raw))
        ref=props["Reference"]
        require(ref not in footprints,"duplicate board reference "+ref)
        props["Footprint"]=land
        props["dnp"]=bool(re.search(r'^\t\t\(attr [^)]*\bdnp\b',raw,re.M))
        props["side"]=re.search(r'\(layer "([FB])\.Cu"\)',raw)[1]
        attr=re.search(r'^\t\t\(attr ([^)]*)\)',raw,re.M)
        props["attr"]=set(attr[1].split()) if attr else set()
        placement=re.search(r'^\t\t\(at ([^)]*)\)',raw,re.M)
        props["placement"]=placement[1].split()
        props["step"]=sorted(re.findall(r'\(model\s+"([^"]+)"',raw))
        props["pads"]=[]
        props["bores"]=[]
        x,y,*degrees=map(float,props["placement"])
        angle=math.radians((degrees or [0])[0])
        a,b=math.cos(angle),math.sin(angle)
        footprints[ref]=props
        for pad in raw.split('\n\t\t(pad ')[1:]:
            pin=re.match(r'^"([^"]*)"',pad)[1]
            signal=re.search(r'\(net \d+ "([^"]+)"\)',pad)
            if " thru_hole " in pad.splitlines()[0] or " np_thru_hole " in pad.splitlines()[0]:
                shape=re.match(r'^"[^"]*" (np_thru_hole|thru_hole) (\w+)',pad)
                u,v=map(float,re.search(r'\(at ([^)]*)',pad)[1].split()[:2])
                bore=re.search(r'\(drill (?:oval )?([0-9. ]+)\)',pad)
                dims=list(map(float,bore[1].split()))
                widths=list(map(float,re.search(r'\(size ([^)]*)',pad)[1].split()))
                shift=re.search(r'\(solder_mask_margin ([^)]*)',pad)
                mask=float(shift[1]) if shift else 0.
                props["bores"].append((pin,signal[1]if signal else "","NPTH" if shape[1].startswith("np") else "PTH",
                      round(x+a*u+b*v,6),round(-y+b*u-a*v,6),u,v,dims[0],dims[-1],*widths,shape[2],mask,mask))
            if pin:
                local=re.search(r'\(at ([^)]*)\)',pad)
                u,v=map(float,local[1].split()[:2])
                props["pads"].append([pin,signal[1]if signal else "",
                    round((x+a*u+b*v)*1e6),round((-y+b*u-a*v)*1e6)])
            if pin and signal:
                key=ref,pin
                require(board_pins.setdefault(key,signal[1])==signal[1],"inconsistent shared pad net "+ref)
    require(footprints.keys()-parts.keys()==BOARD_ONLY and parts.keys()<=footprints.keys(),"board-only references")
    require(not RETIRED.intersection(parts),"retired power component on PCB")
    require(all(parts[r]["MPN"]==m for r,m in (
        ("R125","TNPU120619K1BZEN00"),("R132","RNCF0603TKW10K0"),("R133","RN73H1JTTD3322A05"),("R134","TNPU06032K87AZEN00"),
        ('U151', 'TPS57112CQRTERQ1'),
        ('C153', 'GRM1885C1H103JA01D'),
        ('C154', 'GCM188R71H104KA57D'),
        ('C177', 'GCM1885C1H182FA16J'),
        ('C178', 'C0603C750F1GACTU'),
        ('C179', 'MCAST32MSB7226KPNA01'),
        ('R157', 'RNCF0805TKY12K7'),
        ('R159', 'CRCW06031K30FKEA'),
        ('R166', 'CRCW0603680RFKEA'),
        ('R167', 'CRCW06032K70FKEA'),
        ('R183', 'RT0603BRD0719K1L'),
        ("R1007","CRCW040256R0FKED"),("R1008","CRCW040256R0FKED"),
        ("R1009","CRCW040256R0FKED"),("R1010","CRCW040256R0FKED"),
        ('C134', 'GCM2195C1K512FA16J'),('D122','BZT52H-A24-QX'),
        ("R164","CRCW06034K70FKEA"),("U121","LM76002QRNPRQ1"),("R153","WSLP0603R1000FEA"),("R165","CRM2512-FX-4R70ELF"),("R184","CRM2512-FX-4R70ELF"),
        ("R156","RNCF0603TKW2K00"),("C139","CGA3E2C0G1H390JT0Y0N"),
        ("D105","SMCJ110A-E3/57T"),("D1111","S5JHE3_A/H"),("L121","7443551221"),("R126","CRCW06032K00FKEA"),("R128","WSL1206R0390FEA"),
        ("R131","WSLP0603R0470FEA"),("R136","WSLP0603R0470FEA"),("R175","RT0805BRD07232KL"),
        ("R176","WSLP0603R0330FEA"),("R177","WSLP0603R0330FEA"),("C175","MCAST32MSB7226KPNA01"),("R414","TNPW08051M00BEEA"),
        ("C406","GCM188R71H104KA57D"),("C409","CS2012X7R475K250NRE"),
        ("R412","CRCW0603330RFKEA"),("R413","RC1206FR-07180RL"),
        ("D802","BAV170,215"),("U802","TMUX1511PWR"),("U803","74LVC1G175GV,125"),("U804","TLV9022QDRQ1"),
        ("R185","RNCF0603TKW10K0"),("R819","RNCF0603TKW10K0"),("R820","RNCF0603TKW10K0"),
        ("C811","GCM1885C1H160FA16J"),("R821","CPF0603B14R3E1"),("R1404","CPF0603B14R3E1"),
        ("U805","SN74LVC2G17DBVR"),("R809","RNCF0603TKW1K00"),("R810","ERA-3VEB7501V"),
        ("R808","CRCW060322K0FKEA"), ("U1402","TPS3808EG33DBVRQ1"),
        ("R1405","RT0603BRB07180KL"), ("R1406","RT0603BRB07180KL"), ("C1410","GCM188R71H104KA57D"),("R818","CRCW060322K0FKEA"),("C138","C0805X223J5GECAUTO"),
        ("R811","TNPW06034K53BEEA"),("R812","PLTU0805U1003LST5"),("R813","RNCF0603TKW10K0"),
        ("R814","RN73H1JTTD3322A05"),("R815","RNCF0603TKW10K0"),("R816","TNPW060340K2BEEA"),
        ("R817","RNCF0603TKW10K0"),("C170","C0603C221F5GACAUTO"),("R138","RNCF0603BTE15R8"),
        ("R140","RC0603FR-07680KL"),("C141","GRM1885C1H222JA01D"),("C132","C0603C152F5GACAUTO"),("C135","GCM1885C1H151FA16D"),("C810","GCM1885C1H471FA16D"),("R135","RTT032005FTP"),
        ("C802","C0603X472F5GACAUTO"),("C805","C0603X472F5GACAUTO"),("R174","AR05BTCW4003"),("R155","RNCF0805TKY12K7"),("U405","TPS70936DBVR"),
        ("C407","PHV-5R4V474-R"),("U401","PA1616D"),("U202","TPS3808EG33DBVRQ1"))),
        "wrong power or GNSS design")
    require(all(parts[r]["MPN"]==m for r,m in (
        ("U1001","MCP2518FDT-E/SL"),("R1001","CRCW060310K0FKEA"),
        ("R1002","CRCW06031K00FKEA"),("R1003","CRCW060310K0FKEA"),
        ("J1201","USB4105-GF-A"),("D1201","TPD2EUSB30ADRTR"),
        ("R1201","CRCW06035K10FKEA"),("R1202","CRCW06035K10FKEA"),
        ("R1203","CRCW060322R0FKEA"),("R1204","CRCW060322R0FKEA"),
        ("U1201","TLV3012BIDBVR"))),"wrong A04 interface population")
    require(parts["C134"]["Footprint"]=="RevB:E920_MURATA_GCM21" and
            all(parts[r]["LCSC"]=="C482209" and parts[r]["Footprint"]=="RevB:E920_CRCW0402"
                for r in ("R1007","R1008","R1009","R1010")) and
            all(parts[r]["LCSC"]==code for r,code in (
                ("C811","C20042082"),("C802","C2404500"),("C805","C2404500"),
                ("R811","C2075111"),("R816","C2088702"),("R821","C1696796"),("R812",""),
                ("R133","C4071841"),("R814","C4071841"),("R810","C4332029"),
                ("L121","C1331247"),("D122","C7507867"),("C134","C17345338"),("C810","C3907937"))),
            "wrong E920 part code or 0805 pattern")
    pins={(v.get("ref"),v.get("pin")):n.get("name") for n in net.iterfind("nets/net") for v in n.findall("node")}
    require(board_pins==pins,"native terminal net mismatch")
    # Compare actual polarity landmarks in the unmirrored board frame.
    # A trial D1111 rotated by 180 degrees has the same netlist.
    for ref,side,dx,dy,kat,an in (
        ("D1111","F",-6800000,0,"DISPLAY_RECTIFIED","DISPLAY_FUSED_RAW"),
        ("D105","F",0,6800000,"REV_BLOCKED_12V","GND"),
        ("D122","B",-2800000,0,"5V_SUP_BIAS","GND")):
        item=footprints[ref]
        pads=unique([(k,(net,x,y))for k,net,x,y in item["pads"]])
        require(item["side"]==side and pads.keys()=={"1","2"} and
                (pads["1"][0],pads["2"][0])==(kat,an) and
                (pads["1"][1]-pads["2"][1],pads["1"][2]-pads["2"][2])==(dx,dy),
                "wrong polarity landmark "+ref)
    require({rp for rp,signal in pins.items() if signal=="3V3_SERIES"}=={("R153","2"),("R177","1")},
            "wrong series boundary")
    for ref,pin,node in (("R153","1","3V3_SOURCE"),("R177","2","+3V3"),
                         ("R140","1","5V_VIN"),("R140","2","5V_EN"),
                         ("C141","1","5V_UV_RELEASE"),("C141","2","GND"),
                         ("C170","1","3V3_SOURCE"),("C170","2","3V3_FB_ADJ"),
                         ("R174","1","GND"),("C139","1","5V_SOURCE"),("C139","2","5V_FB"),
                         ("U405","1","3V3_VIN"),("U405","5","GPS_CHARGE_3V6"),
                         ("U405","3","CORE_RAILS_GOOD"),("U801","5","unconnected-(U801-QOD-Pad5)"),
                         ("U801","6","SD_3V3"),("C805","2","+3V3"),("C805","1","SD_SLEW"),("C802","2","+3V3"),("C802","1","SD_SLEW"),
                         ("R809","1","GND"),("R809","2","SD_3V3"),("Q121","2","5V_EN"),
                         ("Q121","1","5V_UV_RELEASE"),("R174","2","3V3_FB_ADJ"),("R412","1","/GPS/GPS_STORE"),
                         ("R412","2","/GPS/VBACKUP"),("U401","4","/GPS/VBACKUP")):
        require(pins.get((ref,pin))==node,"wrong pin binding "+ref+"."+pin)
    require(parts["U801"]["MPN"]=="TPS22917DBVR","wrong SD switch")
    require(parts["R810"]["Footprint"]=="RevB:E920_ERA3V_0603" and parts["R810"]["LCSC"]=="C4332029","wrong Panasonic SD pulldown land or code")
    require(parts["R812"]["Footprint"]=="RevB:E920_PLTU0805" and
            all(parts[k]["Footprint"]=="RevB:E920_RN73H_1J" for k in ("R133","R814")) and
            all(parts[k]["Footprint"]=="RevB:E920_GCM18_C0G" for k in ("C810","C811")) and
            parts["R821"]["Footprint"]==parts["R1404"]["Footprint"]=="RevB:E912_CPF_0603" and
            all(parts[r]["Footprint"]=="RevB:E920_TNPW_0603" for r in ("R811","R816")) and
            all(parts[k]["Footprint"]=="RevB:R_0603_1608Metric" and parts[k]["LCSC"]=="C2482678" and
                parts[k]["MPN"]=="RNCF0603TKW10K0" for k in ("R123","R132","R185","R813","R815","R817","R819","R820")),
            "wrong warning footprint or identity")
    # Keep the entire revised land population pinned, including three single-use
    # 1608 variants retired by this ECO. Matching erroneous CAD and inventory
    # would otherwise evade a parity-only screen.
    land_groups={
        "CGA3":"C1211 C139","CGA4":"C101 C1103 C1104 C1111 C123","GRM32":"C121 C122",
        "KEMET_0603":"C132 C170 C178 C802 C805","KEMET_0805":"C138 C1408 C801",
        "KEMET_1210":"C1102","TNPW_0603":"R811 R816",
        "MURATA_1608":("C1003 C1005 C1006 C1101 C1105 C1201 C1202 C1203 C1212 C124 C1301 C1302 "
                       "C133 C135 C1403 C141 C1410 C152 C153 C154 C158 C161 C177 C202 C205 C301 "
                       "C403 C404 C405 C406 C502 C513 C523 C531 C532 C601 C804 C806 C807 C808 "
                       "C809 C901 C903 C905 C906 C911 C913 C921 C923 C931 C933")}
    require(sum(len(group.split()) for group in land_groups.values())==71,"revised land count")
    for suffix,group in land_groups.items():
        name="RevB:E920_"+suffix
        expected=set(group.split())
        require(expected=={r for r,v in parts.items() if v["Footprint"]==name}==
                {r for r,v in footprints.items() if v["Footprint"]==name},"wrong updated land "+suffix)
    require(parts["U151"]["Footprint"]=="RevB:E920_RTE0016F" and
            parts["U151"]["LCSC"]=="C1855839" and
            all(parts[r]["Footprint"]=="RevB:R_0805_2012Metric" for r in ("R155","R157","R174","R175")),
            "wrong RTE land or mapping")
    for key,expected in {"SENSOR_ENABLE":"U1402.1 R1405.2 R1406.1 U1401.14",
                         "/Power_5V/5V_UV_MID":"R133.2 R185.1",
                         "/Storage/SD_Interlock/INPUT_MON_MID":"R812.2 R819.1",
                         "/Storage/SD_Interlock/SD_REF_MID":"R814.2 R820.1",
                         "/Storage/SD_Interlock/MON_RETURN":"R813.2 R821.1",
                         "3V3_BOOT":"C154.1 U151.13","3V3_SS":"C153.1 U151.9",
                         "3V3_COMP":"C178.1 R183.1 U151.7","3V3_RT":"R175.1 U151.8",
                         "/Power_3V3/3V3_COMP_ZERO":"C177.1 R183.2",
                         "3V3_BUCK_ENABLE":"R166.2 R167.1 U151.15",
                         "3V3_ENABLE":"Q153.1 R159.2 R166.1",
                         "3V3_FB_ADJ":"C170.2 R155.2 R156.1 R157.2 R174.2 U151.6",
                         "3V3_SW":"C154.2 L151.1 U151.10 U151.11 U151.12"}.items():
        require({ref+"."+pin for (ref,pin),signal in pins.items() if signal==key}==set(expected.split()),
                "wrong regulator net "+key)
    for key,expected in {
            "/ESP32/MOSI_OUT":"R1007.1 U201.19", "CAN2_MOSI":"R1007.2 U1001.11",
            "/ESP32/SCK_OUT":"R1008.1 U201.20", "CAN2_SCK":"R1008.2 U1001.10",
            "/Expansion_CAN/SDO_OUT":"R1009.2 U1001.12","CAN2_MISO":"R1009.1 U201.21",
            "/ESP32/CS_OUT_N":"R1010.1 U201.33","CAN2_CS_N":"R1003.2 R1010.2 U1001.13"}.items():
        require({ref+"."+pin for (ref,pin),signal in pins.items()if signal==key}==set(expected.split()),
                "wrong SPI net "+key)
    for key,expected in {
            "CAN2_INT_N":"R1001.2 R1002.1 U1001.4","CAN2_INT_MCU":"R1002.2 U201.22",
            "USB_CC1":"J1201.A5 R1201.1","USB_CC2":"J1201.B5 R1202.1",
            "USB_DM":"D1201.2 J1201.A7 J1201.B7 R1203.2","USB_DM_MCU":"R1203.1 U201.13",
            "USB_DP":"D1201.1 J1201.A6 J1201.B6 R1204.2","USB_DP_MCU":"R1204.1 U201.14",
            "USB_HOST_VBUS":"J1201.A4 J1201.A9 J1201.B4 J1201.B9 R1205.1",
            "USB_REF":"C1202.1 U1201.4 U1201.5","USB_VBUS_DIV":"C1201.1 R1205.2 R1206.1 U1201.3",
            "USB_VALID_OUT":"R1207.1 U1201.1","USB_VBUS_VALID":"R1207.2 U201.38"}.items():
        require({ref+"."+pin for (ref,pin),signal in pins.items() if signal==key}==set(expected.split()),
                "wrong A04 interface net "+key)
    for key,expected in {"GPS_CHARGE_3V6":"C409.1 R413.1 R414.1 U405.5",
                         "/GPS/GPS_STORE":"C407.1 R412.1 R413.2",
                         "/GPS/VBACKUP":"C406.1 R412.2 U401.4"}.items():
        require({ref+"."+pin for (ref,pin),signal in pins.items() if signal==key}==set(expected.split()),
                "wrong backup net "+key)
    monitored={
        "U405":"3V3_VIN GND CORE_RAILS_GOOD unconnected-(U405-NC-Pad4) GPS_CHARGE_3V6",
        "R413":"GPS_CHARGE_3V6 /GPS/GPS_STORE", "C409":"GPS_CHARGE_3V6 GND",
        "C407":"/GPS/GPS_STORE GND", "R412":"/GPS/GPS_STORE /GPS/VBACKUP", "C406":"/GPS/VBACKUP GND",
        "U1402":"SENSOR_ENABLE GND CORE_RAILS_GOOD unconnected-(U1402-CT-Pad4) +3V3 +3V3",
        "R1405":"CORE_RAILS_GOOD SENSOR_ENABLE","R1406":"SENSOR_ENABLE GND","C1410":"+3V3 GND",
        "U151":"3V3_VIN 3V3_VIN GND GND GND 3V3_FB_ADJ 3V3_COMP 3V3_RT 3V3_SS 3V3_SW 3V3_SW 3V3_SW 3V3_BOOT CORE_RAILS_GOOD 3V3_BUCK_ENABLE 3V3_VIN GND",
        "R183":"3V3_COMP /Power_3V3/3V3_COMP_ZERO","C177":"/Power_3V3/3V3_COMP_ZERO GND",
        "C178":"3V3_COMP GND","C153":"3V3_SS GND","C154":"3V3_BOOT 3V3_SW",
        "R165":"3V3_SOURCE 3V3_DISCHARGE_DRAIN","R184":"3V3_SOURCE 3V3_DISCHARGE_DRAIN",
        "C132":"5V_EN GND","C135":"5V_UV_RELEASE 5V_UV_SENSE","R135":"5V_UV_RELEASE 5V_UV_SENSE",
        "R133":"5V_VIN /Power_5V/5V_UV_MID","R185":"/Power_5V/5V_UV_MID 5V_UV_SENSE","R134":"5V_UV_SENSE GND","C134":"5V_UV_SENSE GND","C179":"3V3_SOURCE GND",
        "R155":"3V3_SOURCE 3V3_FB_ADJ","R157":"3V3_SOURCE 3V3_FB_ADJ",
        "R159":"/Power_3V3/RUN 3V3_ENABLE","R166":"3V3_ENABLE 3V3_BUCK_ENABLE",
        "R167":"3V3_BUCK_ENABLE GND",
        "R126":"5V_EN GND", "R128":"5V_SOURCE +5V", "R131":"C131_RETURN GND", "R136":"C136_RETURN GND",
        "R175":"3V3_RT GND", "R176":"C175_RETURN GND", "R177":"3V3_SERIES +3V3", "C175":"3V3_VIN C175_RETURN", "R414":"GPS_CHARGE_3V6 GND",
        "C138":"5V_SS GND", "R808":"SD_POWER_EN GND", "R818":"SD_CLK GND",
        "R810":"SD_SWITCH_ON GND", "R811":"SD_SWITCH_ON SD_BUS_ON", "R812":"5V_VIN /Storage/SD_Interlock/INPUT_MON_MID",
        "R819":"/Storage/SD_Interlock/INPUT_MON_MID INPUT_MON","C811":"INPUT_MON GND",
        "R813":"INPUT_MON /Storage/SD_Interlock/MON_RETURN","R821":"/Storage/SD_Interlock/MON_RETURN GND",
        "D122":"5V_SUP_BIAS GND","C810":"SD_REF GND","R814":"+3V3 /Storage/SD_Interlock/SD_REF_MID","R820":"/Storage/SD_Interlock/SD_REF_MID SD_REF", "R815":"SD_REF GND", "R816":"SD_3V3 CARD_MON", "R817":"CARD_MON GND",
        "D802":"+3V3 SD_3V3 SD_MUX_VDD", "U801":"+3V3 GND SD_SWITCH_ON SD_SLEW unconnected-(U801-QOD-Pad5) SD_3V3",
        "U802":"SD_BUS_ON SD_CLK_LINK SD_CLK SD_BUS_ON SD_CMD SD_CMD_CARD GND SD_DAT0_CARD SD_DAT0 SD_BUS_ON SD_SWITCH_ON SD_ARM SD_POWER_EN SD_MUX_VDD",
        "U803":"SD_CLOCK_REQ GND +3V3 SD_ARM +3V3 SD_CLEAR_N",
        "U804":"CORE_RAILS_GOOD SD_REF INPUT_MON GND CARD_MON SD_REF SD_BUS_ON +3V3",
        "U805":"CORE_RAILS_GOOD GND SD_POWER_EN SD_CLOCK_REQ +3V3 SD_CLEAR_N",
        "C806":"SD_MUX_VDD GND", "C807":"+3V3 GND", "C808":"+3V3 GND", "C809":"+3V3 GND"}
    for ref,values in monitored.items():
        require({pin:v for (r,pin),v in pins.items() if r==ref}==
                {str(i):v for i,v in enumerate(values.split(),1)},"wrong warning or power pins "+ref)
    rows=[]
    positions=[]
    for ref,a in sorted(parts.items()):
        c=components[ref]
        info={f.get("name"):f.text or "" for f in c.findall("fields/field")}
        info.update(Reference=ref,Value=c.findtext("value"),Footprint=c.findtext("footprint"),
                    dnp=c.find("property[@name='dnp']") is not None)
        f=footprints[ref]
        for key in ("Reference","MPN","Manufacturer","Value","Footprint","Assembly","dnp"):
            require(a.get(key)==info.get(key)==f.get(key),f"native mismatch {ref} {key}")
        assembly=a.get("Assembly","")
        if a["dnp"]:
            assembly="DNP"
        elif assembly in ("","BARE PCB","BARE_PCB"):
            require(assembly or ref in ("TP1001","TP1301"),"unclassified "+ref)
            assembly="BARE_PCB"
        else:
            require(assembly in ("OWNER","FACTORY_SMT","FACTORY_THT") and
                    a.get("MPN") and a.get("Manufacturer"),"missing component identity "+ref)
        if assembly!="BARE_PCB":
            require(("exclude_from_pos_files" in f["attr"])==(assembly in ("OWNER","DNP")),
                    "incorrect native position exclusion "+ref)
        if assembly.startswith("FACTORY_"):
            require("exclude_from_bom" not in f["attr"] and a.get("LCSC")==info.get("LCSC","")==f.get("LCSC",""),
                    "incorrect factory mapping "+ref)
        row={key:a.get(key,"") for key in ("Reference","MPN","Manufacturer","Value","Footprint")}
        row.update(Assembly=assembly,side=f["side"])
        rows.append(row)
        if assembly=="FACTORY_SMT":
            positions.append([ref,f["side"],a["Footprint"]])
    require([r["Reference"] for r in rows if r["Assembly"]=="OWNER"]==["U401"] and
            parts["C407"]["Assembly"]=="FACTORY_THT","owner split or C407 assembly")
    require(Counter(x["Assembly"] for x in rows)==COUNTS and len(rows)==457,"unexpected population")
    audit_factory(rows,footprints,parts)
    return rows,positions


def factory_identity():
    tables={name:pin(FACTORY/(name+"-HOLD.csv")) for name in TABLES}
    model_tree={p.name:pin(p) for p in MODELS.glob("*.step")}
    tables["step_sources"]=sha256(serial(model_tree)).hexdigest()
    return tables


def landmarks(ref,mark,footprint,role):
    """Bind both faces, axes, fitted CAD files and all numbered pad witnesses."""
    x,y,*degrees=map(float,footprint["placement"])
    angle=(degrees or [0])[0]
    rad=math.radians(angle)
    face=footprint["side"]
    plane,n=(1.56,1) if face=="F" else (-.12,-1)
    files=footprint["step"]
    names=[Path(f).name for f in files]
    require(files and all(f=="${KIPRJMOD}/models/"+name and name.endswith(".step")
            for f,name in zip(files,names)),"wrong native model "+ref)
    pad="A1" if ref=="J1201" else "1"
    pins=sorted(footprint["pads"])
    anchors=[p for p in pins if p[0]==pad]
    require(len(anchors)==1,"wrong reference pad "+ref)
    _,net,u,v=anchors[0]
    require(mark["role"]==role and mark["face"]==face and
            abs(float(mark["origin_x_mm"])-x)<5.1e-7 and abs(float(mark["origin_y_mm"])+y)<5.1e-7 and
            float(mark["angle_deg"])%360==angle%360 and float(mark["step_plane_mm"])==plane and
            float(mark["step_normal_z"])==n and abs(float(mark["axis_x"])-math.cos(rad))<2e-8 and
            abs(float(mark["axis_y"])-math.sin(rad))<2e-8 and
            mark["reference_pad"]==pad and mark["pad_net"]==net and int(mark["numbered_pads"])==len(pins) and
            float(mark["pad_x_mm"])==u/1e6 and float(mark["pad_y_mm"])==v/1e6 and
            mark["terminal_sha256"]==sha256(json.dumps(pins).encode()).hexdigest() and
            mark["review_models"]==" ".join(names) and mark["model_sha256"]==" ".join(pin(MODELS/f) for f in names),
            "wrong placement evidence "+ref)
    require(0<float(mark["gap_at_50um_1deg_mm"])<=float(mark["body_mm"]) and
            0<=float(mark["swept_gap_mm"])<=float(mark["body_mm"]) and
            float(mark["gap_at_100um_2deg_mm"])<=float(mark["gap_at_50um_1deg_mm"]) and
            float(mark["screen_height_mm"])>0,"inconsistent clearance "+ref)
    if ref=="J401":
        require((x,y,u,v)==(65.775,8.8,64250000,-8800000),"wrong U.FL origin")


def audit_factory(rows,footprints,parts):
    """Compare issued review tables to independent board, netlist and exact-part parsing."""
    def table(name,k="ref"):
        with (FACTORY/(name+"-HOLD.csv")).open(newline="") as src:
            result=unique([(r[k],r)for r in csv.DictReader(src,strict=True)])
        require(all(r["status"]=="HOLD" for r in result.values()),"unexpected factory status")
        return result
    header=table("header-setback")
    profile=set("F1 J701 J702 J703 J704 J705 J706".split())
    require(set(header)==profile and sum(int(g["contacts"])for g in header.values())==42,"wrong header pattern")
    for ref,g in header.items():
        require(float(g["limit_mm"])==10.16 and float(g["axial_spare_mm"])>0 and float(g["side_spare_mm"])>0
                and abs(10.16-float(g["pin1_setback_mm"])-float(g["guard_mm"])-float(g["axial_spare_mm"]))<1.1e-6,
                "wrong edge setback "+ref)
    with (FACTORY/"contact-pattern-HOLD.csv").open(newline="") as src:
        actual=list(csv.DictReader(src,strict=True))
    keys=("x_mm","y_mm","local_x_mm","local_y_mm","bore_x_mm","bore_y_mm","land_x_mm","land_y_mm")
    require(len(actual)==63 and {r["ref"]for r in actual}==profile|{"C407","J202","J203","J1201"},
            "wrong gauge population")
    for ref in profile|{"C407","J202","J203","J1201"}:
        observed=[]
        for b in actual:
            if b["ref"]!=ref:
                continue
            observed.append((b["pin"],b["net"],b["kind"],*(float(b[k])for k in keys),b["shape"],
                             float(b["mask_top_mm"]),float(b["mask_bottom_mm"])))
            for face in ("top","bottom"):
                ring=float(b[face+"_mask_ring_mm"])
                ideal=(float(b["land_x_mm"])-float(b["bore_x_mm"]))/2+float(b["mask_"+face+"_mm"])
                require(ideal-.005002<=ring<=ideal+.000001 and b["status"]=="HOLD","wrong hole mask "+ref)
        require(sorted(observed)==sorted(footprints[ref]["bores"]),"wrong connector geometry "+ref)
    with (FACTORY/"pad-process-HOLD.csv").open(newline="") as src:
        pairs=list(csv.DictReader(src,strict=True))
    expected={("J1201."+n,"J1201.S1"):"common GND pour" for n in ("A1","A12","B1","B12")}
    expected.update({("U1401."+a,"U1401."+b):"verify SMD process" if a=="10" else
                       "intentional joined opening" for a,b in (("7","8"),("10","9"),("10","11"),("12","13"))})
    require(len(pairs)==8 and {(r["first"],r["second"]):r["disposition"]for r in pairs}==expected,
            "wrong 2 oz pad pairs")
    for r in pairs:
        rear=r["first"].startswith("J1201")
        require(r["face"]==("B" if rear else "F") and r["status"]=="HOLD" and
                r["common_net"]==str(r["disposition"]!="verify SMD process") and
                float(r["native_copper_mm"])==(.15 if r["disposition"]=="intentional joined opening" else .16) and
                float(r["nominal_mask_mm"])==(.32 if rear else .25 if r["disposition"]=="intentional joined opening" else .26) and
                float(r["min_web_face_mm"])==(.20 if rear else .15) and
                float(r["min_other_net_face_mm"])>=.09 and
                (float(r["joint_GND_spare_mm"])>.070 if rear else r["joint_GND_spare_mm"]==""),
                "wrong 2 oz pad process")
    with (FACTORY/"contact-gauges-HOLD.csv").open(newline="") as src:
        gauges=list(csv.DictReader(src,strict=True))
    results=unique([((g["feature"],g["trial"]),g) for g in gauges])
    require(len(results)==53 and all(g["status"]=="HOLD" and g["conditions"] for g in gauges),
            "wrong gauge status")
    for part,spare,fit in (("Molex",.066,.015),("Wurth",.051,.01502525),
                           ("GCT14",.011,.03473225),("GCT17",.011,.03346728)):
        for label,value in (("registered size",spare),("registered fixture",fit)):
            g=results.get((part,label))
            require(g and g["category"]=="conditional" and float(g["margin_mm"])==value,
                    "wrong registered gauge "+part)
        for label in ("published size stress","published minimum"):
            g=results.get((part,label))
            require(g and g["category"]=="adverse" and float(g["margin_mm"])<0,
                    "missing adverse gauge "+part)
    for part,label,value in (
             ("C407","floating fixture",.06753707),("C407","rear edge",.55468681),
             ("C407","two degree",-.02342345),("C407","datum only",-.03281802),
             ("GCT assembly","registered shell",.01641864),
             ("GCT assembly","half-degree rigid shell",-.01395330),
             ("GCT assembly","double error",-.00197669)):
        g=results.get((part,label))
        require(g and g["category"]==("conditional" if value>0 else "adverse") and
                float(g["margin_mm"])==value,"wrong insertion envelope "+part)
    pos=table("positions")
    marks=table("landmarks")
    proc=table("process")
    films=table("stencil")
    with (FACTORY/"via-drills-HOLD.csv").open(newline="") as src:
        via=list(csv.DictReader(src,strict=True))
    by_drill={"/".join(f"{float(v[k]):.6f}" for k in ("x_mm","y_mm","drill_mm")):v for v in via}
    require(len(via)==len(by_drill)==70,"wrong print drill inventory")
    marked={}
    for ref,f in films.items():
        ids=f["wide_drill_xy_d_mm"].split()
        require(bool(ids)==(float(f["nearest_uncapped_bore_mm"] or '1')<=.056+.065+math.hypot(.075,.075)),
                "lost print risk "+ref)
        for drill_key in ids:
            require(drill_key in by_drill and drill_key not in marked,"wrong print drill "+ref)
            marked[drill_key]=f["face"]+"."+ref
    require(len(marked)==7 and Counter(v["recommended_process"] for v in via)==
            {"fill and cap":57,"confirm tent or cap":13},"wrong guarded cap counts")
    mask_extra={
        "28.733600/18.209500/0.300000":("GND",.0836),
        "78.730000/64.640000/0.300000":("SD_3V3",.080)}
    require(mask_extra.keys()<=by_drill.keys() and not mask_extra.keys()&marked.keys(),
            "missing mask exception")
    ordinary=[]
    for drill_key,v in by_drill.items():
        extra=mask_extra.get(drill_key)
        require(v["mask_90_extra"]==("top" if extra else ""),"wrong 90 um disposition")
        if extra:
            require(v["top"]==v["process"]=="confirm tent or cap" and v["bottom"]=="" and
                    (v["net"],float(v["top_gap_mm"]))==extra,"lost adverse 90 um result")
        if v["recommended_process"]=="confirm tent or cap":
            for face in ("top","bottom"):
                if v[face]:
                    gap=float(v[face+"_gap_mm"])
                    require(v[face]=="confirm tent or cap" and .090<=gap<=.101,
                            "ordinary via mask clearance")
                    ordinary.append(gap)
        require(v["wide_print_risk"]==marked.get(drill_key,"") and
                v["recommended_process"]==("fill and cap" if drill_key in marked or extra else v["process"]),
                "wrong drill protection")
        if drill_key in marked:
            require(v["process"]=="confirm tent or cap" and
                    v[{"F":"top","B":"bottom"}[marked[drill_key][0]]]=="confirm tent or cap",
                    "wrong print side")
    require(len(ordinary)==13 and min(ordinary)==.095,"ordinary via mask inventory")
    spi=table("spi")
    require(set(spi)=={"R1007","R1008","R1009","R1010"},"missing SPI sites")
    for ref,r in spi.items():
        require(r["source_pad"]==("2" if ref=="R1009" else "1") and r["status"]=="HOLD" and
                {k:net for k,net,x,y in footprints[ref]["pads"]}=={"1":r["pad1"],"2":r["pad2"]} and
                footprints[ref]["side"]=="F","wrong SPI termination "+ref)
        a,b=(float(r[k]) for k in ("copper1_in_r1_mm2","copper2_in_r1_mm2"))
        require(.35<a<=3.142 and .35<b<=3.142 and
                abs(max(a,b)/min(a,b)-float(r["copper_ratio"]))<.000005 and
                .355<float(r["cut_mm2"])<.356 and 1.344<float(r["ar115"])<1.346 and
                .010<float(r["initial_stripe_spare_mm"])<.011 and
                .014<float(r["adverse_stripe_spare_mm"])<.015,"wrong SPI copper or paste "+ref)
    lots=table("lots","mpn")
    leads=table("requests","mpn")
    fit={r["Reference"] for r in rows if r["Assembly"].startswith("FACTORY_")}
    dry={r["Reference"] for r in rows if r["Assembly"] in ("OWNER","DNP")}
    require(dry==set("C203 D1203 R306 R1006 R1217 U401".split()),"wrong dry population")
    require(marks.keys()==fit|{"U401"},"wrong placement witnesses")
    require(pos.keys()==fit and proc.keys()==fit|dry and films.keys()==dry|{r["Reference"]for r in rows
            if r["Assembly"]=="FACTORY_SMT"},"wrong factory population")
    require(lots.keys()==leads.keys()=={parts[r]["MPN"] for r in fit} and len(lots)==186,"wrong factory parts")
    for r in rows:
        ref,role=r["Reference"],r["Assembly"]
        if ref in marks:
            landmarks(ref,marks[ref],footprints[ref],role)
        else:
            require(not footprints[ref]["step"],"unexpected mechanical model "+ref)
        if role=="BARE_PCB":
            continue
        require((proc[ref]["role"],proc[ref]["face"])==(role,r["side"]),"wrong factory process "+ref)
        stage,passes=({"F":(2,1),"B":(1,2)}[r["side"]] if role=="FACTORY_SMT" else
                      {"FACTORY_THT":(3,0),"OWNER":(4,0),"DNP":(0,0)}[role])
        require((int(proc[ref]["stage"]),int(proc[ref]["oven_passes"]))==(stage,passes)
                and int(proc[ref]["joints_after_smt"])==(4 if ref=="J1201" else
                len(footprints[ref]["pads"]) if role=="FACTORY_THT" else 0),
                "wrong assembly sequence "+ref)
        require(proc[ref]["inverted_support"]==("positive" if ref in
                {"L151","C131","C136","C507","J1201"} else "check retention" if stage==1 else ""),
                "wrong inverted support "+ref)
        if ref in films:
            f=films[ref]
            raw,excluded,final=(int(f[k]) for k in ("raw","excluded","finished"))
            shared=4 if ref=="J1201" else 0
            require(int(f["physical_cuts"])==final-shared and int(f["raw_cuts"])==raw-shared and
                    0<=float(f["native_max_delta_um"])<=.15,"wrong physical stencil "+ref)
            if ref=="C134":
                require(f["face"]=="B" and final==2 and
                        abs(float(f["paste_mm2"])-1.767403)<.00001 and
                        float(f["inset3_centroid_disk_mm"])==.694,
                        "C134 custom land or stencil")
            if ref in ("U121","U151","U152"):
                target={"U151":4.547604,"U121":11.259421,"U152":2.952238}[ref]
                require(abs(float(f["paste_mm2"])-target)<.00001,"thermal stencil "+ref)
            if final and ref in fit:
                t=115 if f["face"]=="F" else 125
                require(float(f["cut_perimeter_mm"])>0 and float(f["inset3_centroid_disk_mm"])>.080 and
                        0<float(f["inset3_area_mm2"])<float(f["paste_mm2"]) and
                        float(f["inset3_foil_at_ratio066_um"])>t and float(f["web_mm"])>.006,
                        "stencil sensitivity "+ref)
            fields=("nominal_exposed_fraction","common_print_fraction","adverse_print_fraction",
                    "other_opening_mm","other_net_mm","nearest_uncapped_bore_mm")
            if final:
                nominal,common,adverse,opening,copper,bore=(float(f[k])for k in fields)
                require(0<adverse<=common<=nominal<=1 and .112<opening<=.301
                        and .107<copper<=.301 and .119<bore<=.301,
                        "print registration "+ref)
            else:
                require(not any(f[k] for k in fields),"unexpected dry registration "+ref)
            require((f["role"],f["face"])==(role,r["side"]) and raw>0 and raw==final+excluded and
                    excluded==(raw if ref in dry else 4 if ref=="J1201" else 0) and
                    bool(final)==(ref in fit) and (ref!="J1201" or final==16),"wrong dry film "+ref)
        if ref in fit:
            x,y,*angle=map(float,footprints[ref]["placement"])
            g=pos[ref]
            require((g["mpn"],g["role"],g["side"],g["native_footprint"])==
                    (r["MPN"],role,{"F":"top","B":"bottom"}[r["side"]],r["Footprint"]) and
                    not g["jlc_rotation_deg"] and abs(float(g["x_mm"])-x)<0.00000051 and
                    abs(float(g["y_mm"])+y)<0.00000051 and
                    float(g["native_rotation_deg"])%360==(angle or [0])[0]%360,"wrong placement "+ref)
    require([sum(int(f[k]) for f in films.values())for k in ("raw","excluded","finished")]==[1238,35,1203],
            "wrong factory film totals")
    for m,lot in lots.items():
        refs=sorted(r for r in fit if parts[r]["MPN"]==m)
        q=leads[m]
        require(lot["refs"]==q["refs"]==" ".join(refs) and all(
            parts[r]["Manufacturer"]==lot["maker"]==q["maker"] and parts[r]["LCSC"]==lot["catalog_lead"]==q["code"]
            and parts[r]["Assembly"]==lot["assembly"] for r in refs) and
            int(lot["per_start"])==len(refs) and all(int(lot[k])==int(q[k])==25*len(refs) for k in ("A_net","B_net")),
            "wrong factory demand "+m)


def provenance():
    """Recompute the complete build input ID and match its GR1 header constant."""
    manifest=json.loads(MANIFEST.read_bytes(),object_pairs_hook=unique)
    inputs=[TREE/"firmware/rev1/build.sh",TREE/"firmware/rev1/tools/build_source_id.py"]
    for folder in ("firmware/rev1/cca_telemetry","libraries/NimBLE-Arduino/src"):
        inputs.extend(p for p in (TREE/folder).rglob("*") if p.is_file())
    digest=sha256()
    for p in sorted(inputs):
        digest.update(p.relative_to(TREE).as_posix().encode()+b"\0")
        digest.update(sha256(p.read_bytes()).digest())
    source=digest.hexdigest()
    require(source==CANDIDATE_SOURCE==manifest["input_sha256"] and source!=LEGACY_SOURCE,"stale logger source")
    app=(FW/IMAGE_IDS["logger"]).read_bytes()
    require(sha256(app).hexdigest()==CANDIDATE_APP!=LEGACY_APP and bytes.fromhex(source[:16])[::-1] in app,
            "source ID absent or stale logger app")
    return dict(source_sha=source,source_id=source[:16],manifest_sha=pin(MANIFEST),
                profiles_sha=pin(FW/"flash_check.py"),provisioning_sha=pin(FW/"provisioning-HOLD.json"),
                worker_sha=pin(FW/"worker.csv"))


def captures():
    rows,positions=design()
    out=io.StringIO()
    writer=csv.DictWriter(out,list(rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    bom=out.getvalue().encode()
    stencil=serial(dict(status="HOLD • planning inputs only, no approved paste artwork",
                         board_sha=pin(BOARD),smt=positions,inputs=factory_identity()))
    groups=Counter(r["Assembly"] for r in rows)
    fitted=[r["Reference"] for r in rows if r["Assembly"].startswith("FACTORY_")]
    require(pin(BOARD) not in {pin(ROOT.with_name(v)/"cad/GR86_Rev1.kicad_pcb") for v in ("E913","E917","E918","E919")},"historical board")
    sys.path.insert(0,str(FW))
    from flash_check import PROFILES, validate, read_bundle
    inputs=provenance()
    devices={}
    proof=json.loads((FW/"provisioning-HOLD.json").read_bytes(),object_pairs_hook=unique)["targets"]
    controls=[json.loads((ROOT.with_name(rev)/"inspection/binding-HOLD.json").read_bytes())["images"]
              for rev in ("E918","E919")]
    for target,label in IMAGE_IDS.items():
        sku,mib,_,app,loader,readback=PROFILES[target]
        z=FW/(target+"-blank-HOLD.zip")
        require(pin(ART/label)==app,"logger or display image drift")
        payload=read_bundle(z)
        package,data=validate(target,sku,mib,payload)
        require(proof[target]["manifest"]==package,"provisioning receipt drift")
        partitions=label[:-4]+".partitions.bin"
        require((FW/partitions).read_bytes()==payload[partitions],"partition drift")
        if target=="display":
            require(all(control[target][k]==v for control in controls for k,v in
                    (("profile",sku),("mib",mib),("app_sha",app),("bootloader_sha",loader),("readback_sha",readback))),
                    "unexpected display change")
        require(sha256(data).hexdigest()==readback,"assembled readback drift")
        devices[target]=dict(profile=sku,mib=mib,app_sha=app,bootloader_sha=loader,
                             readback_sha=readback,blank_zip_sha=pin(z),partition_sha=pin(FW/partitions),
                             init_sha=sha256(payload['boot_app0.bin']).hexdigest(),args_sha=package['args_sha256'])
    manifest=dict(status="HOLD",inspection="E9.20",logger_board="B3-E9.20",owner_refs="U401",
                  board_sha=pin(BOARD),netlist_sha=pin(NETS),source_parts_sha=pin(PARTS),
                  parts=sha256(bom).hexdigest(),stencil=sha256(stencil).hexdigest(),
                  reference_sha=sha256(serial(fitted)).hexdigest(),counts=dict(groups),
                  factory_inputs=factory_identity(),factory_qty=len(fitted),backup_part="PHV-5R4V474-R",images=devices,logger_inputs=inputs)
    return {BOM:bom,STENCIL:stencil,BIND:serial(manifest)}


def load():
    b=json.loads(BIND.read_bytes(),object_pairs_hook=unique)
    require(b["status"]=="HOLD" and b["inspection"]=="E9.20" and b["owner_refs"]=="U401"
            and b["logger_board"]=="B3-E9.20" and b["backup_part"]=="PHV-5R4V474-R",
            "wrong inspection design")
    for key,path in (("parts",BOM),("stencil",STENCIL),("board_sha",BOARD),
                     ("netlist_sha",NETS),("source_parts_sha",PARTS)):
        require(pin(path)==b[key],"stale "+key)
    with BOM.open() as f:
        records=list(csv.DictReader(f,strict=True))
    ids=[r["Reference"] for r in records]
    counts=Counter(r["Assembly"] for r in records)
    fitted=[r["Reference"] for r in records if r["Assembly"].startswith("FACTORY_")]
    smt=[[r["Reference"],r["side"],r["Footprint"]] for r in records if r["Assembly"]=="FACTORY_SMT"]
    require(ids==sorted(set(ids)) and not RETIRED.intersection(ids) and
            [r["Reference"] for r in records if r["Assembly"]=="OWNER"]==["U401"] and
            [r["MPN"] for r in records if r["Reference"]=="C407" and r["Assembly"]=="FACTORY_THT"]==[b["backup_part"]],
            "stale reference population")
    require(type(b["factory_qty"]) is int and b["factory_qty"]==len(fitted) and dict(counts)==b["counts"]==COUNTS and len(ids)==457
            and b["reference_sha"]==sha256(serial(fitted)).hexdigest(),"stale reference identity")
    require(b["factory_inputs"]==factory_identity(),"stale factory inputs")
    expected=dict(status="HOLD • planning inputs only, no approved paste artwork",board_sha=b["board_sha"],smt=smt,inputs=b["factory_inputs"])
    require(STENCIL.read_bytes()==serial(expected),"stale stencil population")
    proof=json.loads((FW/"provisioning-HOLD.json").read_bytes(),object_pairs_hook=unique)["targets"]
    for k,n in IMAGE_IDS.items():
        require(pin(ART/n)==b["images"][k]["app_sha"] and
                pin(FW/(k+"-blank-HOLD.zip"))==b["images"][k]["blank_zip_sha"],"stale image "+k)
        require(pin(FW/(n[:-4]+".partitions.bin"))==b["images"][k]["partition_sha"],"stale partition "+k)
        pkg=proof[k]["manifest"]
        pins=[r["sha256"] for r in pkg["images"]]
        actual=b["images"][k]
        require(actual["readback_sha"]==pkg["merged_sha256"] and actual["args_sha"]==pkg["args_sha256"]
                and actual["profile"]==pkg["identity"] and actual["mib"]==pkg["capacity_MiB"]
                and pins==[actual[x+"_sha"] for x in ("bootloader","partition","init","app")],
                "stale package "+k)
    require(b["logger_inputs"]==provenance(),"stale logger provenance")
    return b


def run_fields():
    b=load()
    return dict(inspection=b["inspection"],logger_board=b["logger_board"],board_sha=b["board_sha"],
        logger_sha=b["images"]["logger"]["app_sha"],display_sha=b["images"]["display"]["app_sha"],
        owner_refs=b["owner_refs"],backup_part=b["backup_part"],parts=b["parts"],stencil=b["stencil"],
        reference_sha=b["reference_sha"],design_sha256=pin(BIND),factory_qty=str(b["factory_qty"]))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true",help="update inspection inputs only")
    args=parser.parse_args()
    for p,raw in captures().items():
        if args.write:
            p.write_bytes(raw)
        require(raw==p.read_bytes(),"stale "+p.name)
    b=load()
    print("PASS native board, netlist, full population, reference and both image/readback identities")
    print("FACTORY",b["factory_qty"],"OWNER U401 only",b["counts"],"HOLD")

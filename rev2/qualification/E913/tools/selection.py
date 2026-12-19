"""Authoritative E9.13 selection. Derive from the sealed 17 December offer, never from historical overlays."""
import buck_parts
from timing import uid
import csv
import hashlib
import re
import json
from pathlib import Path

HOME = Path(__file__).resolve().parents[1]
BASE = HOME.parent / "E9"
REVIEW = HOME.parents[1] / "reviews/B3-E9/3e4f6ba"
OFFERS = REVIEW / "jlc/offers"
BASE_HASH = "9e871c72aa24b7dbaab1cf33db1dad3afc6db28422aaa85f488a19a80d0b9f56"
SEALS = {
    "one-owner-BOM-HOLD.csv": "bf3784ca478de9deac760704ba3486a1a63642f19f3acdde98b2dee1434d7756",
    "two-owner-BOM-HOLD.csv": "072b116dc8f2340f097bad7aed660bd5bb2ed24dde098cd6b44e59d80cae32e9",
    "schedule-HOLD.csv": "f1218eb3f65de0ff184bc23e01624e745817c3573e879fb48e1742b577cc41fc",
    "global.csv": "0b3037bd3691aa5673914e090965db5d1dfd081da6dbf3ee236b063294a6884e",
    "library.csv": "626123d632d49b8ab8ab8d3825834dc098af80952c6aa6c85d2069d048f95f81",
}
PROTECTED = {
    "R110": "WSL2512R0330FEA18", "R160": "RN73C2A6K34BTDF", "R503": "RT0603BRD0736K5L",
    "R131": "WSLP0603R0330FEA", "R136": "WSLP0603R0330FEA", "R1205": "RT0603BRD07267KL",
    "L151": "XGL6030-682MEC", "J1201": "USB4105-GF-A", "U1102": "THVD2410DR",
    "R165": "CRM2512-FX-4R70ELF", "C127": "CGA6M1X7S1A336M200AC", "C128": "CGA6M1X7S1A336M200AC",
    "U101": "LTC4367HMS8#TRPBF", "U1103": "LTC4367HMS8#TRPBF", "U122": "LM4030AMF-4.096/NOPB",
    "F101": "0885001.DR", "F1101": "08851.25DR", "F1": "0430451202", "C407": "FMR0H104ZF",
}
# The 11.8k R155 and 4.99k R156 combination remains a load-shed control.
RETAIN = {"R1121":"RT1206BRC07590KL"}
GCM1U=("C1409","C511","C521","C1004","C1106","C1303","C153","C302","C902","C904","C167")
# No public catalog code for these two. A Global intake ID is a separate
# signed, per-return field. It never overrides a catalog identity in CAD.
GLOBAL_INTAKE = {"R155": "RNCF0603TKY4K70", "C407": "FMR0H104ZF"}
GEOMETRY = {
    # Vishay 28950, IPC-7351 reflow row and D/CRCW 20035 reflow.
    "CPF_0603":(.8,1.,.9,.145),
    "TNPW_1206":(1.75,1.15,1.8,.115),
    "TNPW_0805":(1.,.90,1.45,.09),
    "TNPW_0603":(.70,.90,1.,.09),
    "CRCW_0603":(.75,.75,1.,.075),
    "WE_HCI1365":(6.,4.5,5.,.25),
    "TDK_C3216_683":(2.10,1.10,1.45,.11),
    "WSL1206":(1.80,1.65,1.93,.09),
    "CS2012_475":(.90,1.,1.45,.20),
    "MURATA_GCM18_1U":(.70,.65,.75,.065),
    # Inner gap, one axial length, transverse width, corner radius (mm).
    "TDK_C3225_225":(2.08,1.04,2.30,.104),
    "TDK_C1608_682":(.70,.75,.75,.075),
    "KEMET_C0G_0603":(.65,.95,1.,.095),
    "TDK_CGA6_336": (2.08, 1.08, 2.30, .108),
    "SEMCO_3225_J": (1.75, 1.34, 2.78, .22),
    "AVX_TCJ_B":(1.20,1.40,2.80,.12),
    "PANASONIC_C65": (2.1,3.5,1.6,.25),
    "ROHM_KTR03": (1.00,.50,.80,.06),
    "TDK_CGA3_103": (.70,.75,.75,.075),
    "SEMCO_1608": (.68, .76, .85, .076),
    "LITTELFUSE_SMCJ_A": (4.10, 2.50, 3.38, .40),
    "LITTELFUSE_SMCJ_CA": (4.10, 2.50, 3.38, .40),
    "VISHAY_WSL2512_18": (4.06, 1.65, 3.68, .55),
}
GEOMETRY["MURATA_GCM18_1U_I32"]=GEOMETRY["MURATA_GCM18_1U"]
GEOMETRY["SEMCO_1608_EN"]=GEOMETRY["SEMCO_1608"]
GEOMETRY["SEMCO_3225_V"]=GEOMETRY["SEMCO_3225_J"]
# Bounding solids for collision screening, not supplier STEP detail. Local footprint axes in mm.
BOUNDS = {
    "C205":(1.70,.90,.90), "R157":(1.80,1.,.65), "R203":(1.80,1.,.65),
    "U122":(3.,3.05,1.45), "U202":(3.,3.05,1.45),
    "D402":(1.10,.70,.45), "F1":(22.15,13.02,10.),
    **dict.fromkeys(("U151","U501","U1101"),(6.60,5.40,1.20)),
    "D101": (7.10,4.55,1.15),  # E and D max + 0.25 per side for mold flash
    "U401":(16.20,16.20,6.9), "F101":(11.09,4.88,2.9), "F1101":(11.09,4.88,2.9),
    "R128":(3.454,1.854,.889),"R151":(3.454,1.854,.889),"C168":(1.70,.90,.90),"U403":(3.0,3.05,1.45),"R161":(1.80,1.,.65),
    "R168":(1.80,1.,.65),"R162":(1.80,1.,.65),"C159":(3.6,1.9,1.9),"U154":(3.04,2.64,1.22),
    **dict.fromkeys(("C127","C128"),(3.6,2.8,2.2)),
    **dict.fromkeys(("C401","C204","C504","C505","C506","C1401","C1402"),(3.5,2.7,2.7)),
    **dict.fromkeys((*GCM1U,),(1.70,.90,.90)),"C1404":(3.7,3.0,2.1),"C1405":(3.7,3.0,2.1),"C402":(2.2,1.45,1.45),"C503":(2.2,1.45,1.45),"C1407":(2.2,1.45,1.45),
    "R1401":(1.8,1.,.65),"R1403":(1.8,1.,.65),
    **dict.fromkeys(("C103","C129","C1406","C156"),(3.60,2.80,2.50)),
    **dict.fromkeys(("C131","C136"),(7.50,6.80,6.90)),
    **dict.fromkeys(("C130","C134"),(1.80,1.,1.)),
    "L121":(13.30,14.,6.5),"R129":(1.80,1.,.65),
    "C124": (1.70,.90,.90), "C102": (1.70,.90,.90), "C1112": (1.70,.90,.90), "C125": (1.80,1.,1.),
    "C126": (1.80,1.,1.), "C907": (2.2,1.45,1.45), "C407": (11.,7.,12.),
    "L151":(6.71,6.91,3.1), "C501": (3.5,2.8,2.7), "C507":(7.50,6.80,6.9),
    **dict.fromkeys(("R131","R136"),(1.774,1.014,.533)),
    "R134": (1.80,1.,.65), "R124": (1.80,1.,.65), "R137": (1.80,1.,.65),
    "R110": (6.61,3.44,.91), "R1121": (3.35,1.75,.75),
    "U1401": (2.60,3.10,1.), "U1301": (3.10,2.60,1.0),
    "J1201": (9.20,7.60,3.60), "U1102": (6.2,5.,1.75),
    "R165": (6.6,3.4,.80), "R102": (3.5,1.8,.75), "C532": (1.8,1.,1.),
    **dict.fromkeys(("R1205","R503"),(1.8,1.,.65)),
    **dict.fromkeys(("R115","R116"),(1.85,1.,.65)),
    **dict.fromkeys(("C155","C157","C201"),(3.5,2.7,2.7)),
    "C801":(2.3,1.45,1.45),"C166":(3.6,1.9,1.9),"R160":(2.2,1.45,.65),
    **dict.fromkeys(("U101","U1103"),(5.23,3.10,1.10)),
    **dict.fromkeys(("U1201","U1202"),(3.,3.05,1.45)),
    **dict.fromkeys(("Q152","Q153"),(3.10,3.10,1.45)),
    "R153": (1.78,1.02,.54),
    "U121": (6.20,5.,1.75), "U152": (2.1,3.1,.8), "U153": (2.1,3.1,.8),
    "D103": (8.13,6.22,2.62), "D1101": (8.13,6.22,2.62),
    **dict.fromkeys(("R122","R505","R511","R521","R513","R523","R1101"),(2.2,1.45,.75)),
    **dict.fromkeys(("R512","R522","R514","R524","R103","R114","R1122","R1123","R121","R123","R132","R133","R159","R164","R166","R167","R155","R156","R169","R1131","R501","R1213","R1404"),(1.80,1.,.65)),
}

LAND = {
    "D101": "DIODES_POWERDI5_K1",
    "R1404":"CPF_0603","R102":"TNPW_1206","R122":"TNPW_0805","R123":"TNPW_0603",
    **dict.fromkeys(("R159","R164","R166","R167"),"CRCW_0603"),
    "C407":"FMR_5mm_PTH",
    "L121":"WE_HCI1365",
    "Q153":"DIODES_SOT23",
    "R128":"WSL1206","R151":"WSL1206","C168":"SEMCO_1608_EN","U403":"TI_DBV0005A","C159":"TDK_C3216_683","U154":"MAX811M_U4",
    **dict.fromkeys(GCM1U,"MURATA_GCM18_1U"),"C167":"MURATA_GCM18_1U_I32","C1406":"TDK_C3225_225", "C1404":"AVX_TCJ_B","C1405":"AVX_TCJ_B", "C507": "PANASONIC_C65", "R114": "ROHM_KTR03",
    **dict.fromkeys(("C131","C136"),"PANASONIC_C65"),
    **dict.fromkeys(("C125","C126","C130","C134"),"KEMET_C0G_0603"),
    "C156":"TDK_C3225_225","C204":"SEMCO_3225_V","C402":"CS2012_475","C103":"TDK_C3225_225","C129":"TDK_C3225_225",
    "C102":"TDK_C1608_682", "C1112": "TDK_CGA3_103",
    "C127": "TDK_CGA6_336", "C128": "TDK_CGA6_336", "C124": "SEMCO_1608",
    **dict.fromkeys(("C504", "C505", "C506", "C1401", "C1402"), "SEMCO_3225_J"),
    "R110": "VISHAY_WSL2512_18", "D103": "LITTELFUSE_SMCJ_A", "D1101": "LITTELFUSE_SMCJ_CA",
}
# Absolute centers in the native KiCad frame. All routed changes are enumerated in timing.py and winding.py.
CENTERS = {
    "R166":(34.8,-8.,0.),"R167":(39.,-8.,0.),
    "C407":(39.175,-5.63,0.),
    "R401":(36.5,10.2,180),"R128":(68.16,38.,0),"R151":(39.21,1.45,0), "TP121":(72.12,38.08,0),"C168":(30.1,-2.07,180),"C159":(44.875,1.30,-30),"Q153":(50.,43.975,0),
    "C1405":(56.69,66.85,0), "C1406":(45.24,72.10,180),
    "C204":(83.76,5.8,0),"C402":(42.65,6.575,90), "C103":(26.235,21.,0), "C134":(62.89,40.155,180), "C136":(41.55,45.835,90),"R136":(38.65,41.326,180),
    "C124": (51.71, 25.10, 90), "C127": (57.96, 38., 0), "C128": (63.14, 38., 0),
    "C506": (16.06, 21.06, -135), "C1402": (60.18, 54.57, 0),
    "R110": (31.56,16.53,90), "D103": (37.48,37.53,180),
    "C532": (18.80, 25.35, 180), "D501": (71.85, 77.75, 180), "C907": (69.06, 55.455, 0),
}
DRAWING = {
    "D101":"SDT15150V",
    "C156":"2.2u 100V","C204":"10u 50V","C402":"4.7u 25V",
    "Q153":"DMN2056U",
    "R168":"1k / 0.01%","R1403":"1k / 0.01%", "C503":"4.7u 25V", "C1407":"4.7u 25V", "C1404":"47u 10V +1","C1405":"47u 10V +1","C1406":"2.2u 100V", **dict.fromkeys(("C504","C505","C506"),"10u 50V"),
    **dict.fromkeys(GCM1U,"1u 16V"),"C507":"100u 16V", "R114":"620k /1%",
    "R1122":"16.9k 0.1%", "R1123":"16.9k 0.1%", "R1131":"360R 0.1%",
    "C907": "4.7u 25V", "C407": "100mF 5.5V +1", "D1101": "SMCJ24CA",
    "R102": "2M /0.1%", "R103": "105k /0.1%",
    "R153":"50mR 1%","R155":"4.7k 0.01%","R156":"2k 0.01%",
    "C159":"68n C0G","U154":"MAX811M","R162":"4.99k 0.01%","R159": "1k /1%","R164":"6.8k 1%","R166":"2.2k 1%","R167":"4.7k 1%","R128":"20m 1%","R151":"150m 1%","C168":"2.2u 10V","U403":"TPS709 3V3","R161":"931R /0.1%", "R132": "10k /0.1%",
    "U152": "TPS22953", "U153": "TPS22953",
}
GLOBAL = "https://jlcpcb.com/user-center/smtPrivateLibrary/orderParts/?global=1"
JLC = "https://jlcpcb.com/partdetail/"
YAGEO = "https://yageogroup.com/content/datasheet/asset/file/pyu-rt_1-to-0-01_rohs_l"
PTFR = "https://s.resistor.today/shop/products/epdf/PTFR.pdf"
CPF = "https://www.te.com/en/product-9-1879221-1.html"
TVS = "https://www.littelfuse.com/assetdocs/littelfuse_tvs_diode_smcj_datasheet.pdf?assetguid=37388813-0d6d-4329-969b-1aa8b7614ac1"
FUSE = "https://www.littelfuse.com/assetdocs/littelfuse-fuse-885-datasheet?assetguid=F4426CF6-2A53-41B3-B8DA-211F7A44FAD1"
SOURCES = {
    "D101":"https://www.diodes.com/datasheet/download/SDT15150VP5.pdf",
    "Q153":"https://www.diodes.com/datasheet/download/DMN2056U.pdf",
    "R505": YAGEO, "C507":"https://industrial.panasonic.com/cdbs/www-data/pdf/AAB8000/ast-ind-134270.pdf",
    "U121": "https://www.ti.com/lit/ds/symlink/lm5164.pdf",
    "U122": "https://www.ti.com/lit/ds/symlink/lm4030.pdf",
    **dict.fromkeys(("U152", "U153"), "https://www.ti.com/lit/ds/symlink/tps22953.pdf"),
    **dict.fromkeys(("C127", "C128"), "https://product.tdk.com/en/search/capacitor/ceramic/mlcc/info?part_no=CGA6M1X7S1A336M200AC"),
    "C407": "https://search.kemet.com/download/specsheet/FMR0H104ZF",
    "U151": "https://www.ti.com/lit/ds/symlink/lm63625-q1.pdf",
    "C501": "https://www.murata.com/en-us/products/productdetail?partno=GRM32ER71A476KE15L",
    "C1112":"https://product.tdk.com/en/search/capacitor/ceramic/mlcc/info?part_no=CGA3E2X7R2A103KT0Y0N",
    "C124": "https://product.samsungsem.com/mlcc/CL10B222KB8NNN.do",
    **dict.fromkeys(("C1401", "C1402"), "https://product.samsungsem.com/mlcc/CL32B106KBJNNN.do"),
    "C907": "https://datasheet.lcsc.com/datasheet/pdf/9325a92e98d2df8fcc3a8b7fcf57d4c6.pdf?productCode=C513766",
    "D103": TVS, "D1101": TVS, "F101": FUSE, "F1101": FUSE,
    "R159": "https://www.vishay.com/docs/20035/dcrcwe3.pdf",
    "R102": "https://www.vishay.com/docs/28758/tnpw_e3.pdf",
    "R103": YAGEO,
    "R132": YAGEO,
    "R1101": PTFR,
    "R114": "https://fscdn.rohm.com/en/products/databook/datasheet/passive/resistor/chip_resistor/ktr-e.pdf",
    "R1121": YAGEO, "R1122": YAGEO, "R1123": YAGEO, "R1404": CPF, "R1131": PTFR,
    **dict.fromkeys(("R133", "R169", "R501", "R1213", "R503", "R1205"), YAGEO),
    "R165": "https://www.bourns.com/docs/product-datasheets/crm.pdf",
    **dict.fromkeys(("R131", "R136", "R153"), "https://www.vishay.com/docs/30122/wslp.pdf"),
    **dict.fromkeys(("R155", "R156", "R1401","R1403","R511","R521","R512","R522","R513","R523","R514","R524"), "https://seielect.com/Catalog/SEI-RNCF.pdf"),
    **dict.fromkeys(GCM1U,"https://www.mouser.com/datasheet/2/281/GCM188R71C105KA64_01-1967230.pdf"),
}
SOURCES.update(C1404="https://datasheets.kyocera-avx.com/TCJ.pdf",C503=SOURCES["C907"],
               C1407=SOURCES["C907"],C506=SOURCES["C1401"])
NOTES = {
    "D101":"PowerDI5 trench Schottky. Pin 1 K to REV_BLOCKED_12V. Both 2 anodes to F101. Confirm cold VF and reverse pulses.",
    **dict.fromkeys(("R511","R521"),"12.7k 5 ppm/K. Confirm sensor loading, shared returns and leakage over temperature."),
    **dict.fromkeys(("R512","R522"),"1k 2 ppm/K. Calibrate both channels after reflow and at temperature."),
    **dict.fromkeys(("R513","R523"),"10k 2 ppm/K feedback. Test ratio against metered input after calibration."),
    **dict.fromkeys(("R514","R524"),"1k 2 ppm/K. Noise gain 11. Recalibrate every assembly."),
    **dict.fromkeys(("C511","C521"),"Input filter for 12.7k / 1k. Verify settling, insulation and channel tracking."),
    "C1404":"Polarized 47 uF TCJ polymer. B case. Positive stripe pin 1 at SENSOR_REG. Control moisture and reflow.",
    "C506":"10 uF 50 V X7R. Same part as C1402. Limit total capacitance with C1404, C507 and the accessory load.",
    "C503":"4.7 uF terminal bypass. Keep C504 through C507. Verify remote step and accessory shorts.",
    "C1407":"4.7 uF regulator bypass. Preserve both 47 uF polymer parts and 2.2 uF C1406.",
    "C1409":"1 uF feed forward capacitor across both upper resistors. Measure loop response and startup.",
    "R1401":"4.99k RNCF 5 ppm/K. Hold body, fillet and probe dimensions at the F98 contacts.",
    "R1403":"1k RNCF 2 ppm/K. Keep both toe extensions and F98 calibration probe positions.",
    "U121": "LM5164 DDA, 6 to 100 V, 1 A. D121 parallels the low-side switch. Verify hot load and timing.",
    "C127": "TDK CGA6 1210, X7S, 33 uF 10 V 20%, automotive. Use C3833292 preorder with C128.",
    "C128": "TDK CGA6 1210, X7S, 33 uF 10 V 20%, automotive. Use C3833292 preorder with C127.",
    "C407": "Polarized EDLC. Pin 1 positive. Bottom, after SMT only. JLC assembly and US shipping pending.",
    "R102": "2M 200V input UV upper resistor. Verify both 20M feedback parts and D101 at return.",
    "R103": "105k input UV lower resistor. Do not pair with the old 3.3M top.",
    "R132": "10k OUTA pull-up shared with R126. Keep both EN divider legs.",
    "R164": "6.8k from retained 3V3_VIN to Q152 gate. Verify off-state leakage and hot drive.",
    "R166": "U151 EN upper divider. Pull down Q153 via R167 if U154 becomes high impedance.",
    "R167": "U151 EN lower divider and low-bias return. Use 4.7k and check U151 EN at low input.",
    "R159": "Series gate resistor. Isolate U154 push-pull output from Q153 gate capacitance.",
    "R505": "115k oil current limit. Do not exceed 120k with tolerance and drift. Verify startup, overload and auto-retry with MODE at RTN.",
    "C507": "SVT 100 uF C65. Positive terminal 1 at OIL_5V. Verify polarity stripe at GND and Ceff, ESR and installed height.",
    "R110": "Vishay WSL2512 ...18 metal strip, 33 milliohms. Check fuse coordination and derating.",
    "U152": "TPS22953 input isolator, 105 C ambient maximum. Connect PG only to U154 MR with internal pull-up.",
    "U153": "TPS22953 reservoir switch, 105 C ambient maximum. Unused PG tied to ground per TI.",
    "R153": "50 mOhm isolation link. Bound the first unload peak and verify the card supply at full write current.",
    "R155": "4.7k 5 ppm/K feedback top. Recenter U151 for load removal. Check both legs for drift.",
    "R156": "2k 5 ppm/K lower feedback leg directly to GND. Keep 3.350 V nominal at U151.",
    "R114": "620k KTR03 high-voltage OV upper leg. Use the exact 1% F suffix and test surge.",
    "R1121": "200 V 1206 display protection divider, 15 ppm/K. Keep C870221 on preorder.",
    "R1122": "16.9k display UV to OV. Verify both transitions before enabling the display.",
    "R1123": "16.9k display lower leg in series with 360 ohm R1131.",
    "R1131": "Display UV/OV divider return. Check thresholds with R1121, R1122 and R1123.",
    "R169": "Reservoir enable upper resistor. Validate bulk startup with R170.",
    "D103": "Littelfuse unidirectional clamp, cathode pad 1 to PROTECTED_12V.",
    "D1101": "Littelfuse bidirectional clamp across DISPLAY_LIMITED and GND.",
    "C907": "Standard termination X7R on 5V_ANALOG. Require strain and vibration qualification.",
    "F1": "Molex 12-position Micro-Fit 3.0 main harness header. Pin 1 is the return. Confirm latch, key, standoff and cable relief.",
}


for key,(mpn,code,maker,value,drawing,sheet) in buck_parts.DESIGN.items():
    DRAWING[key]=drawing
    SOURCES[key]=sheet+mpn if sheet in (buck_parts.YAG,buck_parts.TDK) else sheet
NOTES.update(buck_parts.NOTES)
for ref in ("R115","R116"):
    NOTES[ref]="20 MOhm HVCB 0603. Keep series pair between INPUT_GATE_DRIVE and INPUT_UV clean and dry. Test hot leakage and recovery."
for ref in ("F101","F1101"):
    branch="1 A input" if ref=="F101" else "1.25 A display"
    NOTES[ref]=f"Littelfuse 885 {branch} fuse. Verify two-ounce Cu, pulse duty, derating and four stencil windows per contact."
NOTES["J1201"]="GCT USB4105-GF-A. Use 0.95 mm shell stakes. Verify four slot joints, two posts and cable restraint."
for ref in ("J202","J203"):
    SOURCES[ref]="https://www.we-online.com/components/products/datasheet/61300211121.pdf"
    NOTES[ref]="Wuerth 61300211121. Pin 1 placement datum. Verify 2.54 mm pitch, shaft, board-tail projection and solder fillet."
SOURCES.update(R166=SOURCES["R159"],R167=SOURCES["R159"],R168=SOURCES["R1403"],R162=SOURCES["R156"],C168="https://product.samsungsem.com/mlcc/CL10B225KP8NNN.do",
               C159=buck_parts.TDK+"C3216C0G2A683JT000E",C166=buck_parts.TDK+"C3216C0G2A683JT000E")
NOTES.update(Q152="DMG2302UKQ-7 N-channel. G1 S2 D3, low-side discharge through R165. Check pulse energy and actual thermal path.", Q153="DMN2056U-7 N-channel. Gate driven by U154 via R159. Verify G1 S2 D3, hot leakage and Q152 turn-off.", C159="68 nF 100 V C0G. Set U152 ramp. Confirm JT000E cross reference and CT timing at both switches.",
             C166="68 nF 100 V C0G. Set U153 ramp. Verify actual C0G body and termination before assembly.",
             R168="C206 continuous bleed. Verify <=3.496 mA at 3.46 V including drift.",
             R162="4.99k U152 EN upper divider. Check rising and falling thresholds with R163.",
             U154="MAX811M 140 to 560 ms release delay from U152 PG. Verify RESET and fast restart.")
SOURCES.update(R151="https://www.vishay.com/docs/30100/wsl.pdf",R128="https://www.vishay.com/docs/30100/wsl.pdf",R161=YAGEO,U403="https://www.ti.com/lit/ds/symlink/tps709.pdf",U154="https://www.analog.com/media/en/technical-documentation/data-sheets/max811-max812.pdf")
SOURCES.update(C402=SOURCES["C907"],C156=SOURCES["C103"],C204=SOURCES["C1401"])
NOTES.update(R151="150 mOhm supply damping ahead of U152. Never bridge during use. Kelvin test 142 to 159 mOhm.",R128="20 mOhm damping and isolation link. Do not bridge. Measure cold and hot by four-wire method. Check U403 input under full load.",U403="TPS70933DBVR. Pin 3 waits for switched 3V3_VIN. Verify startup current, unloaded decay and reverse blocking before fitting U401.",
             C168="U152 enable delay. Test the fastest cold ramp and interrupted restart. R156 now returns directly to ground.",
             R161="931 ohm lower SNS leg. Check PG release over drift and after short power interruptions.",
             C402="4.7 uF 25 V X7R at TPS709. Require 1.50 to 47 uF effective before fitting the receiver. Check PA1616D startup.",
             C156="2.2 uF with C155 and C157. Keep 46.3 uF rated at the buck before R153. Capture soft start and load steps.",
             C204="10 uF near U201. Keep 22 uF at C201. Check module supply with actual boot, card and radio bursts.")
SOURCES.update(C1405=SOURCES["C1404"], C1406=SOURCES["C103"], C504=SOURCES["C1401"], C505=SOURCES["C1401"])
NOTES.update(C1405=NOTES["C1404"], C504=NOTES["C506"], C505=NOTES["C506"],
             C1406="2.2 uF TDK bypass. Use both polymer sites and check the effective total over life.")


# Separate C1401 from the load-side bank. Its reference remains on the
# sensor sheet for traceability. C401 has its own vertical library origin.
GEOMETRY["SEMCO_3225_GPS"]=GEOMETRY["SEMCO_3225_J"]
LAND["C401"]="SEMCO_3225_GPS"
CENTERS.update(L121=(60.39,29.30,90),R122=(49.25,33.,180),C125=(51.7,32.3,90),U154=(37.18,4.96,180),R159=(36.505,8.675,180),C401=(34.76,6.94,90),C1401=(63.82,24.32,180))
DRAWING.update(C401="10u 50V",C1401="22u 25V")
SOURCES.update(C401=SOURCES["C1402"],C1401="https://product.samsungsem.com/mlcc/CL32B226KAJNNN.do")
NOTES.update(C1401="22 uF local reservoir at L121.2. This is on 5V_SOURCE upstream of R128. Verify impedance and capacitance under bias.",
             C401="10 uF at TPS709 input. Check minimum effective capacitance and interrupted startups.")


# Bind shared families to the same inspected family sheet. Use the actual
# procurement suffix for the quote, even when retail listings show a shorter name.
SOURCES.update(R115="https://seielect.com/Catalog/sei-HVCB.pdf",
               R1206="https://www.vishay.com/docs/28758/tnpw_e3.pdf")
SOURCES["R116"]=SOURCES["R115"]
SOURCES["R160"]="https://www.tme.com/Document/4e2d0b0a152d426ab6f7c43ef3f2b224/N73C2A2K26BTDF.pdf"
SOURCES["C801"]="https://docs.rs-online.com/0546/0900766b817074bf.pdf"
for ref in ("C155","C157","C201"):
    SOURCES[ref]="https://ds.yuden.co.jp/TYCOMPAS/ap/detail?pn=MCAST32MSB7226KPNA01&u=M"
SOURCES["C159"]=SOURCES["C166"]="https://www.lcsc.com/product-detail/C2991821.html"
for ref in ("R121","R124","R129","R134","R137"):
    SOURCES[ref]=YAGEO
NOTES["C407"]="KEMET FMR0H104ZF. Positive pad 1 at GPS_STORE. Fit underneath after SMT. Plated 2 x 1 mm slots, 5 mm centers. No reflow. Verify insertion, fill, polarity and shipping."
for ref in ("C159","C166"):
    NOTES[ref]=NOTES.get(ref,"68 nF C0G timing capacitor.")+" Verify C3216C0G2A683JT000E tape and height against the TDK drawing before approval."


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def check_links(ref,a):
    # Reject a plausible URL pointing to a different product. This applies
    # equally to inherited positions and the CAD, never infers availability.
    code=a["LCSC"]
    require(not code or re.fullmatch(r"C[1-9][0-9]+",code),(ref,code))
    require(a["MPN"]==a["SupplierMPN"],ref)
    for k in ("Datasheet","ProcurementURL"):
        url=a[k]
        require(url.startswith("https://") and " " not in url,(ref,k,url))
        for match in re.finditer(r"(?:/|productCode=)(C[0-9]+)(?=[/?#&.]|$)",url):
            require(match[1]==code,(ref,k,match[1],code))
        if "part_no=" in url:
            require(url.split("part_no=")[-1].split("&")[0]==a["MPN"],(ref,url))
    if a["ProcurementRoute"]=="JLC_GLOBAL":
        require(a["ProcurementURL"]==GLOBAL,ref)
    else:
        require(a["ProcurementURL"].startswith(JLC) and a["ProcurementURL"].endswith("/"+code),ref)


def read(p):
    with p.open(newline="", encoding="utf-8") as stream:
        data = csv.DictReader(stream)
        require(data.fieldnames and len(set(data.fieldnames)) == len(data.fieldnames), str(p))
        rows = list(data)
        require(rows and all(None not in row and None not in row.values() for row in rows), str(p))
        return rows


def observations():
    ledger = HOME / "tools/jlc-dec18.csv"
    require(hashlib.sha256(ledger.read_bytes()).hexdigest() ==
            "6f382d8127fcc716e81c337a444a9fd0a65edb7dec9ce5ba7264d0c832f00f72", "18 Dec review")
    records = read(ledger)
    by_site = {r: p for p in records for r in p["refs"].split()}
    require(set(by_site)=={"R128","R153","R151","L121","R511","R521"} and
            len({p["code"] for p in records})==len({p["mpn"] for p in records})==len(records)==5,
            "public catalog coverage")
    for row in records:
        require(row["public_url"].endswith("-"+row["mpn"]+"/"+row["code"]) and
                row["public_url"].startswith(JLC) and row["process"]=="SMT" and
                row["first"]==("library" if int(row["stock"]) else "preorder"),row)
    return by_site


OBSERVED = observations()


def check_population(parts, sites):
    # Validate complete designator sets as well as each individual code.
    codes = {}
    for r in sites:
        item=parts[r]
        m,code = item["MPN"],item["LCSC"]
        require(m==item["SupplierMPN"],r)
        if r in GLOBAL_INTAKE:
            require(m==GLOBAL_INTAKE[r] and not code and item["ProcurementRoute"]=="JLC_GLOBAL",r)
        else:
            require(re.fullmatch(r"C[1-9][0-9]+",code) and codes.setdefault(code,m)==m, (r,code))
        if r in OBSERVED:
            x=OBSERVED[r]
            require((m,code,item["Manufacturer"],item["Footprint"],item["Assembly"])==
                    (x["mpn"],x["code"],x["maker"],x["footprint"],"FACTORY_SMT"),r)
            require(item["ProcurementURL"]==x["public_url"] and
                    item["ProcurementRoute"]=="JLC_"+x["first"].upper(), r)
    require(OBSERVED.keys()<=set(sites), "missing review site")
    for x in OBSERVED.values():
        group={r for r in sites if parts[r]["MPN"]==x["mpn"] or parts[r]["LCSC"]==x["code"]}
        require(group==set(x["refs"].split()), ("wrong site group", x["mpn"],group))
    require(parts["R155"]["MPN"]=="RNCF0603TKY4K70" and
            parts["R156"]["MPN"]=="RNCF0603TKY2K00", "U151 divider")


def seal():
    for name, expected in SEALS.items():
        require(hashlib.sha256((OFFERS / name).read_bytes()).hexdigest() == expected, name)
    inventory = BASE / "SHA256SUMS"
    require(hashlib.sha256(inventory.read_bytes()).hexdigest() == BASE_HASH, str(inventory))
    for line in inventory.read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        require(hashlib.sha256((BASE / name).read_bytes()).hexdigest() == digest, name)


def expand(rows):
    groups = {}
    for row in rows:
        for ref in row["Designator"].split(","):
            require(ref and ref not in groups and ref.strip().upper() == ref, ref)
            groups[ref] = {**row, "Designator": ref}
    return groups


def inputs():
    seal()
    baseline = expand(read(BASE / "assembly/BOM.csv"))
    preferred = expand(read(OFFERS / "one-owner-BOM-HOLD.csv"))
    fallback = expand(read(OFFERS / "two-owner-BOM-HOLD.csv"))
    require(len(preferred) == 366 and preferred.keys() == baseline.keys(), "factory population")
    require(fallback == {k:v for k,v in preferred.items() if k != "C407"}, "fallback")
    changes = {r:v["MPN"] for r,v in preferred.items() if v["MPN"] != baseline[r]["MPN"]}
    require((len(changes), len(set(changes.values()))) == (29, 22), "substitution count")
    for r,mpn in PROTECTED.items():
        require(baseline[r]["MPN"] == preferred[r]["MPN"] == mpn, r)
    for r in ("C127", "C128"):
        require(preferred[r]["LCSC Part #"] == "C3833292", r)
    return baseline, preferred, changes


def select():
    baseline, preferred, changes = inputs()
    chosen = dict(preferred)
    for ref, mpn in RETAIN.items():
        require(baseline[ref]["MPN"] == mpn and ref in changes, ref)
        chosen[ref] = baseline[ref]
    buck_parts.apply(preferred,chosen,require)
    require(preferred["R102"]["MPN"]=="MCA1206MD3304BP500" and
            preferred["R103"]["MPN"]=="RT0603BRD07169KL","cold start control")
    chosen["R102"] = {**preferred["R102"],"MPN":"TNPW12062M00BEEA","Manufacturer":"Vishay",
                      "Comment":"2M /0.1%","LCSC Part #":"C1854583"}
    chosen["R103"] = {**preferred["R103"],"MPN":"RT0603BRD07105KL","Manufacturer":"YAGEO",
                      "Comment":"105k /0.1%","LCSC Part #":"C861072"}
    require(preferred["R159"]["MPN"]=="CRCW060347K0FKEA" and preferred["R126"]["MPN"]=="RT0603BRD0710KL" and preferred["R132"]["MPN"]=="RT0603BRD072K2L",
            "shared parts")
    for target,source,comment in [("R132","R126","10k /0.1%")]:
        chosen[target] = dict(preferred[source], Designator=target, Comment=comment,
                              Footprint=preferred[target]["Footprint"])
    require(preferred["R405"]["MPN"]=="CRCW06031K00FKEA" and preferred["R405"]["LCSC Part #"]=="C844920","R159 series")
    require([preferred[r]["MPN"] for r in ["R162","C159","C165","C166"]]==
            ["PTFR0603Q4K70N9","CGA4J1C0G2A333JT0Y0E","GCM188R71H224KA64D","C3216C0G2A683JT000E"],"load timing controls")
    chosen["R159"]=dict(preferred["R405"],Designator="R159",Footprint=preferred["R159"]["Footprint"])
    require(preferred["U403"]["MPN"]=="MIC5504-3.3YM5-TR" and preferred["R161"]["MPN"]=="PTFR0603Q1K00N9","rail controls")
    chosen["U403"]={**preferred["U403"],"MPN":"TPS70933DBVR","Manufacturer":"Texas Instruments","LCSC Part #":"C89347","Comment":"TPS70933DBVR"}
    chosen["R161"]={**preferred["R161"],"MPN":"RT0603BRD07931RL","Manufacturer":"YAGEO","LCSC Part #":"C861600","Comment":"931R /0.1% SNS BOTTOM"}
    chosen["R162"]=dict(preferred["R156"],Designator="R162",Footprint=preferred["R162"]["Footprint"])
    chosen["C159"]=dict(preferred["C166"],Designator="C159",Comment="68n /100V C0G 5% ISO CT",Footprint=preferred["C159"]["Footprint"])
    chosen["C165"]={**preferred["C165"],"MPN":"CL10B225KP8NNNC","Manufacturer":preferred["C124"]["Manufacturer"],
                    "LCSC Part #":"C100082","Comment":"2.2u /10V X7R 10% EN DELAY"}
    require(preferred["Q153"]["MPN"]=="DMG2302UKQ-7","PG control")
    chosen["Q153"]={**preferred["Q153"],"MPN":"DMN2056U-7","LCSC Part #":"C332302","Comment":"DMN2056U /DISCHARGE"}
    require(preferred["R114"]["MPN"]=="RT0603BRD07576KL" and preferred["R1121"]["MPN"]=="CPF1206B590KE1","OV controls")
    require(preferred["R1102"]["MPN"]=="RT0603BRD0716K9L" and preferred["R1402"]["MPN"]=="PTFR0603B360RN9","shared display resistors")
    chosen["R114"]={**preferred["R114"],"MPN":"KTR03EZPF6203","Manufacturer":"ROHM","LCSC Part #":"C2091340",
                    "Comment":"620k /1% HV"}
    for target in ("R1122","R1123"):
        chosen[target]=dict(preferred["R1102"],Designator=target)
    chosen["R1131"]=dict(preferred["R1402"],Designator="R1131",Comment="360R /0.1% 10ppm DISPLAY DIV RTN",
                         Footprint=preferred["R1131"]["Footprint"])
    require(preferred["R505"]["MPN"]=="ERA6AEB124V" and preferred["C507"]["MPN"]=="10SVPE220M","oil controls")
    chosen["R505"]={**preferred["R505"],"MPN":"RT0805BRD07115KL","Manufacturer":"YAGEO",
                    "LCSC Part #":"C865147","Comment":"115k /0.1%"}
    chosen["C507"]={**preferred["C507"],"MPN":"16SVT100M","Manufacturer":"Panasonic",
                    "LCSC Part #":"C3275681","Comment":"100u /16V POLYMER"}
    require(preferred["R1403"]["MPN"]=="PTFR0603Q1K00N9" and preferred["C1409"]["MPN"]=="GRM188R71E224KA88D","excitation controls")
    chosen["R1403"]={**preferred["R1403"],"MPN":"RNCF0603TKW1K00","Manufacturer":preferred["R1401"]["Manufacturer"],
                     "LCSC Part #":"C2601959","Comment":"1k /0.01% 2ppm"}
    require(preferred["R168"]["MPN"]=="CRCW06031K00FKEA","bleed control")
    chosen["R168"]=dict(chosen["R1403"],Designator="R168",Footprint=preferred["R168"]["Footprint"])
    require(preferred["C1404"]["MPN"]==preferred["C1405"]["MPN"]=="MCAST32MSB7226KPNA01" and
            preferred["C506"]["MPN"]=="CL32B226KAJNNNE","original output banks")
    chosen["C1404"]={**preferred["C1404"],"MPN":"TCJB476M010R0070","Manufacturer":"KYOCERA AVX",
                   "LCSC Part #":"C308912","Comment":"47u /10V POLYMER +1"}
    for ref,source in (("C402","C907"),("C156","C103"),("C204","C1401"),("C1405","C1404"),("C1406","C103")):
        require(preferred[ref]["MPN"]=="MCAST32MSB7226KPNA01",ref)
        chosen[ref]=dict(chosen[source],Designator=ref,Footprint=preferred[ref]["Footprint"])
    for ref,other in (("C1409","C902"),("C504","C1401"),("C505","C1401"),("C506","C1401"),("C503","C907"),("C1407","C907")):
        chosen[ref]=dict(preferred[other],Designator=ref,Footprint=preferred[ref]["Footprint"])
    for block in (510,520):
        refs=[f"R{block+i}" for i in (1,2,3,4)]
        require([preferred[r]["MPN"] for r in refs]==["TNPW08051M00BEEA","ERA3AEB4021V",
                    "PTFR0805B200KN9","TNPW06031K00BEEA"],"oil amplifier controls")
        cap=f"C{block+1}"
        require(preferred[cap]["MPN"]=="GCM188R71H224KA64D",cap)
        require(preferred["C902"]["MPN"]=="GCM188R71C105KA64D","filter")
        chosen[cap]=dict(preferred["C902"],Designator=cap,Footprint=preferred[cap]["Footprint"])
        for ref,(mpn,code,value) in zip(refs,(
                ("RNCF0805TKY12K7",OBSERVED[refs[0]]["code"],"12.7k /0.01% 5ppm"),
                ("RNCF0603TKW1K00","C2601959","1k /0.01% 2ppm"),
                ("RNCF0805TKW10K0","C4161841","10k /0.01%"),
                ("RNCF0603TKW1K00","C2601959","1k /0.01% 2ppm")),strict=True):
            vendor=preferred["R1401"]["Manufacturer"]
            chosen[ref]={**preferred[ref],"MPN":mpn,"Manufacturer":vendor,
                         "LCSC Part #":code,"Comment":value}
    require(chosen.pop("R180")["MPN"]=="CRCW06030000Z0EA" and "C168" not in chosen,"E911 trim link")
    chosen["C168"]=dict(chosen["C165"],Designator="C168",Comment="2.2u /10V X7R 10% EN DELAY")
    require(preferred["R128"]["MPN"]=="CRCW12060000Z0EA","previous +5 V jumper")
    chosen["R128"]={**preferred["R128"],"MPN":"WSL1206R0200FEA","Manufacturer":"Vishay",
                    "LCSC Part #":OBSERVED["R128"]["code"],"Comment":"20m /1% 5V ISOLATION"}
    require(preferred["R151"]["MPN"]=="CRCW12060000Z0EA","previous input jumper")
    chosen["R151"]={**preferred["R151"],"MPN":"WSL1206R1500FEA","Manufacturer":"Vishay",
                    "LCSC Part #":OBSERVED["R151"]["code"],"Comment":"150m /1% U152 DAMPING"}
    require(preferred["C504"]["MPN"]=="CL32B226KAJNNNE" and preferred["C1402"]["MPN"]=="CL32B106KBJNNNE","charge basis")
    chosen["C401"]=dict(preferred["C1402"],Designator="C401")
    chosen["C1401"]=dict(preferred["C504"],Designator="C1401")
    require(preferred["R164"]["MPN"]=="CRCW06034K70FKEA" and preferred["R901"]["MPN"]=="CRCW06032K20FKEA","R164")
    chosen["R164"]={**preferred["R164"],"MPN":"CRCW06036K80FKEA","LCSC Part #":"C844805","Comment":"6.8k /1%"}
    require(chosen["R129"]["MPN"]=="RT0603BRD075K11L","R129")
    for ref in ("R166","R167"):
        require(preferred[ref]["MPN"]=="CRCW0603330KFKEA",ref)
        chosen[ref]=dict(preferred["R901" if ref=="R166" else "R508"],Designator=ref,Footprint=preferred[ref]["Footprint"])
    chosen["U154"]={**chosen.pop("C165"),"MPN":"MAX811MEUS+T","LCSC Part #":"C2066968","Manufacturer":"Analog Devices / Maxim Integrated",
                    "Comment":"MAX811M","Designator":"U154","Footprint":"E912_MAX811M_U4"}
    require(len(chosen)==366 and len({row["MPN"] for row in chosen.values()}) == 160, "MPN count")
    require(preferred["R156"]["MPN"]=="RNCF0603TKY4K99" and
            preferred["R155"]["MPN"]=="TNPW060311K8BEEA" and
            preferred["R162"]["MPN"]=="PTFR0603Q4K70N9","U151 original pairs")
    require(preferred["R153"]["MPN"]=="PA0603FRE570R01L","link control")
    chosen["R153"]={**preferred["R153"],"MPN":OBSERVED["R153"]["mpn"],"LCSC Part #":OBSERVED["R153"]["code"],
                    "Manufacturer":preferred["R131"]["Manufacturer"],"Comment":"50mR /1% MAIN OUTPUT ISOLATION"}
    chosen["R155"]={**preferred["R155"],"MPN":GLOBAL_INTAKE["R155"],"LCSC Part #":"",
                    "Manufacturer":preferred["R156"]["Manufacturer"],"Comment":"4.7k /0.01% 5ppm FB TOP"}
    chosen["R156"]={**preferred["R156"],"MPN":"RNCF0603TKY2K00","LCSC Part #":"C346578",
                    "Comment":"2k /0.01% 5ppm"}
    require(chosen["D101"]["MPN"]==chosen["D1111"]["MPN"]=="S5JHE3_A/H","rectifier control")
    chosen["D101"]={**preferred["D101"],"MPN":"SDT15150VP5-13D","LCSC Part #":"C7310058",
                    "Manufacturer":"Diodes Incorporated","Comment":"SDT15150V /150V 15A"}
    require(len(chosen)==366 and len({row["MPN"] for row in chosen.values()})==162,"issued MPNs")
    schedule = {r["mpn"]:r for r in read(OFFERS / "schedule-HOLD.csv")}
    parts = json.loads((BASE / "parts.json").read_text())
    require(parts.pop("R180")["MPN"]=="CRCW06030000Z0EA","return")
    parts["C168"]=dict(parts["C165"],Reference="C168",id=uid(parts["C165"]["id"]))
    parts["U154"]=dict(parts.pop("C165"),Reference="U154",id=uid("U154"),Height="1.22mm maximum")
    for ref,row in chosen.items():
        a = parts[ref]
        require(not a["dnp"] and a["MPN"] == baseline["C165" if ref in ("C168","U154") else ref]["MPN"], ref)
        code = row["LCSC Part #"]
        mpn = row["MPN"]
        require(bool(code) if ref not in GLOBAL_INTAKE else (not code and mpn==GLOBAL_INTAKE[ref]),ref)
        if ref in GCM1U:require(mpn=="GCM188R71C105KA64D" and code=="C161212",ref)
        route = (OBSERVED[ref]["first"].title() if ref in OBSERVED else "Global" if ref in buck_parts.GLOBAL_FIRST or ref in GLOBAL_INTAKE or ref in ("R156","R164","R124","U154","R161","U403","R114","R1403","R168","R512","R522","R513","R523","R514","R524") else "Preorder" if ref in RETAIN or ref=="D101" else "Recheck library" if ref in buck_parts.DESIGN or ref in ("C156","Q153","R166","R167","U154","C168","R102","R103","R505","C507","C1405","C1404","C1406")
                 else schedule[mpn]["compare_first"])
        mode = {"Preorder":"JLC_PREORDER", "Global":"JLC_GLOBAL",
                "Library":"JLC_LIBRARY", "Recheck library":"JLC_LIBRARY_RECHECK"}[route]
        a.update(Value=row["Comment"], MPN=mpn, SupplierMPN=mpn, Manufacturer=row["Manufacturer"],
                 LCSC=code, ProcurementURL=(OBSERVED[ref]["public_url"] if ref in OBSERVED else GLOBAL if mode=="JLC_GLOBAL" else
                                 JLC+"DiodesIncorporated-SDT15150VP513D/C7310058" if ref=="D101" else
                                 JLC+"MaximIntegrated-MAX811MEUST/C2066968" if ref=="U154" else
                                 JLC+code if ref in buck_parts.DESIGN else
                                 JLC+"VishayIntertech-"+mpn+"/"+code if ref=="R102" else
                                 JLC+"PANASONIC-"+mpn+"/"+code if ref=="C507" else
                                 JLC+"KyoceraAVX-TCJB476M010R0070/C308912" if ref in ("C1404","C1405") else
                                 JLC+"YAGEO-"+mpn+"/"+code if ref in ("R103","R505") else JLC+code),
                 ProcurementRoute=mode,
                 Qualification="E9.13 engineering HOLD. Verify exact suffix, allocation, assembly and first article.")
        if ref in BOUNDS and not a.get("Height"):
            a["Height"]=f"{BOUNDS[ref][2]:g} mm review envelope"
        if ref=="L121":a["Height"]="6.5mm maximum"
        if ref=="D101":a["Height"]="1.15mm maximum"
        if ref=="U403":a["Height"]="1.45mm maximum"
        if ref=="C159":a["Height"]="1.90mm maximum"
        if ref in LAND:
            a["Footprint"] = "RevB:E912_"+LAND[ref]
        if ref in DRAWING:
            a["Drawing"] = DRAWING[ref]
        if ref in SOURCES:
            a["Datasheet"] = SOURCES[ref]
        # Link to the maker's family data where several values share
        # an electrical specification. Keep the actual part under ProcurementURL.
        for prefix,sheet in (("PTFR",PTFR),("RNCF",SOURCES["R156"]),("RT0",YAGEO),("RT1",YAGEO),
              ("CRCW","https://www.vishay.com/docs/20035/dcrcwe3.pdf"),("TNPW",buck_parts.TNPW),
              ("C0603C",buck_parts.KEM),("MCAST32MSB7226KPNA01",SOURCES["C155"]),
              ("GCM188R71H104KA57D","https://www.murata.com/en-us/products/productdetail?partno=GCM188R71H104KA57D"),
              ("WSL2512R0200FEA",SOURCES["R128"])):
            if mpn.startswith(prefix):
                a["Datasheet"]=sheet
                break
        if not a.get("Datasheet") or a["Datasheet"].strip() == "~":
            a["Datasheet"] = JLC+code if code else GLOBAL
        if (ref in NOTES or ref in changes or not a.get("Description") or
                any(t in a["Description"] for t in ("selected for", "I32 design history", "R2C power review"))):
            a["Description"] = NOTES.get(ref, f"{a['Manufacturer']} {mpn} / {a['Value']}")
        check_links(ref,a)
    check_population(parts,chosen)
    owner=parts["U401"]
    require(owner["MPN"]==owner["SupplierMPN"]=="PA1616D" and owner["Assembly"]=="OWNER","GNSS")
    owner.update(Height="6.9 mm review envelope",Datasheet="https://cdn-shop.adafruit.com/product-files/5186/5186_PA1616D_Datasheet.pdf",
                 Description="CDTop PA1616D. Owner fits after factory inspection. Leave pin 2 NRESET open. Keep the antenna clear. No factory paste.",
                 Qualification="E9.13 owner installation HOLD. Verify pin one, charge path, antenna clearance and timing before acceptance.")
    return parts, chosen, changes

"""Challenge native identity and exact inclusive electrical boundaries in scratch."""
import copy
import csv
import json
from decimal import Decimal as D
from pathlib import Path
import shutil
import re
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"operator"))
import product as p
import rails


REFUSALS=[]


def fails(func,why):
    try:
        func()
    except ValueError as exc:
        assert str(exc)==why,(exc,why)
        REFUSALS.append(why)
    else:
        raise AssertionError("accepted "+why)


def native():
    old=p.ROOT.with_name("E917")
    frozen={k:getattr(p,k) for k in ("BOM","STENCIL","BIND","BOARD","NETS","PARTS")}
    try:
        with tempfile.TemporaryDirectory() as name:
            for k,v in frozen.items():
                setattr(p,k,Path(name)/v.name)
                shutil.copyfile(v,getattr(p,k))
            data=p.load()
            for key,stale in (("factory_qty",363),("factory_qty",364),("factory_qty",365),("factory_qty",366),("factory_qty",367),("factory_qty",388),("factory_qty",389),("factory_qty",390),("factory_qty",396),("factory_qty",397),("factory_qty",398),("factory_qty",399),("factory_qty",400),("factory_qty",405),("factory_qty",404),("factory_qty",408),("factory_qty",409),("factory_qty",410),("factory_qty",411),("factory_qty",412),("factory_qty",413),("factory_qty",416),("factory_qty",418),("factory_qty",417),("factory_qty",419),("factory_qty",433),("factory_qty",435),("factory_qty",434),("factory_qty",438),("factory_qty",440),("factory_qty",439),("factory_qty",443),("factory_qty",444),("factory_qty",445),("factory_qty",446),("factory_qty",448),("factory_qty",449),("factory_qty",451),("factory_qty",401),("factory_qty",376),("factory_qty",str(data["factory_qty"])),
                              ("reference_sha","f"*64),("counts",{})):
                p.BIND.write_bytes(p.serial(dict(data,**{key:stale})))
                fails(p.load,"stale reference identity")
            for key,val in (("logger_board","B3-E9.13"),("inspection","E9.17"),("inspection","E9.18"),("inspection","E9.19"),("logger_board","B3-E9.19"),("backup_part","FMR0H104ZF"),
                             ("owner_refs","C407 U401"),("status","PASS")):
                p.BIND.write_bytes(p.serial(dict(data,**{key:val})))
                fails(p.load,"wrong inspection design")
            for k in ("logger","display"):
                b=copy.deepcopy(data)
                b["images"][k]["app_sha"]="0"*64
                p.BIND.write_bytes(p.serial(b))
                fails(p.load,"stale image "+k)
            p.BIND.write_bytes(p.serial(data))
            for key,why in (("BOARD","board_sha"),("PARTS","source_parts_sha"),("NETS","netlist_sha"),
                            ("BOM","parts"),("STENCIL","stencil")):
                path=getattr(p,key)
                if key in ("BOM","STENCIL"):
                    path.write_bytes(path.read_bytes()+b" ")
                else:
                    shutil.copyfile(old/frozen[key].relative_to(p.ROOT),path)
                fails(p.load,"stale "+why)
                shutil.copyfile(frozen[key],path)
            for rev in ("E918","E919"):
                previous=p.ROOT.with_name(rev)
                for key,why in (("BOARD","board_sha"),("PARTS","source_parts_sha"),("NETS","netlist_sha"),
                                ("BOM","parts"),("STENCIL","stencil")):
                    path=getattr(p,key)
                    shutil.copyfile(previous/frozen[key].relative_to(p.ROOT),path)
                    fails(p.load,"stale "+why)
                    shutil.copyfile(frozen[key],path)
            board=p.BOARD.read_text()
            p.BOARD.write_text(board.replace('(gr_text "GR86 R2D E9.21"','(gr_text "GR86 R2D E9.19"'))
            fails(p.design,"wrong candidate marking")
            shutil.copyfile(frozen["BOARD"],p.BOARD)
            for label in ("HOLD","ENGINEERING","RELEASED","ENGINEERING HOLD / RELEASED"):
                p.BOARD.write_text(board.replace('/ ENGINEERING HOLD"',f'/ {label}"'))
                fails(p.design,"wrong candidate marking")
            shutil.copyfile(frozen["BOARD"],p.BOARD)
            for ref,old in (("D1111",180),("D105",90),("D122",180)):
                end=board.index('(property "Reference" "'+ref+'"')
                start=board.rindex('\n\t(footprint ',0,end)
                raw,n=re.subn(r'\(at ([-.0-9]+ [-.0-9]+)(?: [-.0-9]+)?\)',
                              lambda m:'(at '+m[1]+' '+str(old)+')',board[start:end])
                assert n==1 and raw!=board[start:end]
                p.BOARD.write_text(board[:start]+raw+board[end:])
                fails(p.design,"wrong polarity landmark "+ref)
            shutil.copyfile(frozen["BOARD"],p.BOARD)
            # Change both sources together so simple PCB/XML parity still passes.
            for signal in ("CAN2_INT_N","CAN2_INT_MCU","USB_CC1","USB_CC2","USB_DM","USB_DM_MCU",
                           "USB_DP","USB_DP_MCU","USB_HOST_VBUS","USB_REF","USB_VBUS_DIV",
                           "USB_VALID_OUT","USB_VBUS_VALID"):
                for key in ("BOARD","NETS"):
                    label='"'+signal+'"'
                    text=frozen[key].read_text()
                    assert label in text
                    getattr(p,key).write_text(text.replace(label,'"UNREVIEWED"'))
                fails(p.design,"wrong A04 interface net "+signal)
            for key in ("BOARD","NETS"):
                shutil.copyfile(frozen[key],getattr(p,key))
            for ref in ("U1001","R1001","R1002","R1003","J1201","D1201","R1201","R1202","R1203","R1204","U1201"):
                x=json.loads(frozen["PARTS"].read_bytes())
                x[ref]["MPN"]="UNREVIEWED"
                p.PARTS.write_bytes(p.serial(x))
                fails(p.design,"wrong A04 interface population")
            shutil.copyfile(frozen["PARTS"],p.PARTS)
            for ref in ("C406","C409","R412","R413","R414","C501","C502","C533","R531","R532","C534","C535","C536","C537"):
                x=json.loads(frozen["PARTS"].read_bytes())
                x[ref]["MPN"]="UNREVIEWED"
                p.PARTS.write_bytes(p.serial(x))
                fails(p.design,"wrong power or GNSS design")
            shutil.copyfile(frozen["PARTS"],p.PARTS)
            for ref,retired in (('R133', 'RT0603BRB07178KL'),
                       ('R134', 'RN73C1J11KBTG'),
                       ('C134', 'C0603X472F5GACAUTO'),
                       ('R135', 'HVCB0603FDD20M0'),
                       ('C132', 'C0603X821F5GACAUTO'),
                       ('C134', 'GRM1885C1H562JA01D'),
                       ('C135', 'C0603C221F5GACAUTO'),
                       ('C810','GCM1885C1H151FA16D'),('C134','C0603C512F5GACTU'),
                       ('D122','BZT52H-C24-QX'),('D122','BZT52H-A24,115'),
                       ('C810','C0603C221F5GACAUTO'),('R184','CRM2512-FX-2R20ELF'),
                       ('R135', 'CRCW06031M50FKEA'),
                       ('C135', 'GRM1885C1H220JA01D'),
                       ('R175', 'AR05BTCW4003'),
                       ("R133","RT0603BRB07180KL"),("C134","C1608C0G2A682J080AC"),("R166","CRCW0603620RFKEA"),
                       ('R125', 'RT1206BRD0718KL'),
                       ('R132', 'RT0603BRD0710KL'),
                       ('R134', 'RT0603BRD0711KL'),
                       ('R812', 'TNPW0603182KBEEA'),
                       ('R813', 'RNCF0603TKY10K0'),('R813','RNCF0603TKY9K09'),
                       ('R133','RNCF0603TKY43K2'),('R814','RNCF0603TKY43K2'),
                       ('R812','RNCF0805TKY100K'),('R812','PLTU0805U1003LBT5'),('R812','RN73H2ATTD1003A05'),
                       ('R811','CRCW06034K70FKEA'),('R816','TNPW060336K5BEEA'),('R816','TNPW060340K2BEEA'),('R816','RN73H1JTTD4072A10'),
                       ('R814','RN73H1JTTD4072A05'),('R133','RN73H1JTTD4072A05'),('R816','RN73H1JTTD3322A05'),('R817','RNCF0603TKY9K09'),('R821','RNCF0603TKW10K0'),
                       ('R185','RNCF0603TKY10K0'),('R819','RNCF0603TKY10K0'),('R820','RNCF0603TKY10K0'),
                       ('C811','CBR06C160F5GAC'),('C802','GRM1885C1H472JA01D'),('C805','GRM1885C1H472JA01D'),
                       ('R814', 'TNPW060336K5BEEA'),
                       ('R815', 'RNCF0603TKW4K70'),
                       ('R817', 'RNCF0603TKY4K99'),
                       ('R159', 'CRCW06031K00FKEA'),
                       ('R166', 'CRCW06032K20FKEA'),
                       ('R167', 'CRCW06034K70FKEA'),
                       ('R164', 'CRCW06036K80FKEA'),
                       ('C134', 'GRM1885C1H332JA01D'),
                       ('C141', 'GRM1885C1H102JA01D'),
                       ('C177', 'C0603C222F5GACTU'),
                       ("U1402","TPS3808G33DBVR"),("R1405","RT0603BRD07180KL"),
                       ("R1406","RT0603BRD07180KL"),("C1410","GCM188R71H103KA57D"),
                       ("R509","CRCW060322K0FKEA"),("R818","CRCW060322K0FKEA"),("R808","CRCW060322K0FKEA"),
                       ("U807","74LVC1G175GV,125"),("U808","74AUP1T14GW,125"),("R828","CRCW0603220RFKEA"),
                       ("R201","RNCF0603TKW10K0"),("R826","TNPW060340K2BEEA"),("R826","TNPW060325K5BEEA"),
                       ('C135', 'GCM1885C1H151FA16D'),('C810', 'GCM1885C1H471FA16D'),('C811', 'GCM1885C1H160FA16J'),('C816', 'GCM1885C1H270FA16D'),('R1401','RNCF0603TKY4K99'),('R1404','RT0603BRD0713R3L'),('R1404','RT0603BRD0714RL'),('R1404','RT0603BRD0714R3L'),
                       ('R511','RNCF0805TKY12K7'),('R521','RNCF0805TKY12K7'),
                       ('R512','RNCF0603TKW1K00'),('R514','RNCF0603TKW1K00'),
                       ('R522','RNCF0603TKW1K00'),('R524','RNCF0603TKW1K00'),
                       ('R513','RNCF0805TKW10K0'),('R523','RNCF0805TKW10K0'),('R1404', 'CPF0603B14R3E1'),
                       ('R159','TNPW06031K24BEEA'),('R166','TNPW0603681RBEEA'),('R167','TNPW06032K55BEEA'),
                       ('R159', 'TNPW06031K30BEEA'),('R166', 'CRCW0603680RFKEA'),('R167', 'CRCW06032K70FKEA'),('R827', 'TNPW06034K53BEEA'),
                       ("R826","TNPW060324K9BEEA"),("C816","GCM1885C1H220FA16J"),
                       ("U406","74AUP1G97GXZ"),("R415","CRCW08053R30FKEA"),("R416","CRCW0603100KFKEA"),
                       ("C408","GCM188R71C105KA64D"),("C411","GCM188R71C105KA64D"),("C410","C158"),
                       ("R203","CRCW06031K00FKEA"),("R201","CRCW060310K0FKEA"),
                       ("R204","TNPW060320K0BEEA"),("R159","CRCW06031K30FKEA"),
                       ("U809","74AUP1G04GW,125"),("U1403","74AUP1G14GW,125"),("U805","SN74LVC2G17DBVR"),
                       ("U202","TPS3808EG33DBVRQ1"),("C210","GCM31C5C1H823JA16L"),
                       ("C211","GCM31C5C1H823JA16L"),("C212","GCM31C5C1H823JA16L"),
                       ("C1409","C1210C224J3GACTU"),("C1412","GCM1885C2A330GA16J"),
                       ("C1413","C0603C152F5GACAUTO"),("R164","CRCW06034K70FKEA"),("R808","TNPW060322K6BEEA"),
                       ("R1409","CRCW120620R0FKEA"),("Q1402","DMG2302UK-7"),("R1406","RT0603BRB07180KL"),
                       ("C814","GCM188R71H103KA57D"),("C813","GCM188R71H103KA57D"),
                       ("R808","RT0603BRD0714K7L"),("U151","LM63625DQPWPRQ1"),("R157","RNCF0603TKW4K70"),
                       ("R174","TNPW08051M00BEEA"),("R175","RT0603BRD0725K5L"),
                       ("C170","C0603C331F5GACAUTO"),("C153","GCM188R71H104KA57D"),
                       ("C154","GCM188R71H103KA57D"),("C177","C0603C222J5GACTU"),
                       ("C178","C0603C750J1GACTU"),("C179","GCM188R71H103KA57D"),
                       ("R1007","CRCW060356R0FKEA"),("R1008","CRCW040247R0FKED"),
                       ("R1009","CRCW060347R0FKEA"),("R1010","CRCW04020000Z0ED"),
                       ("R183","RT0603BRD0715KL"),("R183","RT0603BRD0716K5L"),("R183","TNPU120619K1BZEN00"),("R125","ERA-8AEB1872V"),
                       ("C134","GRM1885C1H102JA01D"),("R808","CRCW060310K0FKEA"),("R810","CRCW060310K0FKEA"),("R810","CRCW06036K80FKEA"),
                       ("R175","RT0603BRD0727K4L"),("R818","CRCW0603100KFKEA"),("R812","RT0603BRB07180KL"),("C138","C0805C473G3GECAUTO"),("L121","7443551181"),("R126","CRCW06032K20FKEA"),
                       ("C139","GRM1885C1H680JA01D"),("R128","WSL1206R0200FEA"),
                       ("R131","WSLP0603R0330FEA"),("R136","WSLP0603R0390FEA"),
                       ("R176","WSLP0603R0470FEA"),("R177","WSLP0603R0470FEA"),("R814","RT0603BRD0736K5L"),
                       ("R807","CRCW060322R0FKEA"),("R807","CRCW060310R0FKEA"),("R807","CRCW06034R70FKEA"),
                       ("R822","CRCW0603150RFKEA"),("R809","RNCF0603TKW1K00"),("R809","TNPU06031K02AZEN00"),
                       ("U806","TS3USB221ARSER"),("U806","TMUX1574PWR"),("C812","GCM188R71H103KA57D"),
                       ("R811","TNPW06034K64BEEA"),("R810","ERA-3VEB7151V"),
                       ("R810","ERA-3VEB7501V"), ("R416","TNPW0603100KBEEA"),
                       ("R829","TNPW0603110KBEEA"), ("R830","TNPW060331K6BEEA"), ("R831","RT0603BRD07750KL"), ("R829","TNPW0603100KBEEA"), ("R830","TNPW060333K0BEEA"),("R830","TNPW060333K2BEEA"),
                       ("R831","RT0603BRD0775KL"), ("U1404","TLV4051R5DBVR"),
                       ("U1404","TLV4021R5DBVR"), ("C1414","GCM188R71C105KA64D"),("C1415","GCM1885C1H270FA16D"),
                       ("U803","74LVC1G175GW,125"),("D802","BAV199,215")):
                x=json.loads(frozen["PARTS"].read_bytes())
                x[ref]["MPN"]=retired
                p.PARTS.write_bytes(p.serial(x))
                fails(p.design,"wrong power or GNSS design")
            for ref,key,bad in (("C134","Footprint","RevB:C_0805_2012Metric"),
                    ('C135', 'LCSC', 'C17493705'),('C810', 'LCSC', 'C3907937'),('C811', 'LCSC', 'C20042082'),('R1401','LCSC','C3942722'),('R1404','LCSC','C861122'),('R1404','LCSC',''),('R1404','LCSC','C861134'),
                    ('R511','LCSC','C4231814'),('R521','LCSC','C4231814'),
                    ('R512','LCSC','C2601959'),('R514','LCSC','C2601959'),
                    ('R522','LCSC','C2601959'),('R524','LCSC','C2601959'),
                    ('R513','LCSC','C4161841'),('R523','LCSC','C4161841'),('R1404', 'LCSC', 'C1696796'),
                    ("L121","LCSC",""),("D122","LCSC",""),("C134","LCSC","C3875578"),
                    ("C810","LCSC","C17493705"),("R812","LCSC","C1858454"),("R810","LCSC","C844805"),("R810","LCSC","C4332029"),
                    ("R814","LCSC","C2089518"),("R811","LCSC","C844931"),("R816","LCSC","C2089518"),("R816","LCSC","C2088702"),("R816","LCSC","C4328187"),("R816","LCSC","C4071841"),("C811","LCSC","C3907937"),
                    ("C802","LCSC","C85980"),("C805","LCSC","C85980"),("R1008","Footprint","RevB:R_0603_1608Metric"),
                    ("R1009","LCSC","C844179"),("R1010","LCSC","C482185")):
                x=json.loads(frozen["PARTS"].read_bytes())
                x[ref][key]=bad
                p.PARTS.write_bytes(p.serial(x))
                fails(p.design,"wrong E920 part code or 0805 pattern")
            for ref,key,bad in (("U406","LCSC","C545926"),("R415","LCSC","C844919"),
                    ('C816', 'LCSC', 'C126557'),
                    ('R166','LCSC','C1870286'),('R167','LCSC','C2075371'),
                    ('R159', 'LCSC', 'C3953518'),('R166', 'LCSC', 'C844802'),('R167', 'LCSC', 'C844770'),('R827', 'LCSC', 'C2075111'),
                    ('U1404','LCSC','C2873274'),('R416','LCSC','C844888'),('R829','LCSC','C2075212'),('R830','LCSC','C843870'),('R831','LCSC','C861550'),('R829','LCSC','C844888'),
                    ('R830','LCSC','C3009044'),('R830','LCSC','C2075328'),('R831','LCSC','C861551'),('C1414','LCSC','C85973'),('C1415','LCSC','C126557'),
                    ("R1404","Footprint","RevB:E912_CPF_0603"),("C816","LCSC","C3858050"),("R826","LCSC","C3009044"),("R807","LCSC","C71618"), ("R807","Footprint","RevB:R_0603_1608Metric"),
                    ("R809","LCSC","C4267605"), ("R822","LCSC","C844741"), ("C812","LCSC","C85980"),
                    ("U202","LCSC","C34172507"),("U805","LCSC","C10429"),("U806","LCSC","C541801"),
                    ("U809","LCSC","C545594"),("C1409","LCSC","C7507867")):
                x=json.loads(frozen["PARTS"].read_bytes())
                x[ref][key]=bad
                p.PARTS.write_bytes(p.serial(x))
                fails(p.design,"wrong warning footprint or identity" if ref=="R1404" else "wrong clock switch land or membership")
            for ref,key,bad in (("R1404","Value","14.3R /0.1% 25ppm"),
                    ("R511","Footprint","RevB:R_0805_2012Metric"),
                    ("R521","Footprint","RevB:R_0805_2012Metric"),
                    ("R511","ProcurementURL","https://jlcpcb.com/partdetail/C4168086"),
                    ("R522","ProcurementRoute","JLC_GLOBAL"),("R523","Value","16k /0.01% 5ppm")):
                x=json.loads(frozen["PARTS"].read_bytes())
                x[ref][key]=bad
                p.PARTS.write_bytes(p.serial(x))
                fails(p.design,"wrong analog grade or catalog route "+ref)
            for ref in ("R831","U1404"):
                x=json.loads(frozen["PARTS"].read_bytes())
                x[ref]["Footprint"]="RevB:E920_SOT353_1"
                p.PARTS.write_bytes(p.serial(x))
                fails(p.design,"wrong updated land SOT353_1")
            for ref in ("R831","U1404","R810"):
                x=json.loads(frozen["PARTS"].read_bytes())
                x[ref]["Footprint"]="RevB:E920_ERA3V_0603" if ref=="R810" else "RevB:E912_CRCW_0603"
                p.PARTS.write_bytes(p.serial(x))
                fails(p.design,"wrong Vishay SD pulldown land or code" if ref=="R810" else "wrong RUN buffer land")
            for ref in ("R166","R167","R829","R830"):
                x=json.loads(frozen["PARTS"].read_bytes())
                x[ref]["Footprint"]="RevB:E912_CRCW_0603"
                p.PARTS.write_bytes(p.serial(x))
                fails(p.design,"wrong updated land TNPW_0603")
            # The former 10k R813 fault is now a valid W leg, with the old
            # 180k upper leg retained above as a full-configuration refusal.
            assert json.loads(frozen["PARTS"].read_bytes())["R813"]["MPN"]=="RNCF0603TKW10K0"
            x=json.loads(frozen["PARTS"].read_bytes())
            x["R816"]["Footprint"]="RevB:E920_TNPW_0603"
            p.PARTS.write_bytes(p.serial(x))
            fails(p.design,"wrong warning footprint or identity")
            for ref in ("R812","R814","R133","R821","C810","C811","R811","R816","R809"):
                x=json.loads(frozen["PARTS"].read_bytes())
                x[ref]["Footprint"]="RevB:R_0805_2012Metric" if ref=="R812" else "RevB:R_0603_1608Metric"
                p.PARTS.write_bytes(p.serial(x))
                fails(p.design,"wrong warning footprint or identity")
            for ref,old in (("U406","SOT-23-6"),("R415","R_0805_2012Metric"),
                            ("R416","R_0603_1608Metric"),("C1414","C_0603_1608Metric"),("C1415","C_0603_1608Metric"),("C410","C_0603_1608Metric"),
                            ("U806","RSE0010A"),("U202","SOT-23-6"),("U805","SOT-23-6"),
                            ("C210","C_1206_3216Metric"),("C1409","C_1210_3225Metric"),
                            ("R1406","R_0603_1608Metric"),("R1409","R_1206_3216Metric"),
                            ("R828","R_0603_1608Metric"),("R1104","R_0603_1608Metric"),
                            ("C1211","C_0603_1608Metric"),("C101","C_0805_2012Metric"),
                            ("C121","C_1210_3225Metric"),("C802","C_0603_1608Metric"),
                            ("C801","C_0805_2012Metric"),("C1102","C_1210_3225Metric"),
                            ("C152","I32_PROCUREMENT_C152"),("C161","I32_FINISHED_C161"),
                            ("C205","C_0603_1608Metric_RVB22_C205"),("C406","C_0603_1608Metric")):
                x=json.loads(frozen["PARTS"].read_bytes())
                group=x[ref]["Footprint"].split("E920_")[1]
                x[ref]["Footprint"]="RevB:"+old
                p.PARTS.write_bytes(p.serial(x))
                fails(p.design,"wrong updated land "+group)
            for ref in ("C408","C411","U406"):
                x=json.loads(frozen["PARTS"].read_bytes())
                if ref=="U406":
                    x[ref]["ProcurementURL"]=x["D122"]["ProcurementURL"]
                else:
                    x[ref]["Footprint"]="RevB:E912_MURATA"
                p.PARTS.write_bytes(p.serial(x))
                fails(p.design,"wrong charge pattern or intake")
            for ref in ("R812","C1409","U805","R159","R166","R167","R829","R830","R831","U1404"):
                x=json.loads(frozen["PARTS"].read_bytes())
                x[ref]["ProcurementURL"]=x["D122"]["ProcurementURL"]
                p.PARTS.write_bytes(p.serial(x))
                fails(p.design,"wrong supply field "+ref)
            # Same-count MPN changes on a live fitted reference must fail parity.
            x=json.loads(p.PARTS.read_bytes())
            x["R155"]["MPN"]="RNCF0603TKY4K70"
            p.PARTS.write_bytes(p.serial(x))
            fails(p.design,"wrong power or GNSS design")
            x=json.loads(frozen["PARTS"].read_bytes())
            x["C802"]["MPN"]="GRM1885C1H102JA01D"
            p.PARTS.write_bytes(p.serial(x))
            fails(p.design,"wrong power or GNSS design")
            x=json.loads(frozen["PARTS"].read_bytes())
            del x["C805"]
            p.PARTS.write_bytes(p.serial(x))
            fails(p.design,"native reference mismatch")
            x=json.loads(frozen["PARTS"].read_bytes())
            x["R156"]["MPN"]="RNCF0603TKY4K70"
            p.PARTS.write_bytes(p.serial(x))
            fails(p.design,"wrong power or GNSS design")
            shutil.copyfile(frozen["PARTS"],p.PARTS)
            lines=p.BOM.read_bytes()
            p.BOM.write_bytes(lines+lines.splitlines(keepends=True)[1])
            p.BIND.write_bytes(p.serial(dict(data,parts=p.pin(p.BOM))))
            fails(p.load,"stale reference population")
            print("PASS",len(REFUSALS),"stale or internally inconsistent board, population, image and release identities refused")
    finally:
        for k,v in frozen.items():
            setattr(p,k,v)
    assert p.load()==data


def factory():
    original=p.FACTORY
    models=p.MODELS
    start=len(REFUSALS)
    try:
        with tempfile.TemporaryDirectory() as scratch:
            p.FACTORY=Path(scratch)/"factory"
            shutil.copytree(original,p.FACTORY)
            p.MODELS=Path(scratch)/"models"
            shutil.copytree(models,p.MODELS)
            good=p.load()
            file=p.MODELS/"REVIEW_E920_PW0014A.step"
            file.write_bytes(file.read_bytes()+b" ")
            fails(p.load,"stale factory inputs")
            fails(p.design,"wrong placement evidence U802")
            shutil.copyfile(models/file.name,file)
            for tag in p.TABLES:
                name=tag+"-HOLD.csv"
                file=p.FACTORY/name
                file.write_bytes(file.read_bytes()+b" ")
                fails(p.load,"stale factory inputs")
                shutil.copyfile(original/name,file)
            file=p.FACTORY/"pad-process-HOLD.csv"
            source=original/file.name
            for ref,field,bad,why in (
                    ("U1401.10","disposition","common GND pour","wrong 2 oz pad pairs"),
                    ("U1401.10","nominal_mask_mm","0.15","wrong 2 oz pad process"),
                    ("U1401.10","status","RELEASED","wrong 2 oz pad process"),
                    ("J1201.A12","joint_GND_spare_mm","0.070","wrong 2 oz pad process"),
                    ("J1201.A1","min_other_net_face_mm","0.089999","wrong 2 oz pad process")):
                with source.open() as src:
                    rows=list(csv.DictReader(src))
                next(r for r in rows if r["first"]==ref)[field]=bad
                with file.open("w") as out:
                    writer=csv.DictWriter(out,list(rows[0]),lineterminator="\n")
                    writer.writeheader()
                    writer.writerows(rows)
                fails(p.design,why)
            shutil.copyfile(source,file)
            for tag,ref,field,altered,reason in (
                ("landmarks","J401","origin_x_mm","65.300","wrong placement evidence J401"),
                ("landmarks","U401","ref","C203","wrong placement witnesses"),
                ("landmarks","C407","step_normal_z","1","wrong placement evidence C407"),
                ("landmarks","U803","review_models","ENVELOPE_E912_U202_case.step","wrong placement evidence U803"),
                ("landmarks","J1201","numbered_pads","16","wrong placement evidence J1201"),
                ("landmarks","R175","terminal_sha256","f"*64,"wrong placement evidence R175"),
                ("landmarks","U802","pad_x_mm","0","wrong placement evidence U802"),
                ("landmarks","D802","axis_y","2","wrong placement evidence D802"),
                ("positions","R301","ref","R1217","wrong factory population"),
                ("header-setback","J704","limit_mm","10.4","wrong edge setback J704"),
                ("header-setback","F1","contacts","11","wrong header pattern"),
                ("contact-pattern","J202","local_x_mm","2.54","wrong connector geometry J202"),
                ("contact-pattern","J706","pin","7","wrong connector geometry J706"),
                ("contact-pattern","J1201","bottom_mask_ring_mm","1.2","wrong hole mask J1201"),
                ("contact-pattern","J203","status","RELEASED","wrong hole mask J203"),
                ("contact-pattern","C407","x_mm","30.28","wrong connector geometry C407"),
                ("positions","J1201","side","top","wrong placement J1201"),
                ("positions","U801","x_mm","0","wrong placement U801"),
                ("positions","R301","ref","U401","wrong factory population"),
                ("stencil","U401","finished","1","wrong physical stencil U401"),
                ("stencil","J1201","excluded","0","wrong dry film J1201"),
                ("stencil","J1201","physical_cuts","16","wrong physical stencil J1201"),
                ("stencil","R301","native_max_delta_um","1.0","wrong physical stencil R301"),
                ("stencil","D1201","inset3_foil_at_ratio066_um","115","stencil sensitivity D1201"),
                ("stencil","D1201","nominal_exposed_fraction","1.1","print registration D1201"),
                ("stencil","D1201","common_print_fraction","0.1","print registration D1201"),
                ("stencil","U1301","adverse_print_fraction","0.9","print registration U1301"),
                ("stencil","J1201","other_opening_mm","0.112","print registration J1201"),
                ("stencil","R155","other_net_mm","0.107","print registration R155"),
                ("stencil","U201","nearest_uncapped_bore_mm","0.119","print registration U201"),
                ("stencil","U401","nominal_exposed_fraction","1","unexpected dry registration U401"),
                ("stencil","U151","paste_mm2","4.54758","thermal stencil U151"),
                ("stencil","U151","inset3_foil_at_ratio066_um","125","stencil sensitivity U151"),
                ("landmarks","U151","numbered_pads","16","wrong placement evidence U151"),
                ("stencil","C134","paste_mm2","1.71","C134 custom land or stencil"),
                ("stencil","C134","inset3_centroid_disk_mm","0.9","C134 custom land or stencil"),
                ("stencil","U152","inset3_foil_at_ratio066_um","125","stencil sensitivity U152"),
                ("stencil","R301","inset3_centroid_disk_mm","0.08","stencil sensitivity R301"),
                ("stencil","U121","inset3_area_mm2","0","stencil sensitivity U121"),
                ("stencil","J1201","web_mm","0.006","stencil sensitivity J1201"),
                ("stencil","C203","finished","2","wrong physical stencil C203"),
                ("process","C407","face","F","wrong factory process C407"),
                ("process","L151","inverted_support","check retention","wrong inverted support L151"),
                ("process","C136","inverted_support","","wrong inverted support C136"),
                ("process","Q1103","inverted_support","","wrong inverted support Q1103"),
                ("stencil","L151","cut_perimeter_mm","0","stencil sensitivity L151"),
                ("process","C407","oven_passes","1","wrong assembly sequence C407"),
                ("process","U201","oven_passes","2","wrong assembly sequence U201"),
                ("process","U401","stage","3","wrong assembly sequence U401"),
                ("process","J401","stage","2","wrong assembly sequence J401"),
                ("process","J1201","joints_after_smt","0","wrong assembly sequence J1201"),
                ("landmarks","C808","swept_gap_mm","9","inconsistent clearance C808"),
                ("landmarks","L121","gap_at_50um_1deg_mm","-0.01","inconsistent clearance L121"),
                ("stencil","U152","paste_mm2","2.824238","thermal stencil U152"),
                ("stencil","U121","paste_mm2","11.0","thermal stencil U121"),
                ("spi","R1007","source_pad","2","wrong SPI termination R1007"),
                ("spi","R1009","source_pad","1","wrong SPI termination R1009"),
                ("spi","R1008","pad2","CAN2_MISO","wrong SPI termination R1008"),
                ("spi","R1010","adverse_stripe_spare_mm","0.009999","wrong SPI copper or paste R1010"),
                ("spi","R1007","ar115","1.300","wrong SPI copper or paste R1007"),
                ("spi","R1008","copper_ratio","1.75","wrong SPI copper or paste R1008"),
                ("lots","L121","A_net","24","wrong factory demand 7443551221"),
                ("requests","L121","code","FALSE","wrong factory demand 7443551221")):
                file=p.FACTORY/(tag+"-HOLD.csv")
                with file.open() as src:
                    rows=list(csv.DictReader(src))
                row=next(r for r in rows if r.get("ref",r.get("refs"))==ref)
                row[field]=altered
                with file.open("w") as out:
                    writer=csv.DictWriter(out,list(rows[0]),lineterminator="\n")
                    writer.writeheader()
                    writer.writerows(rows)
                fails(p.design,reason)
                shutil.copyfile(original/file.name,file)
            name="via-drills-HOLD.csv"
            file=p.FACTORY/name
            for field,value,why in (("wide_print_risk","","wrong drill protection"),
                                     ("recommended_process","confirm tent or cap","wrong guarded cap counts"),
                                     ("top","fill and cap","wrong print side"),
                                     ("drill_mm","0.2","wrong print drill C127")):
                with (original/name).open() as src:
                    rows=list(csv.DictReader(src))
                next(r for r in rows if r["wide_print_risk"]=="F.C127")[field]=value
                with file.open("w") as out:
                    writer=csv.DictWriter(out,list(rows[0]),lineterminator="\n")
                    writer.writeheader()
                    writer.writerows(rows)
                fails(p.design,why)
            for x,field,value,why in (
                    ("28.7336","mask_90_extra","","wrong 90 um disposition"),
                    ("78.73","mask_90_extra","bottom","wrong 90 um disposition"),
                    ("28.7336","recommended_process","confirm tent or cap","wrong guarded cap counts"),
                    ("28.7336","top_gap_mm","0.09","lost adverse 90 um result"),
                    ("78.73","net","GND","lost adverse 90 um result"),
                    ("60.475","top_gap_mm","0.089999","ordinary via mask clearance"),
                    ("60.475","top_gap_mm","0.100","ordinary via mask inventory")):
                with (original/name).open() as src:
                    rows=list(csv.DictReader(src))
                next(r for r in rows if r["x_mm"]==x)[field]=value
                with file.open("w") as out:
                    writer=csv.DictWriter(out,list(rows[0]),lineterminator="\n")
                    writer.writeheader()
                    writer.writerows(rows)
                fails(p.design,why)
            shutil.copyfile(original/name,file)
            name="contact-gauges-HOLD.csv"
            file=p.FACTORY/name
            for part,trial,field,value,reason in (
                    ("Molex","registered size","margin_mm","0.067","wrong registered gauge Molex"),
                    ("Wurth","registered fixture","margin_mm","0","wrong registered gauge Wurth"),
                    ("GCT14","registered fixture","category","approved","wrong registered gauge GCT14"),
                    ("GCT17","published minimum","margin_mm","+0.1","missing adverse gauge GCT17"),
                    ("Wurth","published size stress","trial","omitted","missing adverse gauge Wurth"),
                    ("C407","floating fixture","margin_mm","0","wrong insertion envelope C407"),
                    ("C407","two degree","category","conditional","wrong insertion envelope C407"),
                    ("GCT assembly","registered shell","margin_mm","0.2","wrong insertion envelope GCT assembly"),
                    ("GCT assembly","half-degree rigid shell","margin_mm","0","wrong insertion envelope GCT assembly"),
                    ("GCT post","full post","status","RELEASED","wrong gauge status")):
                with (original/name).open() as src:
                    rows=list(csv.DictReader(src))
                row=next(r for r in rows if r["feature"]==part and r["trial"]==trial)
                row[field]=value
                with file.open("w") as out:
                    writer=csv.DictWriter(out,list(rows[0]),lineterminator="\n")
                    writer.writeheader()
                    writer.writerows(rows)
                fails(p.design,reason)
            shutil.copyfile(original/name,file)
            assert p.load()==good
    finally:
        p.FACTORY=original
        p.MODELS=models
    print("PASS",len(REFUSALS)-start,"stale factory tables, wrong demand, owner, dry film, positions and processing refused")


def firmware():
    # Mutate only copied manifests or image packages. The operator subprocess
    # also calls load() before every receipt, preflight, claim and archive.
    image,binding=p.FW,p.BIND
    prior=p.ROOT.with_name("E914")/"operator/logger-blank-HOLD.zip"
    try:
        with tempfile.TemporaryDirectory() as scratch:
            p.FW=p.ART=Path(scratch)/"images"
            p.BIND=Path(scratch)/"binding.json"
            shutil.copytree(image,p.FW)
            shutil.copyfile(binding,p.BIND)
            original=p.load()
            for target in ("logger","display"):
                other="display" if target=="logger" else "logger"
                for file,wrong in ((target+"-blank-HOLD.zip",image/(other+"-blank-HOLD.zip")),
                                   (p.IMAGE_IDS[target],image/p.IMAGE_IDS[other])):
                    shutil.copyfile(wrong,p.FW/file)
                    fails(p.load,"stale image "+target)
                    shutil.copyfile(image/file,p.FW/file)
                for key in ("bootloader_sha","init_sha","readback_sha","args_sha"):
                    bad=copy.deepcopy(original)
                    bad["images"][target][key]="0"*64
                    p.BIND.write_bytes(p.serial(bad))
                    fails(p.load,"stale package "+target)
                p.BIND.write_bytes(p.serial(original))
            shutil.copyfile(prior,p.FW/prior.name)
            fails(p.load,"stale image logger")
            shutil.copyfile(image/prior.name,p.FW/prior.name)
            logger=p.FW/p.IMAGE_IDS["logger"]
            shutil.copyfile(p.ROOT.with_name("E9")/"checks/images"/logger.name,logger)
            fails(p.provenance,"source ID absent or stale logger app")
            shutil.copyfile(image/logger.name,logger)
            for rev in ("E918","E919","E920"):
                source=p.ROOT.with_name(rev)
                identity=json.loads((source/"inspection/binding-HOLD.json").read_bytes())["images"]["logger"]
                prev=source/"images" if rev!="E918" else p.ROOT.with_name("E9")/"checks/images"
                bundle=source/"images" if rev!="E918" else p.ROOT.with_name("E914")/"operator"
                assert p.pin(prev/logger.name)==identity["app_sha"] and p.pin(bundle/prior.name)==identity["blank_zip_sha"]
                shutil.copyfile(prev/logger.name,logger)
                fails(p.provenance,"source ID absent or stale logger app")
                fails(p.load,"stale image logger")
                shutil.copyfile(image/logger.name,logger)
                shutil.copyfile(bundle/prior.name,p.FW/prior.name)
                fails(p.load,"stale image logger")
                shutil.copyfile(image/prior.name,p.FW/prior.name)
            for key in original["logger_inputs"]:
                bad=copy.deepcopy(original)
                bad["logger_inputs"][key]="0"*64
                p.BIND.write_bytes(p.serial(bad))
                fails(p.load,"stale logger provenance")
            p.BIND.write_bytes(p.serial(original))
            display=p.FW/p.IMAGE_IDS["display"]
            shutil.copyfile(p.ROOT.with_name("E920")/"images/dash.ino.bin",display)
            fails(p.load,"stale image display")
            shutil.copyfile(image/display.name,display)
            p.BIND.write_bytes(p.serial(dict(original,box_source_sha="0"*64)))
            fails(p.load,"stale BOX provenance")
            p.BIND.write_bytes(p.serial(original))
            record=p.FW/"display-source-HOLD.json"
            gone=json.loads(record.read_bytes())
            del gone["dash-link/dash_link/radio.cpp"]
            record.write_bytes(p.serial(gone))
            fails(p.load,"stale BOX source")
            print("PASS wired-only image, stale BOX binding and omitted radio source rejected")
            print("PASS stale logger bundle, swapped applications and packages, historical GR1 ID and altered readback or source receipts refused")
    finally:
        p.FW=p.ART=image
        p.BIND=binding


def limits():
    valid=dict(zip(rails.FIELDS,"3.281 3.459 3.117051 -4 29 1".split(),strict=True))
    assert rails.ready(rails.envelope(valid))
    for key,value in zip(rails.FIELDS,"3.280999 3.459001 3.11705 -4.0001 29.0001 1.0001".split(),strict=True):
        assert not rails.ready(rails.envelope(dict(valid,**{key:value})))
    sample=dict(u202_lower_V="3.116051",return_upper_mV="5",en_over_vin_upper_V="0",en_lower_V=0,vin_upper_V=16)
    for name in "PAST":
        sample.update({"v5"+name+"_lower_V":"4.9005","v5"+name+"_upper_V":"5.0995"})
    rails.operating(sample)
    for name in "PAST":
        for key,x in (("lower","4.9004999"),("upper","5.0995001")):
            fails(lambda:rails.operating(dict(sample,**{"v5"+name+"_"+key+"_V":x})),"5V service "+name)
    # t=4180 us is the last guard with two independent 10-us edge errors.
    def cuts(t,terminal=140022,returned=400000000):
        for phase in rails.CUTS:
            times=[*range(0,4101,100),t,*range(4200,min(5501,terminal),100),
                   *range(6500,terminal,1000),terminal]
            for at in times:
                v="3.34" if at<t else ".29"
                yield dict(phase=phase,t_us=at,source_max_V=v,bus_max_V=v,error_V=".01",
                           reset_n="0",sd_active="0",sd_max_V=v,sd_io_backfeed="0",en_over_vin_upper_V=".3",en_lower_V="-.30",vin_upper_V=2,restore_next=str(int(at==terminal)),
                           on_low_ns=1960 if at==0 else 0,fast_err_ns=40 if at==0 else 0,raw_return_ns=returned if at==0 else 0,
                           en_prebias_max_V="0.090" if at==terminal else "",en_prebias_error_V="0.010" if at==terminal else "")
    m=dict(time_uncertainty_ms=".01")
    rails.discharge(cuts(4180),m)
    for terminal in (5000,140021):
        fails(lambda:rails.discharge(cuts(4180,terminal),m),"incomplete SD coverage")
    rails.discharge(cuts(4180,returned=320042040),m)
    fails(lambda:rails.discharge(cuts(4180,returned=320042039),m),"U1402 reset GPIO permission")
    print("PASS SD coverage and RAW return at one tick or ns either side")
    fails(lambda:rails.discharge(cuts(4181),m),"late discharge")
    rails.enable(dict(en_lower_V="-.3",en_over_vin_upper_V=".3",vin_upper_V=2),True)
    for low,upper,why in (("-.300001","0","EN absolute minimum"),("-.01","0","powered EN outside recommendation"),
                          ("0",".0001","powered EN outside recommendation"),("0",".30001","shutdown EN limit")):
        fails(lambda:rails.enable(dict(en_lower_V=low,en_over_vin_upper_V=upper,vin_upper_V="3.5"),True),why)
    print("PASS guarded electrical equalities, strict U202 floor, inclusive four-node bounds and 4180/4181 us discharge")


if __name__=="__main__":
    p.require(__debug__,"disable optimization")
    native()
    factory()
    firmware()
    limits()

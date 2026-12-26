"""Recalculate the E9.20 storage inhibit. Conditional screens only, both lots HOLD."""
import argparse
import csv
import io
from pathlib import Path
from xml.etree.ElementTree import parse

BASE=Path(__file__).resolve().parent


def require(test,label):
    if not test:
        raise ValueError(label)


def verify_pins(emit):
    mapping={
        "U801":("VIN GND ON CT QOD VOUT",
                "+3V3 GND SD_SWITCH_ON SD_SLEW unconnected-(U801-QOD-Pad5) SD_3V3"),
        "U802":("SEL1 S1 D1 SEL2 S2 D2 GND D3 S3 SEL3 D4 S4 SEL4 VDD",
                "SUP_RESET_RAW SD_PERMIT_SRC SD_PERMISSION SD_BUS_ON SD_CMD SD_CMD_CARD GND "
                "SD_DAT0_CARD SD_DAT0 SD_BUS_ON SD_SWITCH_ON SD_ARM SD_PERMISSION SD_MUX_VDD"),
        "U803":("CP GND D Q VCC ~{MR}","SD_CLOCK_REQ GND +3V3 SD_ARM +3V3 SD_CLEAR_N"),
        "U804":("OUT1 IN1− IN1+ V− IN2+ IN2− OUT2 V+",
                "CORE_RAILS_GOOD SD_REF INPUT_MON GND CARD_MON SD_REF SD_BUS_ON +3V3"),
        "U805":("1A GND 2A 2Y VCC 1Y","CORE_RAILS_GOOD GND SD_POWER_EN SD_CLOCK_REQ +3V3 SD_CLEAR_N"),
        "U806":("1D+ 1D- 2D+ 2D- GND ~{OE} D- D+ S VCC",
                "SD_CLK_SINK unconnected-(U806-1D--Pad2) SD_CLK_LINK unconnected-(U806-2D--Pad4) "
                "GND GND unconnected-(U806-D--Pad7) SD_CLK SD_BUS_ON SD_3V3"),
        "U807":("CP GND D Q VCC ~{MR}","SD_GATE_DROP GND +3V3 SD_CARD_TRIP +3V3 SD_CLOCK_REQ"),
        "U808":("NC A GND Y VCC","unconnected-(U808-NC-Pad1) SD_BUS_ON GND SD_GATE_DROP +3V3"),
        "U809":("NC A GND Y VCC","unconnected-(U809-NC-Pad1) SD_CARD_TRIP GND CORE_RAILS_GOOD +3V3"),
        "D802":("A1 A2 K","+3V3 SD_3V3 SD_MUX_VDD")}
    expected={(part,str(i)):(fn,net) for part,(pins,nets) in mapping.items()
              for i,(fn,net) in enumerate(zip(pins.split(),nets.split(),strict=True),1)}
    tree=parse(BASE.parent/"checks/native.xml")
    # Pullup count and exact passive orientation matter. Clock must be pulled
    # DOWN on the card side of U806, distinct from CMD and all four DAT pins.
    resistors=[
        ("10k","CRCW060310K0FKEA","SD_3V3",n) for n in
        ("SD_CMD_CARD","SD_DAT0_CARD","SD_DAT1","SD_DAT2","SD_DAT3")]
    resistors.extend([
        ("10k","CRCW060310K0FKEA","+3V3","SD_CD_N"),
        ("47R","CRCW060347R0FKEA","SD_CLK_MCU","SD_CLK_LINK"),
        ("53.6k","TNPW060353K6BEEA","SD_POWER_EN","GND"),
        ("1.05k","TNPW06031K05BEEA","GND","SD_3V3"),
        ("7.68k","TNPW06037K68BEEA","SD_SWITCH_ON","GND"),
        ("4.53k","TNPW06034K53BEEA","SD_SWITCH_ON","SD_BUS_ON"),
        ("100k","PLTU0805U1003LST5","5V_VIN","/Storage/SD_Interlock/INPUT_MON_MID"),
        ("10k","RNCF0603TKW10K0","INPUT_MON","/Storage/SD_Interlock/MON_RETURN"),
        ("33.2k","RN73H1JTTD3322A05","+3V3","/Storage/SD_Interlock/SD_REF_MID"),
        ("10k","RNCF0603TKW10K0","SD_REF","GND"),
        ("40.7k","RN73H1JTTD4072A05","SD_3V3","CARD_MON"),
        ("10k","RNCF0603TKW10K0","CARD_MON","GND"),
        ("22.6k","TNPW060322K6BEEA","SD_CLK","GND"),
        ("10k","RNCF0603TKW10K0","/Storage/SD_Interlock/INPUT_MON_MID","INPUT_MON"),
        ("10k","RNCF0603TKW10K0","/Storage/SD_Interlock/SD_REF_MID","SD_REF"),
        ("14.3R","CPF0603B14R3E1","/Storage/SD_Interlock/MON_RETURN","GND")])
    values={f"R{i}":row for i,row in enumerate(resistors,801)}
    for no in range(813,816):
        values["C"+str(no)]=("100n","GCM188R71H104KA57D","+3V3","GND")
    values["R826"]=("33.2k","TNPW060333K2BEEA","SD_PERMISSION","GND")
    values["R827"]=("1k","TNPW06031K00BEEA","RUN","RUN_SENSE")
    values["R828"]=("220R","CRCW0603220RFKEAHP","SD_POWER_EN","SD_PERMIT_SRC")
    values["C816"]=("27p","GCM1885C2A270FA16D","SD_PERMISSION","GND")
    values["R509"]=("22.6k","TNPW060322K6BEEA","CORE_RAILS_GOOD","GND")
    components={c.get("ref"):c for c in tree.iter("comp")}
    values["R822"]=("150R","CRCW0603150RFKEAHP","SD_CLK_SINK","GND")
    values["C812"]=("100n","GCM188R71H104KA57D","SD_3V3","GND")
    require(components["U806"].findtext("./fields/field[@name='MPN']")=="TS3USB221AQRSERQ1" and
            components["U806"].findtext("./fields/field[@name='LCSC']")=="C181564","clock part")
    monitor=components["C811"]
    values["C811"]=("16p","GCM1885C2A160FA16D","INPUT_MON","GND")
    require(monitor.findtext("footprint")=="RevB:E920_GCM18_C0G" and
            monitor.findtext("./fields/field[@name='LCSC']")=="C17345794","C811 identity")
    lands={"R810":"E920_TNPW_0603","R812":"E920_PLTU0805","R814":"E920_RN73H_1J","R816":"E920_RN73H_1J",
           "R811":"E920_TNPW_0603","R821":"E912_CPF_0603"}
    require(components["R807"].findtext("./fields/field[@name='LCSC']")=="C511383","CLK damping identity")
    require(components["R822"].findtext("./fields/field[@name='LCSC']")=="C843917","HP sink identity")
    require(components["R810"].findtext("./fields/field[@name='LCSC']")=="C2075625","R810 identity")
    require(components["R811"].findtext("./fields/field[@name='LCSC']")=="C2075111","R811 identity")
    for ref,code in (("U805","C546099"),("R808","C1854563"),("C816","C2176861"),
            ("R816","C4088877"),("R826","C2075328"),("R827","C844891"),("R828","C313707")):
        require(components[ref].findtext("./fields/field[@name='LCSC']")==code,"interlock "+ref)
    for ref in ("R808","R826","R827"):
        lands[ref]="E920_TNPW_0603"
    for ref in ("R509","R818"):
        require(components[ref].findtext("./fields/field[@name='LCSC']")=="C1870359","request bleed identity")
        lands[ref]="E920_TNPW_0603"
    for ref,name in lands.items():
        require(components[ref].findtext("footprint")=="RevB:"+name,("land pattern",ref))
    cap=components["C810"]
    values["C810"]=("470p","GCM1885C2A471FA16D","SD_REF","GND")
    require(cap.findtext("footprint")=="RevB:E920_GCM18_C0G" and
            cap.findtext("./fields/field[@name='LCSC']")=="C882573" and
            cap.findtext("./fields/field[@name='Assembly']")=="FACTORY_SMT","C810 identity")
    for ref,(value,mpn,high,low) in values.items():
        c=components[ref]
        require(c.findtext("./fields/field[@name='Assembly']")=="FACTORY_SMT" and
                c.findtext("value").split()[0]==value and
                c.findtext("./fields/field[@name='MPN']")==mpn,("passive",ref))
        expected[ref,"1"]=None,high
        expected[ref,"2"]=None,low
    actual={}
    for net in tree.iter("net"):
        for node in net.iter("node"):
            if node.get("ref") in mapping or node.get("ref") in values:
                key=(node.get("ref"),node.get("pin"))
                require(key not in actual,("duplicate",key))
                actual[key]=node.get("pinfunction"),net.get("name")
    require(actual==expected,("native functions",set(actual.items())^set(expected.items())))
    emit("pins",[dict(ref=p,pad=i,function=f,net=n,MPN=components[p].findtext("./fields/field[@name='MPN']"))
                 for (p,i),(f,n) in expected.items()])


def save(name,rows,write):
    data=io.StringIO()
    out=csv.DictWriter(data, list(rows[0]),lineterminator="\n")
    out.writeheader()
    for row in rows:
        require(row.keys()==rows[0].keys(),name)
        out.writerow({k:format(v,".10g") if isinstance(v,float) else v for k,v in row.items()})
    path=BASE/(name+"-HOLD.csv")
    blob=data.getvalue().encode()
    if write:
        path.write_bytes(blob)
    require(path.read_bytes()==blob,name)
    print(name,len(rows))


def main():
    import os,subprocess,sys
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    parser.add_argument("--full",action="store_true",help="rerun switched trajectories")
    args=parser.parse_args()
    def emit(name,rows):
        save(name,rows,args.write)
    from prior190 import verify as archived
    archived()
    verify_pins(emit)
    from levels import thresholds,power
    thresholds(emit)
    power(emit)
    from veto import verify as verify_veto
    verify_veto(emit)
    from supervisor import supervisor
    supervisor(emit)
    from spi_power import capture,derive
    if args.full or args.write:
        capture(emit)
    derive(emit)
    from drive_budget import derive as installed_demand
    installed_demand(emit)
    from card_trip import ratio,static,static_hold,timing as trip_timing
    ratio(emit)
    static(emit)
    static_hold(emit)
    trip_timing(emit,args.full or args.write,args.write)
    from direct_trip import dynamic
    dynamic(emit,args.full or args.write,args.write)
    from permission import contacts,swing,allowance
    from reset_gate import control
    control(emit)
    from ct_window import delay as cascade
    cascade(emit)
    from veto_state import graph
    graph(emit)
    contacts(emit)
    release=swing(emit)
    from timing import timing
    timing(emit)
    from standby import clock,partial
    clock(emit)
    partial(emit)
    from off_clock import verify as verify_off_clock
    verify_off_clock(emit)
    from clock_gate import verify as verify_gate
    verify_gate(emit)
    from clock_aperture import verify as require_held_open
    require_held_open(emit)
    from edge_budget import verify as edge_balance
    edge_balance(emit)
    from clock_line import verify as line_check
    line_check(emit,args.full or args.write,args.write)
    from clock_return import verify as return_path
    return_path(emit,args.full or args.write,args.write)
    from sequence import sequence
    sequence(emit)
    from life import study
    study(emit)
    from installed import screen as installed_screen
    installed_screen(emit)
    from signals import screen
    screen(emit)
    from limits_io import run as current
    current(emit)
    from phases import run as edges
    edges(emit)
    from coupling import divider,aperture,monitor_budget
    monitor_budget(emit)
    aperture(emit)
    divider(emit)
    from fields import qualification
    qualification(emit,args.full or args.write)
    if args.full or args.write:
        subprocess.run([os.environ["CAM"],"-B",str(BASE/"response.py")]+
            (["--write"] if args.write else []),env=dict(os.environ,OPENBLAS_NUM_THREADS="1"),check=True)
    from response import verify as verify_response
    verify_response()
    from clear_spice import test as verify_clear
    verify_clear(emit,args.full or args.write)
    if args.full or args.write:
        subprocess.run([os.environ["CAM"],"-B",str(BASE/"feedthrough.py")]+
            (["--write"] if args.write else []),env=dict(os.environ,OPENBLAS_NUM_THREADS="1"),check=True)
    else:
        from feedthrough import readback
        readback(emit)
    from marker import run as verify_marker
    verify_marker(emit,args.full or args.write)
    from veto import pressure
    pressure(emit,args.full or args.write)
    from choice import assess
    assess(emit,args.full or args.write,release)
    allowance(emit,release)
    import gate_options
    gate_options.study(emit)
    gate_options.permission(emit)
    from break_drive import study as break_study
    break_study(emit,args.full or args.write)
    from path import run as upstream
    upstream(emit)
    from origins import origins,reference_start
    origins(emit)
    reference_start(emit)
    from energy import run as faults
    faults(emit)
    from native_tracking import verify
    verify()
    verify(True)
    sub=os.environ["CAM"] if args.full or args.write else sys.executable
    extra=["--write"] if args.write else [] if args.full else ["--readback"]
    subprocess.run([sub,"-B",str(BASE.parent/"auxiliary"/"remote.py"),*extra],
                   env=dict(os.environ,OPENBLAS_NUM_THREADS="1"),check=True)
    subprocess.run([sub,"-B",str(BASE/"mounted.py"),*extra],
                   env=dict(os.environ,OPENBLAS_NUM_THREADS="1"),check=True)
    opt=["--write"] if args.write else [] if args.full else ["--quick"]
    subprocess.run([sys.executable,"-B",str(BASE/"socket_boundary.py"),*opt],check=True)
    print("Reproduced interlock margins and adverse controls. Physical qualification pending. HOLD.")


if __name__=="__main__":
    main()

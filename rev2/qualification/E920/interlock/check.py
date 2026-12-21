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
                "SD_BUS_ON SD_CLK_LINK SD_CLK SD_BUS_ON SD_CMD SD_CMD_CARD GND "
                "SD_DAT0_CARD SD_DAT0 SD_BUS_ON SD_SWITCH_ON SD_ARM SD_POWER_EN SD_MUX_VDD"),
        "U803":("CP GND D Q VCC ~{MR}","SD_CLOCK_REQ GND +3V3 SD_ARM +3V3 SD_CLEAR_N"),
        "U804":("OUT1 IN1− IN1+ V− IN2+ IN2− OUT2 V+",
                "CORE_RAILS_GOOD SD_REF INPUT_MON GND CARD_MON SD_REF SD_BUS_ON +3V3"),
        "U805":("1A GND 2A 2Y VCC 1Y","CORE_RAILS_GOOD GND SD_POWER_EN SD_CLOCK_REQ +3V3 SD_CLEAR_N"),
        "D802":("A1 A2 K","+3V3 SD_3V3 SD_MUX_VDD")}
    expected={(part,str(i)):(fn,net) for part,(pins,nets) in mapping.items()
              for i,(fn,net) in enumerate(zip(pins.split(),nets.split(),strict=True),1)}
    tree=parse(BASE.parent/"checks/native.xml")
    # Pullup count and exact passive orientation matter. Clock must be pulled
    # DOWN on the card side of U802, distinct from CMD and all four DAT pins.
    resistors=[
        ("10k","CRCW060310K0FKEA","SD_3V3",n) for n in
        ("SD_CMD_CARD","SD_DAT0_CARD","SD_DAT1","SD_DAT2","SD_DAT3")]
    resistors.extend([
        ("10k","CRCW060310K0FKEA","+3V3","SD_CD_N"),
        ("22R","CRCW060322R0FKEA","SD_CLK_MCU","SD_CLK_LINK"),
        ("22k","CRCW060322K0FKEA","SD_POWER_EN","GND"),
        ("1k","RNCF0603TKW1K00","GND","SD_3V3"),
        ("7.50k","ERA-3VEB7501V","SD_SWITCH_ON","GND"),
        ("4.53k","TNPW06034K53BEEA","SD_SWITCH_ON","SD_BUS_ON"),
        ("100k","PLTU0805U1003LST5","5V_VIN","/Storage/SD_Interlock/INPUT_MON_MID"),
        ("10k","RNCF0603TKW10K0","INPUT_MON","/Storage/SD_Interlock/MON_RETURN"),
        ("33.2k","RN73H1JTTD3322A05","+3V3","/Storage/SD_Interlock/SD_REF_MID"),
        ("10k","RNCF0603TKW10K0","SD_REF","GND"),
        ("40.2k","TNPW060340K2BEEA","SD_3V3","CARD_MON"),
        ("10k","RNCF0603TKW10K0","CARD_MON","GND"),
        ("22k","CRCW060322K0FKEA","SD_CLK","GND"),
        ("10k","RNCF0603TKW10K0","/Storage/SD_Interlock/INPUT_MON_MID","INPUT_MON"),
        ("10k","RNCF0603TKW10K0","/Storage/SD_Interlock/SD_REF_MID","SD_REF"),
        ("14.3R","CPF0603B14R3E1","/Storage/SD_Interlock/MON_RETURN","GND")])
    values={f"R{i}":row for i,row in enumerate(resistors,801)}
    components={c.get("ref"):c for c in tree.iter("comp")}
    monitor=components["C811"]
    values["C811"]=("16p","GCM1885C1H160FA16J","INPUT_MON","GND")
    require(monitor.findtext("footprint")=="RevB:E920_GCM18_C0G" and
            monitor.findtext("./fields/field[@name='LCSC']")=="C20042082","C811 identity")
    lands={"R810":"E920_ERA3V_0603","R812":"E920_PLTU0805","R814":"E920_RN73H_1J",
           "R811":"E920_TNPW_0603","R821":"E912_CPF_0603"}
    require(components["R810"].findtext("./fields/field[@name='LCSC']")=="C4332029","R810 identity")
    require(components["R811"].findtext("./fields/field[@name='LCSC']")=="C2075111","R811 identity")
    for ref,name in lands.items():
        require(components[ref].findtext("footprint")=="RevB:"+name,("land pattern",ref))
    cap=components["C810"]
    values["C810"]=("470p","GCM1885C1H471FA16D","SD_REF","GND")
    require(cap.findtext("footprint")=="RevB:E920_GCM18_C0G" and
            cap.findtext("./fields/field[@name='LCSC']")=="C3907937" and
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
    from prior189 import verify as archived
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
    from timing import timing
    timing(emit)
    from standby import clock,partial
    clock(emit)
    partial(emit)
    from off_clock import verify as verify_off_clock
    verify_off_clock(emit)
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
    assess(emit,args.full or args.write)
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
    print("Reproduced interlock margins and adverse controls. Physical qualification pending. HOLD.")


if __name__=="__main__":
    main()

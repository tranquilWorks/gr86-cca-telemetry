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
        ("6.8k","CRCW06036K80FKEA","SD_SWITCH_ON","GND"),
        ("4.7k","CRCW06034K70FKEA","SD_SWITCH_ON","SD_BUS_ON"),
        ("182k","TNPW0603182KBEEA","5V_VIN","INPUT_MON"),
        ("10k","RNCF0603TKW10K0","INPUT_MON","GND"),
        ("36.5k","TNPW060336K5BEEA","+3V3","SD_REF"),
        ("4.7k","RNCF0603TKW4K70","SD_REF","GND"),
        ("36.5k","TNPW060336K5BEEA","SD_3V3","CARD_MON"),
        ("4.99k","RNCF0603TKY4K99","CARD_MON","GND"),
        ("22k","CRCW060322K0FKEA","SD_CLK","GND")])
    values={f"R{i}":row for i,row in enumerate(resistors,801)}
    components={c.get("ref"):c for c in tree.iter("comp")}
    for ref,(value,mpn,high,low) in values.items():
        c=components[ref]
        require(c.findtext("value").split()[0]==value and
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
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    parser.add_argument("--full",action="store_true",help="rerun switched trajectories")
    args=parser.parse_args()
    def emit(name,rows):
        save(name,rows,args.write)
    verify_pins(emit)
    from levels import thresholds,power
    thresholds(emit)
    power(emit)
    from supervisor import supervisor
    supervisor(emit)
    from timing import timing
    timing(emit)
    from standby import clock,partial
    clock(emit)
    partial(emit)
    from sequence import sequence
    sequence(emit)
    from life import study
    study(emit)
    from signals import screen
    screen(emit)
    from limits_io import run as current
    current(emit)
    from phases import run as edges
    edges(emit)
    from clear_spice import test as verify_clear
    verify_clear(emit,args.full or args.write)
    from path import run as upstream
    upstream(emit)
    from energy import run as faults
    faults(emit)
    from tracking import run
    run(emit,args.full)
    print("Reproduced interlock margins and adverse controls. Physical qualification pending. HOLD.")


if __name__=="__main__":
    main()

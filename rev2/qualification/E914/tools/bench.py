"""Reuse the sealed capture and inspection tools on E913 in a private temporary tree.
E9.14 identifies inspection procedures. The physical marking stays B3-E9.13.
No device control and no example measurements in an operator draft.
"""
from pathlib import Path
import sys

from windings import B, D, HERE, check, digest

CONTROL = D / "tools/bench.py"
check(__debug__ and digest(CONTROL) == "0ba72a2e69bff61f5fc0b7040440c9f1c3d58a711806c764e793dc5dce5e1ea8",
      "inspection adapter changed")
check(digest(B/"cad/GR86_Rev1.kicad_pcb")=="4ccea7685a29d970b7bd8790f4d8f46f35624d0ebdffa6034cc4f5894863bb6d",
      "wrong physical board")
sys.path.insert(0,str(B/"tools"))
text=CONTROL.read_text().replace("E9.12","E9.14").replace("B3-E9.14","B3-E9.13")
text=text.replace("GR86 R2D E9.14 marking","GR86 R2D E9.13 marking").replace(
    "B3-E9.13 inspection identity","E9.14 inspection identity").replace("E9.14 board hash","E9.13 board hash")
# HOME is the frozen CAD, material and plot authority. Only the forms move.
text=text.replace("HOME/Q","forms_home/Q").replace("b3-912-","b3-914-").replace(
    'Path(scratch)/"E912"', 'Path(scratch)/"E914"')
text=text.replace('    manuals(p)\n    return p','    manuals(p)\n    finish(p)\n    return p')
text=text.replace("bad(configuration,x,dict(cfg,inspection='E9.11'))",
                  "for old in ('E9.11','E9.12','E9.13'):bad(configuration,x,dict(cfg,inspection=old))")
text=text.replace("and 23 refused","and 27 refused")
text=text.replace('("setup","integrated","challenge")','("setup","integrated","challenge","routine-check")')
text=text.replace('"setup":["--only","setup"]','"setup":["--only","setup"],"routine-check":["--only","routine"]')
steps={
    "I01":"Block ordering on the E9.14 RFQ and power disposition. Bind the exact E9.13 films, manufacturing archive hash, factory rider and both receipts. Record reviewer, authority, date, restrictions and scope. No automatic prototype release.",
    "I02":"Inspect D501 to J701 joints on both faces, its ground via and clamp returns, C532.2, U401 toe clearance and unpasted pads. Match all 52 factory joints on the preferred build and check C407 rear restraint and vent.",
    "I03":"Use the E913 native contact landmarks at J201. Sense VTREF only. Verify the return before mating signals. No service USB power path.",
    "I04":"Monitor U121 input at its pins. Require 10–16 V steady. Keep U121 total ≤0.930 A including uncertainty. Keep F1 ≤1.8 A. Hold on any evidence of write limiting or loss of regulation.",
    "I05":"Match both blank manifests and verified pre-boot dumps on new units. Preserve NVS on updates. Use a commissioned physical station. Record time to first sync and BLE from the original F1 crossing.",
    "I06":"Record the actual build, lot, firmware, fixture and transducer revisions. Requalify on changes and for the second lot.",
    "I07":"Identify owner installation minutes separately from factory solder work. Attach the controlled package SHA-256 and both image IDs.",
    "A01":"Capture local VIN, SW, IL, FB and P/A/S/T simultaneously with uncertainty at 10, 12, 14 and 16 V local where supported. Include startup, 150 mA precharge baseline, real writes, guarded ceiling, release and hot recovery. Reject recurrent truncation or valley inhibition on service loads and require positive worst-case peak reserve including errors to 1.25 A. Preserve 0–60 °C local scope. Verify D501 clamp at the protected device under approved pulses.",
    "A02":"Check paste exclusion at all U401 pads, orientation at GPS_3V3 and field strength with final shield and housing.",
    "A03":"Require written charge and shipping disposition for the exact FMR before exposure. Log both R412 ends, TP403 PPS, UART and actual UTC uncertainty on one clock.",
    "A04":"Compare both plated coupon cross sections with signed compensation. Include the USB_DM tee, J1201 four shell stakes and ground returns. Service requires separate F1 power.",
    "A05":"Verify fitted R301 with listen-only startup. Record independent TX, ACK and error observations across boot, service, reset and fault.",
    "A06":"Use the production 16 MiB SKU 28141 image for visible acceptance. Keep the characterization image separate. Confirm polarized RS-485 and the powered far end.",
    "A07":"Use the qualified probe guide at R1401 and R1403 with no connector removal. Check J701 harness alignment and clamp operation.",
    "A08":"Compare offline GNSS withdrawals and ordering to PPS and independent truth through power gaps. Record cold and restored sync deadlines with every retry.",
    "A09":"Issue only a separate signed disposition. No manufacturing or vehicle authority is implied.",
}


def finish(p):
    def links(s):
        for old,new in [("../../REVISION.md","../../../E912/REVISION.md"),
                        ("../../checks/power/","../../../E912/checks/power/"),
                        ("../../checks/","../../../E913/checks/")]:
            s=s.replace("]("+old,"]("+new)
        return s.replace("[routine.py](../../tools/bench.py)","[routine.py](../../../E9/bench/first-article/routine.py)").replace(
            "Use SHA-256 of checks/plots-HOLD.zip","Use SHA-256 of E913/checks/plots-HOLD.zip").replace(
            "of assembly/BOM.csv for parts or assembly/fallback/BOM.csv","of E913/assembly/BOM.csv for parts or E913/assembly/fallback/BOM.csv").replace(
            "[E9.14 limits]","[E9.12 limits]").replace("Use E9.14 with C407","Use E9.13 hardware with C407").replace(
            "E9.14 electrical limits","inherited E9.12 electrical limits").replace(
            "E9.14 power envelope","E9.12 power envelope").replace(
            "The engineering candidate has no signed physical record.",
            "The held E9.13 build has no signed physical record.")
    for md in p.glob("*.md"):
        if md.stem not in ("ITP","ATP","README","ROUTINE","CAPTURES"):
            continue
        lines=[]
        for line in links(md.read_text()).splitlines():
            if md.stem in ("ITP","ATP") and line.startswith("| ") and line[2:5] in steps:
                check(line.endswith("|"),line)
                line=line[:-1].rstrip()+" "+steps[line[2:5]]+" |"
            lines.append(line)
        lines.insert(1,"\n**HOLD** • [E9.14 traveler](../../operator/TRAVELER.md) for the E9.13 board only. No physical passes.")
        md.write_text("\n".join(lines)+"\n")
    rows=scope["read"](p/"record.csv")
    check(len(rows)==16 and set(steps)=={r["test_id"] for r in rows},"inspection scope")
    for r in rows:
        r["step"]=links(r["step"])
        r["acceptance"]=links(r["acceptance"])+" "+steps[r["test_id"]]
    scope["table"](p/"record.csv",rows)


scope=dict(forms_home=HERE,finish=finish,__name__="e914_inspection")
exec(compile(text,"E914/inspection-adapter","exec"),scope)
if __name__=="__main__":
    scope["main"](sys.argv[1:])

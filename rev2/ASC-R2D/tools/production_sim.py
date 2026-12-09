"""Run bounded ngspice transient screens of the fitted feedback and reset networks."""
import argparse
import csv
import itertools
import os
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kicad-cli", default=os.getenv("KICAD_CLI", "kicad-cli"))
    parser.add_argument("--ngspice", default=os.getenv("NGSPICE", "ngspice"))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temporary:
        work = Path(temporary)
        netlist = work / "circuit.xml"
        subprocess.run([args.kicad_cli, "sch", "export", "netlist", "--format", "kicadxml",
                        "-o", netlist, ROOT / "cad/GR86_Rev1.kicad_sch"], check=True)
        tree = ET.parse(netlist)
        comps = {c.get("ref"): c for c in tree.findall("components/comp")}
        pins = {(p.get("ref"), p.get("pin")): n.get("name") for n in tree.findall("nets/net")
                for p in n.findall("node")}
        def check(ref, nets):
            if [pins[ref, str(i)] for i in range(1, 1 + len(nets.split()))] != nets.split():
                raise ValueError(f"Unexpected simulation topology at {ref}")
        for ref, nets in {"R121":"5V_RON GND", "R122":"5V_SOURCE 5V_FB", "R123":"5V_FB GND",
                          "R124":"5V_SW 5V_RIPPLE", "C125":"5V_RIPPLE 5V_SOURCE",
                          "C126":"5V_RIPPLE 5V_FB", "L121":"5V_SW 5V_SOURCE",
                          "R201":"+3V3 ESP_EN", "R203":"SUP_RESET_RAW ESP_EN",
                          "R204":"+3V3 SUP_RESET_DELAY",
                          "U202":"SUP_RESET_RAW GND +3V3 SUP_RESET_DELAY +3V3 +3V3"}.items():
            check(ref, nets)
        def part(ref):
            return comps[ref].findtext('fields/field[@name="SupplierMPN"]')
        if part("U202") != "TPS3808EG33DBVRQ1" or not comps["C203"].findall("property[@name='dnp']"):
            raise ValueError("Expected E-generation supervisor and unpopulated reset capacitor")
        if part("U121") not in ("LM5164QDDARQ1", "LM5013QDDARQ1"):
            raise ValueError("No screen for the fitted regulator")
        async_buck = part("U121") == "LM5013QDDARQ1"
        if async_buck:
            check("D121", "5V_SW GND")
        def value(ref):
            label = comps[ref].findtext("value").split()[0]
            m = re.fullmatch(r"(\d+(?:\.\d+)?)([kpun])", label)
            if not m:
                raise ValueError(f"Unrecognized {ref} value {label}")
            return float(m[1]) * {"k":1e3,"u":1e-6,"n":1e-9,"p":1e-12}[m[2]]
        def spice(circuit, measures):
            deck = work / "screen.cir"
            deck.write_text(circuit + "\n.end\n")
            result = subprocess.run([args.ngspice, "-b", str(deck)], cwd=work, text=True,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if result.returncode:
                raise ValueError(result.stdout[-2500:])
            data = {}
            for name in measures:
                m = re.search(rf"^{name}\s*=\s*([-+.\deE]+)", result.stdout, re.M)
                if not m:
                    raise ValueError(result.stdout[-2500:])
                data[name] = float(m[1])
            return data
        for ref,expected in {"R124":"RT0603BRD074K22L", "C125":"GRM1885C1H103FA01D",
                             "C126":"C0603C910F5GACTU"}.items():
            if part(ref)!=expected: raise ValueError(f"Ripple tolerance mismatch at {ref}")
        results = []
        for vin, vf, corner in itertools.product((6.0,7.5,9.0,12.0,16.0,24.0),
                (.45,.9) if async_buck else (0.,), (-1,1)):
            # Switched source with volt-second balance at 5 V. CCM only. No control-loop macro.
            ron = value("R121") * (1 + .001*corner)
            ton = ron / (2.5e9 * vin)
            duty = (5+vf)/(vin+vf)
            period = ton / duty
            # Nominal switch edges, and opposite coupling-cap corner for conservative attenuation.
            response = spice(f"""Fitted Type-3 injection network
Vsw sw 0 pulse({-vf} {vin} 0 1n 1n {ton-1e-9} {period})
Vout out 0 5
Rtop out fb {value("R122")}
Rbot fb 0 {value("R123")}
Ra sw ripple {value("R124") * (1 + .0035*corner)}
Ca ripple out {value("C125") * (1+.013*corner)}
Cb ripple fb {value("C126") * (1-.013*corner)}
.tran {period/60} {1250*period}
.measure tran ripple_pp pp v(fb) from={1248*period} to={1250*period}""", ["ripple_pp"])
            fb = response["ripple_pp"]
            results.append(("feedback",vin,vf,corner,ton*1e9,1e-3/period,fb*1e3,"","","","","",
                            "inside" if 50e-9 <= ton <= 1e-6 and period>=1e-6 and fb>=.012 else "outside"))
        if not 40e3 <= value("R204")*.99 < value("R204")*1.01 <= 200e3:
            raise ValueError("Reset time strap outside the 180–420 ms selection range")
        for rail, delay in itertools.product((3.0,3.393206),(.180,.420)):
            # Prescribed drain assertion/release envelope. R203 and R201 use worst error for VOL.
            # 100 pF is an assumed test-fixture load; board C203 is DNP.
            res=spice(f"""Reset output and CHIP_PU recovery
Vrail rail 0 {rail}
Vvol low 0 .4
Vgate gate 0 PWL(0 1 {delay} 1 {delay+1e-9} 0 {delay+.0005} 0 {delay+.000500001} 1)
Sreset raw low gate 0 open_drain
.model open_drain sw(ron=0.01 roff=1e12 vt=.5 vh=.02)
Rpu rail en {value("R201")*.99}
Rlim en raw {value("R203")*1.01}
Cprobe en 0 100p
.tran 5u {delay+.001}
.measure tran asserted find v(en) at={delay-.0001}
.measure tran high find v(en) at={delay+.0003}
.measure tran reasserted find v(en) at={delay+.0008}""", ["asserted","high","reasserted"])
            ok=max(res["asserted"],res["reasserted"])<rail*.25 and res["high"]>rail*.75
            results.append(("reset","","","","","","",rail,delay*1000,res["asserted"],res["high"],res["reasserted"],
                            "inside" if ok else "outside"))
        with args.output.open("w",newline="") as stream:
            writer=csv.writer(stream,lineterminator="\n")
            writer.writerow(("screen","VIN_V","diode_Vf_V","tolerance_corner","ton_ns","fsw_kHz","FB_pp_mV",
                             "VDD_V","prescribed_release_ms","EN_low_V","EN_high_V","EN_reasserted_V",
                             "datasheet_screen"))
            for row in results:
                writer.writerow([f"{v:.7g}" if isinstance(v,float) else v for v in row])


if __name__ == "__main__":
    main()

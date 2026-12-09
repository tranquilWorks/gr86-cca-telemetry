"""Check how the reservoir affects U501 while the protected output ramps."""
import csv
from itertools import product
from pathlib import Path
import sys
from xml.etree import ElementTree
from switching import bank_values


def main(netlist, output):
    doc = ElementTree.parse(netlist)
    caps = bank_values(doc)
    base = caps["OIL_EFUSE_OUT"] + caps["OIL_5V"]
    dvdt = doc.find("components/comp[@ref='C501']/value").text
    limit = doc.find("components/comp[@ref='R505']/value").text
    if not dvdt.startswith("2.2u ") or not limit.startswith("120k "):
        raise ValueError("U501 timing/limit network requires review")
    rows = []
    # Table 7.5 and Eq. 1 of SLVSDG2G. The static-current limits have
    # specified test conditions; they are a comparison, not a 5 V guarantee.
    for name, timer, extra in (("fitted", 2.2, 0), ("compensated", 2.2, 220),
                               ("22 uF ramp trial", 22, 220), ("47 uF ramp trial", 47, 220)):
        for ct_fraction, current, gain, bulk_fraction in product(
                (.35,.60,.90,1.2), (4.,5.5), (23.75,25.5), (.8,1.2)):
            slope = current*gain/(timer*ct_fraction)
            external_cap = 1.2*base + extra*bulk_fraction*1e-6
            total = .075 + slope*external_cap
            rows.append([name,timer,ct_fraction,current,gain,extra,bulk_fraction,
                         slope,5/slope,total*1000,80.-total*1000])
    with Path(output).open("w",newline="") as stream:
        out=csv.writer(stream,lineterminator="\n")
        out.writerow("variant timer_uF timer_fraction drive_uA gain reservoir_uF reservoir_fraction ramp_V_s ramp_to_5V_s total_mA margin_to_80mA_mA".split())
        out.writerows(rows)


if __name__=="__main__":
    main(*sys.argv[1:])

"""Discrete HOLD experiments only. Never write product CAD or permit arbitrary pairings."""
import csv
import json
import xml.etree.ElementTree as ET

from windings import CONTROL, check, contract, digest, refuse

LEAD = "7443551181"
RON = {23700: ("RT0603BRD0723K7L", "23.7k"), 22100: ("RT0603BRD0722K1L", "22.1k"),
       21500: ("RT0603BRD0721K5L", "21.5k")}
POLY = {100: ("16SVT100M", "100u"), 47: ("25SVPF47M", "47u"), 10: ("25SVPD10M", "10u")}


def valid(v, key, lcode, rcode, opts):
    l, r, c = key
    check(key == (CONTROL, 23700, 100) or
          (l == LEAD and r in RON and (c == 100 or (r == 21500 and c in (47,10)))), "mixed configuration")
    check(all(v[k] == x for k, x in contract(l).items()), "copied winding")
    check(lcode == ("C6089378" if l == CONTROL else "") and
          rcode == ("C861245" if r == 23700 else ""), "stale catalog")
    check(v["R121"] == r and opts == (r, 8450, 10000, 22000, 261000, 2, c, 66, 6 if l == CONTROL else 18),
          "wrong timing, winding or population")
    check(v["C136"] == c*1e-6 and v["C131"] == 2*c*1e-6, "wrong reservoirs")


def replace(comp, old, new, code):
    mpn, val = old
    def translate(name, value):
        if name in ("Qualification", "Description", "description", "ProcurementRoute", "ProcurementURL"):
            return "E915 sensitivity HOLD"
        return value.replace(mpn, new[0]).replace(val, new[1]).replace(code, "")
    for el in comp.iter():
        name = el.get("name", el.tag)
        if el.tag == "property":
            el.set("value", translate(name, el.get("value", "")))
        if el.text:
            el.text = translate(name, el.text)


def bind(work, key, bound, binder):
    l, r, c = key
    v, ev = bound
    spec_path = work/"power/model-contract.json"
    base = spec_path.read_bytes()
    spec = json.loads(base)
    spec["L121"] = ev["contract"]
    xml = ET.parse(work/l/"trial.xml")
    rows = list(csv.DictReader((work/l/"trial.csv").open()))
    folder = work/l/f"{r}-{c}"
    folder.mkdir()
    f, g = folder/"candidate.xml", folder/"candidate.csv"
    timing, = (x for x in rows if x["Designator"] == "R121")
    check(timing["Footprint"] == "RevB:R_0603_1608Metric" and timing["MPN"] == RON[23700][0]
          and timing["LCSC Part #"] == "C861245", "R121 parent")
    if r != 23700:
        replace(xml.find('components/comp[@ref="R121"]'), RON[23700], RON[r], "C861245")
        timing.update(MPN=RON[r][0], Comment=RON[r][1]+" /0.1%")
        timing["LCSC Part #"] = ""
        spec["R121"]["parts"] = dict([RON[r]])
    if c != 100:
        old, = (x for x in rows if x["Designator"] == "C131,C136,C507")
        check(old["MPN"] == "16SVT100M" and old["LCSC Part #"] == "C3275681", "capacitor parent")
        old["Designator"] = "C507"
        trial = dict(old, Designator="C131,C136", MPN=POLY[c][0], Comment=f"{c}u /25V POLYMER")
        trial["LCSC Part #"] = ""
        rows.append(trial)
        for ref in ("C131", "C136"):
            spec[ref]["parts"] = dict([POLY[c]])
            item = xml.find(f'components/comp[@ref="{ref}"]')
            replace(item, POLY[100], POLY[c], "C3275681")
            item.find("value").text = trial["Comment"]
    xml.write(f, encoding="utf-8")
    with g.open("w") as out:
        w = csv.DictWriter(out, timing, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    check(l == CONTROL or b"C6089378" not in f.read_bytes()+g.read_bytes(), "stale coil ID")
    check(r == 23700 or b"C861245" not in f.read_bytes()+g.read_bytes(), "stale resistor ID")
    opts = (r, *ev["options"][1:6], c, *ev["options"][7:])
    lc, rc = ev["catalog"], timing["LCSC Part #"]
    spec_path.write_text(json.dumps(spec, indent=2)+"\n")
    try:
        a = binder(f, g)
        a["C131"] += a["C136"]
        a["distributed"] = True
        valid(a, key, lc, rc, opts)
        check(a == dict(v, R121=r, C131=2*c*1e-6, C136=c*1e-6), "unintended delta")
        for bad in (dict(R121=r+1), dict(Isat_A=14 if l == LEAD else 7.5),
                    dict(DCR_max_25C_ohm=0), dict(C136=0), dict(L121=15e-6)):
            refuse(lambda: valid(dict(a, **bad), key, lc, rc, opts))
        refuse(lambda: valid(a, key, "" if lc else "C6089378", rc, opts))
        refuse(lambda: valid(a, key, lc, "" if rc else "C861245", opts))
        refuse(lambda: valid(a, key, lc, rc, opts[:-1]+(15,)))
        refuse(lambda: valid(a, (CONTROL,21500,100), lc, rc, opts))
        bad = folder/"wrong.csv"
        bad.write_text(g.read_text().replace(RON[r][0], "WRONG"))
        refuse(lambda: binder(f, bad))
        if r != 23700:
            refuse(lambda: binder(work/l/"trial.xml", work/l/"trial.csv"))
        evidence = dict(xml=digest(f), bom=digest(g), model=digest(spec_path), options=opts,
                        original=ev, timing=RON[r], polymer=POLY[c], **contract(l))
    finally:
        spec_path.write_bytes(base)
    return a, evidence

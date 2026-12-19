"""HOLD. Generate isolated model inputs from the exact E913 control and re-bind.
Never modify a product or expose a trial as an assembly file.
"""
import ast
import csv
from copy import deepcopy
from hashlib import sha256
import inspect
import json
import math
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parents[1]
B = HERE.with_name("E913")
D = HERE.with_name("E912")
CONTROL = "7443551600"
# Nominal uH, mOhm at 20 C, limit at 25 C (ohm), I50K, typical I30%, typical I10%.
LEADS = {CONTROL: (6, 8.4, .00943, 12, 14, 6),
         "7443551151": (15.4, 14.8, .0166056, 9, 8, 3.5),
         "7443551181": (18, 22, .024684, 7.5, 7.5, 3.5)}
LIMITS = (5.6e-6, 15.0001e-6)


def check(ok, error):
    if not ok:
        raise ValueError(error)


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def contract(mpn):
    check(mpn in LEADS, "unknown winding")
    u, _, d, rms, sat, _ = LEADS[mpn]
    return dict(MPN=mpn, L121=u*1e-6, DCR_max_25C_ohm=d, tolerance=.2, Irms_A=rms, Isat_A=sat)


def validate(p, mpn, options, inventory, ron=23700):
    expected = contract(mpn)
    check(all(p[k] == v for k, v in expected.items()), "wrong winding parameters")
    check(options == (23700, 8450, 10000, 22000, 261000, 2, 100, 66, LEADS[mpn][0]), "option mismatch")
    check(inventory == ("C6089378" if mpn == CONTROL else ""), "wrong stock identity")
    check(21000 <= ron <= 35000 and p["R121"] == ron, "wrong timing resistor")
    if mpn == CONTROL:
        check(LIMITS[0] <= p["L121"] <= LIMITS[1], "legacy distribution")
    else:
        # Two discrete nominal extensions only. Never widen the production interval.
        check(LIMITS[1] < p["L121"] <= 18e-6 and p["L121"] in (15.4*1e-6, 18*1e-6),
              "trial distribution")


def bind_trial(work, mpn, stock, binder):
    # power.prepare has already matched the selection history, independent
    # evidence, exact E6 source digests and E913 part changes. Keep that anchor.
    from power import OPTIONS, EXPECTED, VALUES
    from buck_parts import DESIGN
    from selection import GEOMETRY
    check(EXPECTED["L121"] == DESIGN["L121"][0] == stock["MPN"] == CONTROL
          and VALUES["L121"] == ("15u","6u") and DESIGN["L121"][1] == "C6089378"
          and GEOMETRY["WE_HCI1365"] == (6.,4.5,5.,.25), "parent generator")
    folder = work/mpn
    folder.mkdir()
    opts = tuple(map(int, OPTIONS.split(",")))[:-1] + (LEADS[mpn][0],)
    path = work/"power/model-contract.json"
    base = path.read_bytes()
    spec = json.loads(base)
    prop = contract(mpn)
    value = f"{LEADS[mpn][0]:g}u"
    spec["L121"].update(parts={mpn:value}, winding={k:v for k,v in prop.items() if k != "L121"})
    xml = ET.parse(B/"checks/native.xml")
    comp = xml.find('components/comp[@ref="L121"]')
    bom = list(csv.DictReader((B/"assembly/BOM.csv").open()))
    row, = [r for r in bom if r["Designator"] == "L121"]
    check(row["Footprint"] == "RevB:E912_WE_HCI1365" and row["MPN"] == CONTROL, "footprint")
    if mpn != CONTROL:
        row.update(MPN=mpn, Comment=value+" /20%")
        row["LCSC Part #"] = ""
        for tag in comp.iter():
            if tag.tag == "property":
                prop_name = tag.get("name")
                if prop_name in ("Description","Qualification","ProcurementRoute","ProcurementURL"):
                    tag.set("value","Trial only HOLD")
                else:
                    tag.set("value",tag.get("value","").replace(CONTROL,mpn).replace("C6089378",""))
            if not tag.text:
                continue
            name = tag.get("name",tag.tag)
            if name in ("Description","description","Qualification","ProcurementRoute","ProcurementURL"):
                tag.text = "Trial only HOLD"
            else:
                tag.text = tag.text.replace(CONTROL,mpn).replace("C6089378","").replace("6u /20%",row["Comment"])
    f, g = folder/"trial.xml", folder/"trial.csv"
    xml.write(f,encoding="utf-8")
    with g.open("w") as out:
        writer = csv.DictWriter(out,row.keys(),lineterminator="\n")
        writer.writeheader()
        writer.writerows(bom)
    check(mpn==CONTROL or all(x not in f.read_bytes()+g.read_bytes() for x in (b"C6089378",CONTROL.encode())),"retained stock code")
    path.write_text(json.dumps(spec,indent=2)+"\n")
    try:
        v = binder(f,g)
        v["C131"] += v["C136"]
        v["distributed"] = True
        validate(v,mpn,opts,row["LCSC Part #"])
        check(v == dict(stock,**prop), "unintended parameter change")
        evidence = dict(status="trial only HOLD",options=opts,contract=spec["L121"],xml=digest(f),
                        bom=digest(g),model_contract=digest(path),catalog=row["LCSC Part #"],
                        legacy_range_pass=LIMITS[0]<=v["L121"]<=LIMITS[1])
        bad = folder/"bad.csv"
        bad.write_text(g.read_text().replace(mpn,"WRONG"))
        refuse(lambda: binder(f,bad))
        if mpn != CONTROL:
            refuse(lambda: binder(B/"checks/native.xml",B/"assembly/BOM.csv"))
    finally:
        path.write_bytes(base)
    bad_values = {"MPN":"7443551199","DCR_max_25C_ohm":0,"L121":15.e-6,"Irms_A":13,
                  "Isat_A":15,"tolerance":.1,"R121":35001}
    for field, value in [*bad_values.items(),("L121",18.01e-6),("L121",5.59e-6),
                         ("DCR_max_25C_ohm",math.nan),("DCR_max_25C_ohm",.0001)]:
        refuse(lambda: validate(dict(v,**{field:value}),mpn,opts,row["LCSC Part #"]))
    refuse(lambda: validate(v,mpn,opts[:-1]+(15,),row["LCSC Part #"]))
    refuse(lambda: validate(v,mpn,opts,"C6089378" if mpn!=CONTROL else ""))
    return v,evidence


def refuse(fn):
    try:
        fn()
    except ValueError:
        return
    raise RuntimeError("negative control accepted")


def judge_for(module, winding):
    # Preserve every original test, substitute only the two fixed winding thresholds.
    literal = inspect.getsource(module.judge)
    for old,new in (('ceiling_A"]<14','ceiling_A"]<sat'),('rms_A"]<12','rms_A"]<rms')):
        check(literal.count(old)==1,old)
        literal = literal.replace(old,new)
    scope = dict(sat=winding["Isat_A"],rms=winding["Irms_A"])
    exec(compile(literal,"trial_judge","exec"),scope)
    return scope["judge"]


def thermal(effective, ron):
    # Read the actual function without importing top-level distribution campaign code.
    source = (B/"tools/heat121.py").read_text()
    func, = [t for t in ast.parse(source).body if isinstance(t,ast.FunctionDef) and t.name=="temp_loss"]
    env = dict(inductance=effective/.8,ron=ron)
    exec(compile(ast.Module([func],type_ignores=[]),"heat121","exec"),env)
    return env["temp_loss"]

#!/usr/bin/env python3
"""Independent E9.12 review from the delivered films, PCB text and procurement tables.

No imports from either design tree. This decodes the specific KiCad 9 and
Excellon records used here. Reject unfamiliar constructs at the measured
locations. Do not use this as a general Gerber or PCB parser.
"""
from collections import Counter
import csv
from datetime import datetime, timezone
from decimal import Decimal as D
import hashlib
from itertools import product
import json
import math
from pathlib import Path
import re
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
NEW = HERE.parents[3] / "qualification/E912"
OLD = NEW.parent / "E9"
FIXED = {
    "R110": "WSL2512R0330FEA18", "R160": "RN73C2A6K34BTDF", "R503": "RT0603BRD0736K5L",
    "R131": "WSLP0603R0330FEA", "R136": "WSLP0603R0330FEA", "R1205": "RT0603BRD07267KL",
    "L151": "XGL6030-682MEC", "J1201": "USB4105-GF-A", "U1102": "THVD2410DR",
    "R165": "CRM2512-FX-4R70ELF", "C127": "CGA6M1X7S1A336M200AC", "C128": "CGA6M1X7S1A336M200AC",
}
ROLES = {"FACTORY_SMT", "FACTORY_THT", "OWNER"}
Z = NEW / "checks/plots-HOLD.zip"


def check(test, detail):
    if not test:
        raise ValueError(detail)


def identity():
    """Check file identity even when the packet is unpacked outside Git."""
    def oid(kind, data):
        return hashlib.sha1(f"{kind} {len(data)}".encode()+b"\0"+data).digest()
    def tree(path):
        entries = []
        for f in sorted(path.iterdir(), key=lambda x:(x.name+("/" if x.is_dir() else "")).encode()):
            check(not f.is_symlink(), f.name)
            if f.is_dir():
                entries.append(b"40000 "+f.name.encode()+b"\0"+tree(f))
            else:
                entries.append(b"100644 "+f.name.encode()+b"\0"+oid("blob",f.read_bytes()))
        return oid("tree",b"".join(entries))
    seal = NEW/"SHA256SUMS"
    check(hashlib.sha256(seal.read_bytes()).hexdigest() ==
          "d72925f276d4fd4921d6e6eec7c6e022987225f25f851da01fa760a9e0eb970f", "seal")
    product = tree(NEW).hex()
    check(product == "9a0c5783ab2cbd8fff2ad932e291db378d6af21d", "product bytes under regular 100644 mode")
    return product


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, strict=True))


def by_ref(path, field="Designator", sep=","):
    indexed = {}
    for record in rows(path):
        for ref in record[field].split(sep):
            check(re.fullmatch("[A-Z]+[0-9]+", ref) and ref not in indexed, (path.name, ref))
            indexed[ref] = record
    return indexed


def native(folder):
    board = (folder / "cad/GR86_Rev1.kicad_pcb").read_text()
    fitted = {}
    seen = set()
    for section in board.split('\n\t(footprint "')[1:]:
        block = section.split("\n\t)")[0]
        properties = dict(re.findall(r'\n\t\t\(property "([^"]+)" "([^"]*)"', block))
        r = properties["Reference"]
        check(r not in seen, r)
        seen.add(r)
        if properties.get("Assembly") not in ROLES:
            continue
        check("(attr " not in block or " dnp" not in block.split("(attr ")[1].split(")")[0], r)
        side = re.search(r'\n\t\t\(layer "([FB])\.Cu"\)', block)[1]
        x, y, *turn = map(D, re.search(r'\n\t\t\(at ([^)]*)\)', block)[1].split())
        check(len(turn) <= 1, r)
        fitted[r] = dict(properties, footprint=block.partition('"')[0],
                         side="Top" if side == "F" else "Bottom",
                         pose=(x, -y, turn[0] if turn else D(0)))
    check(len(seen) == 420 and len(fitted) == 367, (folder.name, len(seen), len(fitted)))
    return fitted


def compare_schedule(part, board, owners):
    w = NEW / "sourcing" / part
    lines = by_ref(w / "schedule-HOLD.csv", "refs", " ")
    check(lines.keys() == board.keys(), (part, "coverage"))
    prices, previous = [], []
    for line in rows(w / "schedule-HOLD.csv"):
        refs = line["refs"].split()
        m = line["mpn"]
        check(set(refs) == {r for r in board if board[r]["MPN"] == m}, (part, m, refs))
        check((int(line["sites"]), int(line["fitted25"]), int(line["fitted50"])) ==
              (len(refs), 25*len(refs), 50*len(refs)), (m, "quantities"))
        check(line["status"] == "HOLD" and line["allocation"] == "unconfirmed", m)
        for ref in refs:
            check(line["installer"] == ("owner" if ref in owners else "JLCPCB"), ref)
            check(line["code"] == board[ref].get("LCSC", ""), (ref, "code"))
        if line["installer"] == "owner":
            continue
        if line["pool_display_usd"]:
            check(line["date"] == "2026-12-17", (m, "price date"))
            prices.append(D(line["pool_display_usd"]))
        elif line["legacy_pool_usd"]:
            t = datetime.fromisoformat(line["legacy_date"])
            check(t.tzinfo == timezone.utc and t.date().isoformat() == "2026-12-09", (m, "sensitivity date"))
            previous.append(D(line["legacy_pool_usd"]))
    if part == "preferred":
        check((len(prices), sum(prices), len(previous), sum(previous)) ==
              (15, D("1646.36"), 87, D("3223.9086")), ("mixed-date sensitivity", sum(prices), sum(previous)))
        t = lines["C127"]
        check(t["mpn"] == FIXED["C127"] and t["code"] == "C3833292" and
              t["buy_minimum"] == "17" and t["buy_pool_floor"] == "100" and
              t["check_first"] == "preorder" and t["pool_display_usd"] == "55.79", "TDK preorder")
    else:
        check((len(prices), sum(prices), len(previous), sum(previous)) ==
              (14, D("1415.99"), 87, D("3223.9086")), "C407 handover sensitivity")
    return {"dated_display": str(sum(prices)), "additional_legacy": str(sum(previous)),
            "remaining_factory_mpns": len(set(x["MPN"] for k,x in board.items() if k not in owners))
                                      - len(prices) - len(previous)}


def populations():
    before, after = native(OLD), native(NEW)
    proposal = by_ref(HERE.parent / "jlc/offers/one-owner-BOM-HOLD.csv")
    check(set(proposal) == before.keys() - {"U401"}, "offer coverage")
    proposed = {r for r in proposal if proposal[r]["MPN"] != before[r]["MPN"]}
    taken = {r for r in proposed if r in after and after[r]["MPN"] == proposal[r]["MPN"]}
    count = (len(proposed), len({proposal[r]["MPN"] for r in proposed}), len(taken))
    check(count == (29, 22, 14), count)
    for r, value in FIXED.items():
        check(before[r]["MPN"] == after[r]["MPN"] == value, r)
    check(before.keys() - after.keys() == {"C165", "R180"} and
          after.keys() - before.keys() == {"C168", "U154"}, "position changes")
    global_intake = {r for r, p in after.items() if not p.get("LCSC") and r != "U401"}
    check(global_intake == {"L121","C407","R128","R151","R153","R155","R511","R521"}, "open codes")
    for r, p in after.items():
        check(p["MPN"] == p["SupplierMPN"], r)
        if r in ("C127","C128"):
            check(p["footprint"] == "RevB:E912_TDK_CGA6_336" and p["LCSC"] == "C3833292", r)
        else:
            check(p["footprint"] != "RevB:E912_TDK_CGA6_336", r)
    result = dict(proposed=count[0], distinct=count[1], accepted_as_offered=sorted(taken),
                  revised=sorted(proposed - taken), protected=len(FIXED), unresolved_codes=sorted(global_intake))
    for name, sub, owners in (("preferred", "", {"U401"}),
                              ("contingency", "fallback", {"U401","C407"})):
        path = NEW / "assembly" / sub
        bom = by_ref(path / "BOM.csv")
        positions = by_ref(path / "CPL.csv")
        manual = by_ref(path / "manual.csv")
        owner = by_ref(path / "owner.csv")
        check(set(owner) == owners and positions.keys() == bom.keys() == after.keys() - owners, name)
        check(set(manual) == {r for r in positions if after[r]["Assembly"] == "FACTORY_THT"}, name)
        check(sum(t["Layer"] == "Top" for t in manual.values()) == 9, "through-hole count")
        check(len(bom) - len(manual) == 356, "SMT count")
        for r in after:
            row = owner[r] if r in owners else bom[r]
            p = after[r]
            check((p["MPN"], p["footprint"]) == (row["MPN"], row["Footprint"]), (name, r, "identity"))
            if r in owners:
                check(p["side"] == row["Side"], r)
                continue
            check((p.get("LCSC", ""), p["Manufacturer"]) ==
                  (row["LCSC Part #"], row["Manufacturer"]), (name, r, "supplier"))
            c = positions[r]
            if r in manual:
                check(manual[r] == c, (name, r, "manual"))
            x, y, a = p["pose"]
            check(c["Layer"] == p["side"] and (D(c["Mid X"].removesuffix("mm")),
                  D(c["Mid Y"].removesuffix("mm"))) == (x,y) and
                  (a-D(c["Rotation"])) % D(360) == 0, (name, r, "transform"))
        result[name] = dict(factory=len(positions), owner=sorted(owners),
                            layers=dict(Counter(r["Layer"] for r in positions.values())),
                            **compare_schedule(name, after, owners))
    return result


def flashes(text):
    check("%FSLAX46Y46*%" in text and "%MOMM*%" in text and "%LPC*%" not in text,
          "expected 4.6 absolute positive exposures")
    apertures = dict(re.findall(r'^%ADD(\d+)([^\*]+)\*%$', text, re.M))
    aperture = net = ref = pin = None
    result = {}
    for line in text.splitlines():
        if m := re.fullmatch(r"D(\d+)\*", line):
            aperture = apertures[m[1]]
        elif line.startswith("%TO.N,"):
            net = line[6:-2]
        elif line.startswith("%TO.P,"):
            ref, pin = line[6:-2].split(",")[:2]
        elif line.startswith("%TO.C,"):
            ref = line[6:-2]
        elif line == "%TD*%":
            net = pin = ref = None
        elif m := re.fullmatch(r"X(-?\d+)Y(-?\d+)D03\*", line):
            result.setdefault((int(m[1]), int(m[2])), []).append((aperture, ref, pin, net))
    return result


def mask_contours(text):
    check("%TF.FilePolarity,Negative*%" in text and "%FSLAX46Y46*%" in text and
          "%MOMM*%" in text and "%LPC*%" not in text, "mask definition")
    openings = {}
    for record in re.findall(r"G36\*(.*?)G37\*", text, re.S):
        points = [(int(x), int(y)) for x,y in re.findall(r"X(-?\d+)Y(-?\d+)D0[12]\*", record)]
        xx, yy = zip(*points)
        cx, cy = (min(xx)+max(xx))*.5, (min(yy)+max(yy))*.5
        if (cx,cy) in CENTRES:
            check((cx,cy) not in openings and len(points) == 21 and points[0] == points[-1]
                  and record.count("D01*") == 20 and record.count("D02*") == 1, "opening contour")
            openings[cx,cy] = [((x-cx)/1e6, (y-cy)/1e6) for x,y in points[:-1]]
    check(len(openings) == len(CENTRES), "four mask contours")
    return openings


def contained(vertices, side, half_band=1.0, axis_error=.100, angle=1.):
    """Bound rotation continuously using a box around the sine/cosine arc.

    Every point of the wettable .20 by 2.00 strip on a 2.8 to 3.6 mm chip
    is inside a larger parameter box. The transformed edge inequality is
    affine in each coordinate separately, so its extrema are at box vertices.
    """
    theta = math.radians(angle)
    check(0 <= theta < .1, "rotation interval")
    points = [(side*(x*c-y*s)-side*1.58, x*s+y*c) for x,y,c,s in
              product((1.20,1.80), (-half_band,half_band), (1-theta*theta/2,1.), (-theta,theta))]
    residuals = []
    for (x,y),(u,v) in zip(vertices, vertices[1:] + vertices[:1]):
        nx, ny = y-v, u-x
        d = x*nx+y*ny
        check(d > 0 and all(a*nx+b*ny <= d+1e-12 for a,b in vertices), "convex clockwise opening")
        extent = max(a*nx+b*ny for a,b in points) + axis_error*(abs(nx)+abs(ny))
        residuals.append((d-extent)/math.hypot(nx,ny))
    return min(residuals)


CENTRES = {(x, -38000000):(r,p) for x,r,p in (
    (56380000,"C127","1"), (59540000,"C127","2"), (61560000,"C128","1"), (64720000,"C128","2"))}
GND = ((60475000,-38000000), (63620000,-38100000))


def validate_films(cu, paste, mask, holes):
    copper = flashes(cu)
    stencil = flashes(paste)
    ports = mask_contours(mask)
    check("; #@! TF.FileFunction,Plated,1,6,PTH" in holes and "METRIC" in holes, "drill file")
    bits = dict(re.findall(r"^T(\d+)C([.0-9]+)$", holes, re.M))
    tool = None
    plated = {}
    slots = []
    for line in holes.splitlines():
        if m := re.fullmatch(r"T(\d+)", line):
            tool = bits.get(m[1])
        if m := re.fullmatch(r"X([-.0-9]+)Y([-.0-9]+)(?:G85X([-.0-9]+)Y([-.0-9]+))?", line):
            coords = tuple(int(D(i)*1000000) for i in m.groups() if i is not None)
            if len(coords) == 2:
                check(coords not in plated and tool, ("duplicate drill", coords))
                plated[coords] = D(tool)
            else:
                slots.append((coords,D(tool)))
    check(len(plated) == 854 and len(slots) == 6, "plated count")
    for site in GND:
        check(len(copper[site]) == 1 and copper[site][0][0] == "C,0.600000"
              and copper[site][0][3] == "GND" and plated[site] == D(".300"), ("return", site))
    for x, pin, net in ((41675000,"1","/GPS/GPS_STORE"), (36675000,"2","GND")):
        location = (x,5630000)
        check(copper[location][0][1:] == ("C407",pin,net) and location not in stencil, "C407 front")
        check(((x-500000,5630000,x+500000,5630000),D("1.000")) in slots, ("C407 slot",pin))
    nominal = .108, .432, 1.042
    margin = []
    fail_at_150 = []
    area = []
    for site,(ref,pin) in CENTRES.items():
        check(len(copper[site]) == len(stencil[site]) == 1, ("flash count", site))
        ap,part,pad,net = copper[site][0]
        check((part,pad,net) == (ref,pin,"GND" if pin == "2" else "5V_SOURCE"), ("net", ref,pin))
        check(stencil[site][0][:2] == (ap,ref) and ap.startswith("RoundRect,"), ("paste", site))
        params = list(map(float,ap.split(",")[1].split("X")))
        r,dx,dy = nominal
        check(params == [r,-dx,-dy,dx,-dy,dx,dy,-dx,dy,0.], ("aperture", site))
        # The mask is inscribed in the flashed rounded rectangle. The
        # .000002 mm allowance bounds polygon coordinate rounding outwards.
        v = ports[site]
        check(all(math.hypot(max(0,abs(x)-dx), max(0,abs(y)-dy)) <= r+.000002 for x,y in v),
              "mask vs copper and paste")
        area.append(abs(sum(x*b-y*a for (x,y),(a,b) in zip(v,v[1:]+v[:1])))/2)
        # Subtract the outward rounding allowance. Combining 50 um of part
        # and 50 um of aperture error per axis also bounds 25 um isotropic
        # copper loss plus the same placement error.
        side = 1 if pin=="2" else -1
        margin.append(contained(v,side) - .000002)
        fail_at_150.append(contained(v,side,axis_error=.150))
    length, width = 2*(r+dx), 2*(r+dy)
    centres = sorted(CENTRES)
    pitch = [(centres[j+1][0] - centres[j][0])/1e6 for j in (0,2)]
    check(pitch == [3.16,3.16], "CGA6 pitch")
    pa = pitch[0]-length
    check(min(margin)>0 and max(fail_at_150)<0 and min(area)>2.47, "strip containment controls")
    acceptance = [min(v-lo,hi-v)/2 for v,lo,hi in ((pa,2.,2.4),(length,1.,1.2),(width,1.9,2.5))]
    check(abs(min(acceptance)-.040)<1e-9, "independent edge limit")
    unlike = (centres[2][0]-GND[0][0])/1e6-length/2-.30
    check(abs(unlike-.245)<1e-9, "ground to C128")
    return dict(finished_nominal_mm=[round(x,3) for x in (pa, length, width)],
                pair_pitch_mm=pitch[0], land_limit_per_edge_um=round(min(acceptance)*1000,3),
                return_to_C128_nominal_mm=round(unlike,4),
                return_to_C128_two_25um_errors_mm=round(unlike-.050,4),
                max_equal_edge_error_for_200um_separation_um=round(500*(unlike-.2),3),
                minimum_nominal_mask_mm2=round(min(area),6),
                continuous_contained_band_mm2=.400, minimum_strip_residual_um=round(1000*min(margin),3),
                excessive_offset_control_um=round(1000*min(fail_at_150),3),
                plated_hits=len(plated), plated_slots=len(slots))


def films():
    with ZipFile(Z) as archive:
        data = [archive.read("HOLD/GR86_Rev1-"+layer).decode() for layer in
                ("F_Cu.gtl","F_Paste.gtp","F_Mask.gts","PTH.drl")]
    result = validate_films(*data)
    mutations = [
        (0, "X61560000Y-38000000D03*", "X61620000Y-38000000D03*"),
        (1, "X59540000Y-38000000D03*", "X59540000Y-38050000D03*"),
        (2, "X56812000Y-39150000D01*", "X56812000Y-39250000D01*"),
        (3, "X63.62Y-38.1", "X63.52Y-38.1"),
        (3, "G85X42.175Y5.63", "G85X42.075Y5.63"),
        (0, "%TO.P,C407,1*%", "%TO.P,C407,2*%"),
    ]
    for n,original,replacement in mutations:
        trial = data.copy()
        check(trial[n].count(original) == 1, original)
        trial[n] = trial[n].replace(original,replacement)
        try:
            validate_films(*trial)
        except (KeyError,ValueError):
            continue
        raise ValueError(("CAM control escaped", original))
    return dict(result, rejected_mutations=len(mutations))


def capacitance():
    # Every graph segment is linear between the saved points. The interval
    # includes the 1.2 V local maximum during charging, well below regulation.
    data = NEW / "checks/power"
    chart = rows(data / "TDK-chart.csv")
    dc = {D(a["volts"]):D(a["approx_delta_pct"])/100 for a in chart if a["chart"] == "DC_only"}
    temp = {D(a["degC"]):D(a["approx_delta_pct"])/100 for a in chart if a["chart"] == "half_rated_total"}
    check(len(dc) == 10 and set((D("0"),D("6.3"))) <= dc.keys() and
          len(temp) == 11 and (min(temp),max(temp)) == (-55,125), "chart limits")
    stresses = [D("13.2"),D("16.5"),D("39.6"),D("97.02"),D("102.96")]
    # The same nominal value appears in every historical CSV. Read the
    # applied fractions from the terminal trials to recover effective C.
    import gzip
    with gzip.open(NEW/"checks/regulator/split.csv.gz","rt") as stream:
        groups = Counter()
        for r in csv.DictReader(stream):
            if r["group"] == "coupled challenge":
                check(not r["flags"] and r["installed"] == "True" and r["screen"] == "True", "regulator")
                groups[66*D(r["cf"])] += 1
    check(sum(groups.values()) == 9213 and set(stresses) <= groups.keys(), "effective trials")
    bounds = {}
    def interval(name, bias, combined=False):
        # Initial error and loss multiply the whole bias/temperature response.
        # No second independent DC shift on the combined temperature trace.
        if combined:
            gains = [1+b-D(".05") for b in bias]
        else:
            gains = []
            for b, t in product((min(bias), max(bias)), (D("-.22"), D(".22"))):
                gains.extend([(1+b)*(1+t), 1+b+t, 1+b+t-D(".10"), 1+b+t+D(".05")])
        lo = 66*D(".8")*D(".8")*min(gains)
        hi = 66*D("1.2")*max(gains)
        check(stresses[0] <= lo <= hi <= stresses[-1], name)
        bounds[name] = [float(round(lo,6)),float(round(hi,6))]
        return lo,hi
    low,high = interval("0_to_6V3", [y for x,y in dc.items() if x<=D("6.3")])
    interval("half_rated_trace", temp.values(), True)
    # Only the two segments meeting at 5 V intersect the regulated interval.
    interval("4V90_to_5V10", [dc[5]+(dc[z]-dc[5])*D(".1")/abs(z-5) for z in (D(4),D("6.3"))])
    trials = rows(data/"TDK-corners.csv")
    check(len(trials)==390 and abs(min(D(q["uF"]) for q in trials)-low) < D("1e-10")
          and abs(max(D(q["uF"]) for q in trials)-high) < D("1e-10"), "TDK limits")
    room = (stresses[-1]-high)/(D("1.2")*66)
    check(room==D(".01") and high > stresses[-2] and low > stresses[1], "extended capacitance needed")
    check(high+D(".0101")*D("1.2")*66>stresses[-1], "high coupling control")
    return dict(pair_interval_uF=bounds,
                selected_trials_by_uF={str(c):groups[c] for c in stresses},
                additional_high_interaction_points=float(100*room))


def leakage_limit(a, on, off):
    """Max C407 leakage in uA to hold 2 V at worst source and contacts.

    a is the RTC load in uA, independent of the leakage. These are boundary
    solutions, with no measurement uncertainty, discharge below 2 V or credit
    for initially stored charge. Separate supplier current limits still apply.
    """
    r, path = 620., 103.3+200.
    series = r+path
    def first(c):
        fill = -math.expm1(-on/(series*c))
        # V_after is concave in 1/C at fixed leakage for positive V_inf.
        # Its minimum over the C interval must occur at an endpoint.
        return ((2.65e6-r*a)*fill-2.e6-a*(path+off/c))/(series*fill+off/c)
    allow_first = min(first(c) for c in (.056,.180))
    # The periodic deficit is proportional to x/(1-exp(-on*x/R)).
    # This function is increasing for x=1/C>0 since exp(z)>1+z.
    k = (off/.056)/(-math.expm1(-on/(series*.056)))
    allow_repeated = .65e6/(series+k)-a
    # An initially empty capacitor followed by repeat outages must pass
    # both the first endpoint and the steady endpoint of the contraction.
    return dict(rtc_uA=a,on_s=on,off_s=off,
                first_boundary_uA=round(allow_first,4),
                periodic_boundary_uA=round(allow_repeated,4),
                mean_charge_boundary_uA=round(150.-a*off/(on+off),4),
                modeled_total_drain_boundary_uA=168-a)


def duty():
    data = NEW / "checks/power"
    sources = {k:r for k,r in enumerate(rows(data/"backup-source.csv"),2) if r["bounded"]=="True"}
    check(len(sources)==2560,"source count")
    table = rows(data/"FMR-cycles.csv")
    by_time = Counter()
    coverage = set()
    review = Counter()
    for q in table:
        sample,on,off = map(int,(q["source_record"],q["on_s"],q["off_s"]))
        check((sample,on,off) not in coverage and
              all(q[k] in ("True","False") for k in ("retained_first","retained_periodic")), "cycle identity")
        coverage.add((sample,on,off))
        row = sources[sample]
        a,b,c,v,drop,ri,rl,esr = (float(row[k]) for k in ("rtc_uA","leak_uA","C_F","rail_V",
                                                            "diode_V","source_ohm","R412_ohm","ESR_ohm"))
        path = rl+esr
        total = ri+path
        v_inf = v-drop-1e-6*(a*ri+b*total)
        decay = math.exp(-on/(total*c))
        fall = (a+b)*1e-6*off/c
        first = v_inf-v_inf*decay-fall-path*a*1e-6
        valid = first >= 2.
        check(valid==(q["retained_first"]=="True"), ("first",sample))
        # Test one more recharge from the boundary. If the deficit
        # shrinks, the fixed point of this affine map is above 2 V.
        at_two = 2.+path*a*1e-6
        next_at_two = v_inf+(at_two-v_inf)*decay-fall
        retained = next_at_two >= at_two
        check(retained == (q["retained_periodic"]=="True"), ("periodic",sample))
        by_time[on,off] += 1
        if retained:
            v0 = float(q["periodic_core_min_V"])
            check(abs(v_inf+(v0-v_inf)*decay-fall-v0)<1e-10, "steady charge balance")
            # uA.s supplied to the capacitor equals leakage for a full
            # period plus the receiver demand during the outage alone.
            charge = b*(on+off)+a*off
            check(abs(charge-float(q["charge_per_cycle_mC"])*1000)<1e-6 and
                  (charge>150*(on+off)) == (q["charge_over_continuous"]=="True"), "cycle integral")
            review[on,off] += int(charge>150*(on+off))
    checks = [(2,10),(300,10),(300,300),(300,1800),(1200,600),(1800,1800)]
    check(by_time == Counter({k:2560 for k in checks}), "cycle population")
    check([review[k] for k in checks] == [848,512,382,0,128,0], "mean duty controls")
    limits = [leakage_limit(a,*k) for k,a in product(checks,(18,45))]
    pulse = rows(data/"FMR-cycle-spice.csv")
    check(len(pulse)==18 and max(float(r["voltage_difference_mV"]) for r in pulse)<1. and
          max(float(r["charge_difference_uC"]) for r in pulse)<2., "spice readback")
    return dict(checked=len(table), repeated_mean_over_limit=sum(review.values()),
                signed_boundaries_before_measurement_margin=limits)


if __name__ == "__main__":
    print(json.dumps(dict(status="HOLD", product_tree=identity(),
                          pcb_sha256=hashlib.sha256((NEW/"cad/GR86_Rev1.kicad_pcb").read_bytes()).hexdigest(),
                          plots_sha256=hashlib.sha256(Z.read_bytes()).hexdigest(),
                          sourcing=populations(), films=films(), ceramic=capacitance(), gnss=duty()),
                     indent=2, sort_keys=True))

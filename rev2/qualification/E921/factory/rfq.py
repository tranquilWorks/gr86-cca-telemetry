"""Generate the unsent feasibility draft from the same native and commercial inputs."""
from collections import Counter
import hashlib
import json
import re
import sys
from ledger import E,F,read
from gauges import dimensions,study,setback
from usb import review as usb_request


def text():
    board=E/"cad/GR86_Rev1.kicad_pcb"
    board_data=board.read_text()
    lots=read(F/"lots-HOLD.csv")
    placements=read(F/"positions-HOLD.csv")
    via=read(F/"via-drills-HOLD.csv")
    masks={int(r["loss_um"]):r for r in read(E/"case/losses-HOLD.csv")}
    assert len(masks)==9 and int(masks[0]["existing"])==56 and int(masks[0]["physical"])==903
    assert float(masks[0]["min_other_spare_um"])>=5 and int(masks[0]["extra_drills"])==0
    sites=read(E/"case/exceptions-HOLD.csv")
    for n,row in masks.items():
        add=sum(round(min(float(r[k]) for k in ("top_mm","bottom_mm"))*1e6)<90000+n*1000 for r in sites)
        assert add==int(row["extra_drills"]) and add+56==int(row["combined_caps"])
    extra=[masks[n]["extra_drills"] for n in (5,10,31,40,75,90)]
    face=Counter(r[s] for r in via for s in ("top","bottom") if r[s])
    assert len({(r["x_mm"],r["y_mm"])for r in via})==len(via)
    shared=", ".join(f"({r['x_mm']}, {r['y_mm']})" for r in via if r["top"] and r["bottom"])
    assert "(45.625, 19.0)" in shared
    bores=read(F/"bores-HOLD.csv")
    points=read(F/"contact-pattern-HOLD.csv")
    nd=dimensions(points)
    dx,_,od,_=nd["Molex"]
    wd,_,wo,_=nd["Wurth"]
    _,_,sw,sy=nd["GCT14"]
    _,_,sw2,sy2=nd["GCT17"]
    assert sw==sw2
    def check_table(name,expected):
        parsed=read(F/(name+"-HOLD.csv"))
        assert parsed==[{k:str(v)for k,v in row.items()}for row in expected],name
    trials=study(points)
    setback_rows=setback(points,board_data)
    check_table("contact-gauges",trials)
    check_table("header-setback",setback_rows)
    setback_min=min(r["axial_spare_mm"]for r in setback_rows)
    grades={(r["feature"],r["trial"]):r["margin_mm"] for r in trials}
    assert Counter(tuple(float(r[k])for k in ("bore_x_mm","bore_y_mm","land_x_mm","land_y_mm"))
                   for r in points if r["kind"]=="PTH")==Counter({
                   tuple(float(r[k])for k in ("drill_x_mm","drill_y_mm","width_mm","height_mm")):int(r["count"])
                   for r in bores if r["type"]=="PTH"})
    available=[]
    for group in ("Molex","Wurth","GCT14","GCT17"):
        available.append("| "+group+" | "+" | ".join(f"{grades[group,key]:+.6f}" for key in
            ("nominal","published size stress","registered size","registered fixture"))+" |")
    joint_table="\n    ".join(available)
    insufficient=any(grades[g,k]<=0 for g in ("Molex","Wurth","GCT14","GCT17")
                     for k in ("registered size","registered fixture"))
    action=("This draft still misses a conditional limit. Resolve copper, drill, gauge or routing before submission."
            if insufficient else "Conditional screening margins require confirmation for the actual materials and process.")
    via_ops=Counter(r["process"] for r in via)
    selected=Counter(r["recommended_process"] for r in via)
    assert selected=={"fill and cap":56,"confirm tent or cap":12}
    assert {(float(r["x_mm"]),float(r["y_mm"]),r["mask_90_extra"],float(r["top_gap_mm"]))
            for r in via if r["mask_90_extra"]}=={
            (28.7336,18.2095,"top",.0836),(78.73,64.64,"top",.080)}
    assert all(r["recommended_process"]==("fill and cap" if r["wide_print_risk"]
                                           or r["mask_90_extra"] else r["process"])
               for r in via)
    assert all(r["process"]==("fill and cap" if "fill and cap" in (r["top"],r["bottom"])
                             else "confirm tent or cap") for r in via)
    for r in via:
        for side in ("top","bottom"):
            gap=r[side+"_gap_mm"]
            assert (not r[side])==(not gap)
            if gap:
                assert r[side]==("fill and cap" if float(gap)<=.050 else "confirm tent or cap")
    pad_process=read(F/"pad-process-HOLD.csv")
    assert len(pad_process)==10 and all(r["status"]=="HOLD" for r in pad_process)
    assert Counter(r["disposition"]for r in pad_process)=={
        "verify SMD process":4,"common GND pour":4,"intentional joined opening":2}
    drills=Counter()
    for r in bores:
        drills["slot" if r["drill_x_mm"]!=r["drill_y_mm"] else r["type"]]+=int(r["count"])
    assert drills["via"]==board_data.count("\n\t(via\n")
    assert (drills["PTH"],drills["slot"],drills["NPTH"])==(48,4,21)
    process=read(F/"process-HOLD.csv")
    headers=["F1","J701","J702","J703","J704","J705","J706"]
    header_sites={r["ref"]:int(r["thru"]) for r in process if r["ref"] in headers}
    assert len(header_sites)==7 and sum(header_sites.values())==42
    assert len(placements)==sum(int(r["per_start"])for r in lots)==450
    assert len(lots)==217
    assert {r["mpn"] for r in lots if not r["catalog_lead"]}=={"RNCF0603TKW4K99","PLTU0805U1003LST5","C1210C224J3GACAUTO","74AUP1G97GW,125","TNPW06031K13BEEA","TNPW0603619RBEEA","TNPW06032K32BEEA","TNPW060368K1BEEA","TNPW060319K6BEEA"}
    opens=[len(json.loads((E/f"checks/drc{i}.json").read_bytes())["unconnected_items"])for i in (9,10)]
    assert opens[0]==opens[1]
    segments=board_data.split("\n\t(segment\n")[1:]
    outer=[(re.search(r'\(width ([.0-9]+)\)',b)[1],re.search(r'\(net (\d+)\)',b)[1])
        for b in segments if re.search(r'\(layer "[FB]\.Cu"\)',b.split('\n\t)')[0])]
    narrow=[net for width,net in outer if float(width)<.160]
    assert len(outer)>0 and all(float(width)>=.150 for width,net in outer)
    films=read(F/"stencil-HOLD.csv")
    assert sum(int(r["excluded"])for r in films)==35
    assert sum(int(r["finished"])for r in films)==1315
    counts={side:sum(int(r["finished"])for r in films if r["face"]==side)for side in "FB"}
    def side_stats(side):
        rows=[r for r in films if r["face"]==side]
        return (sum(int(r["raw_cuts"]) for r in rows),sum(int(r["physical_cuts"]) for r in rows),
                min(float(r["web_mm"]) for r in rows if r["web_mm"]),
                min(float(r["dry_gap_mm"]) for r in rows if r["dry_gap_mm"]))
    front,rear=side_stats("F"),side_stats("B")
    assert front[:2]==(613,591) and rear[:2]==(733,720) and counts=={"F":591,"B":724}
    for side,ref,minimum in (("F","U806",.742),("B","U152",.708)):
        worst=min((float(r["inset3_ratio_100um" if side=="F" else "inset3_ratio_120um"]),r["ref"])
                  for r in films if r["face"]==side and r["min_area_ratio_120um"])
        assert worst[1]==ref and worst[0]>minimum
    assert next(float(r["inset3_ratio_120um"]) for r in films if r["ref"]=="D1201")<.66
    assert min((float(r["inset3_ratio_100um"]),r["ref"]) for r in films
               if r["face"]=="F" and r["ref"]!="U806" and int(r["physical_cuts"]))[1]=="D1201"
    assert next(float(r["inset3_ratio_100um"]) for r in films if r["ref"]=="D1201")>.779
    assert next(float(r["inset3_ratio_120um"]) for r in films if r["ref"]=="U806")<.620
    wet=[x for x in films if int(x['physical_cuts'])]
    def closest_value(field):
        return min(float(x[field])for x in wet)
    small=closest_value('common_print_fraction')
    adverse=closest_value('adverse_print_fraction')
    other_open=closest_value('other_opening_mm')
    other_net=closest_value('other_net_mm')
    drill=closest_value('nearest_uncapped_bore_mm')
    risk_names=", ".join(sorted(x["ref"]for x in wet if float(x["nearest_uncapped_bore_mm"])<=.056+.065+.075*2**.5))
    exposed={r["ref"]:r["wide_drill_xy_d_mm"] for r in wet if r["wide_drill_xy_d_mm"]}
    assert set(exposed)=={r["ref"] for r in wet if float(r["nearest_uncapped_bore_mm"])<=.056+.065+.075*2**.5}
    drill_count=len(set(q for v in exposed.values()for q in v.split()))
    assert other_open>.112 and other_net>.107 and drill>.119 and small>adverse>0
    margins=[]
    for side,t,role in (("F",90,"lower"),("F",100,"nominal"),("F",110,"reject"),("F",115,"reject"),("F",120,"reject"),
                        ("B",100,"lower"),("B",110,"trial target"),("B",120,"upper"),
                        ("B",125,"transfer stress only, exceeds J401"),("B",132,"reject")):
        rows=[r for r in films if r["face"]==side and int(r["physical_cuts"])]
        limit,ref=min((float(r["inset3_foil_at_ratio066_um"]),r["ref"])for r in rows)
        ar=.66*limit/t
        if side=="F" and t==110:
            assert ar>.66 and ref=="U806"
            role="reject at 6 µm inset, shown at 3 µm"
        else:
            assert (ar>.66)==(role!="reject")
        disk=min(float(r["inset3_centroid_disk_mm"])for r in rows)
        assert disk>.080
        volume=sum(float(r["inset3_area_mm2"])for r in rows)*t/1000
        margins.append(f"| {side} | {t} | {role} | {ref} | {disk:.3f} | {ar:.5f} | {ar-.66:+.5f} | {volume:.3f} |")
    foil="\n".join(margins)
    landmarks=read(F/"landmarks-HOLD.csv")
    surface=[r for r in process if r["role"]=="FACTORY_SMT"]
    manual=sum(int(r["joints_after_smt"])for r in process)
    assert manual==52 and len(surface)==440
    numbered=sum(int(r["numbered_pads"])for r in landmarks if r["role"]=="FACTORY_SMT")
    smd=numbered-sum(int(r["thru"])for r in surface)
    cuts=front[1]+rear[1]
    feeders=len({r["mpn"] for r in surface})
    separate=len({(r["mpn"],r["face"])for r in surface})
    assert (smd,cuts,feeders,separate)==(1277,1311,211,243),(smd,cuts,feeders,separate)
    def cost(setups,joints):
        assert 0<joints*25<=50000 and 0<manual*25<=10000
        return 51.12+16.42+3.58+1.53*setups+25*(.0016*joints+.0164*manual)
    a,b=cost(feeders,smd),cost(separate,cuts)
    assert a<b
    positive={r["ref"]for r in process if r["inverted_support"]=="positive"}
    assert positive=={"L151","C131","C136","C507","J1201"}
    assert sum(r["inverted_support"]=="check retention" for r in process)==257
    pilots=[]
    for ref,mass in [("L151",760),("C131",320),("C136",320),("C507",320),("J1201",None)]:
        f=next(row for row in films if row["ref"]==ref)
        c=next(row for row in landmarks if row["ref"]==ref)
        assert c["face"]==f["face"]=="B"
        ar,per=float(f["paste_mm2"]),float(f["cut_perimeter_mm"])
        assert ar>0 and per>0
        if mass:
            assert mass>4*per and (mass>30*1000*ar/25.4**2)==(ref=="L151")
        pilots.append(f'| {ref} | {c["origin_x_mm"]}, {c["origin_y_mm"]} | {c["screen_height_mm"]} | {mass or "confirm"} | {ar:.3f} | {per:.3f} | {30*1000*ar/25.4**2:.1f} | {4*per:.1f} |')
    support="\n    ".join(pilots)
    contact=read(E/"checks/contact-HOLD.csv")
    assert len(contact)==686
    assert Counter(r["ref"][0] for r in contact)=={"R":418,"C":268}
    assert len({(r["ref"],r["pin"]) for r in contact})==686
    assert {r["pin"] for r in contact}=={"1","2"}
    site={r["ref"]:r["mpn"] for r in surface}
    assert all(r["status"]=="HOLD" and r["MPN"]==site[r["ref"]] for r in contact)
    assert min(float(r["margin_100um"]) for r in contact)==.0217068
    assert [sum(float(r[k])<=0 for r in contact) for k in
            ("margin_100um","margin_125um","margin_175um")]==[0,12,28]
    contact_id=json.loads((E/"checks/contact-HOLD.json").read_bytes())
    assert contact_id["pcb_sha256"]==hashlib.sha256(board.read_bytes()).hexdigest()
    assert contact_id["corners"]==32*len(contact)
    closest=min((float(r["swept_gap_mm"]),r["ref"],r["swept_neighbor"])for r in landmarks)
    lines=[]
    for item in ["../checks/si/stack-HOLD.csv","../order/inquiry-HOLD.csv","../checks/mask-window-HOLD.csv","../case/losses-HOLD.csv","../case/exceptions-HOLD.csv","../cad/GR86_Rev1.kicad_pcb","../checks/native.xml","../checks/contact-HOLD.csv","../checks/contact-HOLD.json","../parts.json","lots-HOLD.csv",
                 "requests-HOLD.csv","public-20261226-HOLD.csv","intake-20261226-HOLD.csv","response-20261226-HOLD.csv","process-HOLD.csv","positions-HOLD.csv","landmarks-HOLD.csv","bores-HOLD.csv","contact-pattern-HOLD.csv","contact-gauges-HOLD.csv","header-setback-HOLD.csv","via-drills-HOLD.csv","via-delta-HOLD.csv","pad-process-HOLD.csv","stencil-HOLD.csv","spi-HOLD.csv"]:
        path=F/item
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        lines.append(f"| [{path.name}]({item}) | `{digest}` |")
    manifest="\n".join(lines)
    return f"""# E9.21 JLCPCB capability inquiry · UNSENT · HOLD

No quotation accepted. No material, tooling, fabrication, programming or assembly authorized. Please price Standard PCBA for a pilot of two, a separate alternative of five, and two recurring starts of 25 each about six months apart. State the minimum panel and bare-board purchases for each option. This is a feasibility request only. No production files are attached.

Use the [dated demand worksheet](../order/inquiry-HOLD.csv) with all identifiers imported as text. Each pilot is an independent option. For A and B quote separate purchases and one pooled purchase including storage. The fit columns count installations. Setup columns include estimated attrition and per-start minima, with no preorder or storage uplift. Replace estimates with actual loss, MOQ, pack, fees, expiry and residual stock. Keep both setup allowances when pooling. Return each exact manufacturer, suffix, code, accepted machine pack, automated or secondary operation, available quantity, allocation and earliest assembly and shipping dates. Show differences from the inquiry by reference. Quote JLC inventory, preorder or JLC Global only. Search terms identify leads. No substitutions, consignment or outside sourcing by the owner. C407 stays factory-installed. U401 is the only owner installation.

| Review input | SHA-256 |
| --- | --- |
{manifest}

The current layout has {opens[0]} open connections. Report what can be guaranteed, the process assumptions, pricing deltas, exceptions and the evidence needed for each decision below. Do not alter lands, stroke widths, mask, apertures or materials without approval.

1. **Copper and stack.** Confirm [multilayer width and spacing](https://jlcpcb.com/capabilities/pcb-capabilities) of 0.150 mm versus 0.160 mm in the [copper guide](https://jlcpcb.com/help/article/jlcpcb-copper-weight) for both 2 oz external layers. On this draft {len(narrow)} external segments on {len(set(narrow))} nets are below 0.160 mm, out of {len(outer)} external and {len(segments)} total segments. Separately state minimum gaps, pad-to-track, finished conductor tolerance, neckdowns and registration. Preserve larger automotive clearances. Confirm six layers, ENIG, 1.60 mm finished thickness, 70 µm external and 35 µm internal finished copper, L2/L5 references, nominal 203/160/574/160/203 µm dielectrics. Supply pressed stack limits, mask and copper profiles, Dk and loss versus frequency, weave, plating and coupons. Return a field-solved USB pair for both plug orientations including tee, stubs, bends, reference transitions and the 81–99 Ω window at tolerance extremes. Specify TDR and microsection acceptance.
    {usb_request(board_data)}

    **Print registration.** Confirm [simultaneous print and drill limits](MODELS.md) at both sites and both runs. Under the illustrated 25 µm print displacement and independent mask and etch budgets, the smallest common area is {100*small:.3f}% of nominal cut area. At the wider stress it is {100*adverse:.3f}%. These do not predict transfer. Return SPI and tolerance data. Confirm minimum nominal separation from other openings {other_open:.6f} mm, unrelated copper {other_net:.6f} mm and drills without planned cap {drill:.6f} mm. A 56 µm outward cut displacement, 65 µm radial bore growth and 75 µm XY registration per axis leave {drill-.056-.065-.075*2**.5:+.6f} mm against the closest such drill. Check {drill_count} distinct drills in the wide_drill_xy_d_mm column of the [stencil comparison](stencil-HOLD.csv), listed by board X/Y/drill diameter. Add planar fill and copper cap at those seven drills near {risk_names}. No substitution with tenting unless a separately approved combined process guarantee keeps the worst-case print clear and preserves mask coverage. Confirm every assumption with finished parts. No unqualified tent may enter a paste window.
    **Chip registration.** For the [686 terminals](../checks/contact-HOLD.csv) on all 209 SMT resistors and 134 ceramic capacitors, guarantee net terminal displacement ≤0.100 mm per axis separately against copper, print and mask, including placement, component, travel and process errors, with yaw ≤2°. Keep all tighter placement and registration gates below. If unsupported, supply guaranteed limits for a new evaluation before release. The 0.100 mm projection leaves at least 21.7068 µm. The 0.125 and 0.175 mm controls miss 12 and 28 terminal limits respectively even with nominal patterns. Confirm package and metallization drawings, minimum wrap, plating, solder wetting and stencil transfer for every exact suffix, especially PTFR0603, R133, R814 and R816 RN73H1J, and R507 WSL2512R0200FEA 20 mΩ. Identify limits for the nine revised families and all 133 dedicated E920 locations, including the TE RU73X 2A pair at R511 and R521. Provide actual paste inspection, reflow, placement and section data at first article. Confirm nozzle reach and terminal placement at R531 and U501. Their swept bodies clear by only 80.321 µm in the installed geometry. Verify all four rear C534–C537 bodies clear the nearby through-hole pins, locks, solder tools and strain relief after connector insertion.
    **KOA 1J placement.** R133/R814/R816 on 0.50 × 0.60 reflow lands need guard-banded placement within 0.050 mm per axis and 1° including component, machine, travel and measurement errors. Confirm the [seven-site footprint checks](MODELS.md#sensor-and-warning-lands) and ≥0.095 × 0.340 mm available contact stripe on each KOA end under those registration and component budgets. The expanded 0.100 mm and 2° placement stress fails this requirement. Confirm actual profile, fillet acceptability, balance and stencil capability. Reject or require engineering change if these budgets cannot be held.

    **2 oz mask process.** Does the 0.20 mm pad spacing in the [soldermask bridge rule](https://jlcpcb.com/capabilities/pcb-capabilities) apply to copper or mask openings for mask-defined pads? Confirm 0.160 mm copper with 0.260 mm web at U1401 and 0.165 mm copper with 0.265 mm web at U202. Confirm 0.050 mm nominal inset, registration, residual underlap and web after compensation. Supply the proposed CAM and stencil for comparison to the issued rows of the [land check](../checks/mask-window-HOLD.csv). The spread and narrow trials are excluded. No widening or ganging without engineering review.

    **Fine pitch.** Review the [native pair and physical mask checks](pad-process-HOLD.csv). Keep the eight NSMD and seven mask-defined contacts per [TI RNM0015A p.40](https://www.ti.com/lit/ds/symlink/tps63070.pdf#page=40). Confirm the 0.010 mm outward shift of pads 9 and 11 with their four cuts, allowing 0.160 mm copper between U1401.9–10 and .10–11 under a 0.260 mm mask web in 2 oz, and the exact joined sensor-regulator openings at .7/.8 and .12/.13. Preserve distinct copper at 9, 10 and 11. Reject added gang openings. Confirm the 0.025 mm expansion for 1–6, 14 and 15 at full registration and imaging tolerance. The J1201 contact-to-stake 0.16 mm nominal spans are continuous GND copper with 0.32 mm physical mask webs. For U1301 confirm 0.25 × 0.475 mm NSMD lands, 0.05 mm expansion, 94% linear paste scaling and ≤25 µm alignment under the [ST MEMS guidelines](https://www.st.com/resource/en/technical_note/tn1383-pcb-design-guidelines-for-mems-sensors-stmicroelectronics.pdf#page=6). Return a qualified registration budget for each pattern and verify every web after compensation. Verify [C134 terminal overlap](MODELS.md) against the actual GCM21 chip dimensions and wettable wrap. Require its dedicated 0805 footprint for both panels.

2. **Drills, panel and support.** Confirm {drills['via']+48} round plated holes including {drills['via']} vias, four plated slots and 21 NPTHs. For each tool return finished size range, plating, true position, drill wander, edge loss, breakout, burr limits, imaging registration and test method. The historical 79 face decisions on 78 drills have been recalculated on this artwork. Review {sum(face.values())} face decisions on {len(via)} physical drills, including {face['fill and cap']} fill-and-cap and {face['confirm tent or cap']} mask decisions. Handle both faces at {shared} mm on the same barrel. Use the stronger barrel treatment wherever one face requires planar fill and copper cap. That nominal screen gives {via_ops["fill and cap"]} physical fill/cap requests and {via_ops["confirm tent or cap"]} other barrels. Apply recommended_process in the [full drill schedule](via-drills-HOLD.csv), including the seven additional print risks above and two further 90 µm mask exceptions. Require planar fill and cap at (28.7336, 18.2095) GND and (78.730, 64.640) SD_3V3. The front clearances of 83.6 and 80 µm miss 90 µm by 6.4 and 10 µm. Require at least 90 µm from any ordinary uncapped land to any mask opening on either face. Confirm finished separation under actual imaging, drill and mask tolerances. Quote {selected["fill and cap"]} physical fills with planar copper caps and verify the remaining {selected["confirm tent or cap"]} for reliable tent or cap. Review drill gaps ≤0.251 mm and prioritize fill/cap for annulus gaps ≤0.050 mm. Return proposed treatment at tolerance extremes, including drills outside this nominal screen. Confirm opposite-side mask, cavity-free fill, exposed pad void limits, inspection and coupons. Provide [Standard PCBA rails and fiducials](https://jlcpcb.com/capabilities/pcb-assembly-capabilities), tooling holes, panel flatness, supported print and insertion fixture, pallet clearance, carrier breakaway, depanel method, stress limits and edge keep-outs. Preserve the antenna keep-out.

    **Finished via clearance.** Guarantee at least 90 µm between the annulus and mask opening at every ordinary uncapped via on both faces after the full inward stack of etch, image transfer and mask registration. Confirm measured worst loss, signed limits by side and process capability before order. Starting from 56 capped drills among 903, aggregate inward losses of 5, 10, 31, 40, 75 and 90 µm require {", ".join(extra[:-1])} and {extra[-1]} additional caps respectively. The 31 µm case needs {masks[31]["combined_caps"]} physical caps, including {masks[31]["extra_outside_original"]} outside the original 68-drill request. Include a qualified expanded fill, planarization and copper cap schedule for every affected location if ordinary process limits cannot guarantee clearance. Reconcile all affected faces, see [loss sensitivity](../case/losses-HOLD.csv) and [individual locations](../case/exceptions-HOLD.csv), and rerun CAM before approval. No supplier override or blanket tenting is authorized.

3. **Connector fit.** Confirm **seven Micro-Fit headers with 42 contacts** at F1 and J701–J706. Distinguish artwork from guaranteed finished annulus for the 0.254 mm rule at every PTH and each side. [Contact and gauge basis](CONTACTS.md). Provide the actual pressed stack, post-plating and mask measurements, all-direction registration, copper edge loss, plated-wall thickness, insertion forces and fit reports. Include process distribution, measurement uncertainty and simultaneous pin registration on both lots. Confirm the final annulus through all axes and slot ends. {action}


    | Features | Artwork spare mm | Published size stress mm | Registered annulus spare mm | Registered insertion spare mm |
    |---|---:|---:|---:|---:|
    {joint_table}

    * **Micro-Fit.** The 42 contacts use {od:.2f} mm lands and {dx:.2f} mm nominal drills. Evaluate a finished 1.000–1.070 mm window within [Molex SD-43045-001](https://www.molex.com/content/dam/molex/molex-dot-com/products/automated/en-us/salesdrawingpdf/430/43045/430450600_sd.pdf#page=1), measured contact diagonal ≤0.910 mm and ≤0.030 mm simultaneous residual at every pin including lock engagement and tilt. Confirm compatibility with 1.60 mm finished thickness versus 1.57 mm recommendation, nine Ø3.00 ±0.05 mm lock openings, spring retention, anti-rotation, all positions, 3.00 mm pitch and contact seating. Check cable insertion against 10.16 mm maximum setback. The modeled minimum edge spare is {setback_min:+.6f} mm before actual fixture confirmation. Resolve J706/R1215 and J706/R1214 body and tool access before release.
    * **J202/J203.** Four pins use {wo:.2f} mm lands and {wd:.2f} mm nominal drills. Confirm finished {wd-.05:.3f}–{wd+.05:.3f} mm within [Würth 61300211121](https://www.we-online.com/components/products/datasheet/61300211121.pdf#page=1). Require measured maximum cross-sections and residual center errors against the 0.70 mm square and 0.065 mm radial trial bounds. Gauge both pins together, projection and solder fill. Obtain the same transportation-use decision as for L121, respect the 25 mating-cycle limit and keep a service cycle register. Do not presume nominal shafts can be substituted for guaranteed corners.
    * **J1201.** Gauge all six features on one rigid shell. Include shell yaw in each hole residual. The measured-pattern screen at ±0.015 mm radial aggregate before rotation and ±0.2° leaves {grades["GCT assembly","registered shell"]:+.6f} mm. ±0.025 mm and 0.5° leaves {grades["GCT assembly","half-degree rigid shell"]:+.6f} mm. Four nominal 0.60 × 1.40/1.70 mm plated slots have {sw:.2f} × {sy:.2f}/{sy2:.2f} mm lands and target 1.00 × 1.80/2.10 mm mask openings. Confirm ±0.05 mm finished dimensions, straight sections, radii, position and support for both locator posts. Confirm the body dimensions, tab sizes, force, Ø0.65 mm post holes, ≤0.51 mm screening post and ≤0.025 mm combined post residual against both [gauge cases](contact-gauges-HOLD.csv). Shell stakes of 0.95 ±0.15 mm remain recessed on the assumed stack. Verify post-reflow wetting, controlled secondary fill through the recessed plated slots, retention, shell grounding and two-way mating, with objective section and inspection criteria. Verify the front fixture does not load the receptacle.
    * The registered annulus screen uses 0.065 mm total radial registration and 0.005 mm radial land loss. Quote these or return the actual combined budget with guaranteed minimum finished copper. The [public table](https://jlcpcb.com/capabilities/pcb-capabilities) lists special precision for circular press-fit holes. Confirm available controls for our soldered contacts and slots separately. A positive number above does not approve release.

    **Secondary tool access.** Qualify the [52 contacts](../access/README.md) with actual tools and the insertion fixture. Review each front stake at J1201, rear J203.2, J706.6–7, J701.1 and the top C407 contacts. A 1.5 mm projected tool radius with 0.10 mm additional allowance fails at J1201 and J203.2. Confirm the available contact spots, registered mask and pin position, thermal profile, underside support and inspection method. Keep all secondary work at the factory.
4. **Assembly and stencil.** Confirm 178 front and 262 rear SMT sites plus nine front and one rear through-hole components, yielding 450 factory placements. Quote the 52 factory secondary joints including four J1201 S1 stakes once. Use 12 distinct J1201 SMT openings for the 16 contacts. GND A1/B12 and A12/B1 and VBUS A4/B9 and A9/B4 each share one opening. Check the [GCT drawing](https://gct.co/files/drawings/usb4105.pdf#page=1). Prevent duplicate paste. Leave the 20 U401 lands and 11 lands on C203, D1203, R306, R1006 and R1217 dry. The review stencil suppresses those 31 and all four stake apertures. Compare actual supplier films to the {counts['F']} front and {counts['B']} back retained flashes, including U121, U151 and U152 thermal windows. The retained images give {front[1]} front and {rear[1]} rear physical cuts. Nominal minimum webs are {front[2]:.3f} and {rear[2]:.3f} mm. Minimum edge gaps to suppressed strokes are {front[3]:.3f} and {rear[3]:.3f} mm. Verify webs, print registration, dry clearances and bridging after tolerances. Evaluate 100 µm nominal front with measured 90–100 µm at U806 and guaranteed 90–115 µm elsewhere and 110 µm rear with guaranteed 100–120 µm. A catalog thickness alone cannot guarantee that interval. Assess 100 or 120 µm nominal rear only with actual foil inside those bounds. Compare SPI on U121, U151 and U152 against manufacturer examples at 125 µm and evaluate local steps with clearance from other apertures. Confirm [RTE0016F](https://www.ti.com/lit/ds/symlink/tps57112c-q1.pdf) at U151. Its 1.51 mm square R0.05 cut gives 2.27795 mm² over the 1.65 mm square EP. Keep the 16 nominal 0.24 × 0.60 mm R0.05 apertures centered on 0.25 × 0.60 mm copper. Return written acceptance for 0.025 mm NSMD expansion with registration and size errors combined below this value, and four resin-filled planarized copper-capped 0.20 mm EP vias on 1.16 mm centers. Confirm two U152 windows 0.80 × 1.08 mm and eight U121 windows 0.80 × 0.94 mm. Report thickness and cut tolerances, wall finish, local steps, shrink, volume and paste transfer. D1201 front loses 0.66 area-ratio margin in a 120 µm stress case. Qualify any alternate thickness by measured volume and wetting. Provide SPI, AOI, X-ray, void and profile limits for both passes, first-article feeder angles and bottom transformation, test access and safe fixture support. Verify fitted R301 and exclusion of every DNP in actual production data.
    **Foil sensitivity.** For every retained opening the screen insets all edges by 3 µm and tests 0.66 area ratio. The [published stencil table](https://jlcpcb.com/capabilities/pcb-stencil-manufacturing) gives cutting tolerance. These thicknesses are trial bounds only. The smallest centroid disk and total ideal cavity volume are per face. Confirm actual cut dimensions, registration, deposit volume and transfer efficiency at the assembly line.

    | Face | µm | Case | Limiter | Min disk (mm) | Ratio | Margin | Volume (mm³) |
    |---|---:|---|---|---:|---:|---:|---:|
    {foil.replace(chr(10),chr(10)+"    ")}

    **Supervisor.** At U202, confirm the [TI DSE0006A](https://www.ti.com/lit/ds/symlink/tps3890-q1.pdf#page=25) split mask pattern and [measured artwork](dse.py). Pins 1–3 have 0.35 mm copper with 0.05 mm mask inset. Centers of pins 1 and 3 move 0.015 mm outward to obtain 0.515 mm pitch. Pins 4–6 have 0.25 mm copper, 0.50 mm pitch and 0.05 mm NSMD expansion. Preserve the 0.165 mm copper and 0.150 mm web minima, 0.25 mm stencil width, 0.80 mm paste length at pin 1 and 0.70 mm at all others. Qualify the rounded SMD window corner where as-drawn print projects about 0.377% outside the opening. No automatic aperture growth. Confirm the 15 µm shift against actual lead and placement tolerances, stencil transfer, inspection, CT contamination, two reflows and orientation.

    **Clock steering.** Confirm [U806 TS3USB221AQRSERQ1](https://jlcpcb.com/partdetail/TexasInstruments-TS3USB221AQRSERQ1/C181564) C181564, TI RSE0010A, ten exposed contacts. Check 0.025 mm NSMD expansion against total size and registration error. Keep the [ten aperture sizes](rse.py) with 0.050 mm corner radii. Pads 2, 3, 7 and 8 use 0.20 × 0.55 mm print. The other side apertures use 0.25 × 0.55 mm and the two ends use 0.30 × 0.60 mm. Confirm ≤100 µm local actual foil, aperture inset ≤3 µm per edge, release and deposit volume. Ratio at 100 µm is 0.74277 with that inset. Reject 110 µm with 6 µm inset (0.65704), 115 µm with 3 µm and 120 µm even as drawn. Verify the location of any local step against clearances, SPI and X-ray results. Confirm C812 GCM188R71H104KA57D, [R807 CRCW060347R0FKEA C511383](https://item.szlcsc.com/525857.html), [R809 TNPW06031K05BEEA](https://www.lcsc.com/es/product-detail/C1870311.html), and [R822 CRCW0603150RFKEAHP](https://www.lcsc.com/product-detail/C843917.html). For R822 keep the [HP reflow land](https://www.vishay.com/docs/20043/crcwhpe3.pdf#page=9) with 0.75 mm gap, 0.75 × 1.00 mm lands and 2.25 mm overall. Require exact HP suffix, pulse data and lot traceability. Do not substitute ordinary 150 Ω.

    **Logic startup.** Confirm [U1404 TLV4041R5DBVR C2873273](https://www.lcsc.com/product-detail/C2873273.html), DBV0005A, mark [23XT](https://www.ti.com/lit/ds/symlink/tlv4041.pdf#page=26), pin 3 NC, non-inverting input at 4, push-pull output at 5. Confirm switching thresholds, POR, supply ramp and delay including high-Z loss. Verify C1414 100 nF at pin 1. Fit C1415 GCM1885C2A270FA16D C2176861, 27 pF 1% 100 V on RUN_DIV at pin 4, separate from C816 on SD_PERMISSION. Confirm 26.46–27.54 pF installed across bias, temperature and ageing, plus at most 25 pF for pads, input, copper and probe. Request JLC Global confirmation for R829 [TNPW060368K1BEEA](https://www.digikey.com/en/products/detail/vishay-dale/TNPW060368K1BEEA/7355062) 541-3702-1-ND at 68.1 kΩ and R830 [TNPW060319K6BEEA](https://www.digikey.com/en/products/detail/vishay-dale/TNPW060319K6BEEA/7354961) 541-3601-1-ND at 19.6 kΩ. Confirm R831 [RT0603BRD07470KL C705778](https://www.lcsc.com/product-detail/C705778.html) 470 kΩ separately from 47 kΩ R1408. Confirm [R159 TNPW06031K13BEEA](https://www.digikey.com/en/products/detail/vishay-dale/TNPW06031K13BEEA/1606772) through JLC Global, 541-3604-1-ND, exact 0.1% and 25 ppm/K grade. Quote [R166 TNPW0603619RBEEA](https://www.digikey.com/en/products/detail/vishay-dale/TNPW0603619RBEEA/1606743) 541-TNPW0603619RBEEACT-ND and [R167 TNPW06032K32BEEA](https://www.digikey.com/en/products/detail/vishay-dale/TNPW06032K32BEEA/1606806) TNP2.32KAACT-ND separately through JLC Global. Confirm their dedicated TNPW lands.

    **Delayed GNSS charging.** For U406 seek [Nexperia 74AUP1G97GW,125](https://www.digikey.com/en/products/detail/nexperia-usa-inc/74AUP1G97GW-125/1300771), Global split key 1727-6844-1-ND. Verify SOT363-2 pin 1, marking, environmental suitability and application. Reject the GXZ land. Confirm R416 [TNPW0603110KBEEA C2075212](https://www.lcsc.com/product-detail/C2075212.html) with 25 net per date and 100 nF C410 C85864. R415 requires [CRCW08053R30FKEAHP C313912](https://item.szlcsc.com/296441.html), high-power 0805 only, with split 541-3.30TCT-ND as a Global lead. Verify actual pulse energy and repetition rating, 3.00–3.70 Ω installed and the custom land. Confirm [MCAST32MSB7226KPNA01 C5372271](https://jlcpcb.com/partdetail/TaiyoYuden-MCAST32MSB7226KPNA01/C5372271) at eleven sites including C408 and C411. Quote 275 per lot before losses. Require 7.70–34.32 µF each on the GPS branch and qualification of bias, low ESR, retention, board flex and the second reflow.

    **Card trip and reset isolation.** Confirm [U805](https://www.lcsc.com/product-detail/C546099.html), U807 and U406 SOT363-2 and U808, U809 and U1403 SOT353-1, with a 0.150 mm minimum mask web. Require marking, reel orientation and powered-off tests for each distinct function. R827 uses 1 kΩ TNPW C844891. R811 stays 4.53 kΩ. R828 is the 220 Ω HP part, separate from R822. C816 is [Murata GCM1885C2A270FA16D C2176861](https://www.lcsc.com/product-detail/C2176861.html), 27 pF C0G 1% in parallel with [R826 TNPW060333K2BEEA C2075328](https://jlcpcb.com/partdetail/VishayIntertech-TNPW060333K2BEEA/C2075328). Confirm exact active D suffix, continued supply, date and 4000-pack splitting, no J substitution or full-reel commitment. Preserve 28–42 pF total SD_PERMISSION including probe. Qualify the fourteen rear 0.150 mm webs at U805, U807, U406 and U202.4–6 after process changes. Inspect U802.1 to SUP_RESET_RAW and U802.2 to R828, with U802.3 and U802.13 on SD_PERMISSION. Check isolation under partial power after both reflows.

    **SPI.** Confirm [Vishay CRCW040256R0FKED C482209](https://www.lcsc.com/product-detail/C482209.html) at R1007–R1010, 56 Ω, 1%, 0402. Verify reflow at the [projected contacts](spi-HOLD.csv), solderability, active lot, spacing, body and terminal tolerances, feeder support, total placement and print error, two-end wetting, no lift, SPI joint inspection and repetitive pulse suitability. Review same-net copper asymmetry at R1009 by thermal profile. Quote setup, loss, pack, minimum purchase, net 100 per date and 200 pooled.
5. **C407.** Factory install Eaton PHV-5R4V474-R on the rear after both SMT passes. Confirm 1.50 mm nominal finished bores on 11.80 mm centers, 2.60 mm lands, measured lead-pair centering and ≤0.5° yaw. The floating fixture screen gives {grades["C407","floating fixture"]:+.6f} mm with 1.42 mm min bore, Ø0.52 leads, 11.3–12.3 mm pitch, ≤0.075 mm pair error per leg per axis and ≤0.025 mm midpoint error per axis. At 2° the reserve is {grades["C407","two degree"]:+.6f} mm. Verify tolerance stack, floating fixture, insertion gauge, top tool sweep, access around the body and terminals, polarity, vent, retention and vibration restraint. Supply permitted selective-solder dwell and temperature, lead trim, barrel fill inspection, cleaning, charge control, packing, shipping and storage approval. No reflow or owner deferral. Only U401 PA1616D is owner soldered.
6. **Exact sourcing.** For C1409 [C1210C224J3GACAUTO](https://www.digikey.com/en/products/detail/kemet/C1210C224J3GACAUTO/9925790) submit 399-20348-1-ND for JLC Global acceptance, confirming C0G 220 nF 25 V ±5%, suffix AUTO, 1210 and assembly. Check C2180026 and R812 C4343501 and reconcile all [217 public lookups](intake-20261226-HOLD.csv) with authenticated process and package data. Return a [separate, dated response](response-20261226-HOLD.csv) for each proposal. Confirm the exact manufacturer and suffix at all sites. Verify KYOCERA AVX provenance for C1404 and C1405 C308912 and the leading zero on the four Molex header numbers. Resolve the public buy block on L121 in writing, including manufacturer lifecycle, application approval and a confirmed Global route or a documented correction and approved JLC supply. Confirm C177 C17318160 (180 mm W8P4) and D101 C7357199 (7-inch, 16 mm tape) for automated placement. The F1101 C3163938 page indicates manual welding. Require written automated factory SMT approval on the exact reel or an accepted identical Global MPN and pack with automated factory SMT. Allow no new manual site or change of part. Start with JLC mappings or JLC Global intake for L121 [Würth 7443551221, C1331247](https://item.szlcsc.com/1421526.html), 22 µH, and D122 [Nexperia BZT52H-A24-QX, C7507867](https://item.szlcsc.com/8598932.html). Require GJ marking, A grade, SOD123F and automotive QX suffix. Verify cathodes at the pad 1 coordinates of [D1111, D105 and D122](landmarks-HOLD.csv). In the unmirrored board view D1111 faces −X at DISPLAY_RECTIFIED, D105 faces decreasing board Y and rear D122 faces −X. Validate tape and machine rotations separately. Confirm [manufacturer ratings](https://assets.nexperia.com/documents/data-sheet/BZT52H-Q_SER.pdf#page=6), thermal and installed hot leakage. Confirm [U151 TPS57112CQRTERQ1](https://jlcpcb.com/partdetail/TexasInstruments-TPS57112CQRTERQ1/C1855839) C1855839, RTE0016F, pin 1, EP17 to ground, 7112Q marking, shipping reel, MSL 3, ≤168 h floor life under rated conditions, two thermal cycles and X-ray limits. Qualify C153, C154, C177 Murata GCM 1.8 nF 1%, C178, C179, [R183 RT0603BRD0719K1L C861184](https://jlcpcb.com/partdetail/YAGEO-RT0603BRD0719K1L/C861184) 0603 19.1 kΩ ±0.1% 25 ppm/K, R159 1.13 kΩ, R166 619 Ω, R167 2.32 kΩ, R164 4.42 kΩ, C132 KEMET C0603C152F5GACAUTO C1845657 1.5 nF 1%, C134 [Murata GCM2195C1K512FA16J, C17345338](https://jlcpcb.com/partdetail/18474502-GCM2195C1K512FA16J/C17345338) 5.1 nF 80 V C0G 1% 0805 on dedicated lands (1.20 mm inside span, two 0.70 × 1.30 mm pads on 1.90 mm pitch), C810 [Murata GCM1885C2A471FA16D, C882573](https://www.lcsc.com/product-detail/C882573.html) 470 pF 1% and C135 [Murata GCM1885C2A151FA16D](https://www.lcsc.com/product-detail/C2176758.html) 150 pF 1%, R135 [RALEC RTT032005FTP](https://www.lcsc.com/product-detail/C332692.html) 20 MΩ C332692 1% ±100 ppm/K 75 V (±4% installed including drift, ±25 nA added board leakage at SENSE, clean and dry after assembly, HVCB retained only at R115/R116) and C141 2.2 nF and the shared reels. Confirm [U1402 TPS3808EG33DBVRQ1](https://jlcpcb.com/partdetail/35903417-TPS3808EG33DBVRQ1/C34172507) with U1402.4 intentionally open, [U202 TPS389025QDSERQ1](https://www.lcsc.com/it/product-detail/C2066931.html), C205 and C1410. C210, C211 and C212 are 82 nF [GCM31C5C1H823FA16L](https://www.lcsc.com/product-detail/C17220368.html). Quote both 75-piece net setups plus losses, reel or cut fees and storage. Verify SENSOR_GOOD pull-up R204 12 kΩ, R201 12 kΩ and R203 PTFR0603Q1K00N9 on its dedicated 0.85 mm gap land, R1405 180 kΩ, R1406 90.9 kΩ, R1407 CRCW06031K00FKEA on its 0.75 mm gap land, R1408 47 kΩ, R1409 20 Ω HP only, C1411 1.5 nF, C1412 33 pF and C1413 100 nF. Check Q1401 BSS123Q-7, [Q1402 DMG2302UKQ-7](https://www.lcsc.com/product-detail/C5224573.html) and [U1403 74AUP1G17GW,125](https://www.lcsc.com/ko/product-detail/C545626.html). Retain 53.6 kΩ R808 and 22.6 kΩ R818. Do not conflate the two nets. Do not quote the superseded 18 µH 7443551181 as fitted. Verify R128 39 mΩ 1206, R131/R136 47 mΩ WSLP0603, R176/R177 33 mΩ, R153 100 mΩ, R174 Viking AR05BTCW4003 C3013969 400 kΩ, R175 [RT0805BRD07232KL C865315](https://www.lcsc.com/product-detail/C865315.html) 232 kΩ, R123/R132/R185/R813/R815/R817/R819/R820, R809, R156 W grade and R155/R157 Y grade 12.7 kΩ at four sites total including R511 and R521, C139 C445758 39 pF (confirm exact suffix and lifecycle), C170 220 pF 1%, C127/C128 C3833292 preorder, U802–U805, D802 and R808–R818 including exact pulldowns. Verify R125 TNPU120619K1BZEN00 C4167487 and [R134 TNPU06032K87AZEN00](https://www.lcsc.com/product-detail/C4264229.html) C4264229, 2.87 kΩ 0.05% 5 ppm/K. Request Global intake for R812 Vishay PLTU0805U1003LST5. Check Mouser 71-PLTU0805U1003LST5 or an authorized split tape. Confirm 0.01%, 2 ppm/K, e1 lead-free wrap termination, date code, written suitability for automotive telemetry without an assumed AEC rating and accepted assembly. Report a full T5 minimum separately. No automatic 500-piece commitment. Confirm R133 and R814 KOA RN73H1JTTD3322A05 C4071841, value-specific solder, humidity and cycle limits and 5 ppm/K over the installed range. Confirm 200 plus setup and loss per lot for RNCF0603TKW10K0 C2482678. The W grade has 2 ppm/K. Require C802/C805 4.7 nF 1% KEMET C2404500 separate from five Murata 5% sites, R810 [Vishay 7.68 kΩ TNPW C2075625](https://item.szlcsc.com/2167211.html), and C811 C17345794 16 pF AEC-Q200, including reel format and package. Require C135, C810, C811 and C816 at 100 V with the exact D suffix. Check effective values and availability for both lots. Price [R1401 RNCF0603TKW4K99](https://www.digikey.com/en/products/detail/stackpole-electronics-inc/RNCF0603TKW4K99/12806811) 4.99 kΩ ±0.01% 2 ppm/K through JLC Global. Quote [R1404 RT0603WRB0714R3L](https://jlcpcb.com/partdetail/C3946734) C3946734 14.3 Ω ±0.05% 10 ppm/K. Verify tolerance after two independent 0.5% + 0.050 Ω drift contributions, 125 K excursion and soldering. Retain separate three and six contribution stresses. Verify R511/R521 RU73X2A20KLTDF C4047073 20 kΩ, R512/R514/R522/R524 RNCF0603TKW499R C2601957 499 Ω and R513/R523 RNCF0805TKW16K0 C7293491 16 kΩ, all ±0.01% and 2 ppm/K. Return reel-level data for cold and hot limits, drift over the service life, installed terminations and matching on the actual board. No implicit substitutions from older 12.7 kΩ, 10 kΩ, 1 kΩ or Y-grade reels. Require exact traceable lots for both builds, separate W feed from R162 Y (C3942722) and establish post-install drift. Segregate R1404 from the retired 13.3 Ω and 14 Ω trims, BRB or BRD suffixes, and R821 CPF0603B14R3E1 C1696796 14.3 Ω independently, 25 net per setup and 50 per year each. Confirm both R165 and R184 Bourns CRM2512-FX-4R70ELF, C1694255. Require 50 net per setup or 100 annually before attrition. Price both library and JLC Global (118-CRM2512-FX-4R70ELFCT-ND), confirm the two-site pulse duty and no part changes. Confirm R160, F101, R503 Yageo and [R811 4.53 kΩ C2075111](https://www.lcsc.com/product-detail/C2075111.html) TNPW06034K53BEEA, 0.1%, 25 ppm/K, separate from R164 at 4.42 kΩ and R508 at 4.70 kΩ, and the distinct [KOA R816 RN73H1JTTD4072A05 C4088877](https://jlcpcb.com/partdetail/C4088877) orderable quantities separately from stock. For this 40.7 kΩ E192 part confirm reel trace and electrical verification before and after placement. Do not interchange unmarked R816 with R133/R814 33.2 kΩ RN73H1JTTD3322A05 C4071841. For all three demand initial ±0.05%, signed TCR data bounding ±5 ppm/K through cold and hot service, installed drift, joint and lifetime evidence. [KOA p.2](https://www.koaspeer.com/pdfs/RN73H.pdf#page=2) tests the 5 ppm/K grade at +25 and +125 °C. Resolve both ends beyond that test range before any release. Quote all {len(lots)} exact factory lines through JLC inventory, preorder or Global Sourcing. No substitutes, consignment, outside factory purchases or owner rework. Price two independent buys and one pooled scenario with two setup allowances separately. For each return maker, exact library number for inventory or preorder, accepted source SKU for Global, route, package, reel handling, availability, lifecycle, accepted placement, MOQ, pack, losses, storage allowance, lot and date codes, storage conditions, warranty, expiry, remaining shelf life through the second build and separate allocation IDs. Include proposed purchase dates before quote expiry and assembly. Require a common purchase date for each pooled line. Identify warehouse arrival, orderability and commercial validity. Itemize freight, insurance, customs, inspection, setup, rails, depanel, stencil, secondary work, coupons, fees, duties, taxes and landed cost for both dates. No automatic approval follows from a response.
7. **Manufacturer application conditions.** Engineering must resolve [Würth 7443551221 revision 003.002, page 1](https://www.we-online.com/components/products/datasheet/7443551221.pdf#page=1) transportation notification before design-in, required terms and any special high-reliability agreement for non-safety GR86 race-car telemetry. Provide written manufacturer guidance on suitability and life, including hot DCR ≤42 mΩ, incremental L ≥14.08 µH at 1.25 A and 440–560 kHz over the installed temperature range, tolerances, hot ripple core loss, saturation and survival during controller delay pulses beyond 6 A. Distinguish our six-layer 70/35 µm stack from the 40 mm wide, 1,000 µm Class D thermal fixture. Confirm applicability and retention for Hirose [J401](https://www.hirose.com/product/p/CL0331-0472-2-80) and J801 in this environment. Resolve all manufacturer conditions before approval.
8. **Assembly coordinates.** Review the [model and pin witnesses](landmarks-HOLD.csv) against the actual feeder, nozzle, tape and mating geometry. J401 has its socket center at X 65.775 mm and Y −8.8 mm in the common top-view frame. Pad 1 is at X 64.250 mm. Use both-side first-article overlay and require manual sign-off of each feeder angle, offset and handedness. Only the {len(placements)} sites in the factory position list belong in assembly data. U401 is a mechanical and pin witness only. Confirm actual package outlines and placement tolerances on both sides. Review the closest ±0.1 mm/axis and ±2° projected pair {closest[1]}/{closest[2]} at {closest[0]:.6f} mm. This model excludes solder and fixture overhang.
9. **Pass order.** Quote [rear SMT first, then front SMT, factory secondary, owner last](process-HOLD.csv). Check rails, fiducials, panel dimensions, support clearances, thermocouples and both-side orientation against the [Standard line](https://jlcpcb.com/capabilities/pcb-assembly-capabilities). Verify every rear component through two excursions, particularly C131/C136/C507, L151, J1201 and J401. Observe [J401](https://www.hirose.com/en/product/document?clcode=CL0321-1177-0-05&documentid=ed_U.FL_CAT&documenttype=Catalog&lang=en&productname=U.FL-2LPHF6-088N2T-AC-70&series=U.FL#page=33) foil 100–120 µm, maximum two cycles and 250 °C. Provide support, peak, dwell, cooling and approved handling. U201 requires separate module-level process approval. Check [module instructions](https://documentation.espressif.com/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf#page=47) including MSL 3, dry-pack and exposure tracking, conditioning and a single reflow. No third pass or routine repair. Return written per-MPN exceptions before any order.
    **Positive support during inversion.** Quote a qualified reusable fixture for all five sites below during the second pass. Do not rely on gravity retention or unqualified adhesive. Include the front support interface, material limits, local relief and height tolerances, thermal shadowing, retention through cooling and post-pass alignment. Resolve all 244 other inverted sites including Q1103, D1101, D102 and D1112 using actual wetted joints, mass and empirical retention or added qualified support.

    | Site | Origin X,Y mm | Height screen mm | Mass mg | Cut area mm² | Cut perimeter mm | Area proxy mg | Perimeter proxy mg |
    |---|---|---:|---:|---:|---:|---:|---:|
    {support}

    [Screening method and limitations](MODELS.md). Use the highest listed family mass at L151 and typical capacitor mass. Return actual weights, profiles, material limits and drawings. Confirm transport-related use with Panasonic.

10. **C162.** For [C2690546](https://www.lcsc.com/product-detail/C2690546.html), confirm exact PXTE010M477E040STU, polarity, derating, frequency, temperature, lifetime, capacitance and ESR distributions. Supply guarantees or revised limits for service through 105 °C or the lower confirmed limit, effective 376–576 µF in the ripple replay and ≥210.56 µF for the separate derating challenge. Supply ESR evidence against 1–72 mΩ, and qualified ripple and event limits covering 0.261 A RMS and 0.827 A peak including heat rise. Document hot leakage and reflow conditions separately. The 120 mΩ sensitivity case gives failures. The 125 °C analysis confers no operating permission.
11. **Cost reconciliation.** Quote actual joint counts, feeder billing, fixture, X-ray and inspection. Using [published Standard rates](https://jlcpcb.com/help/article/pcb-assembly-price) for one build of 25, trial A uses {feeders} distinct SMT MPNs and {smd} numbered SMT terminals. Trial B uses {separate} face-specific loads and {cuts} physical apertures. The respective partial fees are ${a:.2f} and ${b:.2f} per order or ${a/25:.2f} and ${b/25:.2f} per board. Each includes $51.12 setup, $16.42 stencil, $3.58 secondary labor, $1.53 per load, $0.0016 per assumed SMT joint and $0.0164 per assumed manual joint for 52 joints per board. These scenarios establish neither actual billing quantities nor pricing bounds. Components, boards, stepped foil, special handling, pre-reflow, inspection, fixtures, tooling, packaging and logistics remain unpriced.
"""


if __name__=="__main__":
    if not __debug__ or sys.argv[1:] not in ([],["--write"]):raise SystemExit("Assertions required. Optional --write.")
    result=text().encode()
    target=F/"RFQ.md"
    if sys.argv[1:]:target.write_bytes(result)
    assert target.read_bytes()==result,"stale request"
    print("PASS unsent RFQ, seven Micro-Fit headers, 42 pins and 52 factory joints. HOLD.")

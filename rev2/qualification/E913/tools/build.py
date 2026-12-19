"""Generate a fresh E9.13 engineering project from the sealed E9.11 control with KiCad 9.0.9."""
from pathlib import Path
import json
import re
import shutil
import sys
import uuid

import pcbnew as k
import timing
import local_fill
import supervisor
from packages import align, describe, proxy

from selection import BASE, BOUNDS, CENTERS, GCM1U, LAND, GEOMETRY, require, select

NAME = "GR86_Rev1.kicad_pcb"
IDENT = "B3-E9.13"
FIELDS = ("Drawing", "Height", "Value", "Datasheet", "Description", "MPN", "Manufacturer", "SupplierMPN", "LCSC",
          "Assembly", "ProcurementRoute", "ProcurementURL", "Qualification")
CAN = {"base":(6.80,6.80,6.90),"tabs":(7.50,.90,.65)}
DBV = {"case": (1.75,3.05,1.45), "pins": (3.00,2.40,1.45)}
# Withdrawing pads, silkscreen and courtyard allowance from a package solid
# matters near C205. Keep the 1.45 mm height over the full lead sweep.
# Positive offsets use the top library axes. F1 is anchored on pin 1.
GROUPS = {
    **dict.fromkeys(("C131","C136","C507"),CAN),
    **dict.fromkeys(("U1201","U1202","U202"),DBV),
    "U122":{"case":DBV["case"], "outer1":(3.,.50,1.45,0,.95),
            "outer2":(3.,.50,1.45,0,-.95), "center":(1.00,.50,1.45,-1.,0.)},
    "F1":{"housing":(22.15,10.41,10.,7.50,-3.965),"tails":(16.30,3.,6.,7.50,2.35)}
}
LABELS = {
    "315 factory placements.": "366 factory placements.",
    "Fit U401 by hand.": "Fit U401 only. See BOM.",
    '(text "39.50" (at 154.94 105.156': '(text "39.05" (at 154.94 105.156',
    "The oil and excitation paths use a gain of 0.805 V/V.":
        "Oil and excitation paths use a gain of 0.8029 V/V.",
    "Allocate 75 mA continuous across all four ports. Nominal limit is 100 mA.":
        "Allow 75 mA total across all four ports. Nominal limit is 104.35 mA.",
    "SNS monitors the main rail. PG is unused.":
        "SNS senses +3V3. PG ties to GND.",
    "R128 isolation link": "20 mOhm R128",
    "Compare TP122 with TP121 across the isolation link.":
        "Check TP122 to TP121. Never bridge R128.",
    "Both VIN pins share the local input capacitor bank.":
        "C1401 precedes R128. C1402 and C1408 follow it.",
    "when probing the polymer capacitor.": "when probing the polymer capacitors.",

    "LM5164QDDARQ1_74d6ab4": "LM5164DDAR_74d6ab4",
    "TPS22953QDQCRQ1_12f46e8": "TPS22953DQCR_12f46e8",
    "TPS22953QDQCRQ1_c05f89a": "TPS22953DQCR_c05f89a",
    "B3-E9": IDENT,
    "Nominal DC gain = (4.02k / 1004.02k) × (1 + 200k / 1k) = 0.805 V/V.":
        "Nominal DC gain = (1k / 13.7k) × (1 + 10k / 1k) = 0.8029 V/V.",
    "at TP506 is about 4.02 V.":"at TP506 is about 4.015 V.",
    "2026-12-14": "2026-12-19",
    "R123 terminates at 5V_SOURCE. Never connect its pad 2 to GND.":
        "Fit both 0.1% parts. Verify R122 and R123 before power.",
    "Keep both return resistors in circuit": "Keep both 33 mΩ returns in circuit",
    "R155 senses the source before R153.": "R155 senses before R153. Keep both legs 5 ppm/K.",
    "NRESET stays open. U401 internally charges C407 via R412.":
        "C407 +1 at R412. Underside after SMT. No reflow.",
}
PROP = re.compile(r'\(property (?:private )?"([^"]+)" "([^"]*)"')


def add_nmos(text):
    # Same 1G 2S 3D pin geometry. Preserve the old library symbol for Q152.
    pat=r'^\(symbol "(?:H2:)?DMG2302UKQ_9517e53" .*'
    old,=re.findall(pat,text,flags=re.M)
    return text.replace(old,old+"\n"+old.replace("DMG2302UKQ_9517e53","DMN2056U_E912"))


def text_labels(body):
    for old,new in LABELS.items():
        body = body.replace(old,new)
    return body


def schematic(out, parts, fitted):
    seen = set()
    def edit(match):
        symbol = match[0]
        prior = dict(PROP.findall(symbol))
        ref = prior["Reference"]
        if ref not in fitted:
            return symbol
        require(ref not in seen, f"Repeated symbol {ref}")
        seen.add(ref)
        rec = parts[ref]
        if ref=="Q153":
            require('"H2:DMG2302UKQ_9517e53"' in symbol,ref)
            symbol=symbol.replace('"H2:DMG2302UKQ_9517e53"','"H2:DMN2056U_E912"')
        if ref in ("C1404","C1405"):
            require('"H2:C_c0ebb9c"' in symbol,ref)
            symbol=symbol.replace('"H2:C_c0ebb9c"','"H2:C_Polarized_89076e6"')
        require(rec["id"] in symbol and "(dnp no)" in symbol, ref)
        def assign(m):
            key = m[1]
            if key not in rec:
                return m[0]
            v = rec[key]
            require('"' not in v and "\n" not in v, (ref,key,v))
            return m[0][:m.start(2)-m.start()]+v+'"'
        symbol = PROP.sub(assign, symbol)
        # Several legacy instances omitted hidden properties, particularly R301.
        missing = [s for s in FIELDS if s in rec and s not in prior]
        if missing:
            xy = re.search(r"\(at ([\d.-]+ [\d.-]+) ",symbol)[1]
            tag = " (pin " if " (pin " in symbol else " (instances"
            pos = symbol.index(tag)
            extra = "".join(f' (property "{key}" "{rec[key]}" (at {xy} 0) '
                            '(effects (font (size 1.524 1.524)) (hide yes)))' for key in missing)
            symbol = symbol[:pos] + extra + symbol[pos:]
        after = dict(PROP.findall(symbol))
        for key,value in rec.items():
            if key not in ("id","dnp"):
                require(after.get(key)==value,(ref,key,after.get(key),value))
        return symbol
    for path in sorted(out.glob("*.kicad_sch")):
        data = text_labels(path.read_text())
        if path.name=="Test_Points.kicad_sch":
            old='(text "72.00" (at 134.62 115.57 0)'
            y_row,=[row for row in data.splitlines() if row.startswith('(text "38.20" ') and ' 115.57 0)' in row]
            require(data.count(old)==1,"TP121 X datum")
            data=data.replace(y_row,y_row.replace("38.20",f'{CENTERS["TP121"][1]:.2f}'))
            data=data.replace(old,old.replace("72.00",f'{CENTERS["TP121"][0]:.2f}'))
        if path.name=="GPS.kicad_sch":
            require(data.count('lib_id "H2:MIC5504_3V3_5529a17"')==1,"DBV symbol")
            data=data.replace("MIC5504_3V3_5529a17","TPS70933_E912")
            data=timing.gps_sheet(data)
        if path.name=="Power_3V3.kicad_sch":data=supervisor.schematic(timing.power_sheet(add_nmos(data)))
        if path.name=="Sensor_Supply.kicad_sch":
            data=timing.local_sheet(data)
            polar,=[line for line in (BASE/"cad/Oil_Pressure.kicad_sch").read_text().splitlines()
                    if line.startswith('(symbol "H2:C_Polarized_89076e6"')]
            token='(symbol "H2:C_c0ebb9c"'
            require(data.count(token)==1,"C1404 polarized symbol")
            data=data.replace(token,polar+"\n"+token)
        path.write_text(re.sub(r"^\(symbol \(lib_id .*$",edit,data,flags=re.M))
    require(seen == fitted.keys(), ("schematic coverage", fitted.keys()-seen))
    lib = out/"libraries/H2.kicad_sym"
    lib.write_text(supervisor.library(add_nmos(text_labels(lib.read_text()))).replace("MIC5504_3V3_5529a17","TPS70933_E912"))
    project = out/"GR86_Rev1.kicad_pro"
    text = project.read_text()
    old = "TI TPS22953-Q1 SLVSGK4A p24 \u00a79.3.3 unused open-drain PG on GND. F1.1 is the ground return."
    require(text.count(old)==1, "Changed ERC exclusion")
    setting = '"pth_inside_courtyard": "ignore"'
    require(text.count(setting)==1, "PTH courtyard rule changed")
    text = text.replace(setting, '"pth_inside_courtyard": "error"')
    project.write_text(text.replace(old, "TI TPS22953 SLVSCT5D p24 unused PG must be grounded. F1.1 is the ground return."))


def make_step(out, label, size):
    """Use the project's checked, closed six-face STEP solid and replace its eight vertices."""
    template = (BASE/"cad/models/ECO_DBV5.step").read_text()
    x,y,z = size[:3]
    dx,dy=size[3:] or (0,0)
    if label.startswith("REVIEW_"):
        template=template.replace("Generic maximum body envelope","Illustrative package for placement review")
    for i in range(8):
        coords = (x/2 if i%4 in (1,2) else -x/2, y/2 if i%4 >= 2 else -y/2, z if i>=4 else 0.)
        coords=(coords[0]+dx,coords[1]-dy,coords[2])
        line = "#%d = CARTESIAN_POINT('',(%s));" % (8+i,",".join(f"{c:.5f}" for c in coords))
        template,count = re.subn(r"^#%d = CARTESIAN_POINT.*$"%(8+i),line,template,flags=re.M)
        require(count==1, label)
    for a,b in (("DBV5_CLEARANCE_ENVELOPE",label),("2026-09-14","2026-12-18"),("I32","E912")):
        template=template.replace(a,b)
    path=out/"models"/(label+".step")
    path.write_text(template)
    return "$"+"{KIPRJMOD}/models/"+path.name


def attach(f, model, reset=True):
    m=k.FP_3DMODEL()
    m.m_Filename=model
    if reset:
        f.Models().clear()
    f.Models().push_back(m)


def update_lands(f, ref, rec, local=False, ids=None):
    name = LAND[ref]
    f.SetFPIDAsString(rec["Footprint"])
    if local:
        f.SetReference(ref[0]+"**")
        f.SetValue(rec["Footprint"].split(":")[1])
    f.SetKeywords("E9.13 "+name)
    if ref=="D101":
        # Diodes PowerDI-5 2026-02-06, p1. Both anode leads are pin 2.
        # Adopt the actual part centre, not the asymmetric land centroid.
        require(local or abs(f.GetOrientationDegrees())==180,ref)
        sign=1 if local else -1
        center=f.GetPosition()
        def mm(x,y):
            return k.VECTOR2I(round(x*1e6),round(y*1e6))
        def xy(x,y):
            return center+mm(sign*x,sign*y)
        def add(p,key):
            if not local:
                ids[p.m_Uuid.AsString()]=timing.uid("D101:"+key)
            f.Add(p)
        def block(p,x,y,w,h,layers):
            p.SetAttribute(k.PAD_ATTRIB_SMD)
            p.SetPosition(xy(x,y))
            p.SetOrientationDegrees(0 if local else 180)
            p.SetShape(k.PAD_SHAPE_RECT)
            p.SetSize(mm(w,h))
            ls=k.LSET()
            for layer in layers:ls.AddLayer(layer)
            p.SetLayerSet(ls)
        f.SetLibDescription("SDT15150VP5-13D PowerDI5. Large pad 1 K. Anodes 2. 2026-02-06 plus 0.08 heel, 0.02 each side on A. Six stencil windows.")
        cathode=f.FindPadByNumber("1")
        anode=f.FindPadByNumber("2")
        block(cathode,-1.12,0,4.86,3.36,[k.F_Cu,k.F_Mask])
        # Add 80 um at the heel and 20 um at each side. Hold the
        # original 3.562 mm outer toe and the 1.84 mm pitch. Full
        # anode paste follows the land. See PowerDI5-contacts.csv.
        block(anode,2.822,-.92,1.48,1.43,[k.F_Cu,k.F_Mask,k.F_Paste])
        twin=k.PAD(f)
        twin.SetNumber("2")
        if not local:twin.SetNet(anode.GetNet())
        block(twin,2.822,.92,1.48,1.43,[k.F_Cu,k.F_Mask,k.F_Paste])
        add(twin,"lower")
        # 67.95 % exposed tab coverage, 0.30 mm horizontal and
        # vertical dams. Paste-only primitives do not add electrical pins.
        for dx in (-1.64,0,1.64):
            for dy in (-.84,.84):
                p=k.PAD(f)
                block(p,dx-1.12,dy,1.34,1.38,[k.F_Paste])
                add(p,f"{dx}:{dy}")
        f.Reference().SetPosition(xy(0,-3.12))
        f.Value().SetPosition(xy(0,3.12))
        for edge in f.GraphicalItems():
            if not isinstance(edge,k.PCB_SHAPE):
                if edge.GetLayer()==k.F_Fab:edge.SetPosition(xy(0,-1.26))
                continue
            layer=edge.GetLayer()
            def fit(pt):
                x,y=[sign*a/1e6 for a in pt-center]
                if layer==k.F_Fab:
                    if abs(x)<3:return pt
                    return xy(2.73 if x>0 else -2.73,2 if y>0 else -2)
                if layer==k.F_CrtYd:
                    return xy(3.85 if x>0 else -3.85,2.57 if y>0 else -2.57)
                require(layer==k.F_SilkS,ref)
                return xy(2.80 if x>0 else -3.93,2.40 if y>0 else -2.40)
            edge.SetStart(fit(edge.GetStart()))
            edge.SetEnd(fit(edge.GetEnd()))
        return
    if ref=="C407":
        f.SetLibDescription("FMR0H104ZF, upright on underside. 5 +/-0.5 mm pitch. Positive pad 1 beside +. Solder from top after SMT.")
        for pad in f.Pads():
            require(pad.GetNumber() in ("1","2") and pad.GetAttribute()==k.PAD_ATTRIB_PTH,ref)
            pad.SetSize(k.VECTOR2I(2750000,1750000))
            pad.SetDrillShape(k.PAD_DRILL_SHAPE_OBLONG)
            pad.SetDrillSize(k.VECTOR2I(2000000,1000000))
            if pad.GetNumber()=="1":
                pad.SetShape(k.PAD_SHAPE_ROUNDRECT)
                pad.SetRoundRectCornerRadius(400000)
            else:
                pad.SetShape(k.PAD_SHAPE_OVAL)
        return
    if ref=="U154":
        f.SetLibDescription("MAX811MEUS+T. U4+1 per 21-0052J, land 90-0183D. Wide GND pad 1, RESET 2, MR 3, VCC 4.")
        return
    if ref=="U403":
        f.SetLibDescription("TPS70933DBVR. DBV0005A 4214839/K. EN on switched 3V3_VIN.")
        require(local or f.GetOrientationDegrees()==0.,ref)
        for pad in f.Pads():
            x,y={"1":(-1.30,-.95),"2":(-1.30,0.),"3":(-1.30,.95),"4":(1.30,.95),"5":(1.30,-.95)}[pad.GetNumber()]
            pad.SetPosition(f.GetPosition()+k.VECTOR2I(round(1e6*x),round(1e6*y)))
            pad.SetSize(k.VECTOR2I(1100000,600000))
            pad.SetShape(k.PAD_SHAPE_ROUNDRECT)
            pad.SetRoundRectCornerRadius(50000)
        return
    if ref=="Q153":
        f.SetLibDescription("Diodes DS38480 p7 SOT23. Pitch X 2.00 Y 0.95 mm. Gate 1 source 2 drain 3.")
        require(local or f.GetOrientationDegrees()==0.,ref)
        for pad in f.Pads():
            x,y={"1":(-1.,-.95),"2":(-1.,.95),"3":(1.,0.)}[pad.GetNumber()]
            pad.SetPosition(f.GetPosition()+k.VECTOR2I(round(1e6*x),round(1e6*y)))
            pad.SetSize(k.VECTOR2I(900000,800000))
            pad.SetShape(k.PAD_SHAPE_ROUNDRECT)
            pad.SetRoundRectCornerRadius(80000)
        return
    if ref in ("C1404","C1405"):
        # AVX B case. Enlarge the body and courtyard and replace the two MLCC
        # silkscreen segments with an explicit + outside the positive terminal.
        require(local or f.GetOrientationDegrees()==0,ref)
        center=f.GetPosition()
        def v(x,y):return center+k.VECTOR2I(round(1e6*x),round(1e6*y))
        for edge in f.GraphicalItems():
            if not isinstance(edge,k.PCB_SHAPE):
                continue
            if edge.GetLayer()==k.F_SilkS:
                if edge.GetStart().y<center.y:
                    begin,end=v(-2.96,1.04),v(-2.36,1.04)
                else:
                    begin,end=v(-2.66,.74),v(-2.66,1.34)
                edge.SetWidth(160000)
            elif edge.GetLayer() in (k.F_Fab,k.F_CrtYd):
                w,h=(1.75,1.4) if edge.GetLayer()==k.F_Fab else (2.30,1.80)
                def vertex(point):
                    q=point-center
                    return v(w if q.x>0 else -w,h if q.y>0 else -h)
                begin,end=vertex(edge.GetStart()),vertex(edge.GetEnd())
            else:
                continue
            edge.SetStart(begin)
            edge.SetEnd(end)
    if ref in ("C131","C136","C507"):
        # C65 uses a square seat and narrow projecting metal terminals.
        # Bound the full base, including both corners of the polarized end.
        def c65(pt):
            center=f.GetPosition()
            def edge_position(d):
                a=abs(d)
                t={3545000:3650000,3550000:3650000,2397928:3250000,2400000:3250000}
                return (1 if d>0 else -1)*t.get(a,a)
            u=pt-center
            return center+k.VECTOR2I(edge_position(u.x),edge_position(u.y))
        for edge in f.GraphicalItems():
            if edge.GetLayer() in (k.F_CrtYd,k.B_CrtYd):
                edge.SetStart(c65(edge.GetStart()))
                edge.SetEnd(c65(edge.GetEnd()))
    if ref=="C402":
        # Match the existing CS2012 footprints at C503 and C907.
        center=f.GetPosition()
        for edge in f.GraphicalItems():
            if not isinstance(edge,k.PCB_SHAPE):
                continue
            if edge.GetLayer()==k.F_Fab:half=(1.,.625)
            elif edge.GetLayer()==k.F_CrtYd:half=(1.75,1.)
            elif edge.GetLayer()==k.F_SilkS:half=(.25,.88)
            else:continue
            if not local:
                require(f.GetOrientationDegrees()==90,ref)
                half=half[::-1]
            def scaled(pt):
                a=pt-center
                return center+k.VECTOR2I(*[round(1e6*(1 if x>0 else -1)*y) for x,y in zip(a,half)])
            edge.SetStart(scaled(edge.GetStart()))
            edge.SetEnd(scaled(edge.GetEnd()))
    if ref=="C159":
        # Replace the former 0805 Fab/Courtyard box on both faces of the library transformation.
        center=f.GetPosition()
        for edge in f.GraphicalItems():
            if not isinstance(edge,k.PCB_SHAPE):
                continue
            if edge.GetLayer() in (k.F_Fab,k.B_Fab):
                half=(1.60,.80)
            elif edge.GetLayer() in (k.F_CrtYd,k.B_CrtYd):
                half=(2.35,1.20)
            else:
                continue
            def corner(pt):
                a=pt-center
                return center+k.VECTOR2I(*[round(1e6*(1 if u>0 else -1)*v) for u,v in zip(a,half)])
            edge.SetStart(corner(edge.GetStart()))
            edge.SetEnd(corner(edge.GetEnd()))
    if ref in ("R128","R151"):
        require(local or f.GetOrientationDegrees()==0.,ref)
        center=f.GetPosition()
        for edge in f.GraphicalItems():
            if not isinstance(edge,k.PCB_SHAPE) or edge.GetLayer() not in (k.F_CrtYd,k.F_SilkS,k.B_CrtYd,k.B_SilkS):continue
            # The lands extend well beyond the terminals. Use a 0.12 mm
            # dense courtyard beyond each toe, 0.25 mm at both sides.
            hw=(2.67,1.18) if edge.GetLayer() in (k.F_CrtYd,k.B_CrtYd) else (.55,1.09)
            def bounds(pt):
                return center+k.VECTOR2I(*[round(1e6*(1 if x>0 else -1)*v) for x,v in zip(pt-center,hw)])
            edge.SetStart(bounds(edge.GetStart()))
            edge.SetEnd(bounds(edge.GetEnd()))
        if ref=="R151":
            # Match the two non-polar bars of the R128 library master.
            for y in (-1090000,1090000):
                edge=k.PCB_SHAPE(f)
                edge.SetLayer(k.F_SilkS if local else k.B_SilkS)
                edge.SetShape(k.SHAPE_T_SEGMENT)
                edge.SetWidth(150000)
                edge.SetStart(center+k.VECTOR2I(-550000,y))
                edge.SetEnd(center+k.VECTOR2I(550000,y))
                if not local:ids[edge.m_Uuid.AsString()]=timing.uid(f"R151-silk:{y}")
                f.Add(edge)
    if ref=="L121":
        center=f.GetPosition()
        require(local or f.GetOrientationDegrees()==90,ref)
        for edge in f.GraphicalItems():
            if not isinstance(edge,k.PCB_SHAPE):continue
            if edge.GetLayer()==k.F_Fab:half=(6.40,6.50)
            # Dense placement. 0.10 mm beyond each toe and at least
            # 0.25 mm outside the maximum body, including winding overhang.
            elif edge.GetLayer()==k.F_CrtYd:half=(6.90,7.60)
            else:continue
            if not local:half=half[::-1]
            def scale(pt):
                return center+k.VECTOR2I(*[round(1e6*(1 if x>0 else -1)*y) for x,y in zip(pt-center,half)])
            edge.SetStart(scale(edge.GetStart()))
            edge.SetEnd(scale(edge.GetEnd()))
    if ref=="R110":
        # Keep at least 0.25 mm beyond the expanded WSL power lands.
        def enlarge(pt):
            center=f.GetPosition()
            orig=pt-center
            def expand(v):
                return (1 if v>0 else -1)*{3750000:3950000,2000000:2100000}[abs(v)]
            return center+k.VECTOR2I(*[expand(u) for u in orig])
        for edge in f.GraphicalItems():
            if edge.GetLayer()==k.F_CrtYd:
                edge.SetStart(enlarge(edge.GetStart()))
                edge.SetEnd(enlarge(edge.GetEnd()))
    gap,length,width,radius = GEOMETRY[name]
    f.SetLibDescription(f"{name} reflow gap {gap} mm, lands {length} x {width} mm. Pin 1 at local -X.")
    if ref in ("C1404","C1405"):
        f.SetLibDescription("KYOCERA AVX TCJ B. Band on positive terminal 1 at -X. Gap 1.20, pads 1.40 x 2.80 mm.")
    pads = list(f.Pads())
    require(len(pads)==2 and {p.GetNumber() for p in pads}=={"1","2"},ref)
    for pad in pads:
        offset = pad.GetPosition()-f.GetPosition()
        dx,dy = (int(x>0)-int(x<0) for x in offset)
        require(abs(dx)+abs(dy)==1, (ref,offset))
        d = round(1e6*(gap+length)/2)
        pad.SetPosition(f.GetPosition()+k.VECTOR2I(dx*d,dy*d))
        # The SMCJ pads have a local 90-degree rotation in the original SMC footprint.
        dims = (width,length) if ref.startswith("D") or ref=="L121" else (length,width)
        pad.SetSize(k.VECTOR2I(*[round(q*1e6) for q in dims]))
        pad.SetShape(k.PAD_SHAPE_ROUNDRECT)
        pad.SetRoundRectCornerRadius(round(radius*1e6))


def make_board(out, parts, fitted):
    path = out/NAME
    timing.preboard(path)
    supervisor.preboard(path)
    b = k.LoadBoard(str(path))
    refdata = json.loads((BASE/"parts.json").read_text())
    refdata["C168"]=refdata["C165"]
    refdata["U154"]=parts["U154"]
    b.GetTitleBlock().SetRevision(IDENT+" / HOLD")
    changed_ids = {}
    made = set()
    for ref in sorted(fitted):
        rec = parts[ref]
        f = b.FindFootprintByReference(ref)
        require(f and f.GetFPIDAsString() == refdata[ref]["Footprint"] and not f.IsDNP(),ref)
        for key in FIELDS:
            if key not in rec:
                continue
            original = f.HasFieldByName(key)
            f.SetField(key,rec[key])
            fld = f.GetFieldByName(key)
            if not original:
                fld.SetVisible(False)
                changed_ids[fld.m_Uuid.AsString()] = str(uuid.uuid5(uuid.NAMESPACE_URL, "gr86:E912:"+ref+":"+key))
        # Molex 43045 H1. Centre both molded pegs on the pin-one grid.
        if ref in ("F1","J706"):
            lib,name=rec["Footprint"].split(":")
            src=out/"libraries"/(lib+".pretty")/(name+".kicad_mod")
            data=src.read_text()
            pegs=[p for p in f.Pads() if not p.GetNumber()]
            require(f.GetOrientationDegrees()==90 and len(pegs)==2,ref)
            for p in pegs:
                x,y=p.GetPosition()
                offset=(f.GetPosition().y-y)/1e6
                token=f"(at {offset:.2f} -4.32)"
                require(offset in (2.16,6.86,12.86) and data.count(token)==1,(ref,token))
                data=data.replace(token,f"(at {offset-.01:.2f} -4.32)")
                p.SetPosition(k.VECTOR2I(x,y+10000))
            src.write_text(data)
        model = None
        if ref in BOUNDS:
            label="ENVELOPE_E912_"+LAND.get(ref,ref)
            if ref in GROUPS:
                for i,(plane,size) in enumerate(GROUPS[ref].items()):
                    attach(f,make_step(out,label+"_"+plane,size),reset=i==0)
            else:
                model=make_step(out, label, BOUNDS[ref])
                attach(f,model)
        elif not len(f.Models()) or any("KIPRJMOD" not in m.m_Filename for m in f.Models()):
            # KiCad 6/7 external model variables are not portable. Scene proxies
            # are for navigation and package orientation only.
            slug=re.sub(r"[^A-Za-z0-9_]","_",rec["Footprint"].split(":")[1])
            label="REVIEW_E912_"+slug
            attach(f,make_step(out,label,proxy(ref,rec)))
        if ref in LAND:
            alias=LAND[ref]
            if alias not in made:
                src,lib=refdata[ref]["Footprint"].split(":")
                mod=k.FootprintLoad(str(out/"libraries"/(src+".pretty")),lib)
                update_lands(mod,ref,rec,True)
                if ref in GROUPS:
                    for i,(plane,size) in enumerate(GROUPS[ref].items()):
                        attach(mod,make_step(out,label+"_"+plane,size),reset=i==0)
                else:
                    attach(mod,model)
                k.FootprintSave(str(out/"libraries/RevB.pretty"),mod)
                # KiCad assigns new item IDs to library copies on load. Stabilize those only.
                dst=out/"libraries/RevB.pretty"/("E912_"+alias+".kicad_mod")
                ids=iter(range(10000))
                def stable(m):
                    key=f"gr86:E912:{alias}:{next(ids)}"
                    return f'(uuid "{uuid.uuid5(uuid.NAMESPACE_URL,key)}")'
                dst.write_text(re.sub(r'\(uuid "[-a-f0-9]{36}"\)',stable,dst.read_text()))
                made.add(alias)
            update_lands(f,ref,rec,ids=changed_ids)
        if ref in CENTERS:
            x,y,angle=CENTERS[ref]
            f.SetPosition(k.VECTOR2I(round(1e6*x),round(1e6*y)))
            if ref in ("C1401","U154","R159"):f.Flip(f.GetPosition(),k.FLIP_DIRECTION_TOP_BOTTOM)
            f.SetOrientationDegrees(angle)
            if ref=="C159":
                f.Reference().SetPosition(k.VECTOR2I(49400000,1300000))
                f.Reference().SetTextAngle(k.EDA_ANGLE(0,k.DEGREES_T))
        if ref in ("R166","R167"):
            f.Reference().SetPosition(k.VECTOR2I(round(1e6*CENTERS[ref][0]),-9200000))
            f.Reference().SetTextSize(k.VECTOR2I(820000,1000000))
            f.Reference().SetTextThickness(150000)
        if ref in ("R159","U154","R151"):
            x,y={"R159":(33.10,7.855),"R151":(37.95,-.53),"U154":(37.3,7.40)}[ref]
            f.Reference().SetPosition(k.VECTOR2I(round(1e6*x),round(1e6*y)))
            f.Reference().SetTextAngle(k.EDA_ANGLE(0,k.DEGREES_T))
        if ref=="R159":
            f.Reference().SetTextSize(k.VECTOR2I(800000,1000000))
        if ref=="U152":
            f.Reference().SetPosition(k.VECTOR2I(43650000,2460000))
            f.Reference().SetTextSize(k.VECTOR2I(800000,1000000))
            f.Reference().SetTextThickness(150000)
        describe(f,ref,rec)
    legend,=[d for d in b.GetDrawings() if isinstance(d,k.PCB_TEXT) and
             d.GetText()=="151" and d.GetLayer()==k.B_SilkS and d.GetPosition().x==32400000]
    legend.SetPosition(k.VECTOR2I(32400000,6460000))
    # TP121 is a bare probe target, excluded from the assembly list.
    pad=b.FindFootprintByReference("TP121")
    require(pad.GetPosition().x==72000000 and pad.GetPosition().y==38200000,"legacy probe")
    x,y,_=CENTERS["TP121"]
    pad.SetPosition(k.VECTOR2I(round(1e6*x),round(1e6*y)))
    timing.reroute(b,k,changed_ids)
    align(out,b,parts,fitted,PROP)
    # Keep the existing legend body length while assigning an unambiguous silk identifier.
    legend,=[d for d in b.GetDrawings() if isinstance(d,k.PCB_TEXT) and d.GetText()=="GR86 R2D B3-E9"]
    legend.SetText("GR86 R2D E9.13")
    for z in b.Zones():
        z.UnFill()
    b.BuildConnectivity()
    k.ZONE_FILLER(b).Fill(b.Zones())
    k.SaveBoard(str(path),b)
    text=path.read_text()
    for each in changed_ids:
        require(text.count(each)==1,each)
    path.write_text(re.sub(r'[-0-9a-f]{36}',lambda m:changed_ids.get(m[0],m[0]),text))
    # Canonical KiCad segment ordering follows the stable IDs.
    candidate=k.LoadBoard(str(path))
    local_fill.preserve(candidate)
    k.SaveBoard(str(path),candidate)


def build(out):
    require(k.GetBuildVersion()=="9.0.9","Use KiCad 9.0.9 for editing and zone refill")
    parts,fitted,changes=select()
    require(not out.exists(),"Choose an empty output path")
    shutil.copytree(BASE/"cad",out,ignore=shutil.ignore_patterns("*.kicad_prl","*.lck","*~"))
    placed={**fitted,"U401":parts["U401"]}
    schematic(out,parts,placed)
    make_board(out,parts,placed)
    (out/'GR86_Rev1.kicad_prl').unlink(missing_ok=True)
    (out.parent/"parts.json").write_text(json.dumps(parts,indent=1,ensure_ascii=False)+"\n")
    (out.parent/"delta.json").write_text(json.dumps(
        dict(control="E9",candidate=IDENT,centers=CENTERS,lands=LAND,geometry=GEOMETRY,
             proposed=changes,selected={r:parts[r]["MPN"] for r in [*changes,*__import__("buck_parts").DESIGN,'R102','R103','R114','R1121','R1122','R1123','R124','R132','R134','R137','R153','R156','R159','R164','R166','R167','R161','R162','R168','R128','R151','U403','C168','C156','C204','C402','C159','U154','C166','Q153','C507','R505','C1404','C1405','C1406','C503','C504','C505','C1407','C1409','C511','C521','R1403','R511','R512','R514','R521','R522','R524']},envelopes=BOUNDS,groups=GROUPS),
        indent=1,sort_keys=True)+"\n")
    print(f"{IDENT} wrote {len(parts)} component records and {len(fitted)} factory placements")


if __name__=="__main__":
    build(Path(sys.argv[1]).resolve())

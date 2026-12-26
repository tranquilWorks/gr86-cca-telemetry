"""Bind E9.20 KiCad review boxes and align U152 thermal paste with TI.

Run add_models(board, cad) from layout.py before save. The independent audit
in model_check.py checks the saved copy. No supplier CAD is redistributed.
"""
from hashlib import sha256
from pathlib import Path
import re

# Historical topology from this repository. Only eight vertex positions,
# provenance and part name change. The twelve edges are axis-parallel lines.
TEMPLATE="REVIEW_E912_TO_252_2"
TEMPLATE_SHA="828d62ef89edecb9c9b6a77e332b2b39bb12dc13b3c98a3ff6d29c48808cdf97"
LOCAL="${KIPRJMOD}/models/"
# Local XY dimensions, height and X offset, in millimetres.
# Review envelopes, no solder or mounting allowance. See MODELS.md.
PATTERNS={
    "E920_RU73X_2A":(2.15,1.40,.65,0),
    "E920_RN73H_1J":(1.80,.90,.55,0),
    "E920_GCM18_C0G":(1.8,1.0,1.0,0),
    "E920_CGA3":(1.8,1.,1.,0),
    "E920_CGA4":(2.2,1.45,1.45,0),
    "E920_GRM32":(3.5,2.7,2.7,0),
    "E920_KEMET_0603":(1.9,1.1,1.1,0),
    "E920_KEMET_0805":(2.30,1.55,1.65,0),
    "E920_KEMET_1210":(3.5,2.7,2.7,0),
    "E920_CRCW0805HP":(2.15,1.40,.60,0),
    "E920_CRCW1206HP":(3.30,1.75,.65,0),
    "E920_CRCW0603HP":(1.70,.95,.55,0),
    "E920_TNPW_0603":(1.60,.95,.65,0),
    "E920_MURATA_1608":(1.8,1.0,1.0,0),
    "E920_PLTU0805":(2.20,1.45,.84,0),
    "C_0603_1608Metric":(1.90,1.10,1.10,0),
    "E920_MURATA_GCM21":(2.30,1.55,1.65,0),
    "C_0805_2012Metric":(2.30,1.55,1.65,0),
    "C_1210_3225Metric":(3.50,2.70,2.70,0),
    "E920_CRCW0402":(1.05,.55,.40,0),
    "R_0603_1608Metric":(1.80,1.00,.65,0),
    "R_0805_2012Metric":(2.20,1.45,.75,0),
    "R_1206_3216Metric":(3.50,1.90,.90,0),
    "D_SOD-123F":(3.90,1.80,1.30,0),
    "SOT-23":(2.50,3.00,1.10,0),
    "SOIC-8_3.9x4.9mm_P1.27mm":(6.20,5.32,1.76,0),
    "E920_SOT353_1":(2.40,2.60,1.10,0),
    "E920_SOT363_2":(2.40,2.60,1.10,0),
    "E920_GCM31_C0G":(3.40,1.80,1.80,0),
    "E920_DSE0006A":(1.55,1.55,.80,0),
    "E920_RSE0010A":(1.55,2.05,.60,0),
    "E920_RTE0016F":(3.10,3.10,.80,0),
    "E920_PW0014A":(6.60,5.40,1.20,0),
    "WSLP0603_MANUFACTURER":(1.78,1.02,.54,0),
    "TO-252-2":(10.30,6.60,2.40,-1.00),
}

# U803 shares its pads with differently sized DBV parts. Keep the
# manufacturer-specific body on this fitted occurrence only.
SPECIFIC={"U803_case":(1.70,3.10,1.45,0),"U803_leads":(3.00,2.50,1.10,0)}
LIMITS={**PATTERNS,**SPECIFIC}
# Restore the allocated heights on reused CAD and replace an oversized
# historical WSLP courtyard box at both new shunts.
REPLACE={"C408","R415","R201","R203","C802","C805","R133","R134","R135","C132","C134","C135","U151","R155","R157","R174","R175","C153","C154","C170","R812","R815","R183","C177","C178","Q101","Q1103","U802","C135","R412","R809","R817","R176","R177"}
EXCEPTION={"R817":"R_0603_1608Metric"}


def model(land):
    return "REVIEW_E920_"+re.sub("[^A-Za-z0-9]+","_",land.removeprefix("E920_"))+".step"


def make(cad,land):
    template=(cad/"models"/(TEMPLATE+".step")).read_bytes()
    assert sha256(template).hexdigest()==TEMPLATE_SHA,"wrong historical topology"
    name=Path(model(land)).stem
    body=(template.decode("ascii").replace(TEMPLATE,name)
          .replace("2026-12-18","2026-12-21").replace("E912 procurement box generator","E920 model_patch.py")
          .replace("'E912'","'E920'").replace("Illustrative package for placement review; not vendor CAD",
              "Project review box only. Verify supplier drawings and tolerances."))
    x,y,z,dx=LIMITS[land]
    for i,(u,v,w) in enumerate([(u,v,w) for w in (0,z)
            for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))],8):
        row=f"#{i} = CARTESIAN_POINT('',({dx+x*u/2:.5f},{y*v/2:.5f},{w:.5f}));"
        body,n=re.subn(f"^#{i} = CARTESIAN_POINT.*$",row,body,flags=re.M)
        assert n==1
    return body.encode("ascii")


def library_text(source,path):
    """Preserve the exact local pad, courtyard and field source text."""
    result,n=re.subn(r'(\(model\s+)(?:"[^"]+"|[^\s()]+)',lambda m:m[1]+'"'+path+'"',source)
    assert n<=1
    if n:
        return result
    assert source.rstrip().endswith(")")
    return (source.rstrip()[:-1]+f' (model "{path}" (offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n')


def active(f):
    attr=f.GetFieldByName("Assembly")
    return attr and attr.GetText() in ("OWNER","FACTORY_THT","FACTORY_SMT") and not f.IsDNP()



def update_u152(board,cad):
    """Apply TI DQC0010A example 4218281/C to the two paste-only windows.

    Pin 11 metal, mask, numbered pins, nets, reference and package stay put.
    This changes the footprint instance and its reusable project-local land.
    """
    import pcbnew as k
    root=Path(cad)/"libraries/RevB.pretty"
    name="I32_FINISHED_U152"
    land=board.FindFootprintByReference("U152")
    assert land.GetFPIDAsString()=="RevB:"+name and land.IsFlipped()
    def inspect(item,side):
        ep,=[p for p in item.Pads() if p.GetNumber()=="11"]
        assert tuple(ep.GetSize())==(840000,2400000)
        assert tuple(ep.GetFPRelativePosition())==(0,0)
        assert not ep.IsOnLayer(k.B_Paste) and not ep.IsOnLayer(k.F_Paste)
        windows=[p for p in item.Pads() if not p.GetNumber()]
        state=[]
        for p in windows:
            assert p.GetShape()==k.PAD_SHAPE_ROUNDRECT and p.GetRoundRectRadiusRatio()==.0625
            assert list(p.GetLayerSet().Seq())==[side]
            a,b=p.GetFPRelativePosition()
            w,h=p.GetSize()
            assert a==0 and w==800000 and b
            state.append((b,h))
        return sorted(state),windows
    old=[(-600000,1000000),(600000,1000000)]
    goal=[(-640000,1080000),(640000,1080000)]
    current,windows=inspect(land,k.B_Paste)
    assert current in (old,goal),current
    if current==old:
        for p in windows:
            sign=1 if p.GetFPRelativePosition().y>0 else -1
            p.SetFPRelativePosition(k.VECTOR2I(0,sign*640000))
            p.SetSize(k.VECTOR2I(800000,1080000))
    assert inspect(land,k.B_Paste)[0]==goal
    file=root/(name+".kicad_mod")
    text=file.read_text()
    state=inspect(k.FootprintLoad(str(root),name),k.F_Paste)[0]
    assert state in (old,goal)
    if state==old:
        for s in ("-",""):
            before=f"(at 0 {s}0.6)\n\t\t(size 0.8 1)\n\t\t(layers \"F.Paste\")"
            after=before.replace("0.6)","0.64)").replace("0.8 1)","0.8 1.08)")
            assert text.count(before)==1
            text=text.replace(before,after)
        file.write_text(text)
    assert inspect(k.FootprintLoad(str(root),name),k.F_Paste)[0]==goal
    print("U152 EP11 paste",current,"to",goal)


def add_models(b,cad):
    import pcbnew as k
    assert __debug__ and k.GetBuildVersion().startswith("9.0.9")
    cad=Path(cad)
    update_u152(b,cad)
    root=cad/"libraries/RevB.pretty"
    assert len(set(map(model,LIMITS)))==len(LIMITS)
    for land in sorted(LIMITS):
        path=LOCAL+model(land)
        (cad/"models"/model(land)).write_bytes(make(cad,land))
        if land in SPECIFIC:
            continue
        file=root/(land+".kicad_mod")
        file.write_text(library_text(file.read_text(),path))
        test=k.FootprintLoad(str(root),land)
        assert [m.m_Filename for m in test.Models()]==[path],land
    count=changed=0
    dry=set()
    for f in b.GetFootprints():
        if f.IsDNP():
            # No component on the unpopulated board sites. Preserve the
            # footprint, pads and reusable library model for future design.
            dry.add(f.GetReference())
            f.Models().clear()
            continue
        if not active(f):
            continue
        count+=1
        ref=f.GetReference()
        lib,land=f.GetFPIDAsString().split(':')
        land=EXCEPTION.get(ref,land)
        current=[m.m_Filename for m in f.Models()]
        if ref=="U803":
            target=[LOCAL+model(v) for v in SPECIFIC]
            if current!=target:
                f.Models().clear()
                for path in target:
                    item=k.FP_3DMODEL()
                    item.m_Filename=path
                    f.Models().push_back(item)
                changed+=1
        elif lib=="RevB" and land in PATTERNS:
            target=LOCAL+model(land)
            # Preserve any application-specific envelope already bound to
            # an unchanged component on a shared footprint.
            if (ref in REPLACE or not current or
                    any(m.startswith("${KICAD") for m in current)):
                if current!=[target]:
                    item=k.FP_3DMODEL()
                    item.m_Filename=target
                    f.Models().clear()
                    f.Models().push_back(item)
                    changed+=1
        paths=[m.m_Filename for m in f.Models() if m.m_Show]
        assert paths and all(v.startswith(LOCAL) for v in paths), (ref,paths)
        assert all((cad/"models"/Path(v).name).is_file() for v in paths), (ref,paths)
    # Enforce the RTE layout and complete removal of the old oscillator.
    revised=set("C534 C535 C536 C537 C502 C501 C533 R531 R532 U1404 C1414 C1415 R810 R829 R830 R831 R159 R166 R167 R1404 C411 C410 R416 U406 C408 R415 R201 R203 R184 U151 C153 C154 C170 C179 R155 R157 R174 R175 R183 C177 C178 U1402 R1405 R1406 C1410 U202 C210 C211 C212 U1403 C1413 R826 R827 C816 R828 Q1401 Q1402 C1411 C1412 R1407 R1408 R1409".split())
    removed=set("C505 C506 U156 R178 R179 R180 R181 R182 C176".split())
    all_refs={f.GetReference() for f in b.GetFootprints()}
    fitted={f.GetReference() for f in b.GetFootprints() if active(f)}
    assert removed.isdisjoint(all_refs) and revised<=fitted,(removed&all_refs,revised-fitted)
    assert b.FindFootprintByReference("U151").GetFPIDAsString()=="RevB:E920_RTE0016F"
    for ref in ("R155","R157","R174","R175"):
        f=b.FindFootprintByReference(ref)
        assert f.GetFPIDAsString()=="RevB:R_0805_2012Metric",ref
        assert [item.m_Filename for item in f.Models()]==[LOCAL+model("R_0805_2012Metric")]
    assert count==451 and dry==set("C203 R306 R1006 D1203 R1217".split()),(count,dry)
    print("Local placement review models",count,"changed",changed,"new shapes",len(LIMITS))

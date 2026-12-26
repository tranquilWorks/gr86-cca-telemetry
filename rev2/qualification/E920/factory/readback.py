"""Run the two pinned KiCad exports, parse plots in scratch, and retain inspection evidence only."""
from collections import Counter
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from ledger import E, F, read, save, validate, ET


def via_history(rows):
    """Preserve every original decision even if a coordinate has left the screen."""
    source=E.with_name("E919")/"checks/via-requests-HOLD.csv"
    assert hashlib.sha256(source.read_bytes()).hexdigest()=="b0f4c5cd99b2ef1de14c287133f43aae5b394e116af8a0a5e681c283916dbc6b"
    baseline=read(source)
    old={(float(r["x"]),float(r["y"]),r["side"].lower()):(r["net"],float(r["drill"]),float(r["od"]),r["action"])
         for r in baseline}
    assert len(old)==len(baseline)==79 and len({p[:2] for p in old})==78
    current={(r["x_mm"],r["y_mm"],s):(r["net"],r["drill_mm"],r["land_mm"],r[s])
             for r in rows for s in ("top","bottom") if r[s]}
    assert len(current)==sum(bool(r[s])for r in rows for s in ("top","bottom"))
    result=[]
    for pos in sorted(old.keys()|current.keys()):
        a=old.get(pos,("","","",""))
        b=current.get(pos,("","","",""))
        change=("entered screen" if pos not in old else "left screen" if pos not in current else
                "changed barrel" if a[:3]!=b[:3] else "changed action" if a!=b else "same action")
        result.append(dict(x_mm=pos[0],y_mm=pos[1],side=pos[2],previous_net=a[0],previous_drill_mm=a[1],
                          previous_land_mm=a[2],previous_action=a[3],net=b[0],drill_mm=b[1],land_mm=b[2],
                          action=b[3],comparison=change,status="HOLD"))
    save("via-delta-HOLD.csv",result)
    print("PASS 79 historical face requests on 78 drills against",len(current),"requests on",len(rows),
          "drills",dict(Counter(r["comparison"]for r in result)))


def exposed_faces(r):
    # The older .050 mm screen is retained in top/bottom. Apply the
    # E913 ordinary-stitch rule to *all* as-yet uncapped holes.
    return " ".join(side for side in ("top","bottom")
                    if r[side] and r[side+"_gap_mm"]<.090)


def print_actions(rows,films):
    """Preserve nominal face dispositions and resolve adverse print overlap."""
    active={(r["x_mm"],r["y_mm"],r["drill_mm"]):r for r in rows}
    assert len(rows)==len(active)==68
    for r in rows:
        r.update(wide_print_risk="",recommended_process=r["process"])
    for ref,cut in films.items():
        for triplet in cut["wide_drill_xy_d_mm"].split():
            row=active[tuple(map(float,triplet.split("/")))]
            assert not row["wide_print_risk"] and row["process"]=="confirm tent or cap"
            face=cut["face"]
            assert row[dict(F="top",B="bottom")[face]]=="confirm tent or cap"
            row.update(wide_print_risk=face+"."+ref,recommended_process="fill and cap")
    assert Counter(r["recommended_process"] for r in rows)=={
        "fill and cap":54,"confirm tent or cap":14}
    print('PASS seven extra print controls. Interim 54 cap requests and 14 tent-or-cap confirmations.')
    for nm,expected in ((89999,"top"),(90000,""),(90001,"")):
        trial=dict(top=True,bottom=False,top_gap_mm=nm/1e6)
        assert exposed_faces(trial)==expected
        assert exposed_faces(dict(trial,bottom=True,bottom_gap_mm=.080))==(
            expected+" bottom").strip()
    upgraded={}
    left=[]
    for r in rows:
        r["mask_90_extra"]=""
        if r["recommended_process"]=="fill and cap":
            continue
        extra=exposed_faces(r)
        if extra:
            upgraded[r["x_mm"],r["y_mm"]]=(r["net"],extra,r["top_gap_mm"])
            r.update(mask_90_extra=extra,recommended_process="fill and cap")
        else:
            left.extend(r[side+"_gap_mm"] for side in ("top","bottom") if r[side])
    assert upgraded=={(28.7336,18.2095):("GND","top",.0836),
                      (78.73,64.64):("SD_3V3","top",.08)}
    assert min(left)==.095
    assert Counter(r["recommended_process"] for r in rows)=={
        "fill and cap":56,"confirm tent or cap":12}
    print("PASS 90 um annulus clearance on remaining ordinary holes, six boundary controls.",
          "Two additional caps, 56 physical fills and 12 tent-or-cap confirmations.")


def validate_rte(k,board,parts,bores):
    # TI RTE0016F, eight coordinates on each axis including rotations.
    # Perimeter Cu gets 10 µm total growth for the 0.25 mm process rule.
    # Paste retains the 0.24 mm nominal. One independent 1.51 mm EP cut.
    assert parts["U151"]["Footprint"]=="RevB:E920_RTE0016F"
    lib=k.FootprintLoad(str(E/"cad/libraries/RevB.pretty"),"E920_RTE0016F")
    fitted=board.FindFootprintByReference("U151")
    assert fitted.IsFlipped() and not lib.IsFlipped()
    for item in (lib,fitted):
        face=-1 if item.IsFlipped() else 1
        paste,cu,mask=(k.B_Paste,k.B_Cu,k.B_Mask) if face<0 else (k.F_Paste,k.F_Cu,k.F_Mask)
        coords={17:(0,0)}
        for i,v in enumerate((-750000,-250000,250000,750000)):
            coords.update({1+i:(-1400000,v),5+i:(v,1400000),9+i:(1400000,-v),13+i:(-v,-1400000)})
        found={}
        centers=[]
        for pad in item.Pads():
            pin=pad.GetNumber()
            p=pad.GetFPRelativePosition()
            at=p.x,p.y*face
            assert pad.GetShape()==k.PAD_SHAPE_ROUNDRECT and abs(pad.GetRoundRectCornerRadius()-50000)<1
            assert pad.GetOrientationDegrees()%180==0
            if pin:
                assert int(pin) not in found and set(pad.GetLayerSet().Seq())=={cu,mask}
                assert pad.GetLocalSolderMaskMargin()==25000
                found[int(pin)]=at
                w,d=250000,1650000
            else:
                assert list(pad.GetLayerSet().Seq())==[paste] and not any(tuple(pad.GetSolderPasteMargin(paste)))
                centers.append(at)
                w,d=240000,1510000
            size=(d,d) if at==(0,0) else (600000,w) if abs(at[0])>abs(at[1]) else (w,600000)
            assert tuple(pad.GetSize())==size
        assert found==coords and sorted(centers)==sorted(coords.values())
    xy=fitted.GetPosition()
    required={(x,y,200000,600000,"GND")for x in (-580000,580000)for y in (-580000,580000)}
    actual=[(x-xy.x,y-xy.y,d,w,n)for x,y,d,w,n in bores if max(abs(x-xy.x),abs(y-xy.y))<1000000]
    assert len(actual)==4 and set(actual)==required,actual
    print("PASS U151 library, rear pads, openings and 4 GND VIPPO drill sites. Cap quality pending.")


def native(root):
    import pcbnew as k
    assert k.GetBuildVersion().startswith("9.0.9")
    board=k.LoadBoard(str(root/"source"/"GR86_Rev1.kicad_pcb"))
    parts=json.loads((E/"parts.json").read_bytes())
    import rse
    import dse
    dse.native(k,board,parts,E/"cad/libraries/RevB.pretty")
    rse.native(k,board,parts,E/"cad/libraries/RevB.pretty")
    import spi0402
    spi0402.native(k,board,parts,E/"cad/libraries/RevB.pretty")
    import resistor_fit
    resistor_fit.native(k,board,parts,E/"cad/libraries/RevB.pretty")
    import gcm21
    gcm21.native(k,board,parts,E/"cad/libraries/RevB.pretty")
    # Check library and placed copies against separate TI window definitions.
    for ref,pin,size,dy,dx,h in (
            ("U152","11",(840000,2400000),(-640000,640000),(0,),1080000),
            ("U121","31",(1800000,4500000),(-1710000,-570000,570000,1710000),(-500000,500000),940000)):
        lib=k.FootprintLoad(str(E/"cad/libraries/RevB.pretty"),parts[ref]["Footprint"].split(":")[1])
        for item in (lib,board.FindFootprintByReference(ref)):
            paste=k.B_Paste if item.IsFlipped() else k.F_Paste
            ep=item.FindPadByNumber(pin)
            assert not ep.IsOnLayer(k.B_Paste) and not ep.IsOnLayer(k.F_Paste)
            assert (ep.GetSize().x,ep.GetSize().y)==size
            windows=[]
            for pad in item.Pads():
                if pad.GetNumber():
                    continue
                assert pad.GetLayerSet().Seq()==[paste] or list(pad.GetLayerSet().Seq())==[paste]
                assert pad.GetShape()==k.PAD_SHAPE_ROUNDRECT and pad.GetRoundRectRadiusRatio()==.0625
                assert (pad.GetSize().x,pad.GetSize().y)==(800000,h)
                p=pad.GetFPRelativePosition()
                windows.append((p.x,p.y))
            assert sorted(windows)==[(x,y)for x in dx for y in dy],(ref,windows)
    from gauges import pad_record,outline,FIXTURES
    padbores=[]
    bores=Counter()
    for f in board.GetFootprints():
        if f.GetReference() in FIXTURES:
            stock=parts[f.GetReference()]["Footprint"]
            library,name=stock.split(":")
            native=k.FootprintLoad(str(E/"cad/libraries"/(library+".pretty")),name)
            def features(item):
                return sorted(outline(pad_record(k,p),item.IsFlipped()) for p in item.Pads() if p.GetDrillSize().x)
            assert features(native)==features(f),("library/board hole mismatch",f.GetReference(),features(native),features(f))
        for pad in f.Pads():
            d=pad.GetDrillSize()
            if not d.x:
                continue
            padbores.append(pad_record(k,pad))
            m=pad.GetSize()
            kind={k.PAD_ATTRIB_PTH:"PTH",k.PAD_ATTRIB_NPTH:"NPTH"}[pad.GetAttribute()]
            bores[kind,d.x,d.y,m.x,m.y]+=1
    vias=[]
    for via in board.GetTracks():
        if isinstance(via,k.PCB_VIA):
            hole=via.GetDrillValue()
            diam=via.GetWidth(k.F_Cu)
            bores['via',hole,hole,diam,diam]+=1
            vias.append([via.GetPosition().x,via.GetPosition().y,hole,diam,via.GetNetname()])
    (root/"padbores.json").write_text(json.dumps(padbores))
    (root/"vias.json").write_text(json.dumps(vias))
    (root/"bores.json").write_text(json.dumps([(*k,n)for k,n in sorted(bores.items())]))
    data={}
    for f in board.GetFootprints():
        ref=f.GetReference()
        assert ref not in data
        part=parts.get(ref,{})
        assembly=part.get('Assembly','')
        placed=assembly.startswith('FACTORY_')
        require_dry=part.get('dnp') or assembly=='OWNER'
        if not placed and not require_dry:
            continue
        assert bool(f.IsDNP())==part['dnp'],ref
        assert bool(f.IsExcludedFromPosFiles())==bool(require_dry),ref
        assert not placed or not f.IsExcludedFromBOM(),ref
        if placed:
            assert f.GetFPIDAsString()==part['Footprint'] and f.GetValue()==part['Value']
            for field in ('Assembly','MPN','SupplierMPN','Manufacturer','LCSC','ProcurementRoute','ProcurementURL'):
                item=f.GetFieldByName(field)
                assert (item.GetText() if item else '')==part.get(field,''),(ref,field)
        def xy(item):
            pt=item.GetPosition()
            return [pt.x*1e-6,-pt.y*1e-6]
        off=[]
        stencil=[]
        for pad in f.Pads():
            for face,layer in (("F",k.F_Paste),("B",k.B_Paste)):
                if not pad.IsOnLayer(layer):
                    continue
                # Independent native geometry. KiCad approximates chamfered
                # Gerber regions at the project's polygon tolerance. Normal
                # aperture macros retain analytic corners. Use fine polygons
                # for those and include each pad's effective paste margins.
                margin=pad.GetSolderPasteMargin(layer)
                size=pad.GetSize()
                poly=k.SHAPE_POLY_SET()
                err=board.GetDesignSettings().m_MaxError if pad.GetShape()==k.PAD_SHAPE_CHAMFERED_RECT else 100
                assert err in (100,5000)
                try:
                    if margin.x or margin.y:
                        pad.SetSize(k.VECTOR2I(size.x+2*margin.x,size.y+2*margin.y))
                    pad.TransformShapeToPolygon(poly,layer,0,err,k.ERROR_INSIDE)
                finally:
                    if margin.x or margin.y:
                        pad.SetSize(size)
                assert poly.OutlineCount()==1 and poly.HoleCount(0)==0
                contour=poly.COutline(0)
                points=[(contour.CPoint(i).x,-contour.CPoint(i).y) for i in range(contour.PointCount())]
                stencil.append((face,pad.GetNumber(),pad.GetNetname(),points))

            if (require_dry and pad.GetAttribute()==k.PAD_ATTRIB_SMD) or (ref=='J1201' and pad.GetNumber()=='S1'):
                off.append(xy(pad))
        face={k.F_Cu:"F",k.B_Cu:"B"}[f.GetLayer()]
        pads=[[p.GetNumber(),p.GetNetname(),p.GetPosition().x,-p.GetPosition().y]
              for p in f.Pads() if p.GetNumber()]
        data[ref]=dict(xy=xy(f),rot=f.GetOrientationDegrees(),face=face,off=off,stencil=stencil,pads=pads)
    assert data.keys()=={r for r,p in parts.items() if p.get('Assembly','').startswith('FACTORY_')
                         or p.get('Assembly')=='OWNER' or p['dnp']}
    from land_process import capture
    capture(k,board,root)
    validate_rte(k,board,parts,json.loads((root/'vias.json').read_bytes()))
    (root/'native.json').write_text(json.dumps(data))


def positions(parts,contacts,rows):
    keyed={r["Ref"]:r for r in rows}
    assert len(keyed)==len(rows)
    expected={r for r,p in parts.items() if p.get("Assembly","").startswith("FACTORY_") and not p["dnp"]}
    assert keyed.keys()==expected,sorted(keyed.keys()^expected)
    for ref,row in keyed.items():
        p=parts[ref]
        template=contacts[ref]
        assert row["Side"]=={"F":"top","B":"bottom"}[template["face"]]
        assert row["Val"]==p["Value"] and row["Package"]==p["Footprint"].split(":")[-1]
        assert float(row["Rot"])%360==template["rot"]%360
        assert all(abs(float(row[col])-n)<0.00000051 for col,n in zip(("PosX","PosY"),template["xy"]))
    return keyed


def challenge(parts,refs,rows):
    def replace(ref,**v):
        return [dict(r,**v) if r['Ref']==ref else r for r in rows]
    for trial in (rows+rows[:1], rows+[dict(rows[0],Ref="U401")], rows+[dict(rows[0],Ref="R1006")],
                  [r for r in rows if r["Ref"]!="R301"],replace("C407",Side="top"),
                  replace("R131",Val="0.033R /1%"),replace("R128",Package="WSLP"),
                  replace("J1201",PosX="19.501"),replace("U803",Rot="90"),replace("R301",Ref="R301 ")):
        try: positions(parts,refs,trial)
        except AssertionError: continue
        raise AssertionError("accepted altered factory placement")
    print("PASS ten POS controls including the formerly missing R301 and extra DNP")


def compare(root):
    source=E/"cad"/"GR86_Rev1.kicad_pcb"
    digest=hashlib.sha256(source.read_bytes()).hexdigest()
    d=root/"source"
    d.mkdir()
    raw=d/source.name
    shutil.copyfile(source,raw)
    shutil.copyfile(source.with_suffix(".kicad_pro"),raw.with_suffix(".kicad_pro"))
    shutil.copytree(source.parent/"models",d/"models")
    from model_check import components,validate as check_assembly,check_boxes,verify_sources,challenge as challenge_assembly
    check_boxes(E/"cad")
    builds=[]
    dimensions=[]
    finished=root/"stencil"/source.name
    finished.parent.mkdir()
    parts=json.loads((E/"parts.json").read_bytes())
    groups=validate(parts,ET.parse(E/"checks/native.xml"))
    refs=root/"refs.csv"
    refs.write_text("Ref\n"+"".join(r+"\n" for r in sorted(r for v in groups.values() for r in v)))
    def run(*args):
        subprocess.run(args,check=True,stdout=subprocess.DEVNULL)
    py=os.environ["PY"]
    run(py,"-B",__file__,"native",root)
    run(py,"-B",F/"stencil.py",raw,refs,finished,root/"excluded.json")
    records=[]
    for var,version in [("K9","9.0.9"),("K10","10.0.6")]:
        cli=os.environ[var]
        assert subprocess.check_output([cli,"version"],text=True).strip()==version
        win=root/var
        win.mkdir()
        full=win/"review.step"
        run(cli,"pcb","export","step","--no-dnp","-o",full,raw)
        frames,dim=components(full)
        builds.append(frames)
        dimensions.append(dim)
        for label,pcb in [("raw",raw),("finished",finished)]:
            run(cli,"pcb","export","gerbers","--layers","F.Paste,B.Paste","--precision","6","-o",win/label,pcb)
        run(cli,"pcb","export","gerbers","--layers","F.Mask,B.Mask,F.Cu,B.Cu","--precision","6","-o",win/"mask",raw)
        run(cli,"pcb","export","drill","--format","excellon","--drill-origin","absolute",
            "--excellon-separate-th","--excellon-oval-format","route","-o",win/"drills",raw)
        for index,extra in enumerate(([],["--exclude-dnp"])):
            path=win/f"pos{index}.csv"
            run(cli,"pcb","export","pos","--format","csv","--side","both","--units","mm",*extra,"-o",path,raw)
            records.append(path.read_bytes())
    assert len(set(records))==1,"independent placement exports differ"
    contacts=json.loads((root/"native.json").read_bytes())
    assert [len(items)for items in builds]==[459,459],"missing component geometry or KiCad project"
    assert builds[0]==builds[1],"inconsistent KiCad assembly transforms"
    assert dimensions[0]==dimensions[1],"different component shapes"
    import gauges
    joints=gauges.pincheck(root,contacts)
    (root/"profiles.json").write_text(json.dumps(joints))
    verify_sources(E/"cad",dimensions[0])
    map_rows=check_assembly(E/"cad",parts,contacts,builds[0])
    (root/"assembly.json").write_text(json.dumps(dict(models=dimensions[0],parts=map_rows)))
    print("PASS independent K9/K10 STEP frames, 459 model placements, 451 sites and 1349 numbered pads")
    challenge_assembly(E/"cad",parts,contacts,builds[0])
    rows=read(root/"K9"/"pos0.csv")
    placement=positions(parts,contacts,rows)
    challenge(parts,contacts,rows)
    assert Counter(r["Side"] for r in rows)=={"top":187,"bottom":263}
    subprocess.run([os.environ["CAM"],"-B",F/"films.py",root],check=True)
    save("pad-process-HOLD.csv",json.loads((root/"pad-report.json").read_bytes()))
    films=json.loads((root/"films.json").read_bytes())
    body=json.loads((root/"body.json").read_bytes())
    save("landmarks-HOLD.csv",[dict(row,**body[row["ref"]])for row in map_rows])
    work=[]
    loc=[]
    for ref,entry in sorted(contacts.items()):
        p=parts[ref]
        role="DNP" if p["dnp"] else p["Assembly"]
        if ref in placement:
            line=placement[ref]
            loc.append(dict(ref=ref,mpn=p["MPN"],role=role,
                x_mm=line["PosX"],y_mm=line["PosY"],native_rotation_deg=line["Rot"],
                side=line["Side"],native_footprint=p["Footprint"],jlc_rotation_deg="",status="HOLD"))
        if ref in films:
            work.append(dict(ref=ref,role=role,**films[ref],status="HOLD"))
            assert role!="FACTORY_THT" and bool(films[ref]["finished"])==(role=="FACTORY_SMT")
    assert hashlib.sha256(source.read_bytes()).hexdigest()==digest
    assert len(loc)==450 and len(work)==446
    holes=[dict(type=kind,drill_x_mm=x/1e6,drill_y_mm=y/1e6,width_mm=w/1e6,height_mm=h/1e6,
        count=n,radial_artwork_mm=min(w-x,h-y)/2e6 if kind!="NPTH" else "",status="HOLD")
        for kind,x,y,w,h,n in json.loads((root/"bores.json").read_bytes())]
    assert sum(r["count"] for r in holes if r["type"]=="PTH")==52
    assert sum(r["count"] for r in holes if r["type"]=="NPTH")==21
    assert sum(r["count"] for r in holes if r["type"]=="PTH" and r["drill_x_mm"]!=r["drill_y_mm"])==4
    profiles=json.loads((root/"profiles-masked.json").read_bytes())
    assert all({k:row[k]for k in baseline}==baseline for baseline,row in zip(joints,profiles,strict=True))
    gauges.controls()
    margins=gauges.study(profiles)
    headers=gauges.setback(profiles,source.read_text())
    save("contact-pattern-HOLD.csv",profiles)
    save("contact-gauges-HOLD.csv",margins)
    save("header-setback-HOLD.csv",headers)
    via_rows=json.loads((root/"vias-report.json").read_bytes())
    via_history(via_rows)
    print_actions(via_rows,films)
    save("via-drills-HOLD.csv",via_rows)
    save("bores-HOLD.csv",holes)
    save("stencil-HOLD.csv",work)
    save("positions-HOLD.csv",loc)
    save("spi-HOLD.csv",json.loads((root/"spi.json").read_bytes()))
    print("PASS native positions, two versions, default and DNP filtering, 450 factory placements")
    print("PASS two plot versions, 1350 raw flashes, 1315 after 31 dry and 4 secondary exclusions")
    print("HOLD only, no production plot retained. PCB",digest)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Assertions required.")
    if len(sys.argv)==3 and sys.argv[1]=="native":
        native(Path(sys.argv[2]))
    elif sys.argv[1:] in ([],["--write"]):
        with tempfile.TemporaryDirectory(prefix="held-films-") as work:
            compare(Path(work))
    else:
        raise SystemExit("Only --write for deliberate evidence refresh.")

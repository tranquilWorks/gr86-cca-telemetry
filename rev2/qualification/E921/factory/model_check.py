"""Read component occurrences and reference frames from actual KiCad STEP exports.

The check is specific to KiCad's AP214 output. The comparison deliberately
retains multiple solids for a part and ignores generated entity numbers.
"""
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
import re

from model_patch import make,model,LOCAL,LIMITS,SPECIFIC,PATTERNS,EXCEPTION,REPLACE


def xyz(text):
    vec=tuple(float(v)for v in re.search(r",\(([^()]+)\)\)$",text)[1].split(","))
    assert len(vec)==3 and all(math.isfinite(v) for v in vec)
    return tuple(round(v,10)for v in vec)


def components(path):
    data=path.read_text()
    db=dict(re.findall(r"^#(\d+)\s*=\s*([^;]*);",data,re.M))
    def refs(idx):
        return re.findall(r"#(\d+)",db[idx])
    def records(kind):
        return ((i,s)for i,s in db.items()if s.startswith(kind+"("))
    def frame(i):
        assert db[i].startswith("AXIS2_PLACEMENT_3D(")
        p,z,x=refs(i)
        return tuple(xyz(db[j]) for j in (p,z,x))

    # Recover true boundary vertices, excluding helper points on axes,
    # lines and planes. Validate the actual imported solids, separately
    # from the placement frame and independent of generated entity IDs.
    by_name={Path(model(land)).stem:limits for land,limits in LIMITS.items()}
    boxes={}
    local={}
    for i,_ in records("SHAPE_DEFINITION_REPRESENTATION"):
        definition,shape=refs(i)
        if not db[shape].startswith("ADVANCED_BREP_SHAPE_REPRESENTATION("):
            continue
        root,=refs(definition)
        ident=db[refs(refs(root)[0])[0]]
        assert ident.startswith("PRODUCT(")
        name=ident.split("'")[1]
        if name.endswith("_PCB"):
            continue
        base,=[j for j in refs(shape) if db[j].startswith("MANIFOLD_SOLID_BREP(")]
        visit={base}
        seen=set()
        points=set()
        counters=Counter()
        while visit:
            idx=visit.pop()
            if idx in seen:
                continue
            seen.add(idx)
            kind=db[idx].split("(")[0]
            counters[kind]+=1
            if kind=="VERTEX_POINT":
                point,=refs(idx)
                assert db[point].startswith("CARTESIAN_POINT(")
                points.add(xyz(db[point]))
            else:
                visit.update(set(refs(idx))-seen)
        assert root not in local and points
        local[root]=bounds(points)
        if name not in by_name:
            continue
        assert name not in boxes
        assert (counters["CLOSED_SHELL"],counters["ADVANCED_FACE"],counters["EDGE_CURVE"],
                counters["VERTEX_POINT"])==(1,6,12,8)
        box_bounds(name,by_name[name],points)
        boxes[name]=points
    # The old generic capacitor review body is retained for comparison.
    unused={"REVIEW_E920_C_0603_1608Metric"}
    assert boxes.keys()==by_name.keys()-unused,(by_name.keys()-boxes.keys(),unused)
    assert len(boxes)==36
    used={}
    for i,_ in records("CONTEXT_DEPENDENT_SHAPE_REPRESENTATION"):
        link,definition=refs(i)
        use,=refs(definition)
        assert use not in used
        tx=re.search(r'REPRESENTATION_RELATIONSHIP_WITH_TRANSFORMATION\(#(\d+)\)',db[link])[1]
        assert db[tx].startswith("ITEM_DEFINED_TRANSFORMATION(")
        src,dest=refs(tx)
        assert frame(src)==((0,0,0),(0,0,1),(1,0,0))
        used[use]=frame(dest)
    aliases={}
    for i,s in records("NEXT_ASSEMBLY_USAGE_OCCURRENCE"):
        if s.split("'")[3].startswith("=>"):
            parent,child=refs(i)
            assert parent not in aliases
            aliases[parent]=child
    names={}
    dimensions={}
    for i,s in records("NEXT_ASSEMBLY_USAGE_OCCURRENCE"):
        label=s.split("'")[3]
        if label.startswith("=>"):
            assert used[i]==((0,0,0),(0,0,1),(1,0,0)),"part subassembly is not in local coordinates"
            continue
        parent,child=refs(i)
        product=db[refs(refs(child)[0])[0]]
        assert product.startswith("PRODUCT(")
        part=product.split("'")[1]
        k=(label,part)
        assert k not in names,k
        names[k]=used[i]
        key=aliases.get(child,child)
        assert key in local,(k,child,key)
        bound=local[key]
        assert dimensions.setdefault(part,bound)==bound
    assert len(used)==sum(1 for _ in records("NEXT_ASSEMBLY_USAGE_OCCURRENCE"))
    return names,dimensions


def bounds(points):
    return tuple((round(min(seq),7),round(max(seq),7)) for seq in zip(*points))


def verify_sources(cad,extents):
    for part,want in extents.items():
        data=(cad/"models"/(part+".step")).read_text()
        db=dict(re.findall(r"^#(\d+)\s*=\s*([^;]*);",data,re.M))
        indices=re.findall(r"VERTEX_POINT\([^#]*#(\d+)",data)
        corners={xyz(db[i]) for i in indices}
        assert len(corners)>=8 and bounds(corners)==want,(part,bounds(corners),want)
    assert len(extents)>145


def box_bounds(name,size,actual):
    length,width,height,dx=size
    expected={(round(dx+s*length/2,10),round(t*width/2,10),z)
              for s in (-1,1) for t in (-1,1) for z in (0,height)}
    assert actual==expected,(name,expected-actual,actual-expected)


def check_frame(got,contact):
    # Pinned exporters position the seated model planes 1.68 mm apart.
    # This is the export transform, not a finished board thickness claim.
    x,y=contact["xy"]
    z,sign=(1.56,1) if contact["face"]=="F" else (-.12,-1)
    angle=math.radians(contact["rot"])
    want=((x,y,z),(0,0,sign),(math.cos(angle),math.sin(angle),0))
    assert len(got)==3 and all(len(a)==3 and math.dist(a,b)<=2e-8 for a,b in zip(got,want)),(got,want)


def project(pads,contact,frame):
    # The board file already mirrors local pad Y for the rear face.
    # Project using the STEP X axis, keeping one common top-view datum.
    (x,y,_),normal,(c,s,_)=frame
    calculated=[]
    for pin,net,u,v in pads:
        calculated.append([pin,net,round((x+u*c+v*s)*1e6),round((y+u*s-v*c)*1e6)])
    assert sorted(calculated)==sorted(contact["pads"]),("terminal projection",calculated,contact["pads"])


def local_pads(raw):
    result=[]
    for pad in raw.split("\n\t\t(pad ")[1:]:
        pin=re.match(r'^"([^"]*)"',pad)[1]
        if not pin:
            continue
        net=re.search(r'\(net \d+ "([^"]+)"\)',pad)
        point=re.search(r'\(at ([^)]*)\)',pad)
        result.append((pin,net[1] if net else "",*map(float,point[1].split()[:2])))
    return result


def alias_check(ref,land,files):
    if ref in ("R203","R1407"):
        assert land=={"R203":"E921_PTFR_0603","R1407":"E921_CRCW_0603"}[ref]
        assert files==[LOCAL+model("R_0603_1608Metric")]
        return
    land=EXCEPTION.get(ref,land)
    if ref in ("C534","C535","C536","C537","C902"):
        assert land=="E912_MURATA_GCM18_1U" and files==[LOCAL+"ENVELOPE_E912_MURATA_GCM18_1U.step"]
    if ref in ("R511","R521"):
        assert land=="E920_RU73X_2A" and files==[LOCAL+model(land)]
    if ref=="U803":
        assert files==[LOCAL+model(v)for v in SPECIFIC]
    elif any("REVIEW_E920" in f for f in files):
        assert land in PATTERNS and files==[LOCAL+model(land)],(ref,land,files)
    if ref in REPLACE:
        assert files==[LOCAL+model(land)]


def check_boxes(cad):
    for land in LIMITS:
        item=cad/"models"/model(land)
        assert item.read_bytes()==make(cad,land),("stale model",land)
        if land in SPECIFIC:
            continue
        pattern=cad/"libraries/RevB.pretty"/(land+".kicad_mod")
        assert re.findall(r'\(model\s+"([^"]+)"',pattern.read_text())==[LOCAL+item.name],("wrong library model",land)
    assert len(LIMITS)==37 and len(PATTERNS)==35 and "E920_ERA3V_0603" not in PATTERNS


def validate(cad,parts,contacts,assembly):
    board=(cad/"GR86_Rev1.kicad_pcb").read_text()
    active={r for r,p in parts.items() if not p["dnp"] and p.get("Assembly")in ("FACTORY_SMT","FACTORY_THT","OWNER")}
    assert len(assembly)==459 and len(active)==451 and {r for r,name in assembly}==active
    rows=[]
    summary=Counter()
    changed=set()
    for fp in board.split('\n\t(footprint "')[1:]:
        ref=re.search(r'\(property "Reference" "([^"]+)"',fp)[1]
        files=re.findall(r'\(model\s+"([^"]+)"',fp)
        if ref not in active:
            assert not files,ref
            continue
        alias_check(ref,parts[ref]["Footprint"].split(":")[-1],files)
        if any("REVIEW_E920" in f for f in files):
            changed.add(ref)
        contact=contacts[ref]
        versions=[]
        names=[]
        assert files,ref
        for path in sorted(files):
            assert path==LOCAL+Path(path).name and path.endswith(".step"),(ref,path)
            key=(ref,Path(path).stem)
            assert key in assembly,key
            frame=assembly[key]
            check_frame(frame,contact)
            versions.append(sha256((cad/"models"/Path(path).name).read_bytes()).hexdigest())
            names.append(Path(path).name)
        assert len(names)==len(set(names))
        pads=local_pads(fp)
        project(pads,contact,frame)
        primary="A1" if ref=="J1201" else "1"
        anchor,=[p for p in contact["pads"] if p[0]==primary]
        x,y=frame[0][:2]
        if ref=="J401":
            assert (x,y)==(65.775,-8.8)
            assert {(n,u,v)for n,net,u,v in pads}=={("1",-1.525,0),("2",0,1.475),("2",0,-1.475)}
            assert anchor[2:]==[64250000,-8800000]
        group=parts[ref]["Assembly"]
        summary[group]+=len(pads)
        rows.append(dict(ref=ref,role=group,face=contact["face"],origin_x_mm=x,origin_y_mm=y,
            angle_deg=contact["rot"],step_plane_mm=frame[0][2],step_normal_z=frame[1][2],
            axis_x=frame[2][0],axis_y=frame[2][1],reference_pad=primary,pad_net=anchor[1],
            pad_x_mm=anchor[2]/1e6,pad_y_mm=anchor[3]/1e6,numbered_pads=len(pads),
            terminal_sha256=sha256(json.dumps(sorted(contact["pads"])).encode()).hexdigest(),
            review_models=" ".join(names),model_sha256=" ".join(versions),status="HOLD"))
    assert len(changed)==175 and {"R511","R521","R531","R532","C501","C502","C533","C1415","C1414","R829","R830","R831","R166","R167","R159","R827","R1404","U406","R416","R415","C408","C411","C410","R201","U805","U202","U1403","R1104","C210","C211","C212","R203","R204","R1405","R1406","R1408","R1409","R828","C816","C1409","U807","U808","C813","C814","U809","C815","R808","R818","R509","U806","R822","C812","R809","R811","C802","C805","C811","R185","R819","R820","R810","R1007","R1008","R1009","R1010","C810","R133","R134","R135","C132","C134","C135","R812","R813","R814","R815","R816","R817","C1410","R1405","R1406","U151","R155","R157","R174","R175","R183","C153","C154","C170","C177","C178","C179"}<=changed
    assert len(rows)==451 and sum(len(r["review_models"].split())for r in rows)==459
    assert summary["OWNER"]==20 and sum(summary.values())==1349,summary
    return sorted(rows,key=lambda r:r["ref"])

def challenge(cad,parts,contacts,assembly):
    """Challenge exports and source independently in memory or isolated scratch."""
    import tempfile
    import shutil
    counter=0
    def reject(test,*args):
        nonlocal counter
        try:
            test(*args)
        except AssertionError:
            counter+=1
            return
        raise AssertionError(("accepted adverse model case",test.__name__))
    for ref in ("U401","U802","U803","J401"):
        trimmed=dict(assembly)
        key=next(k for k in assembly if k[0]==ref)
        del trimmed[key]
        if ref=="U802":
            trimmed[("U802","REVIEW_E920_SOT_23")]=assembly[key]
        if ref=="J401":
            trimmed[("C203",key[1])]=assembly[key]
        reject(validate,cad,parts,contacts,trimmed)
    for ref in ("J401","C407","U803"):
        pos,normal,axis=next(v for k,v in assembly.items() if k[0]==ref)
        contact=contacts[ref]
        dx=-.475 if ref=="J401" else .000001
        bad=((pos[0]+dx,*pos[1:]),normal,axis)
        reject(check_frame,bad,contact)
        reject(check_frame,(pos,normal,(-axis[1],axis[0],0)),contact)
        reject(check_frame,(pos,(0,0,-normal[2]),axis),contact)
        reject(check_frame,((*pos[:2],pos[2]+.01),normal,axis),contact)
    contact=contacts["J401"]
    frame=next(v for k,v in assembly.items() if k[0]=="J401")
    net,=set(p[1]for p in contact["pads"]if p[0]=="1")
    truth=[("1",net,-1.525,0),("2","GND",0,1.475),("2","GND",0,-1.475)]
    project(truth,contact,frame)
    reject(project,[("1",net,-1.525001,0),*truth[1:]],contact,frame)
    reject(project,[("1","GND",-1.525,0),*truth[1:]],contact,frame)
    reject(project,truth[:-1],contact,frame)
    reject(alias_check,"U802","E920_PW0014A",[LOCAL+model("SOT-23")])
    reject(alias_check,"U803","TPS3808_DBV0006A",[LOCAL+model("U803_case")])
    size=LIMITS["TO-252-2"]
    x,y,z,_=size
    centered={(s*x/2,t*y/2,h)for h in (0,z) for s in (-1,1)for t in (-1,1)}
    reject(box_bounds,"TO-252-2",size,centered)
    with tempfile.TemporaryDirectory() as tmp:
        local=Path(tmp)
        for name in ("models","libraries/RevB.pretty"):
            shutil.copytree(cad/name,local/name)
        check_boxes(local)
        item=local/"models"/model("E920_PW0014A")
        data=item.read_bytes()
        item.write_bytes(data.replace(b"3.30000",b"3.30001"))
        reject(check_boxes,local)
        item.write_bytes(data)
        lib=local/"libraries/RevB.pretty/E920_PW0014A.kicad_mod"
        lib.write_text(lib.read_text().replace(model("E920_PW0014A"),model("SOT-23")))
        reject(check_boxes,local)
    assert counter==24,counter
    print("PASS 24 STEP, terminal and local source controls including stale J401, missing U401 and shifted TO-252")

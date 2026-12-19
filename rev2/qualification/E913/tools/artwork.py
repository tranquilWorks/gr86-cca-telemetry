"""Gate the two TDK sheet inputs on real plot, layout and model identity.

Compare E912 with E913, including every physical layer. Run with the CAM
interpreter, after fresh native, CAM, crossplot and land checks.
"""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import json
import shutil
import sys

import shapely as sh
from gerbonara import GerberFile

from results import HOME, read, output, require, sha, table
sys.path.insert(0, str(HOME.parents[1]/"reviews/ASC-R2D-B3-E6-engineering/tools"))
from cam_geometry import object_shape
from drill_artwork import read_excellon

OLD = HOME.parent/"E912"
if sha(OLD/"SHA256SUMS") != "d72925f276d4fd4921d6e6eec7c6e022987225f25f851da01fa760a9e0eb970f":
    raise ValueError("Control identity")
BOMS = ("assembly/BOM.csv", "assembly/fallback/BOM.csv")
REUSE = {
    "TDK-sheet.csv": "e55c1f775d9143d28a0fc811e05f7c9bf4f49cea061378c87a551f0aa9c77582",
    "TDK-loops.csv": "c51572570f6ce7ab98bdd70662d4a2a6a23506cf973a1017f13cee55ab1d53ee",
}
ELECTRICAL = ("gtl","g1","g2","g3","g4","gbl","gts","gbs","gtp","gbp","gm1")
# X, -Y in mm. Windows include reliefs around the features.
WINDOWS = {"D501": sh.box(67.8,-80.6,74.6,-74.95), "C532": sh.box(17,-26.9,21.35,-23.95)}
BOTH = sh.union_all(list(WINDOWS.values()))
TDK = sh.box(41,-43,70,-20)


def plot(base,ext):
    with ZipFile(base/"checks/plots-HOLD.zip") as z:
        name, = [k for k in z.namelist() if k.endswith("."+ext)]
        return GerberFile.from_string(z.read(name).decode()).objects


def combine(objects):
    shapes = []
    for t in objects:
        require(t.polarity_dark, "unexpected clear polarity in copper, paste, outline or mask")
        shapes.append(object_shape(t))
    return sh.union_all(shapes)


def for_pad(objects,ref,pin):
    pads = [o for o in objects if isinstance(o.attrs,dict) and
            tuple(o.attrs.get(".P",())[:2])==(ref,str(pin))]
    require(len(pads)==1, (ref,pin,len(pads)))
    return object_shape(pads[0])


def drill(base):
    items = Counter()
    with TemporaryDirectory() as tmp, ZipFile(base/"checks/plots-HOLD.zip") as z:
        for kind in ("PTH","NPTH"):
            name, = [n for n in z.namelist() if n.endswith("-"+kind+".drl")]
            dest=Path(tmp)/Path(name).name
            dest.write_bytes(z.read(name))
            items.update((kind,*hole.coordinates()) for hole in read_excellon(dest,kind,6))
    return items


def compare():
    rows=[]
    for ext in ELECTRICAL:
        a,b = (combine(plot(folder,ext)) for folder in (OLD,HOME))
        changes=sh.symmetric_difference(a,b,grid_size=.000001)
        outside=changes.difference(BOTH)
        local=changes.intersection(TDK)
        row=dict(layer=ext,before_mm2=a.area,after_mm2=b.area,
                 **{k+"_xor_mm2":changes.intersection(v).area for k,v in WINDOWS.items()},
                 elsewhere_mm2=outside.area,tdk_window_mm2=local.area)
        rows.append(row)
        print(ext,tuple(round(q,8) for q in list(row.values())[3:]),flush=True)
        require(outside.area<1e-10 and local.area==0,("copper/film change outside scope",ext,outside.bounds))
    table("checks/film-delta.csv",rows)
    before,after=drill(OLD),drill(HOME)
    added=list((after-before).elements())
    require(not before-after and added==[("PTH",.30,69.69,-77.75,69.69,-77.75)],added)
    return added


def gate(work):
    added=compare()
    frozen=dict(line.split("  ",1)[::-1] for line in (OLD/"SHA256SUMS").read_text().splitlines())
    pinfile="checks/pins.json"
    require(sha(HOME/pinfile)==sha(OLD/pinfile)==frozen[pinfile],"pin connectivity")
    require(sha(HOME/"cad/GR86_Rev1.kicad_pcb")==sha(work/"cad/GR86_Rev1.kicad_pcb"),"board")
    old,new=[json.loads((d/"parts.json").read_text()) for d in (OLD,HOME)]
    require(old.keys()==new.keys() and len(old)==414,"population")
    allowed={"LCSC","ProcurementRoute","ProcurementURL","Qualification"}
    for ref,a in old.items():
        b=new[ref]
        require(a.keys()==b.keys() and all(a[k]==b[k] for k in a.keys()-allowed),ref)
    for key in allowed-{"Qualification"}:
        require({r for r in old if old[r].get(key)!=new[r].get(key)} ==
                {"R128","R151","R153","L121","R511","R521"},key)
    prior,current = (read(folder/"checks/pin-map.csv") for folder in (OLD,HOME))
    require(len(prior)==len(current)==1165,"pad count")
    require([p for p in prior if p["ref"] not in WINDOWS]==
            [p for p in current if p["ref"] not in WINDOWS],"other pad changes")
    model={}
    for item in ("split_pair.py","isolation.py","kernel.hpp","critical.csv","remote_caps.py","heat121.py"):
        name="tools/"+item
        require(frozen[name]==sha(HOME/name)==sha(OLD/name),item)
        model[item]=sha(HOME/name)
    oldpy=(OLD/"tools/power.py").read_text().splitlines()
    require(oldpy[1:]==(HOME/"tools/power.py").read_text().splitlines()[1:],"power model")
    for item in ("sheet.py","sheet.cpp"):
        model[item]=sha(OLD/"tools"/item)
        require(model[item]==frozen["tools/"+item],item)
    # Validate both TDK flashes and the opposing ground annulus on plotted copper.
    front=plot(HOME,"gtl")
    for ref in ("C127","C128"):
        require((new[ref]["MPN"],new[ref]["LCSC"])==("CGA6M1X7S1A336M200AC","C3833292"),ref)
        p,q=[for_pad(front,ref,i) for i in (1,2)]
        require(abs(p.distance(q)-2.08)<1e-6 and
                all(abs(a.bounds[2]-a.bounds[0]-1.08)<1e-6 and
                    abs(a.bounds[3]-a.bounds[1]-2.30)<1e-6 for a in (p,q)),ref)
    x,y=60.475,-38.
    via,=[o for o in front if abs(getattr(o,"x",0)-x)<1e-8 and abs(getattr(o,"y",0)-y)<1e-8 and
          isinstance(o.attrs,dict) and o.attrs.get(".N",[""])[0]=="GND"]
    gap=object_shape(via).distance(for_pad(front,"C128",1))
    require(abs(gap-.245)<1.e-6,gap)
    for f,digest in REUSE.items():
        name="checks/power/"+f
        require(sha(OLD/name)==frozen[name]==digest,f)
        shutil.copyfile(OLD/name, HOME/name)
    output("checks/power/reuse.json",dict(source="E912 / 918be7e",pins_sha256=sha(HOME/pinfile),
            sheet_window_gerber_mm=TDK.bounds,plot_delta="checks/film-delta.csv",added_drill_mm=added,
            layers=list(ELECTRICAL),component_and_net_changes=0,unmodified_model_sha256=model,
            upstream_files_sha256={str(d.name):sha(d/"checks/plots-HOLD.zip") for d in (OLD,HOME)},
            via_C128_1_mm=round(gap,6),copied_input_sha256=REUSE,
            scope="Unchanged forward path, F.Cu ground and In1.Cu sheet electrodes and holes only. No prior pass is carried forward."))
    print("PASS unchanged TDK current paths and model inputs. C128 to opposite net via",gap)


if __name__=="__main__":
    gate(Path(sys.argv[1]).resolve())

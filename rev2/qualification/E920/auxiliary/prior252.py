"""Check the two earlier copper issues against the fitted solver inputs.

The 253 revision changed two component labels. The 254 revision also
changed a sensor trace and reserialized eight zone fills. Check the exact
archived 253 geometry and prior labels separately from the fresh 254 mesh.
Compare all eleven serialized model sets before reusing a numerical result.
"""
import json
import lzma
import csv
from hashlib import sha256
from pathlib import Path
from report import HERE,require,table
from run_cross import bind
from routed import binding,results

ARCHIVE=HERE/"controls/plate252"
PREVIOUS={
    "qualification/E920/cad/GR86_Rev1.kicad_pcb":(
        "24673f95b0b98f32ea09655bf8f0660b30c071b845c100ec6d369e526682dbed",
        "c3f7d199979ef19aebb3fc63fb3df26857e062e754f556e597e228132019936f"),
    "qualification/E920/auxiliary/board_readback.py":(
        "c0aa5163cff88168f57eb28fa91a619059be50f3fcf879e920d0b59356959fbc",
        "7edc51aeff93d8115bf1661995f2c8e97ff56e3866f1a7b8e5f0409f0a85d138"),
}
STAGES={
    "stage-step":("forced-",6),
    "stage-launch":("ramp-",2),
    "stage-tracking":("tracking-native-",1),
    "stage-extended":("extended-",6),
    "stage-tracking-extended":("tracking-extended-",1),
}
PRIOR="ce18df7e2e61d75dee009760c7824f3087c4b41ea453e6f9dae9cd4378c268e3"
SOURCES={
    "run_cross.py":"3b8c85645fb848781fa484bafa983a93a3a7c3874a3fdc6fac3fddb6a8e48a73",
    "run_recross.py":"d9e7c87ee75a3029b8d6244066dde2520b321070cfb41d8553336d212842fe90",
    "inrush.py":"4cb53bda92b9f6aef5aeb4d68cf4fba88e9a9944a881874fce15468d0a8a8958",
    "solver_inputs.py":"059c472896742b81692be8b0a56effb19134b6aa1637218f02ead7b695111db8",
}


MIDDLE=HERE/"controls/plate253"
PATCH={
    "qualification/E920/cad/GR86_Rev1.kicad_pcb":(
        "c3f7d199979ef19aebb3fc63fb3df26857e062e754f556e597e228132019936f",
        "2ab5be5a64c80f0f2a74e048dee976b81f4850d0efa3d2e983ef08b0670d77a7"),
    "qualification/E920/auxiliary/board_readback.py":(
        "7edc51aeff93d8115bf1661995f2c8e97ff56e3866f1a7b8e5f0409f0a85d138",
        "0cc5ae0f32e178a44301bc591c400a51f6f7ca5ecef707399fbfd8e4836fff84"),
}
MIDDLE_BIND="cae7c54d2524380c11b07dbde532f485c7cf85651361bd10c0f71bc01c11e9df"


def geometry():
    compressed=HERE.parent/"design/controls/253.json.xz"
    payload=compressed.read_bytes()
    require(sha256(payload).hexdigest()=="40f55f8fe2083d6130e8363b54842eeae63320ebcc858d33e43ede44bdbc3274",
            "253 geometry archive")
    data=lzma.decompress(payload)
    require(sha256(data).hexdigest()=="9eda69e12bbff267def9ca0df771fc9decd6083e93cc18e71e4b7463badb1e83",
            "wrong 253 geometry")
    board=json.loads(data)
    # Direct native readback verifies the same digest with both new
    # SENSOR_REG segments removed. The full matrices use the new fills.
    for index in (0,4,62,72,74,86,90,92):
        del board["z"][index]["fill"]
    require(sha256(json.dumps(board).encode()).hexdigest()==
            "d748611ebcd981229027667c5c2ab2419dd76168a6dd33c65f66dc2c897a8d06",
            "unexpected change outside SENSOR_REG and eight fill lists")
    board=json.loads(data)
    for ref,new,old in (("R1401","4.99k /0.01% 2ppm","4.99k /0.01% 5ppm"),
                        ("R1404","14R /0.1% 25ppm","13.3R /0.1% 25ppm")):
        require(board["fp"][ref]["value"]==new,("unexpected replacement",ref))
        board["fp"][ref]["value"]=old
    require(sha256(json.dumps(board).encode()).hexdigest()==
            "8afce8f3ab65558a26951304eef8d78b2f98007ab1285941f3277c44c0d0b3f7",
            "252 numerical geometry changed")


def sensor_contact():
    # A reduced port matrix alone cannot detect a floating feedback land.
    # Keep independent terminal coverage and the narrower-line failures
    # for the previous board in the same verification as the matrix reuse.
    path=HERE.parent/"checks/etch-HOLD.csv"
    require(sha256(path.read_bytes()).hexdigest()==
            "f5c17dcbcbb7eea64e101d2667f8f28d77727e7a096a6e124a6e1b0641c3d138",
            "sensor contact witness")
    with path.open() as stream:
        rows=[r for r in csv.DictReader(stream) if r["net"]=="SENSOR_REG"]
    tests=("as_drawn","common_edge","foil90","foil80","extra75")
    for r,(issue,test) in zip(rows,((i,t) for i in ("253","254") for t in tests),strict=True):
        failed=issue=="253" and test in tests[2:]
        require(r["issue"]==issue and r["test"]==test and
                (r["pads"],r["tracks"],r["vias"])==("16","102" if issue=="253" else "104","4")
                and r["groups"]==("2" if failed else "1") and r["orphans"]=="0"
                and r["isolated_pin"]==("R1401.1" if failed else ""),
                ("feedback branch connectivity",issue,test))
        if test!="common_edge":
            area=float(r["R1401_overlap_mm2"])
            require(area==0. if failed else area>0.,("feedback land",issue,test,area))


def original(rows,changes=PREVIOUS):
    prior=[]
    seen=set()
    for row in rows:
        item=row["item"]
        if item in changes:
            old,new=changes[item]
            require(item not in seen and row["kind"]=="input" and row["sha256"]==new,
                    ("invalid board source",item))
            seen.add(item)
            row=row|dict(sha256=old)
        prior.append(row)
    require(seen==changes.keys(),"missing geometry or reader")
    return prior


def archived(name,archive=ARCHIVE):
    with (archive/(name+"-HOLD.csv")).open() as stream:
        return list(csv.DictReader(stream))


def audit_files(folder,digest):
    files=sorted(folder.iterdir())
    require(all(p.is_file() and not p.is_symlink() for p in files),"old plate receipts")
    aggregate=sha256(b"".join(p.name.encode("ascii")+sha256(p.read_bytes()).digest()
                               for p in files)).hexdigest()
    require(aggregate==digest,("archived plate",folder.name))


def verify_mesh(prior,fitted):
    """Retain the changed graph and reciprocal residuals, check all port values."""
    entry="qualification/E920/auxiliary/return-mesh-HOLD.csv"
    changed=[(a,b) for a,b in zip(prior,fitted,strict=True) if a!=b]
    require(len(changed)==1 and all(r["item"]==entry and r["kind"]=="result"
                                    for r in changed[0]),"unexpected mesh changes")
    paths=(HERE/"controls/route253-return-HOLD.csv",HERE/"return-mesh-HOLD.csv")
    for f,r in zip(paths,changed[0],strict=True):
        require(sha256(f.read_bytes()).hexdigest()==r["sha256"],("return matrix identity",f.name))
    require(changed[0][1]["sha256"]==
            "bfdd4b9d8c11c229f4ca4142d3c34da695a90aafe26f70de72cf788f74d724fe",
            "254 ground matrix")
    rows=[]
    for f in paths:
        with f.open() as stream:
            rows.append(list(csv.DictReader(stream)))
    require(len(rows[0])==1026,"ground row count")
    graph=residual=0
    for a,b in zip(*rows,strict=True):
        if a==b:continue
        require(a["mesh_mm"]=="0.1" and int(a["nodes"])-int(b["nodes"])==2
                and int(a["edges"])-int(b["edges"])==4,"return graph counts")
        graph+=1
        distance=abs(float(a["reciprocal_uOhm"])-float(b["reciprocal_uOhm"]))
        require(distance<1.001e-8,"return reciprocity change")
        residual+=int(distance>0.)
        require(a|{k:b[k] for k in ("nodes","edges","reciprocal_uOhm")}==b,
                ("ground transfer changed",a["port1"],a["port2"]))
    require((graph,residual)==(900,4),"return diagnostic counts")


def verify():
    audit_files(ARCHIVE,"2b16b37dbc63785b6a3500e66c094f73874cfff7335e2205839e83374a10d625")
    audit_files(MIDDLE,"2df6f0d0ac9642645110b5774d06dcd47f0395a1f47c0af1330634299d58d04c")
    geometry()
    sensor_contact()
    for name,value in SOURCES.items():
        require(sha256((HERE/name).read_bytes()).hexdigest()==value,("prior source",name))
    vectors=archived("solver-vectors")
    require(vectors==archived("solver-vectors",MIDDLE) and len(vectors)==11 and
            sum(int(row["rows"]) for row in vectors)==86280,"missing solver vectors")
    table("solver-vectors",vectors,False)
    frozen=results(mesh_only=True)
    mesh=binding(True)+frozen
    table("extracted",mesh,False)
    prior=archived("extracted",MIDDLE)
    require(archived("extracted")==original(prior),"252 and 253 raw matrices differ")
    pre=original(binding(True),PATCH)
    require(prior[:len(pre)]==pre,"extraction scripts changed")
    prior_mesh=prior[len(pre):]
    verify_mesh(prior_mesh,frozen)
    current=bind()
    for name in ("RUN-returns","RUN-filter-returns"):
        rows=archived(name)
        require(rows and all(r["digest"]==PRIOR for r in rows),("old ground matrix",name))
        require([r|dict(digest=MIDDLE_BIND) for r in rows]==archived(name,MIDDLE),
                ("253 ground matrix",name))
        current_rows=[r|dict(digest=current) for r in rows]
        if name=="RUN-filter-returns":
            changes={"0.115":(2,3),"0.1":(3,6)}
            for pitch,(n,e) in changes.items():
                selected=[r for r in current_rows if r["pitch_mm"]==pitch]
                require(len(selected)==128,("filter graph count",pitch))
                for r in selected:
                    r.update(nodes=str(int(r["nodes"])-n),edges=str(int(r["edges"])-e))
            require(len(current_rows)==256 and
                    sha256((HERE/(name+"-HOLD.csv")).read_bytes()).hexdigest()==
                    "72acbf8462117779678fd9e3787f8d38c7e68e95f733e019e51dc2136bb996b8",
                    "254 filter return matrix")
        table(name,current_rows,False)

    # Every model source and rendered vector must match. Compare each
    # result file to the staged receipt on both prior boards, keeping
    # the applicable geometry identity and matrix set for each stage.
    records=binding()+frozen
    before=original(binding(),PATCH)+prior_mesh
    outputs=results(waves=True)
    for name,(prefix,count) in STAGES.items():
        selected=sorted((r for r in outputs if Path(r["item"]).name.startswith(prefix)),
                        key=lambda r:r["item"])
        require(len(selected)==count and archived(name)==original(before)+selected and
                archived(name,MIDDLE)==before+selected,("numerical case or result",name))
        table(name,records+selected,False)
    print("252 and 253 receipts checked against 254 across 11 groups and five stages")


if __name__=="__main__":
    verify()

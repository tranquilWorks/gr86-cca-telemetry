"""Check every held plate against its exact source and solver inputs.

253 changed two labels, 254 repaired R1401.1, 255 retuned R816
and 256 changes the pressure channels and R1404.
Keep geometry, port results and replay identities separate for each.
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


PATCHED=HERE/"controls/plate254"
PATCHED_BIND="646ebf5a5705fe4ab4b187f62eec0a6559b61b44994760cf64fd58b92dc1abdb"
NEW_MESH={
    "qualification/E920/cad/GR86_Rev1.kicad_pcb":(
        "2ab5be5a64c80f0f2a74e048dee976b81f4850d0efa3d2e983ef08b0670d77a7",
        "5c426d5f8c85fff5d4ab8ab5b727fef362f31f945de74b2f69ad2d18c52bb7c0"),
    "qualification/E920/auxiliary/board_readback.py":(
        "0cc5ae0f32e178a44301bc591c400a51f6f7ca5ecef707399fbfd8e4836fff84",
        "974d96f58353dab13c6915116e9b4162719cb407f8748c068f83aa69e952c4df"),
}
NEW_FULL=NEW_MESH|{
    "qualification/E920/interlock/native_tracking.py":(
        "fe8a65c92166e43c699ca4d8082225609d50e55837fd06d479b8e8136349c65d",
        "f69431ad98304464102c568186db4438fc4c1ba4cbc720408af68000ec8934b7"),
    "qualification/E920/interlock/tracking.py":(
        "ab5fd106a395d0775bda865dd1d3000e18a1094da823d13e70984daae237af42",
        "fcfb1dd1b15bf4d4cf643ed4813b76d93b30d71019d1da301b4a90d10ebfacab"),
    "qualification/E920/interlock/response.py":(
        "eed8e3cc3649a537ba6186a3873dd395085b85830ede7d0ce4ebf31fe0f4eb18",
        "afce688736047b63406efe951e28e259973f933ac05afa1ea7820710c79b7b3b"),
}


CARD=HERE/"controls/plate255"
CARD_BIND="856144aaaa682baccc8467a18680a7248251469db5f1358a124f4ec2a463a557"
ACTIVE={
    "qualification/E920/cad/GR86_Rev1.kicad_pcb":(
        "5c426d5f8c85fff5d4ab8ab5b727fef362f31f945de74b2f69ad2d18c52bb7c0",
        "6336da91507fb06dad61b83387dd0f436b414441b2adaa2e6e4bb6bb765d7328"),
    "qualification/E920/auxiliary/board_readback.py":(
        "974d96f58353dab13c6915116e9b4162719cb407f8748c068f83aa69e952c4df",
        "2aed70bbbb1affdc287ceca499bc4626589188ef896a3730011ebb8bb1916acd"),
}


def card_geometry():
    payload=(HERE.parent/"design/controls/255.json.xz").read_bytes()
    require(sha256(payload).hexdigest()=="8e906c9a06aa301d2d661d1cd80d00c9658590570d37611510e3eb9b6bbf0f7e",
            "255 geometry archive")
    data=lzma.decompress(payload)
    require(sha256(data).hexdigest()=="8c4e62cad2d65f39968e592bb03fa265e33ef95087c1c957e4bc1f8908af7f95",
            "wrong 255 geometry")
    before=json.loads(data)
    r=before["fp"].pop("R816")
    require(r["value"].startswith("40.7k "),"KOA card divider")
    before["p"]=[p for p in before["p"] if p["ref"]!="R816"]
    for index in (0,4,62,72,74,76,86,90,92):
        del before["z"][index]["fill"]
    require(sha256(json.dumps(before).encode()).hexdigest()==
            "eae71c1caed5c9af16331b63c75fd26a11ef20641de8f223631b843c72ef8c07",
            "unexplained change from issue 254")
    before=json.loads(data)
    changed={"R511","R512","R513","R514","R521","R522","R523","R524","R1404"}
    for ref in changed:
        del before["fp"][ref]
    before["p"]=[p for p in before["p"] if p["ref"] not in changed]
    for index in (4,62,74,76,86,90):
        del before["z"][index]["fill"]
    require(sha256(json.dumps(before).encode()).hexdigest()==
            "db56db6d70062202412624d249f6ad75a04c0f0d6ff23abf6bd388605c7e5a01",
            "unexpected change outside pressure networks and R1404")


def patched_geometry():
    payload=(HERE.parent/"design/controls/254.json.xz").read_bytes()
    require(sha256(payload).hexdigest()=="e3b8f31f22e38c1eca009777f4ba51799e536ca855d1c4c1676376d487d70728",
            "254 geometry archive")
    data=lzma.decompress(payload)
    require(sha256(data).hexdigest()=="bb140bcef8f30c64b0b713c52bd41eec89ac9c5779939802e54449a9c1c48e9e",
            "wrong 254 geometry")
    before=json.loads(data)
    for track in (
              dict(a=[36.788736,70.177864],b=[37.1666,69.8],l=0,w=.38,n="SENSOR_REG"),
              dict(a=[37.1666,69.8],b=[37.925,69.8],l=0,w=.38,n="SENSOR_REG")):
        before["t"].remove(track)
    for index in (0,4,62,72,74,86,90,92):
        del before["z"][index]["fill"]
    require(sha256(json.dumps(before).encode()).hexdigest()==
            "d748611ebcd981229027667c5c2ab2419dd76168a6dd33c65f66dc2c897a8d06",
            "repair differed from issue 253")
    before=json.loads(data)
    r=before["fp"].pop("R816")
    require(r["value"]=="40.2k /0.1% 25ppm","old card divider")
    before["p"]=[p for p in before["p"] if p["ref"]!="R816"]
    for index in (0,4,62,72,74,76,86,90,92):
        del before["z"][index]["fill"]
    require(sha256(json.dumps(before).encode()).hexdigest()==
            "eae71c1caed5c9af16331b63c75fd26a11ef20641de8f223631b843c72ef8c07",
            "unexpected change outside R816")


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
            "705cd758ef2a76fff36d250fef58ebe806dc62ac2f3822aec63dcd2dc25b1e3a",
            "sensor contact witness")
    with path.open() as stream:
        rows=[r for r in csv.DictReader(stream) if r["net"]=="SENSOR_REG"]
    tests=("as_drawn","common_edge","foil90","foil80","extra75")
    for r,(issue,test) in zip(rows,((i,t) for i in ("253","254","255","256") for t in tests),strict=True):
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
    paths=(HERE/"controls/route253-return-HOLD.csv",HERE/"controls/route254-return-HOLD.csv")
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


def solver_match(previous,fitted):
    """Recheck the archive of inputs, including the deliberately changed tracking code."""
    require(len(previous)==len(fitted)==11 and sum(int(r['rows']) for r in fitted)==86280,
            'solver set')
    different=[]
    for a,b in zip(previous,fitted,strict=True):
        if a==b:
            continue
        require(a|dict(source_sha256=b['source_sha256'])==b and
                b['source_sha256']=="e1ec18dbd529ba5e7fc6ffcd3a3dbc540a6df5f0effd0eaab2d239729a04f08f",
                ("solver inputs changed",b["model"]))
        different.append(b['model'])
    require(different==['veto-1000','veto-2000'],'veto instrument revisions')


def card_mesh(previous,fitted):
    # The complete earlier matrix was computed with the old R816 land.
    # Only the new assembly uses the smaller KOA land. Retain both tables.
    root=HERE.parent/"interlock/controls/254"
    paths={
      "source-mesh-HOLD.csv":HERE/"controls/route254-source-HOLD.csv",
      "return-mesh-HOLD.csv":HERE/"controls/route254-return-HOLD.csv",
      "copper-HOLD.csv":root/"copper-HOLD.csv",
    }
    old_files=set()
    changed=set()
    for a,b in zip(previous,fitted,strict=True):
        file=Path(a["item"]).name
        require(a['item']==b['item'] and a['kind']==b['kind']=='result','changed port identity')
        if file in paths:
            require(sha256(paths[file].read_bytes()).hexdigest()==a['sha256'],('prior card mesh',file))
            old_files.add(file)
        if a!=b:
            changed.add(file)
    require(old_files==set(paths) and changed==set(paths),'unexpected R816 copper changes')
    zone=archived("copper",root)
    now=archived("copper",HERE.parent/"interlock")
    altered=[(a,b) for a,b in zip(zone,now,strict=True) if a!=b]
    require(len(altered)==4 and all(a['net']==b['net']=='CARD_MON'
            and float(b['pad_plate_pF'])<float(a['pad_plate_pF']) and
            float(b['spare_pF'])>float(a['spare_pF']) for a,b in altered),'monitor footprint')
    require(sha256((root/"mounted-track-HOLD.csv").read_bytes()).hexdigest()==
            "490962f92115b36bceed7d7d035f08c4e82b1c02b374196ba39d74336fddc344",
            '254 mounted trajectories')
    for name,old,expected in (("source-mesh","route254-source",646),
                              ("return-mesh","route254-return",1026)):
        rows=archived(old,HERE/"controls")
        new=archived("route255-"+name.split("-")[0],HERE/"controls")
        require(len(rows)==len(new)==expected,"supply and ground coverage")
        constants=("net","source","port1","port2","mesh_mm","clip_mm")
        for a,b in zip(rows,new,strict=True):
            if a==b:continue
            require(all(a[k]==b[k] for k in constants) and b["net"] in ("GND","SD_3V3"),
                    ("R816 location changed other rails",name,b))
        diff=[(a,b) for a,b in zip(rows,new,strict=True) if a!=b]
        supply=name=="source-mesh"
        moved=[(a,b) for a,b in diff if a["mOhm"]!=b["mOhm"]]
        require(len(diff)==(9 if supply else 936) and len(moved)==(5 if supply else 689),
                ("255 mesh changes",name))
        for a,b in diff:
            key=(b["net"],b["mesh_mm"])
            expected={("SD_3V3","0.05"):(-117,-231),
                      ("GND","0.075"):(228,470),("GND","0.1"):(127,263)}
            require(key in expected and tuple(int(b[k])-int(a[k]) for k in ("nodes","edges"))
                    ==expected[key],("255 graph size",name,key))
        if supply:
            require(all("R816.1" in (a["port1"],a["port2"]) for a,b in moved),
                    "unexpected supply coupling")
        peak=max((abs(float(b["mOhm"])-float(a["mOhm"])),b["port1"],b["port2"]) for a,b in moved)
        node="R816.1" if supply else "R817.2"
        require(peak[1:]==(node,node) and abs(peak[0]-(.4416158 if supply else .033638))<1.e-8,
                ("255 maximum transfer change",peak))
    digests={Path(q["item"]).name:q["sha256"] for q in fitted if Path(q["item"]).name in paths}
    require(digests=={
      "source-mesh-HOLD.csv":"bb3f8a01fa0cf7a3fd12683603df0345c0e41528b87e29e27701a5fcfe34905c",
      "return-mesh-HOLD.csv":"4aa8b083607c5480f806ef3cf0e74e76b31e0cafdf3a6fdf668c86f5d0dbe6ee",
      "copper-HOLD.csv":"5fe7c0cb94d8b6ed7c5af3501c175b913f499abb807bad230b6ca33590e1fafa",
    },"255 divider and port matrices")


def compare_run(reference,rows,name,changed,upper,seal):
    """Prior contacts and sweep order stay fixed. Verify solved transfer changes."""
    metric="transfer_mOhm" if name=="RUN-filter-returns" else "mOhm"
    keys=(("source","injection","pickup","pitch_mm","offset") if metric=="transfer_mOhm"
          else ("route","net","one","two","mesh_mm","phase"))
    require(all(all(a[k]==b[k] for k in keys) for a,b in zip(reference,rows,strict=True)),
            ("ground contacts",name))
    movements=[abs(float(a[metric])-float(b[metric])) for a,b in zip(reference,rows,strict=True)]
    require(sum(d>0 for d in movements)==changed and max(movements)<=upper,
            ("unexpected transfer difference",name))
    payload=json.dumps(rows,sort_keys=True,separators=(",",":")).encode()
    require(sha256(payload).hexdigest()==seal,("ground acquisition",name))


def run_history():
    current=bind()
    for name in ("RUN-returns","RUN-filter-returns"):
        rows=archived(name)
        require(rows and all(r["digest"]==PRIOR for r in rows),("old ground matrix",name))
        require([r|dict(digest=MIDDLE_BIND) for r in rows]==archived(name,MIDDLE),
                ("253 ground matrix",name))
        patch=[r|dict(digest=PATCHED_BIND) for r in rows]
        if name=="RUN-filter-returns":
            for pitch,(n,e) in {"0.115":(2,3),"0.1":(3,6)}.items():
                selected=[r for r in patch if r["pitch_mm"]==pitch]
                require(len(selected)==128,("filter graph count",pitch))
                for r in selected:
                    r.update(nodes=str(int(r["nodes"])-n),edges=str(int(r["edges"])-e))
            require(len(patch)==256 and
                    sha256((PATCHED/(name+"-HOLD.csv")).read_bytes()).hexdigest()==
                    "72acbf8462117779678fd9e3787f8d38c7e68e95f733e019e51dc2136bb996b8",
                    "254 filter return matrix")
        require(patch==archived(name,PATCHED),("254 returns",name))
        fresh=archived(name,CARD)
        require(len(patch)==len(fresh) and all(row["digest"]==CARD_BIND for row in fresh),
                ("ground matrix coverage",name))
        if name=="RUN-returns":
            compare_run(patch,fresh,name,0,0,
                        "249ebbd40ff032719595cf37605bf6f7d70658cc7586964490c0a8f327536b09")
        else:
            compare_run(patch,fresh,name,256,3.40103401e-06,
                        "c0337237a77637d8a796104a3694707d670f5a62a0dce6d163235aa65cb24f93")


        installed=archived(name,HERE)
        require(len(installed)==len(fresh) and all(r["digest"]==current for r in installed),
                ("256 ground matrix coverage",name))
        if name=="RUN-returns":
            compare_run(fresh,installed,name,0,0,
                        "d6d4b274dbf45ad037975756095180dce05304d74780a8370093eb0af13f7b1a")
        else:
            compare_run(fresh,installed,name,250,7.200071996e-08,
                        "d4c0154ce72eb6e873a6b524b5623581dbc0a4ded4462395618844fd98c64bef")


def prior_model():
    audit_files(ARCHIVE,"2b16b37dbc63785b6a3500e66c094f73874cfff7335e2205839e83374a10d625")
    audit_files(MIDDLE,"2df6f0d0ac9642645110b5774d06dcd47f0395a1f47c0af1330634299d58d04c")
    audit_files(PATCHED,"48a61a9956f9fcf97b342780b5c61411847873602bc56e6af49923e8ad5924f7")
    geometry()
    card_geometry()
    patched_geometry()
    audit_files(CARD,"3190336277f3b51fb2f5afa272d6563fd1ac22bd69653f348aab0626dd5fb484")
    sensor_contact()
    for name,value in SOURCES.items():
        require(sha256((HERE/name).read_bytes()).hexdigest()==value,("prior source",name))
    before=archived("solver-vectors")
    require(before==archived("solver-vectors",MIDDLE)==archived("solver-vectors",PATCHED),
            "old numerical vectors")
    pre=archived("extracted",MIDDLE)
    patch=archived("extracted",PATCHED)
    require(archived("extracted")==original(pre),"252 and 253 raw matrices differ")
    geo=original(original(binding(True),ACTIVE),NEW_MESH)
    require(pre[:len(geo)]==original(geo,PATCH) and patch[:len(geo)]==geo,"extraction tools changed")
    first=pre[len(geo):]
    second=patch[len(geo):]
    verify_mesh(first,second)
    prem=original(original(binding(),ACTIVE),NEW_FULL)
    return original(prem,PATCH)+first,prem+second,second


def transition():
    first,second,previous=prior_model()
    solver_match(archived("solver-vectors",PATCHED),archived("solver-vectors",CARD))
    require(archived("solver-vectors",CARD)==archived("solver-vectors",HERE),
            "256 rendered solver input differs")
    old=archived("extracted",CARD)
    prior=original(binding(True),ACTIVE)
    require(prior==old[:len(prior)],"255 extraction identity")
    earlier=old[len(prior):]
    frozen=results(mesh_only=True)
    table("extracted",binding(True)+frozen,False)
    card_mesh(previous,earlier)
    require(all(p["item"]==q["item"] and p["kind"]==q["kind"]=="result"
                for p,q in zip(earlier,frozen,strict=True)),"256 ports or order")
    delta={Path(q["item"]).name:q["sha256"] for p,q in zip(earlier,frozen) if p!=q}
    require(delta=={'return-mesh-HOLD.csv': '0036eb44ec608c9bc129433fb4b77223432fd5f2bba18b76440d810ec85b09cd'},"256 recalculated transfer data")
    f=HERE/"controls/route255-return-HOLD.csv"
    require(sha256(f.read_bytes()).hexdigest()==
            "4aa8b083607c5480f806ef3cf0e74e76b31e0cafdf3a6fdf668c86f5d0dbe6ee",
            "255 return witness")
    before=archived("route255-return",HERE/"controls")
    after=archived("return-mesh",HERE)
    require(len(before)==len(after)==1026,"256 ground matrix size")
    counts={}
    moves=[]
    diagnostic=0
    for p,q in zip(before,after,strict=True):
        if p==q:continue
        require(all(p[k]==q[k] for k in ("net","source","port1","port2","mesh_mm","clip_mm")),
                ("256 ground contacts",q))
        key=(q["net"],q["source"],q["mesh_mm"],int(q["nodes"])-int(p["nodes"]),
             int(q["edges"])-int(p["edges"]))
        counts[key]=counts.get(key,0)+1
        require(int(q["max_iterations"])-int(p["max_iterations"])==1,"ground iteration count")
        error=abs(float(q["reciprocal_uOhm"])-float(p["reciprocal_uOhm"]))
        require(error<=2.401e-7,"ground reciprocity change")
        diagnostic+=int(error>0.)
        if p["mOhm"]!=q["mOhm"]:
            moves.append((abs(float(q["mOhm"])-float(p["mOhm"])),q["port1"],q["port2"]))
    require(counts=={('GND', 'U151.5', '0.1', 13, 26): 900} and diagnostic==418,"256 graph movement")
    require(max(moves)[1:]==("U807.2","U807.2"),"largest return shift")
    require(len(moves)==635 and max(moves,default=(0.,))[0]<=0.00042216422159983824,
            "256 return movement")
    return first,second,original(binding(),ACTIVE)+earlier,frozen


def verify():
    first,second,card,frozen=transition()
    run_history()
    # Issue 255 changed both veto instruments. Compare their old and
    # new results separately, then enforce every 255 projected input on 256.
    records=binding()+frozen
    outputs=results(waves=True)
    for name,(prefix,count) in STAGES.items():
        selected=sorted((r for r in outputs if Path(r["item"]).name.startswith(prefix)),
                        key=lambda r:r["item"])
        earlier=selected
        if prefix.startswith("tracking-"):
            old=HERE.parent/"interlock/controls/254"/Path(selected[0]["item"]).name
            earlier=[selected[0]|dict(sha256=sha256(old.read_bytes()).hexdigest())]
            require(earlier!=selected,("missing veto recalculation",name))
        require(len(selected)==count and archived(name)==original(first)+earlier and
                archived(name,MIDDLE)==first+earlier and archived(name,PATCHED)==second+earlier
                and archived(name,CARD)==card+selected,
                ("prior model or solver output",name))
        table(name,records+selected,False)
    print("252 through 256 checked, eleven model groups and five staged results")


if __name__=="__main__":
    from argparse import ArgumentParser
    ArgumentParser(description=__doc__).parse_args()
    verify()

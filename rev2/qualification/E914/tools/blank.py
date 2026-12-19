"""Build two disjoint programming bundles and verify emitted offsets against the full builds."""
import json
from pathlib import Path
import sys
import zipfile
from hashlib import sha256

root=Path(__file__).resolve().parents[1]
op=root/"operator"
sys.path.insert(0,str(op))
from flash_check import PROFILES, read_bundle, validate, check


def bundle(target,folder,argsfile,init):
    label,mb,stem,app,boot,merged=PROFILES[target]
    emit=argsfile.read_bytes()
    entries={}
    rows=[]
    for line in emit.decode("ascii").splitlines()[1:]:
        offset,name=line.split()
        check(Path(name).name==name and name not in entries,"filename")
        b=(init if name=="boot_app0.bin" else folder/name).read_bytes()
        entries[name]=b
        rows.append(dict(offset=hex(int(offset,0)),file=name,bytes=len(b),sha256=sha256(b).hexdigest()))
    for suffix in (".bin",".partitions.bin"):
        check(entries[stem+suffix]==(root.with_name("E9")/"checks/images"/(stem+suffix)).read_bytes(),"issued identity")
    merged_bytes=(folder/(stem+".merged.bin")).read_bytes()
    m=dict(status="HOLD",identity=label,capacity_MiB=mb,profile=target,args_sha256=sha256(emit).hexdigest(),
           images=rows,merged_sha256=sha256(merged_bytes).hexdigest())
    entries["manifest.json"]=(json.dumps(m,indent=2)+"\n").encode()
    entries["flash_args"]=emit
    zpath=op/(target+"-blank-HOLD.zip")
    with zipfile.ZipFile(zpath,"w") as z:
        for name,b in sorted(entries.items()):
            z.writestr(zipfile.ZipInfo(name,(2026,12,19,0,0,0)),b,zipfile.ZIP_DEFLATED,compresslevel=9)
    actual=read_bundle(zpath)
    _,image=validate(target,label,mb,actual,merged_bytes)
    check(image==merged_bytes,"merged differs")
    return m


def challenge():
    records={}
    for target,(name,size,*_) in PROFILES.items():
        other="display" if target=="logger" else "logger"
        payload=read_bundle(op/(target+"-blank-HOLD.zip"))
        manifest,flash=validate(target,name,size,payload)
        negatives=[]
        def refused(case,data=payload,n=name,c=size,rb=None):
            try:
                validate(target,n,c,data,rb)
            except ValueError:
                negatives.append(case)
                return
            raise ValueError("incorrect acceptance "+case)
        refused("other archive",read_bundle(op/(other+"-blank-HOLD.zip")))
        refused("other assembly",n=PROFILES[other][0])
        refused("wrong capacity",c=PROFILES[other][1])
        refused("overlap",dict(payload,flash_args=payload["flash_args"].replace(b"0xe000",b"0x8000")))
        refused("trace",dict(payload,trace=b"trace"))
        refused("NVS touched",dict(payload,flash_args=payload["flash_args"].replace(b"0xe000",b"0x9000")))
        for row in manifest["images"]:
            image=row["file"]
            bad=bytearray(payload[image])
            bad[-1]^=1
            refused("corrupt "+image,{**payload,image:bytes(bad)})
            refused("missing "+image,{k:v for k,v in payload.items() if k!=image})
        flash[0x10000]^=1
        refused("corrupt readback",rb=flash)
        refused("truncated readback",rb=flash[:0x10000])
        records[target]=dict(manifest=manifest,rejected=negatives)
    print("Verified two targets and",sum(len(r["rejected"]) for r in records.values()),"negative cases")
    return dict(scope="Offline full build and synthetic readback only. No device operations.",targets=records)


if __name__=="__main__":
    if len(sys.argv)>1:
        folder,init=map(Path,sys.argv[1:])
        bundle("logger",folder/"logger",folder/"logger/flash_args",init)
        bundle("display",folder/"dash",folder/"display-args",init)
        (op/"provisioning-HOLD.json").write_text(json.dumps(challenge(),indent=2)+"\n")
    else:
        check(challenge()==json.loads((op/"provisioning-HOLD.json").read_text()),"stale test record")

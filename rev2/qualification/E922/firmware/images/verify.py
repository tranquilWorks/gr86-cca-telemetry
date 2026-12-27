"""Seal and independently reconstruct both E9.22 blank images."""
import argparse
from hashlib import md5,sha256
import io
import json
from pathlib import Path
import struct
import sys
import zipfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
SOURCE=ROOT/"firmware-source"
E914=ROOT.with_name("E914")/"operator"
E920=ROOT.with_name("E920")/"images"
RECEIPT=HERE/"provisioning-HOLD.json"
sys.path.insert(0,str(SOURCE/"firmware/rev1/tools"))
from build_source_id import digest
from flash_check import PROFILES, read_bundle, validate, check

LOGGER="9756657c6592652404f64e093c13a31fdf711677e1d9e27192e649ddf08cb3ba"


def display_source():
    src=SOURCE/"firmware/rev1/cca_telemetry/src/protocol"
    inputs=[ROOT/"dash-link/build.sh",*sorted((ROOT/"dash-link/dash_link").rglob("*")),
            *(ROOT/"display/dash"/n for n in ("dash.ino","dash.h","glyphs.h")),
            *(src/n for n in ("frame.h","frame.cpp","rev1_wire.h"))]
    return {f.relative_to(ROOT).as_posix():sha256(f.read_bytes()).hexdigest()
            for f in inputs if f.is_file()}


def source():
    check(emit(display_source())==(HERE/"display-source-HOLD.json").read_bytes(),"BOX input drift")
    recipe=(SOURCE/"firmware/rev1/build.sh").read_text()
    manifest=json.loads((SOURCE/"firmware/rev1/SOURCE_MANIFEST.json").read_bytes())
    check(digest()==manifest["input_sha256"]==LOGGER,"unexpected build inputs")
    check("profile 7" in manifest["target"] and manifest["target"].endswith("H2")
          and manifest["fqbn"] in recipe and "-DGR86_E9 " in recipe and
          '-DGR86_SOURCE_ID=0x${source_id:0:16}ULL' in recipe,"logger profile")
    for file,pin in manifest["source_files"].items():
        check(sha256((SOURCE/file).read_bytes()).hexdigest()==pin,"altered source "+file)
    print("PASS logger source",LOGGER,"profile 7 H2",len(manifest["source_files"]),"manifest pins")


def emit(obj):
    return (json.dumps(obj,indent=2)+"\n").encode()


def bundle(build,init,target="logger"):
    label,mb,stem,*_=PROFILES[target]
    if target=="display":
        with zipfile.ZipFile(build/"dash-link-28141.zip") as z:
            check(len(z.namelist())==len(set(z.namelist()))==6 and z.testzip() is None,
                  "build ZIP inventory")
            upload={i:z.read(i) for i in z.namelist()}
        args=upload["flash_args"]
    else:
        args=(build/"flash_args").read_bytes()
    data={"flash_args":args}
    rows=[]
    for line in args.decode("ascii").splitlines()[1:]:
        offset,name=line.split()
        check(Path(name).name==name and name not in data,"unsafe or duplicate filename")
        data[name]=(init if name=="boot_app0.bin" else build/name).read_bytes()
        rows.append(dict(offset=hex(int(offset,0)),file=name,bytes=len(data[name]),
                         sha256=sha256(data[name]).hexdigest()))
    if target=="display":
        sums="".join(f"{sha256(b).hexdigest()}  {n}\n" for n,b in data.items())
        check(upload==dict(data,SHA256SUMS=sums.encode()),"display package differs from build")
    merged=(build/(stem+".merged.bin")).read_bytes()
    data["manifest.json"]=emit(dict(status="HOLD",identity=label,capacity_MiB=mb,profile=target,
        args_sha256=sha256(args).hexdigest(),images=rows,merged_sha256=sha256(merged).hexdigest()))
    _,rebuilt=validate(target,label,mb,data,merged)
    check(rebuilt==merged and (target!="logger" or data[stem+".bin"].count(bytes.fromhex(LOGGER[:16])[::-1])==1),
          "full build or GR1 constant mismatch")
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w") as z:
        for name,raw in sorted(data.items()):
            entry=zipfile.ZipInfo(name,(2026,12,27,0,0,0))
            z.writestr(entry,raw,zipfile.ZIP_DEFLATED,compresslevel=9)
    return {target+"-blank-HOLD.zip":out.getvalue(),stem+".bin":data[stem+".bin"],
            stem+".partitions.bin":data[stem+".partitions.bin"]}


def inspect(target,images):
    _,mb,stem,*_=PROFILES[target]
    app,boot,table=(images[stem+end] for end in (".bin",".bootloader.bin",".partitions.bin"))
    for binary in (app,boot):
        check(binary[0]==0xe9 and binary[23]==1 and sha256(binary[:-32]).digest()==binary[-32:],
              "ESP image checksum")
    end=0
    entries={}
    for off in range(0,len(table),32):
        mark,kind,sub,start,length,label,flags=struct.unpack_from("<HBBII16sI",table,off)
        if mark==0xebeb:
            check(md5(table[:off]).digest()==table[off+16:off+32],"ESP partition checksum")
            break
        key=label.rstrip(b"\0")
        check(mark==0x50aa and key not in entries and end<=start and length and start+length<=8<<20,
              "partition order or range")
        entries[key]=start,length,kind,sub
        end=start+length
    else:
        raise ValueError("missing partition checksum")
    check(entries[b"app0"]==(0x10000,0x330000,0,16) and entries[b"app1"]==(0x340000,0x330000,0,17)
          and len(app)<=0x330000,"OTA allocation")
    for suffix in (".bin",".partitions.bin"):
        name=stem+suffix
        check((HERE/name).read_bytes()==images[name],"bare file differs from package "+name)
    if target=="logger":
        prefix=bytes.fromhex(LOGGER[:16])[::-1]
        check(app.count(prefix)==1,"embedded source ID")
        print("PASS GR1 source ID",LOGGER[:16],"at byte",app.index(prefix))
    else:
        old=read_bundle(E920/"display-blank-HOLD.zip")
        check(boot==old["dash.ino.bootloader.bin"] and table==old["dash.ino.partitions.bin"]
              and app!=old["dash.ino.bin"],"unreviewed display change or old wired app")
    print("PASS",target,len(app),"application bytes",0x330000-len(app),"slot bytes free",
          "application SHA256",sha256(app).hexdigest())
    print("PASS",target,mb,"MiB expected readback SHA256",PROFILES[target][-1])


def challenge():
    records={}
    for target,(name,size,*_) in PROFILES.items():
        other="display" if target=="logger" else "logger"
        payload=read_bundle(HERE/(target+"-blank-HOLD.zip"))
        manifest,flash=validate(target,name,size,payload)
        inspect(target,payload)
        negatives=[]
        def refused(case,data=payload,n=name,c=size,rb=None):
            try:
                validate(target,n,c,data,rb)
            except ValueError:
                negatives.append(case)
                return
            raise ValueError("incorrect acceptance "+case)
        refused("other archive",read_bundle(HERE/(other+"-blank-HOLD.zip")))
        previous=read_bundle(ROOT.with_name("E921")/"images"/(target+"-blank-HOLD.zip"))
        refused("E9.21 package",previous)
        app=PROFILES[target][2]+".bin"
        refused("E9.21 app",{**payload,app:previous[app]})
        stale=read_bundle(E920/(target+"-blank-HOLD.zip"))
        refused("E9.20 package",stale)
        refused("E9.20 app",{**payload,PROFILES[target][2]+".bin":
                stale["dash.ino.bin" if target=="display" else "cca_telemetry.ino.bin"]})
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
        if target=="logger":
            for label,base in [("E9.18",E914),("E9.19",ROOT.with_name("E919")/"images")]:
                old=read_bundle(base/"logger-blank-HOLD.zip")
                refused(label+" logger package",old)
                refused(label+" logger app",{**payload,"cca_telemetry.ino.bin":old["cca_telemetry.ino.bin"]})
                refused(label+" manifest",{**payload,"manifest.json":old["manifest.json"]})
        refused("modified full readback pin",{**payload,
            "manifest.json":emit(dict(manifest,merged_sha256="0"*64))})
        flash[0x10000]^=1
        refused("corrupt readback",rb=flash)
        refused("truncated readback",rb=flash[:0x10000])
        records[target]=dict(manifest=manifest,rejected=negatives)
    print("Verified two targets and",sum(len(r["rejected"]) for r in records.values()),"negative cases")
    return dict(scope="Offline full build and synthetic readback only. No device operations.",targets=records)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--build",type=Path,help="external Arduino build directory for exact full comparison")
    ap.add_argument("--box",type=Path,help="actual BOX rebuild with dash-link-28141.zip")
    ap.add_argument("--init",type=Path,help="pinned core tools/partitions/boot_app0.bin")
    ap.add_argument("--refresh",action="store_true",help="regenerate pinned outputs from both full builds")
    args=ap.parse_args()
    check(bool(args.build)==bool(args.box)==bool(args.init) and (not args.refresh or args.build),"require --build, --box and --init together")
    source()
    if args.build:
        packages={**bundle(args.build,args.init),**bundle(args.box,args.init,"display")}
        for name,raw in packages.items():
            path=HERE/name
            if args.refresh:
                path.write_bytes(raw)
            check(raw==path.read_bytes(),"fresh build differs "+name)
        print("PASS exact Arduino merged binary, file bytes, offsets and both deterministic ZIPs")
    proof=emit(challenge())
    if args.refresh:
        RECEIPT.write_bytes(proof)
    check(RECEIPT.read_bytes()==proof,"stale challenge record")
    print("HOLD offline reconstruction only. No device or manufacturing approval.")


if __name__=="__main__":
    main()

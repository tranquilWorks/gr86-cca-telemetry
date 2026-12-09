"""Archive tracked firmware inputs, build two clean source trees and verify every product."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile

ISSUE=Path(__file__).resolve().parents[1]
REPO=ISSUE.parents[1]
SOURCES=("firmware/rev1","libraries/NimBLE-Arduino","docs/engineering/rev1/proposal/gpio_assignment.csv")


def sha(path):
    return hashlib.file_digest(path.open("rb"),"sha256").hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("work",type=Path)
    p.add_argument("--issue",type=Path,default=ISSUE)
    a=p.parse_args();work=a.work.resolve();work.mkdir(parents=True,exist_ok=False)
    dest=a.issue.resolve()/"firmware"
    stock=json.loads((dest/"build-identity.json").read_text())
    archive=work/"firmware-source.tar.gz"
    names=subprocess.check_output(["git","ls-files","-z","--",*SOURCES],cwd=REPO).decode().split("\0")[:-1]
    with archive.open("wb") as output,gzip.GzipFile(filename="",mode="wb",fileobj=output,mtime=0) as gz,tarfile.open(fileobj=gz,mode="w") as tar:
        for name in sorted(names):
            path=REPO/name
            if not path.is_file() or path.is_symlink():raise ValueError(f"Missing or nonregular source {name}")
            with path.open("rb") as f:
                entry=tar.gettarinfo(str(path),arcname=name);entry.mtime=entry.uid=entry.gid=0
                entry.uname=entry.gname="";tar.addfile(entry,f)
    unpack=work/"archive";unpack.mkdir()
    with tarfile.open(archive) as tar:
        for name in names:
            dest_file=unpack/name;dest_file.parent.mkdir(parents=True,exist_ok=True)
            member=tar.getmember(name)
            with dest_file.open("xb") as output:shutil.copyfileobj(tar.extractfile(member),output)
            dest_file.chmod(member.mode)
    for label,root in (("editable",REPO),("archived",unpack)):
        build=work/label
        with (work/(label+".log")).open("w") as log:
            subprocess.run(["bash",root/"firmware/rev1/build.sh"],cwd=root,
                           env=dict(os.environ,FIRMWARE_BUILD_DIR=str(build)),stdout=log,stderr=subprocess.STDOUT,check=True)
        if label=="editable":
            editable={n:sha(build/n) for n in stock["products"]}
        elif {n:sha(build/n) for n in editable}!=editable:
            raise ValueError("Product hashes differ between archive and editable source")
    for name,alias in (("cca_telemetry.ino.bin","app"),("cca_telemetry.ino.merged.bin","merged")):
        subprocess.run(["zstd","-q","-f","-19",work/"editable"/name,"-o",dest/f"ASC-R2D-{alias}.bin.zst"],check=True)
    shutil.copyfile(work/"editable/cca_telemetry.ino.partitions.bin",dest/"cca_telemetry.ino.partitions.bin")
    shutil.copyfile(archive,dest/archive.name)
    stock.update(input_sha256=subprocess.check_output(["python3",REPO/"firmware/rev1/tools/build_source_id.py"],text=True).strip(),
                 source_archive_sha256=sha(archive),products=editable,editable_and_archived_builds_match=True)
    (dest/"build-identity.json").write_text(json.dumps(stock,indent=2)+"\n")
    print(json.dumps(editable,indent=2))


if __name__=="__main__":main()


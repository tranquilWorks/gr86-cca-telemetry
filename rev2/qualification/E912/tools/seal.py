"""Exact product directory inventory. SHA-256 provides reproducibility, not authorization."""
from hashlib import file_digest
from pathlib import Path
import re
import sys
from urllib.parse import unquote

home=Path(__file__).resolve().parents[1]
manifest=home/"SHA256SUMS"
def must(ok,label):
    if not ok:raise ValueError(label)
def links(file,body):
    for href in re.findall(r"\]\(([^)\s]+)\)",body):
        # Preserve the original upstream license text, including its HTTP URL.
        if href=="http://kicad-pcb.org/libraries/license" and file.name=="TSOT-23-6-LICENSE.md":continue
        if href.startswith(("https://","#")):continue
        dest=(file.parent/unquote(href.split("#")[0])).resolve()
        must(dest.is_relative_to(home.parents[1]) and dest.is_file(),("broken reference",file.name,href))
def compute():
    rows=[]
    for p in sorted(home.rglob("*")):
        rel=p.relative_to(home).as_posix()
        must(not p.is_symlink(),rel)
        if p==manifest or p.is_dir() or "__pycache__" in p.parts:continue
        must(p.is_file() and not p.name.endswith((".pyc",".kicad_prl",".lck","~")) and
             not any(c in rel for c in "\r\n\\"),"unexpected product "+rel)
        if p.suffix==".md":
            links(p,p.read_text())
        with p.open("rb") as f:digest=file_digest(f,"sha256").hexdigest()
        rows.append((rel,digest))
    return "".join(f"{v}  {k}\n" for k,v in sorted(rows))
def main():
    mode,=sys.argv[1:]
    must(mode in ("check","write"),"check or write")
    data=compute()
    if mode=="write":
        for name in ("README.md","VERIFICATION.md","REVISION.md","sourcing/README.md","checks/plots-HOLD.zip",
                     "assembly/layout-HOLD.glb","checks/population.csv","checks/regulator/remote.csv.gz",
                     "checks/solids.csv","bench/first-article/record.csv","E912-visual-review.pdf","E912-schematics.pdf"):
            must((home/name).is_file(),name)
        manifest.write_bytes(data.encode())
    expected=manifest.read_bytes()
    if data.encode()!=expected:
        changed=set(data.splitlines())^set(expected.decode().splitlines())
        raise ValueError(("modified, extra or missing",len(changed),sorted(changed)[:6]))
    print("PASS exact HOLD inventory and relative document links",len(data.splitlines()))
if __name__=="__main__":main()

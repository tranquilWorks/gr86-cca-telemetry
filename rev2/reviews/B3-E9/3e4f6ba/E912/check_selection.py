#!/usr/bin/env python3
"""Exercise only board selection with pcb-design-assurance. Writes to a temporary clone."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[5]
REL = "rev2/qualification/E912"
BOARD = "gr86-logger-r2d"


def run(kit, anchor, baseline):
    driver = kit.resolve() / "tools/kicad-review/product.py"
    result = {}
    with tempfile.TemporaryDirectory() as temp:
        repo = Path(temp) / "repo"
        subprocess.run(["git","clone","--local","--shared","--quiet",str(ROOT),str(repo)],check=True)
        def git(*args, content=None):
            return subprocess.check_output(["git","-c","user.name=Selection tests",
                "-c","user.email=local@localhost",*args], cwd=repo,input=content).strip().decode()
        def change(path):
            # Only the disposable object store and index receive these edits.
            git("read-tree",anchor)
            original = subprocess.check_output(["git","show",f"{anchor}:{path}"],cwd=repo)
            blob = git("hash-object","-w","--stdin",content=original+b"\n")
            git("update-index","--cacheinfo",f"100644,{blob},{path}")
            return git("commit-tree",git("write-tree"),"-p",anchor,"-m","unpublished test")
        def test(label, base, tip, previous, expect):
            out = []
            for full,reason in zip((False,True),expect,strict=True):
                target = Path(temp)/(label+("-all" if full else "-selected"))
                subprocess.run([sys.executable,str(driver),"--repo",str(repo),"--config",REL+"/pcb-review.toml",
                          "--rev",tip,"--base",base,"--out",str(target),"--plan-only",
                          *(["--all"] if full else [])],cwd=repo,stdout=subprocess.PIPE,check=True)
                index = json.loads((target/"index.json").read_text())
                if (list(index["boards"])!=[BOARD] or index["status"]!="planned" or
                    index["packets_rendered"]!=0 or index["full_refresh"]!=full):
                    raise ValueError((label,full,"packet selection"))
                selection = index["boards"][BOARD]
                stamp = selection["candidate"]["snapshot_sha256"]
                if (selection["reason"]!=reason or len(selection["candidate"]["include"])!=216 or
                    (previous and previous != selection["baseline"]["snapshot_sha256"]) or
                    (previous and (stamp==previous) != (label=="review_only")) or
                    (out and stamp!=out[-1]["snapshot"])):
                    raise ValueError((label,full,"input identity",selection["reason"]))
                out.append(dict(full=full,reason=reason,snapshot=stamp))
            result[label]=out
            return stamp
        snapshot = test("new_map",baseline,anchor,None,["baseline_has_no_manifest"]*2)
        for label,path in [("board",REL+"/cad/GR86_Rev1.kicad_pcb"),
                           ("shared_input","rev2/qualification/rails.py"),
                           ("sealed_control","rev2/qualification/E9/SOFTWARE.md"),
                           ("review_only","rev2/reviews/CURRENT.md")]:
            expect = ["inputs_unchanged","full_refresh"] if label=="review_only" else ["inputs_changed"]*2
            test(label,anchor,change(path),snapshot,expect)
    return result


if __name__=="__main__":
    if len(sys.argv)!=4:
        sys.exit("usage: check_selection.py assurance-root engineering-commit baseline-commit")
    print(json.dumps(run(Path(sys.argv[1]),*sys.argv[2:]),indent=2,sort_keys=True))

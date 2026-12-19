"""Challenge the comparison CLI with disposable copies of a real clean pass."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
import tempfile

NEW=Path(__file__).resolve().parents[4]/"qualification/E912"
REL=Path("stage/rev2/qualification/E912")


def expect(left, right, message):
    p=subprocess.run([sys.executable,"-B","tools/verify.py","compare",str(left),str(right)],
                     cwd=NEW,capture_output=True,text=True)
    if not p.returncode or f"ValueError: {message}" not in p.stderr:
        raise ValueError((message,p.stderr[-300:]))
    print("REJECT",message)


def check(first,second):
    expect(first,first,"independent passes")
    expect(second,first,"independent passes")
    with tempfile.TemporaryDirectory() as home:
        work=Path(home)
        # No symlinks or hardlinks back to the original evidence.
        for name in ("inputs.sha256","products.sha256","support.sha256","receipt.json","control/normalized"):
            (work/name).parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(second/name,work/name)
        shutil.copytree(second/"stage",work/"stage")
        receipt=work/"receipt.json"
        before=receipt.read_bytes()
        for k,v in [("revision","0"*40),("tree","0"*40),("seal_sha256","0"*64),("products",329)]:
            doc=json.loads(before)
            doc[k]=v
            receipt.write_text(json.dumps(doc))
            expect(first,work,k)
        receipt.write_bytes(before)
        checks=[
            ("control/normalized","('verification input', 'host_normalized')"),
            ("support.sha256","('verification input', 'support_sha256')"),
            ("products.sha256","export inventory"),
            (REL/"cad/GR86_Rev1.kicad_pcb","staged sources"),
            ("stage/rev2/qualification/rails.py","staged dependency integrity"),
            (REL/"assembly/BOM.csv","recheck staged output"),
            (REL/"checks/plots-HOLD.zip","recheck staged output"),
        ]
        for local,reason in checks:
            p=work/local
            content=p.read_bytes()
            p.write_bytes(content+b" ")
            expect(first,work,reason)
            p.write_bytes(content)
        (work/REL/"checks/unauthorized.txt").write_text("trial")
        expect(first,work,"recheck staged output")
        (work/REL/"checks/unauthorized.txt").unlink()
        p=work/REL/"assembly/CPL.csv"
        p.unlink()
        expect(first,work,"recheck staged output")
    print("PASS 15 comparison controls. Original pass directories unchanged.")


if __name__=="__main__":
    check(*(Path(p).resolve() for p in sys.argv[1:]))

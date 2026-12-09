"""Seal the indexed candidate tree. Run at the end of release packaging."""
from pathlib import Path
import hashlib
import subprocess

ROOT=Path(__file__).resolve().parents[1]
def main():
    names=subprocess.check_output(["git","ls-files","-z","--","."],cwd=ROOT).decode().split("\0")
    rows=[]
    for name in sorted(x for x in names if x and x!="SHA256SUMS"):
        file=ROOT/name
        if not file.is_file() or file.is_symlink():raise ValueError(f"Invalid issue file {name}")
        rows.append(f"{hashlib.sha256(file.read_bytes()).hexdigest()}  {name}\n")
    (ROOT/"SHA256SUMS").write_text("".join(rows))


if __name__=="__main__":main()


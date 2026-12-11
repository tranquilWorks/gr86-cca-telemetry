"""Rebuild a checked simulation library from the specified TI baseline and local line edits."""
import argparse
import base64
import difflib
import hashlib
import json
from pathlib import Path

def digest(data): return hashlib.sha256(data).hexdigest()

def delta(stock,model):
    old=stock.splitlines(keepends=True);new=model.splitlines(keepends=True)
    changes=[[i,j,base64.b64encode(b''.join(new[a:b])).decode()] for op,i,j,a,b in difflib.SequenceMatcher(a=old,b=new,autojunk=False).get_opcodes() if op!='equal']
    return dict(stock_sha256=digest(stock),output_sha256=digest(model),edits=changes)

def rebuild(stock,changes):
    if digest(stock)!=changes['stock_sha256']:raise ValueError('TI source hash differs')
    lines=stock.splitlines(keepends=True)
    for i,j,coded in reversed(changes['edits']):lines[i:j]=[base64.b64decode(coded)]
    result=b''.join(lines)
    if digest(result)!=changes['output_sha256']:raise ValueError('reconstructed model hash differs')
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('stock','changes','destination'):p.add_argument(n,type=Path)
    a=p.parse_args();a.destination.write_bytes(rebuild(a.stock.read_bytes(),json.loads(a.changes.read_text())))

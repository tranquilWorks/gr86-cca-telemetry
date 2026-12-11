"""Rebind the 30 known clock and load switching inputs to the current upper feedback trim."""
import argparse,hashlib,json,shutil
from pathlib import Path
from native import read,verify,value

def bind(cad,old,out):
    parts=read(cad/'candidate.xml');verify(parts,json.loads((cad/'contract.json').read_text()))
    assert parts['R171'][1]=='TNPW060369K8BEEA' and value(parts,'R171')==69800
    hashes={r['case']:r['deck_sha256'] for r in json.loads((old/'fitted-fixtures.json').read_text())}
    result=[]
    for key,sha in hashes.items():
        p=old/key;buf=p.read_bytes();assert hashlib.sha256(buf).hexdigest()==sha
        src=buf.decode();needle='Rparallel rail fb 66500.0';assert src.count(needle)==1
        q=out/key;q.parent.mkdir(parents=True,exist_ok=True)
        q.write_text(src.replace(needle,f'Rparallel rail fb {value(parts,"R171")}'))
        for name in ('.spiceinit','vendor.lib'):shutil.copyfile(p.parent/name,q.parent/name)
        result.append(dict(case=key,original=sha,deck=hashlib.sha256(q.read_bytes()).hexdigest()))
    assert len(result)==30
    (out/'binding.json').write_text(json.dumps(result,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('cad','old','out'):p.add_argument(name,type=Path)
    bind(**vars(p.parse_args()))

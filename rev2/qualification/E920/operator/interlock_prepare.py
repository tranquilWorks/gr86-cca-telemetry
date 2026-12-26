"""Stage A08 scope indices without altering a capture, signed run or existing archive."""
import argparse
import csv
from hashlib import sha256
from itertools import groupby
import json
from pathlib import Path
import re
import os
import tempfile

import interlock as gate
from interlock import check

HEAD=['phase','slot','raw','speed_khz','stimulus','mode','trigger_nv',*gate.MEASURE,*gate.veto.FIELDS]


def number(value):
    check(type(value) is str and re.fullmatch(r'0|-?[1-9][0-9]{0,12}',value),'integer required')
    return int(value)


def dump(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def copy_raw(src,out):
    check(src.is_file() and not src.is_symlink() and src.stat().st_nlink==1,'raw input')
    key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    h=sha256()
    with tempfile.NamedTemporaryFile(dir=out,delete=False) as tmp,src.open('rb') as fp:
        before=key(os.fstat(fp.fileno()))
        while chunk:=fp.read(1024*1024):
            tmp.write(chunk)
            h.update(chunk)
        check(tmp.tell()>0,'empty input')
        check(before==key(os.fstat(fp.fileno()))==key(src.stat(follow_symlinks=False)),
              'input changed')
    digest=h.hexdigest()
    path=out/(digest+'.scope')
    check(not path.exists(),'repeated capture')
    Path(tmp.name).rename(path)
    return digest


def write(root,name,data):
    with (root/name).open('xb') as fp:
        fp.write(data)


def stage(run,summary,output):
    check(output.is_absolute() and output.resolve()==output and not output.exists(),'fresh directory required')
    meta=json.loads(run.read_text(),object_pairs_hook=gate.unique)
    token=meta['artifacts']['interruption_review']['acquisition_id']
    check(type(token) is str and re.fullmatch('[0-9a-f]{32}',token) and int(token,16)
          and all(meta[k] for k in gate.BIND),'missing unit identity')
    check(not output.is_relative_to(run.parent) and not output.is_relative_to(summary.parent)
          and not output.is_relative_to(Path(__file__).resolve().parents[4]),'separate staging root')
    # The staging service reviews and registers a fresh output as a unit.
    # Finish all checks before moving any files. Write the index list last.
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp,summary.open(newline='') as src:
        root=Path(tmp)
        reader=csv.DictReader(src,strict=True)
        check(reader.fieldnames==HEAD,'CSV headings')
        names=set()
        indices={}
        seen=set()
        for phase,rows in groupby(reader,lambda r:r['phase']):
            check(list(indices)+[phase]==gate.CUTS[:len(indices)+1],'phase order')
            ident=gate.identify(meta,token,phase)
            cases=[]
            for key,tests in groupby(rows,lambda r:tuple(r[k]for k in HEAD[1:7])):
                slot,name,speed,stim,mode,trigger=key
                check(number(slot)==len(cases) and name not in names and
                      re.fullmatch('[A-Za-z0-9][A-Za-z0-9_.-]*',name),'slot or file')
                names.add(name)
                sha=copy_raw(summary.parent/name,root)
                events=[]
                for row in tests:
                    check(None not in row,'extra columns')
                    fields=list(gate.MEASURE)
                    if stim in gate.veto.TRIGGERS:
                        fields.extend(gate.veto.FIELDS)
                    else:
                        check(all(row[k]=="" for k in gate.veto.FIELDS),"misplaced veto fields")
                    events.append({k:number(row[k])for k in fields})
                cases.append(dict(speed_khz=number(speed),stimulus=stim,mode=mode,
                                  trigger_nv=number(trigger),raw_sha256=sha,events=events))
            data=dump(dict(identity=ident,cases=cases))
            index=sha256(data).hexdigest()
            write(root,index+'.json',data)
            for i,c in enumerate(cases):
                write(root,c['raw_sha256']+'.owner.json',dump(dict(index=index,slot=i)))
            gate.bundle(root,ident,index,seen)
            indices[phase]=index
        check(list(indices)==gate.CUTS and len(seen)==42,'scope inventory')
        output.mkdir(mode=0o700)
        # File names were derived only from digests and constant suffixes.
        for path in root.iterdir():
            path.rename(output/path.name)
        write(output,'indices.json',dump(indices))
    return indices


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    argv=parser.add_subparsers(dest='op',required=True)
    argv.add_parser('headings',help='print the ordered CSV headings')
    build=argv.add_parser('stage',help='check and stage a fresh A08 evidence set')
    for name in ('run','summary','output'):
        build.add_argument(name,type=Path)
    args=parser.parse_args()
    if args.op=='headings':
        print(','.join(HEAD))
    else:
        print(dump(stage(args.run.resolve(),args.summary.resolve(),args.output)).decode(),end='')

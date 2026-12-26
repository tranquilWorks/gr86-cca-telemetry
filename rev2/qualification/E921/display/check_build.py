"""Compare two fresh outputs of each BOX build. Does not issue or flash them."""
import argparse
import hashlib
import json
from pathlib import Path
import re

home=Path(__file__).resolve().parent
root=home.parent
protocol=root/'firmware-source/firmware/rev1/cca_telemetry/src/protocol'
trace=root/'bench/first-article/trace'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sources():
    files=[home/'build.sh',*sorted((home/'dash').iterdir()),
           *(protocol/k for k in ('frame.h','frame.cpp','rev1_wire.h'))]
    return {str(p.relative_to(root)):sha(p) for p in files if p.is_file()}


def compare(stem,a,b):
    def name(d,k):
        return d/(stem+'.ino.'+k)
    files={}
    for k in ('bin','elf','bootloader.bin','partitions.bin','merged.bin'):
        x,y=name(a,k),name(b,k)
        assert x.read_bytes()==y.read_bytes(),k
        print(sha(x),x.name,'both clean builds')
        files[k]=sha(x)
    # Link maps contain the absolute temporary build directory. Restrict the
    # substitution to that single path and compare every remaining byte.
    def linkmap(d):
        raw=name(d,'map').read_bytes()
        prefix,=set(re.findall(rb'/[^ \n\t]+?/tmp\.[a-zA-Z0-9]+/build/',raw))
        return raw.replace(prefix,b'<build>/')
    assert linkmap(a)==linkmap(b)
    print('PASS link map after replacing the temporary build path',stem)
    assert name(a,'bin').read_bytes()[176:208].hex()==files['elf']
    assert files['partitions.bin']==sha(root/'checks/images/dash.ino.partitions.bin')
    return files


def main(args):
    assert __debug__ and len({p.resolve() for p in (args.a,args.b,args.c,args.d)})==4
    issued=compare('dash',args.a,args.b)
    observed=compare('observe',args.c,args.d)
    assert issued['bin']==sha(root/'checks/images/dash.ino.bin')
    assert observed['bin']!=issued['bin']
    assert observed['bin']==sha(trace/'GR86RX10-bench-only.bin')
    assert sha(args.c/'profile.json')==sha(args.d/'profile.json')==sha(trace/'profile.json')
    profile=json.loads((trace/'profile.json').read_bytes())
    assert observed['bin']==profile['application_sha256']
    assert observed['elf']==profile['elf_sha256']
    assert observed['partitions.bin']==profile['partition_sha256']
    print(sha(trace/'profile.json'),'observer profile in both clean builds')
    (args.output/'issued.json').write_text(json.dumps(dict(role='issued',files=issued,sources=sources()),indent=2)+'\n')
    print('PASS distinct applications, embedded ELF fingerprints and frozen partitions')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for s in 'abcd':
        p.add_argument(s,type=Path)
    p.add_argument('output',type=Path)
    main(p.parse_args())

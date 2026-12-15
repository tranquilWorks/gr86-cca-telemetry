"""Cross-check build identity and ESP flash allocation without flashing a unit."""
import hashlib,struct,sys,json,re
from pathlib import Path
home=Path(__file__).resolve().parents[1]
src=home/'firmware-source/firmware/rev1'
sys.path.insert(0,str(src/'tools'))
from build_source_id import digest
key=digest()
manifest=json.load(open(src/'SOURCE_MANIFEST.json'))
assert manifest['input_sha256']==key and 'profile 7' in manifest['target']
assert '-DGR86_E9' in (src/'build.sh').read_text()
build=(home/'checks/builds.txt').read_text()
assert key in build
for i,name in enumerate(['cca_telemetry','dash']):
    p=home/'checks/images'
    app=(p/(name+'.ino.bin')).read_bytes()
    table=(p/(name+'.ino.partitions.bin')).read_bytes()
    assert app[0]==0xe9 and hashlib.sha256(app[:-32]).digest()==app[-32:]
    end=0
    partitions={}
    for off in range(0,len(table),32):
        magic,kind,sub,start,size,label,flags=struct.unpack_from('<HBBII16sI',table,off)
        if magic==0xebeb:
            assert hashlib.md5(table[:off]).digest()==table[off+16:off+32]
            break
        assert magic==0x50aa and start>=end and start+size<=8*1024*1024
        end=start+size
        partitions[label.rstrip(b'\0')]=start,size
    else:raise ValueError('partition table missing digest')
    assert partitions[b'app0']==(0x10000,0x330000) and partitions[b'app1']==(0x340000,0x330000)
    used=int(re.findall('Sketch uses ([0-9]+)',build)[i])
    assert used<len(app)<=0x330000
    print(name,'program',used,'image',len(app),'slot',0x330000,'SHA256',hashlib.sha256(app).hexdigest())
    if not i:
        source=bytes.fromhex(key[:16])[::-1]
        assert app.count(source)==1
        print('Logger source',key[:16],'at',app.index(source))

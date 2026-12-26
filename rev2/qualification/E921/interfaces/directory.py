"""Challenge both directory advances with properly encoded and correlated replies."""
from pathlib import Path
from importlib.util import spec_from_file_location,module_from_spec
import sys
E=Path(__file__).resolve().parents[1]
TOOLS=Path('firmware-source/firmware/rev1/tools')
sys.path.insert(0,str(E/TOOLS))
from download import Reader,wire

N=b'01234567.GR1'
Z=bytes(12)
class Directory:
    def __init__(self,rows):
        self.rows=list(rows)
        self.calls=0
    def write(self,data):
        f=wire.decode_frame(data)
        p=f.payload
        assert p[1]==int(self.calls>0) and len(p)==24 and p[8:]==bytes(16)
        self.calls+=1
        status,name,offset,tail=self.rows.pop(0)
        payload=b'\1'+bytes([status])+p[2:8]+name+offset.to_bytes(4,'little')+tail
        self.reply=wire.encode_frame(wire.Frame(wire.MessageType.FILE_REPLY,9,0,payload,wire.FLAG_RESPONSE))
    def read_until(self,*_):
        f=self.reply
        self.reply=None
        assert f
        return f

entry,skip,eof=(0,N,0,b''),(3,Z,0,b''),(2,Z,0,b'')
if __name__=='__main__':
    assert __debug__
    spec=spec_from_file_location('before',E.with_name('E920')/TOOLS/'download.py')
    old=module_from_spec(spec)
    spec.loader.exec_module(old)
    tests=0
    for prefix in ([],[skip]):
        for bad in ((0,b'12345678.000',0,b''),(0,N,1,b''),(0,N,0,b'a'),
                    (3,N,0,b''),(3,Z,1,b''),(3,Z,0,b'a'),
                    (2,N,0,b''),(2,Z,1,b''),(2,Z,0,b'a')):
            rows=prefix+[bad,eof]
            assert list(old.Reader(Directory(rows)).names())==([bad[1].decode()] if not bad[0] else [])
            try:list(Reader(Directory(rows)).names())
            except (ValueError,IOError):tests+=1
            else:raise AssertionError(('accepted invalid directory',bad))
    assert list(Reader(Directory([skip,entry,skip,eof])).names())==[N.decode()]
    assert list(Reader(Directory([eof])).names())==[]
    for bad in ([entry,entry,eof],[(1,Z,0,b''),eof]):
        try:list(Reader(Directory(bad)).names())
        except (ValueError,IOError):tests+=1
        else:raise AssertionError('accepted refused or repeated entry')
    print('USB directory controls 2 healthy and',tests,'adverse')

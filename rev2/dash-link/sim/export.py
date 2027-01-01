"""Export unmodified panel pixel captures from the host test as RGB PNGs."""
import struct,sys,zlib
from pathlib import Path
def chunk(tag,b):
    return struct.pack('>I',len(b))+tag+b+struct.pack('>I',zlib.crc32(tag+b))
def rgb(c):
    return bytes(((c>>11)*255//31,((c>>5)&63)*255//63,(c&31)*255//31))
palette=list(map(rgb,range(65536)))
out=Path(sys.argv[2])
out.mkdir(parents=True,exist_ok=True)
for path in Path(sys.argv[1]).glob('*.rgb565'):
    p=path.read_bytes()
    assert len(p)==768000
    data=b''.join(b'\0'+b''.join(palette[n] for n in struct.unpack_from('<800H',p,row*1600)) for row in range(480))
    (out/(path.stem+'.png')).write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',800,480,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(data))+chunk(b'IEND',b''))

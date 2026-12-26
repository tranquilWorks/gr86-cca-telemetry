"""Read immutable files over E9 USB CDC. Install pyserial only for real hardware."""
import argparse
import hashlib
from pathlib import Path
import re
import secrets
import struct
import sys
import time
import read_session
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"protocol"))
import rev1_codec as wire

NAME=re.compile(r"[0-9A-F]{8}\.(?:GR1|(?!000)[0-9A-F]{3})")
class Reader:
    def __init__(self,port):
        self.port=port
        self.token=secrets.randbits(32)

    def call(self,op,name="",offset=0):
        if op==2 and not NAME.fullmatch(name):
            raise ValueError(name)
        self.token=(self.token+1)&0xffffffff
        data=struct.pack("<BB2xI12sI",1,op,self.token,name.encode("ascii"),offset)
        request=wire.Frame(wire.MessageType.FILE_REQUEST,self.token,0,data,wire.FLAG_REQUEST_REPLY)
        self.port.write(wire.encode_frame(request))
        deadline=time.monotonic()+4
        while time.monotonic()<deadline:
            try:
                frame=wire.decode_frame(self.port.read_until(b"\0",300))
            except wire.ProtocolError:
                continue
            p=frame.payload
            if (frame.message_type!=wire.MessageType.FILE_REPLY or frame.flags!=wire.FLAG_RESPONSE or
                    len(p)<24 or p[0]!=1 or p[2:8]!=data[2:8]):
                continue
            if p[1] not in (0,2,3) or (op==2 and (p[1]==3 or p[8:24]!=data[8:] or
                    (p[1]==0)!=(len(p)>24))):
                raise IOError("media changed, refused or invalid response")
            if op in (0,1) and (len(p)!=24 or any(p[20:]) or (p[1] and any(p[8:20]))):
                raise IOError("malformed directory reply")
            return p[1],p[8:20].decode("ascii"),p[24:]
        raise TimeoutError("USB timeout. Restart listing or download to a new directory.")

    def names(self):
        op=0
        seen=set()
        while True:
            status,name,_=self.call(op)
            if status==2:
                return
            if not status:
                if not NAME.fullmatch(name) or name in seen:
                    raise ValueError("invalid directory")
                seen.add(name)
                yield name
            op=1

    def save(self,name,directory):
        dest=directory/name
        if not NAME.fullmatch(name) or dest.exists():
            raise ValueError(name)
        partial=directory/(name+".partial")
        digest=hashlib.sha256()
        with partial.open("xb") as f:
            while True:
                status,_,data=self.call(2,name,f.tell())
                if status==2:
                    break
                if f.tell()+len(data)>1<<30:
                    raise IOError("segment size")
                f.write(data)
                digest.update(data)
        with partial.open("rb") as f:
            if f.read(3) not in (b"GH1",b"GH2"):
                raise ValueError("missing header")
            f.seek(0)
            segment=0 if name.endswith(".GR1") else int(name[-3:],16)
            identity=read_session.FamilyState(filename_family=name[:8],next_segment=segment)
            if read_session.read(f,None,None,family=identity):
                raise ValueError("torn or corrupt recording retained as .partial")
        dest.hardlink_to(partial)
        partial.unlink()
        return digest.hexdigest()

if __name__=="__main__":
    import serial
    p=argparse.ArgumentParser()
    p.add_argument("port")
    p.add_argument("--family",help="8 uppercase hex digits. Otherwise list only.")
    p.add_argument("--output",type=Path)
    args=p.parse_args()
    with serial.Serial(args.port,115200,timeout=.25,write_timeout=2) as port:
        reader=Reader(port)
        files=list(reader.names())
        if not args.family:
            print(*files,sep="\n")
        else:
            if args.family+".GR1" not in files or not args.output:
                p.error("closed family and new output directory required")
            args.output.mkdir()
            for file in files:
                if file.startswith(args.family+"."):
                    print(reader.save(file,args.output),file)
            first=args.output/(args.family+".GR1")
            with first.open("rb") as stream:
                sys.exit(read_session.read_family(first,stream,None,None))

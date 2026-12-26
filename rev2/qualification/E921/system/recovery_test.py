"""Test recovery with recording identities, resealed semantic errors and real torn writes."""
from pathlib import Path
import contextlib,hashlib,io,json,struct,subprocess,sys,zlib
E=Path(__file__).resolve().parents[1]
TOOLS=Path("firmware-source/firmware/rev1/tools")
sys.path.insert(0,str(E/TOOLS))
import read_session as gr
from download import Reader,wire
from session_timing import TimingReport


class Link:
    """Frame-level USB stand-in. Deliver a stale token ahead of the current one."""
    def __init__(self,name,data,bad=False):
        self.name,self.data,self.bad=name.encode(),data,bad
        self.offset=0
    def write(self,b):
        r=wire.decode_frame(b)
        assert r.message_type==wire.MessageType.FILE_REQUEST and r.flags==wire.FLAG_REQUEST_REPLY
        p=r.payload
        assert p[:4]==b'\1\2\0\0' and p[8:20]==self.name
        assert int.from_bytes(p[20:24],'little')==self.offset
        sent=self.data[self.offset:self.offset+232]
        self.offset+=len(sent)
        def answer(n):
            d=bytes([1,0 if sent else 2])+p[2:4]+struct.pack('<I',n&0xffffffff)+p[8:]+sent
            if self.bad:d=d[:20]+bytes([d[20]^1])+d[21:]
            return wire.encode_frame(wire.Frame(wire.MessageType.FILE_REPLY,7,0,d,wire.FLAG_RESPONSE))
        self.frames=[answer(r.sequence),answer(r.sequence-1)]
    def read_until(self,*args):
        return self.frames.pop()


def replay(source,path):
    f=source.name
    data=source.read_bytes()
    offset=next(i for i in range(64,len(data),32) if data[i:i+3]==b'GT2')
    prefix=data[:offset]
    raw=[data[i:i+28] for i in range(offset,offset+128,32)]
    assert [r[:3] for r in raw]==[b'GT2',b'GL1',b'GV1',b'GZ1']
    assert raw[-1][3]==1
    def reseal(parts,head=prefix):
        out=head
        prev=head[4:8] if len(head)==64 else head[-4:]
        for body in parts:
            assert len(body)==28
            prev=struct.pack('<I',zlib.crc32(prev+body))
            out+=body+prev
        return out
    def edit(row,at,value,kind='I'):
        b=bytearray(row)
        struct.pack_into('<'+kind,b,at,value)
        return bytes(b)
    full=reseal(raw)
    assert full==data[:offset+128]
    seq,t=struct.unpack_from('<IQ',raw[0],4)
    def decision(advance,at,keep):
        q=edit(raw[3],4,seq+advance)
        return edit(edit(q,8,t+at,'Q'),3,int(keep),'B')
    late=reseal(raw+[decision(4,150000,False)])
    trial=path/'challenge'
    trial.mkdir()
    candidate=trial/f
    def cli(tree,blob):
        candidate.write_bytes(blob)
        copy=path/'copy'
        copy.unlink(missing_ok=True)
        p=subprocess.run([sys.executable,'-B',tree/TOOLS/'read_session.py',candidate,'--family',
                          '--recover',copy,'--timing'],capture_output=True)
        return p.returncode,copy.read_bytes(),json.loads(p.stdout)['rmc'],p.stderr
    torn=full[:offset+32]
    old=E.with_name("E920")
    rc,copy,report,_=cli(old,torn)
    assert rc==0 and copy==torn and report["records"]==1
    assert cli(old,late)[2]['valid_fix_epochs']==1
    count=0
    for n in range(1,96):
        sample=full[:offset+n]
        prefix_out=io.BytesIO()
        rows=io.StringIO()
        timing=TimingReport()
        state=gr.FamilyState(filename_family=source.stem)
        with contextlib.redirect_stderr(io.StringIO()):
            assert gr.read(io.BytesIO(sample),prefix_out,rows,timing,state)==1
        assert prefix_out.getvalue()==prefix and 'rmc_' not in rows.getvalue()
        assert state.verified_bytes==offset and timing.rmc==0 and not timing.sequence_gaps
        count+=1
    rc,out,r,why=cli(E,torn)
    assert rc==1 and b'short RMC group' in why and out==prefix and r['records']==0
    invalid=[
        ([raw[1]],b'orphan RMC'),([raw[2]],b'orphan RMC'),
        ([raw[0],raw[2],raw[1]],b'inconsistent RMC'),
        ([raw[0],edit(raw[1],4,seq),raw[2]],b'inconsistent RMC'),
        ([raw[0],raw[1],edit(raw[2],8,t-1,'Q')],b'inconsistent RMC'),
        ([raw[0],raw[1],edit(raw[2],24,12345)],b'inconsistent RMC'),
        ([edit(raw[0],3,0,'B'),*raw[1:]],b'inconsistent RMC'),
        ([raw[0],edit(raw[1],3,2,'B'),raw[2]],b'invalid flags')]
    for mutated,marker in invalid:
        rc,out,r,why=cli(E,reseal(mutated))
        assert rc==1 and out==prefix and marker in why and r['records']==0,(marker,why)
        count+=1
    corrupt=bytearray(full)
    corrupt[offset+63]^=1
    rc,out,r,why=cli(E,corrupt)
    assert rc==1 and out==prefix and b'CRC mismatch' in why and r['records']==0
    count+=1
    wrap=reseal([edit(b,4,(0xfffffffe+i)&0xffffffff) for i,b in enumerate(raw)],prefix[:64])
    gga=struct.pack('<3sBIQIiBHB',b'GG1',0,seq+4,t+500000,struct.unpack_from('<I',raw[0],20)[0],gr.MISSING,0xff,0xffff,0)
    for blob,want in [(wrap,1),(full,1),(full[:-32],0),(late,0),(reseal(raw+[gga]),0),
                      (reseal(raw+[edit(gga,8,t+500001,'Q')]),1),
                      (reseal(raw+[decision(4,150000,False),decision(5,150001,True)]),None),
                      (reseal(raw+[decision(4,500006,False)]),None),
                      (reseal(raw[:3]+[edit(raw[3],16,20260811)]),None)]:
        rc,out,r,why=cli(E,blob)
        assert not rc and not why and blob==out and r['valid_fix_epochs']==want,(r,want,why)
        count+=int(want!=1)
    # The exact desktop binary export used in the gap inspector must also
    # use the candidate reader and must blank retracted coordinates.
    for n,blob in enumerate([full,torn,late]):
        candidate.write_bytes(blob)
        root=path/f'export{n}'
        d=subprocess.run([sys.executable,'-B',E/'desktop/reconstruct.py',trial,root],capture_output=True)
        assert d.returncode==(n>0),(d.returncode,d.stderr)
        dest=root/('000-'+source.stem)
        report=json.loads((dest/'manifest.json').read_text())
        assert report['decoder']=='E9.21' and report['segments'][0]['valid_bytes']==(offset if n==1 else len(blob))
        positions=[row for row in map(json.loads,(dest/'timeline.jsonl').read_text().splitlines())
                   if row['kind']=='rmc_position']
        if n==1: assert not positions and report['segments'][0]['tail_bytes']==32
        elif n==2: assert positions[0]['latitude_deg'] is None and not positions[0]['fix_valid']
        else: assert positions[0]['latitude_deg']==33.5 and positions[0]['fix_valid']
    for n,(filename,blob) in enumerate([(f,data),(f,torn),(f,corrupt),('11111111.GR1',data),
                                        (f[:-3]+'001',data),(f,data)]):
        wd=path/f'download{n}'
        wd.mkdir()
        dest=wd/filename
        with contextlib.redirect_stderr(io.StringIO()):
            reader=Reader(Link(filename,blob,n==5))
            try:digest=reader.save(filename,wd)
            except (ValueError,IOError) as err:
                assert n>0 and not dest.exists()
                assert ('invalid response' if n==5 else 'torn or corrupt') in str(err)
                assert (wd/(filename+'.partial')).read_bytes()==(b'' if n==5 else blob)
                count+=1
            else:assert n==0 and dest.read_bytes()==data and digest==hashlib.sha256(data).hexdigest()
    print(f'PASS {count} adverse tests. USB file transfer, retractions, prefix boundaries and historical false acceptances.')

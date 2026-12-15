"""Round-trip MCP receive objects and corrupt/cut complete and fragmented GR1 frames."""
import contextlib
import io
import json
import pathlib
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

REV=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REV/'tools'))
import read_session

CODE=r"""
#include "can2_record.h"
#include <cassert>
#include <cstdio>
using namespace recording;
void emit(Record r,uint32_t seq){rev1_put_u32(r.data()+4,seq);seal(r);assert(fwrite(r.data(),1,32,stdout)==32);}
int main(){
 emit(headerRecord(0,0x88,true),0);uint32_t seq=0xfffffff8;
 unsigned example=0;
 for(unsigned fd=0;fd<2;++fd) for(unsigned ide=0;ide<2;++ide) for(unsigned dlc=0;dlc<16;++dlc){
   uint8_t object[76]{};
   uint32_t id=ide?0x1abcde:0x123;
   rev1_put_u32(object,ide?(id>>18)|((id&0x3ffff)<<11):id);
   rev1_put_u32(object+4,dlc|(ide?16:0)|(fd?0x1c0:0));
   rev1_put_u32(object+8,example*10000);
   for(unsigned i=0;i<64;++i)object[12+i]=i+example;
   Can2Frame frame;assert(parseRxObject(object,frame));
   Record group[7];unsigned n=can2Records(frame,example+1000,19,example==0,group);
   for(unsigned j=0;j<n;++j)emit(group[j],seq++);
   ++example;
 }
 uint8_t object[76]{};Can2Frame frame;
 rev1_put_u32(object+4,0xaf);assert(!parseRxObject(object,frame));
 rev1_put_u32(object+4,0x40);assert(!parseRxObject(object,frame));
 rev1_put_u32(object+4,0x2f);assert(parseRxObject(object,frame) && !frame.size && frame.dlc==15);
 Record group[7];assert(can2Records(frame,9999,20,true,group)==1);emit(group[0],seq++);
}
"""

def recover(raw):
    dst=io.BytesIO()
    result=io.StringIO()
    with contextlib.redirect_stderr(io.StringIO()):
        rc=read_session.read(io.BytesIO(raw),dst,result)
    return rc,dst.getvalue(),[json.loads(line) for line in result.getvalue().splitlines()]


class Can2StorageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as temp:
            exe=pathlib.Path(temp)/'emit'
            subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror','-fsanitize=undefined',
                            '-I',str(REV/'cca_telemetry/src/recording'),'-x','c++','-','-o',str(exe)],input=CODE,text=True,check=True)
            cls.raw=subprocess.check_output([exe])

    def test_real_frames(self):
        rc,verified,rows=recover(self.raw)
        self.assertEqual((rc,verified,len(rows)),(0,self.raw,66))
        lengths=[0,1,2,3,4,5,6,7,8,12,16,20,24,32,48,64]
        for i,row in enumerate(rows[1:-1]):
            dlc=i%16
            fd=i>=32
            ide=(i//16)%2!=0
            length=lengths[dlc] if fd else min(8,dlc)
            self.assertEqual((row['fd'],row['brs'],row['esi'],row['extended'],row['dlc'],row['can_id']),
                             (fd,fd,fd,ide,dlc,'0x1ABCDE' if ide else '0x123'))
            self.assertEqual(row['data_hex'],bytes(range(i,i+length)).hex())
            self.assertEqual((row['controller_us'],row['generation'],row['discontinuity']),(i*10000,19,i==0))
        self.assertTrue(rows[-1]['rtr'])
        self.assertEqual(rows[-1]['data_hex'],'')

    def test_last_full_payload_every_torn_byte(self):
        # Drop the terminal RTR; the preceding frame is 64 bytes in six chunks.
        raw=self.raw[:-32]
        prefix=raw[:-224]
        for cut in range(1,224):
            rc,verified,rows=recover(raw[:len(prefix)+cut])
            self.assertEqual((rc,verified),(1,prefix))
            self.assertFalse(any(row.get('mono_us')==1063 for row in rows))

    def test_invalid_chunks_with_valid_crc(self):
        raw=self.raw[:-32]
        prefix=raw[:-224]
        for offset in (0,3,4,8,27):
            corrupt=bytearray(raw)
            corrupt[len(raw)-32+offset]^=0x01
            struct.pack_into('<I',corrupt,len(raw)-4,zlib.crc32(corrupt[-32:-4]))
            rc,verified,_=recover(corrupt)
            self.assertEqual((rc,verified),(1,prefix))
        rc,verified,_=recover(self.raw[:32]+self.raw[-64:-32])
        self.assertEqual((rc,verified),(1,self.raw[:32]))


if __name__=='__main__':
    unittest.main()

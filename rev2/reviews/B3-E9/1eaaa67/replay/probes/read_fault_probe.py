"""Run with python3 -B /path/to/read_fault_probe.py from the repo root or E920.

Test whether a reported hard EIO opening a closed session for USB transfer is
treated as a terminal storage fault. Uses the E920 worker fixture and its
temporary filesystem only. The write-fault path is a positive control.
"""
import csv
from pathlib import Path
import subprocess
import sys
import tempfile

if not __debug__ or len(sys.argv)!=1:
    raise SystemExit("Run without arguments, assertions enabled.")
here=Path.cwd()
if (here/'rev2/qualification/E920').is_dir():
    here/='rev2/qualification/E920'
sys.path.insert(0,str(here/'recorder'))
import recovery as r
src=r.adapter.split('void observe(){')[0]
key=' return __real_fopen(path+8,mode);'
assert src.count(key)==1
src=src.replace(key,r'''
 assert(media::valid() && session.load()==1 && pg() && !openNow());
 if(scenario=="read-eio"){
    errno=EIO;
    printf("INJECT,%u,fopen,%d\n",now(),errno);
    return nullptr;
 }
''' + key)
src+=r"""
int replyCode=-1;
void observe(){
 if(now()==1800 && scenario!="io"){
    assert(activeSession()==1 && activeMark().first);
    uint8_t req[24]={1,2};
    memcpy(req+8,"AABBCCDD.GR1",12);
    assert(requestFile(req,sizeof(req)));
 }
 if(now()==1850 && scenario!="io"){
    uint8_t reply[256]={};
    const auto n=collectFile(reply);
    assert(n>=24);
    replyCode=reply[1];
    printf("REPLY,%u,%zu,%d\n",now(),n,replyCode);
 }
 if(now()==1880 || now()==3450){
    uint8_t h[32]{};
    storageStatus(h,42);
    printf("RESULT,%s,%u,%d,%u,%u,%u,%d,%u,%u\n",scenario.c_str(),now(),replyCode,h[1],h[2],
           writeErrors.load(),lastMediaError.load(),activeSession(),unsigned(socketPower));
    if(now()==3450)throw Finished{};
 }
}
int main(int argc,char** argv){
 assert(argc==2);
 scenario=argv[1];drop=2000;rise=2020;
 recording::identify(0x123456,0xabcdef,5);
 recording::begin();
 try{callback(nullptr);return 2;}catch(const Finished&){}
}
"""
with tempfile.TemporaryDirectory() as td:
    root=Path(td)
    r.build(root,src)
    print("case worker_ms USB_reply storage_state card_state errors last_errno active_session socket_power")
    for case in ("clean","read-eio","io"):
        path=root/case
        path.mkdir()
        prior=path/'AABBCCDD.GR1'
        prior.write_bytes(b'previous session')
        result=subprocess.check_output([root/'worker',case],cwd=path,text=True,timeout=10)
        assert prior.read_bytes()==b'previous session'
        rows=[row for row in csv.reader(result.splitlines()) if row[0]=='RESULT']
        assert len(rows)==2
        _,name,*fields=rows[0]
        print(name,*fields)
        print(*rows[1][1:])
        if case=='read-eio':
            assert ',fopen,5' in result
        assert list(map(int,fields))==dict(clean=[1880,0,2,1,0,0,1,1],io=[1880,-1,7,3,1,5,0,0],**{'read-eio':[1880,1,2,1,0,0,1,1]})[case]
        assert list(map(int,rows[1][2:]))==dict(clean=[3450,0,2,1,0,0,2,1],io=[3450,-1,7,3,1,5,0,0],**{'read-eio':[3450,1,2,1,0,0,2,1]})[case]
    print("PG falls 2000 through 2020 ms. No contact opening. EIO reading a closed file does not inhibit a remount.")

"""Exercise real wired services through resets with a running healthy recorder."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys,csv,subprocess,struct
P=Path(__file__).resolve().parent
E=P.parent
sys.path.insert(0,str(E/'recorder'))
import recovery as r
import rev1_codec as wire

def stage(folder,before):
    source=r.adapter.split("void observe(){")[0]
    for header in ('USB.h','USBCDC.h','tusb.h','driver/uart.h'):
        path=folder/header
        path.parent.mkdir(parents=True,exist_ok=True)
        path.touch()
    for marker,body in [
        ('int gpio_set_level(int pin,int level){','if(pin==board::rs485De){assert(!level);return ESP_OK;}'),
        ('int digitalRead(int pin){','if(pin==board::usbVbusValid)return hostPower?HIGH:LOW;'),
        ('void digitalWrite(int pin,int v){','if(pin==board::rs485De){assert(!v);return;}')]:
        assert source.count(marker)==1
        source=source.replace(marker,marker+body)
    hook='return __real_fopen(path+8,mode);'
    assert source.count(hook)==1
    source=source.replace(hook,'if(scenario=="slow" && now()>=1800 && now()<1900)tick(350);\n '+hook)
    source='static bool hostPower=false;\n'+source+(P/'links.cpp').read_text()
    if before:
        source='#define PREVIOUS_LINK\n'+source
        old=E.with_name('E920')/'firmware-source/firmware/rev1/cca_telemetry/src/protocol/ports.cpp'
        # Only the old link implementation changes. Use the same E9.22
        # board, worker and protocol definitions in both executions.
        previous=old.read_text().replace('#include "', '#include "protocol/')
        source=source.replace('#include "protocol/ports.cpp"',previous)
    r.build(folder,source,extra_wrap=('opendir',))

def unpack(raw):
    chunks=bytes.fromhex(raw).split(b'\0')
    assert not chunks.pop()
    frames=[wire.decode_frame(p+b'\0') for p in chunks]
    assert any(int(f.message_type)==1 for f in frames)
    assert any(int(f.message_type)==4 for f in frames)
    replies=[]
    for f in frames:
        if int(f.message_type)!=0x32:continue
        p=f.payload
        assert f.flags==wire.FLAG_RESPONSE and p[:4]==b'\1\0\0\0' and p[8:24]==b'AABBCCDD.GR1'+bytes(4),p
        token=struct.unpack_from('<I',p,4)[0]
        assert p[24:]==(b'' if token==4 else b'previous session')
        replies.append(token)
    return replies

def run(folder,before):
    cases={}
    names=('vbus','dtr','fast','late','fragment','partial-tx','slow')
    if not before:names+=('de-fail','write-fail')
    for name in names:
        p=folder/name
        p.mkdir()
        prior=p/'AABBCCDD.GR1'
        prior.write_bytes(b'previous session')
        cmd=subprocess.run([folder/'worker',name],cwd=p,text=True,capture_output=True,timeout=8)
        assert not cmd.returncode,(name,cmd.stderr[-400:],cmd.stdout[-150:])
        rows=list(csv.reader(cmd.stdout.splitlines()))
        def get(label):
            x,=[row[1:] for row in rows if row[0]==label]
            return x
        assert unpack(*get('FIRST'))==[2]
        assert prior.read_bytes()==b'previous session'
        cases[name]=unpack(*get('SECOND'))
        print(name,cases[name],get('UART'))
    return cases

if __name__=='__main__':
    assert __debug__
    for before in (True,False):
        with TemporaryDirectory() as scratch:
            root=Path(scratch)
            stage(root,before)
            results=run(root,before)
            if before:
                assert all(results[k]==[3,6] for k in ('vbus','dtr','fast','late'))
                assert results['fragment']==results['partial-tx']==[4,6]
                assert results['slow']==[3,4,6]
            else:
                assert all(x==[4,6] for x in results.values()),results
    print('USB reattach, file worker and half-duplex traffic',len(results))

"""Deterministic GR1 fixtures. Every sample and instrument identity here is synthetic."""
import datetime as dt, json,struct,tempfile,zlib,sys,csv,contextlib,io
from pathlib import Path
from reconstruct import run,Clock,gr
from download import Reader,wire
from analysis import evaluate
P=struct.pack
def record(magic,flags,seq,t,payload,prior=None):
    body=P('<3sBIQ',magic.encode(),flags,seq,t)+payload
    assert len(body)==28
    return body+P('<I',gr.record_checksum(body,prior))

class Writer:
    def __init__(self,root,session,boot=123):
        self.name=f'{session:08X}'
        self.boot=boot
        self.root=root
        self.seq=0
        self.chain=9
        self.start(0)

    def start(self,n):
        self.path=self.root/(self.name+('.GR1' if not n else f'.{n:03X}'))
        self.path.write_bytes(record('GH2',1,self.chain,10000,P('<III',1,2,7+2**17))+
               record('GB1',1,int(self.name,16),self.boot,P('<QHBB',5,n,3 if n else 1,0)))

    def add(self,magic,stamp,flags,*args,fmt='III'):
        data=record(magic,flags,self.seq,stamp,P('<'+fmt,*args),self.chain)
        self.seq+=1
        self.chain=int.from_bytes(data[-4:],'little')
        with self.path.open('ab') as f:f.write(data)

def create(root):
    root.mkdir()
    a=Writer(root,1)
    for i in range(26):
        if i==13:a.start(1)
        t=1000000*(i+1)
        date=20261214 if i<10 else 20261215
        a.add('GP1',t,1,1000000,1,(i+0xfffffff8)&0xffffffff)
        a.add('GT1',t+110000,1,date,(86390000+i*1000)%86400000,i)
        a.add('GL1',t+110000,1,332000000+900*i,-1120000000,i,fmt='iiI')
        a.add('GV1',t+110000,1,10000,0,i)
        a.add('GC1',t+115000,4,64,source(i),fmt='I8s')
        a.add('GC1',t+116000,5,0x345,bytes.fromhex('0000008082'),fmt='I8s')
        a.add('GC1',t+117000,6,0x139,bytes(5)+bytes([int(i%5==0)]),fmt='I8s')
        for k in range(10):
            now=t+125000+k*40000
            a.add('GI1',now,0,16,120,5000,8150,0,2,1,fmt='BhhhBHH')
            a.add('GA1',now,0,501,1,129,500,210,fmt='hBBIB3x')
            a.add('GA1',now+1000,4,900,1,193,500,208,fmt='hBBIB3x')
            a.add('GA1',now+4000,0,600,1,129,500,210,fmt='hBBIB3x')
            a.add('GJ1',now+2000,0,2000,1000,5)
            a.add('GW1',now+2000,1,501,900,42000+100*i,200000,fmt='hhiI')
            failed=(i,k)==(4,6)
            a.add('GO1',now+6000,int(failed),65535 if failed else 410+i,6000,999)
    a=Writer(root,2,124)
    a.add('GP1',1000000,1,1000000,1,1)
    a.seq+=2
    a.add('GP1',2000000,1,1000000,1,2)
    with a.path.open('ab') as f:f.write(b'GO1')
    a=Writer(root,3,125)
    a.start(2)

def source(i):
    return P('<HH',0,3000+i*10)

class Mock:
    def __init__(self,data):
        self.data=data
        self.name=b'00000001.GR1'
    def write(self,b):
        r=wire.decode_frame(b)
        p=r.payload
        status=0
        if p[1]==2:
            off=int.from_bytes(p[-4:],'little')
            data=self.data[off:off+232]
            status=0 if data else 2
            body=p[8:]+data
        else:
            status=2 if p[1] else 0
            body=self.name+bytes(4)
        out=bytes([1,status])+p[2:8]+body
        self.packet=wire.encode_frame(wire.Frame(wire.MessageType.FILE_REPLY,1,0,out,1))
        self.bad=True
    def read_until(self,*args):
        if self.bad:
            self.bad=False
            return self.packet[:-3]+b'\x01\x01\0'
        return self.packet

def test(root):
    create(root/'inputs')
    windows=[dict(block=0,start_us=1000000,end_us=5000000,label='lap A • turn 1'),
             dict(block=0,start_us=5000000,end_us=9000000,label='lap B • turn 1')]
    alignment=dict(matrix=[[1,0,0],[0,1,0],[0,0,1]],bias_mg=[0,0,0],version='sim1',unit='0000000000000005')
    results=run((root/'inputs').iterdir(),root/'out',100,alignment,windows)
    assert [r['review'] for r in results]==[False,True,True]
    ok,bad,missing=[root/'out'/r['folder'] for r in results]
    assert json.loads((bad/'manifest.json').read_text())['segments'][0]['tail_bytes']==3
    assert len(json.loads((bad/'manifest.json').read_text())['gaps'])==2
    assert json.loads((missing/'manifest.json').read_text())['unjoined']==['00000003.002']
    anchors=json.loads((ok/'anchors.json').read_text())['0']
    assert len(anchors)==25
    rows=[json.loads(s) for s in (ok/'timeline.jsonl').read_text().splitlines()]
    assert all(r['filter']['signal_code']==501 and r['inputs']['signal_us']==r['mono_us']-6000
               for r in rows if r['kind']=='oil')
    assert [r['psi'] for r in rows if r['kind']=='oil'].count(None)==1
    assert json.loads((ok/'comparisons.json').read_text())[0]['channels']['rpm']['n']==4
    assert 'sustained lateral' in (ok/'events.csv').read_text()
    masked=list(csv.DictReader((ok/'masked.csv').open()))
    assert len(masked)>10 and {r['verdict'] for r in masked}=={'reject','research only'}
    assert max(float(r['smooth_error_m']) for r in masked)<2
    assert '<path' in (ok/'trace.svg').read_text()
    for mode in ['void','duplicate','missing','delay','correction','unqualified','bad_count','reboot']:
        c=Clock(None if mode=='unqualified' else 100)
        sample=[r.copy() for r in rows if r['kind'] in ('rmc_utc','pps')][:4]
        if mode=='void':sample[1]['fix_valid']=False
        if mode=='duplicate':sample.append(sample[1])
        if mode=='missing':sample.pop(2)
        if mode=='delay':sample[1]['mono_us']+=500000
        if mode=='correction':sample[-1]['utc_ms_of_day']-=2000
        if mode=='bad_count':sample[2]['edges_since_service']=2
        if mode=='reboot':sample[2]['mono_us']=100
        for r in sample:c.add(r)
        c.finish()
        assert c.map(1600000)[0] is None,mode
    first=(root/'inputs/00000001.GR1').read_bytes()
    reader=Reader(Mock(first))
    assert list(reader.names())==['00000001.GR1']
    reader.save('00000001.GR1',root)
    assert (root/'00000001.GR1').read_bytes()==first
    with contextlib.redirect_stderr(io.StringIO()):
        try:Reader(Mock(first[:-1])).save('00000004.GR1',root)
        except ValueError:pass
        else:raise AssertionError()
    assert (root/'00000004.GR1.partial').exists()
    print('PASS GR1 boot/chain, midnight, rollover, 8 ambiguous time cases, intervening ADC, gaps, torn tail, missing segment, plots, comparisons, withheld fixes, USB CRC and partial preservation')
    print('Withheld points',len(masked),'worst straight-line smoother error (m)',max(float(r['smooth_error_m']) for r in masked))
    return windows,alignment

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:
        temp=Path(d)
        windows,alignment=test(temp)
        if '--examples' in sys.argv:
            import shutil
            here=Path(__file__).parent/'example'
            shutil.copytree(temp/'inputs',here/'inputs',dirs_exist_ok=True)
            for k,v in [('windows',windows),('alignment',alignment)]:
                (here/(k+'.json')).write_text(json.dumps(v,indent=2)+'\n')
            for p in (temp/'out').rglob('*'):
                if p.suffix in ('.svg','.json') or p.name=='masked.csv':
                    target=here/'expected'/p.relative_to(temp/'out')
                    target.parent.mkdir(exist_ok=True,parents=True)
                    shutil.copy(p,target)

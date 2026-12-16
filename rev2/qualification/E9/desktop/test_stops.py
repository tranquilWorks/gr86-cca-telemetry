"""Stop the current logger between consecutive observations and join two boots."""
from pathlib import Path
import csv,json,collections,subprocess,tempfile
from rmc_probe import src,code,Writer,run
from trip import coverage
code+=r'''
int main(int argc,char** argv) {
  char body[120]; unsigned start=atoi(argv[1]);
  int n=atoi(argv[2]);
  if(n==0) {
    // Keep running through an offline sample and two distinct mounts.
    for (int i=0; i<5; ++i) {
      recording::mount=i==0?0:i<=2?1:2;
      snprintf(body,sizeof(body),"GPRMC,00001%d.00,A,3345.0,N,11200.0,W,10,0,141226,,,A",i);
      sentence(body,1110000ULL+i*1000000ULL);
    }
    return 0;
  }
  for (int i=0; i<atoi(argv[2]); ++i) {
    snprintf(body,sizeof(body),"GPRMC,0000%02u.%d0,A,3345.0,N,11200.0,W,10,0,141226,,,A",start+i/10,i%10);
    sentence(body,1110000ULL+i*100000ULL);
  }
}
'''

with tempfile.TemporaryDirectory() as tmp:
    probe=Path(tmp)/'probe'
    subprocess.run(['c++','-std=c++17','-I',str(src),str(src/'gps_nmea.cpp'),str(src/'protocol/live.cpp'),'-x','c++','-','-o',probe],input=code,text=True,check=True)
    reconnect=subprocess.check_output([probe,'10','0'])
    assert [int.from_bytes(reconnect[i+24:i+28],'little') for i in range(0,len(reconnect),32)
            if reconnect[i:i+3]==b'GZ1']==[2,4]
    for count in range(101,112):
        paths=[]
        p=Path(tmp)/str(count)
        p.mkdir()
        for session in (1,2):
            data=subprocess.check_output([probe,str(10+20*(session-1)),str(count)])
            records=[data[i:i+32] for i in range(0,len(data),32)]
            assert collections.Counter(r[:3] for r in records)=={b'GT2':count,b'GL1':count,b'GV1':count,b'GZ1':count-1}
            w=Writer(p,session,120+session)
            events=[(1000000+i*1000000,'GP1',1,(1000000,1,1+i),'III') for i in range((count-1)//10+1)]
            for r in records:
                events.append((int.from_bytes(r[8:16],'little'),r[:3].decode(),r[3],(r[16:28],),'12s'))
            paths.append(w.path)
            for j,(t,typ,flag,payload,fmt) in enumerate(sorted(events,key=lambda e:e[0])):
                if j==52:
                    w.start(1)
                    paths.append(w.path)
                w.add(typ,t,flag,*payload,fmt=fmt)
        for phase in (100,None):
            out=p/str(phase)
            idx=run(paths,out,phase)
            assert len(idx)==2
            for row in idx:
                folder=out/row['folder']
                with (folder/'channels.csv').open() as f: rows=list(csv.DictReader(f))
                meta=json.loads((folder/'manifest.json').read_text())
                assert not row['review'] and not meta['gaps'] and len(meta['segments'])==2
                assert meta['unconfirmed_tail'][0]['epoch_id']==count
                assert len(rows)==count*3 and all(not r['value'] and 'unconfirmed' in r['quality'] for r in rows[-3:])
                timed=sum(bool(r['value']) for r in rows)
                assert timed==(3*(1+10*((count-2)//10)) if phase else 0),(timed,count)
            plan=json.loads((out/'trip-template.json').read_text())
            plan.update(trip='drive',unit='0000000000000005')
            for item in plan['sessions']:item['trip']='drive'
            gap,=coverage(out,plan)
            assert gap['duration_us']==((11000000 if count==101 else 10000000) if phase else None)
            print('GT2',count,'timed',timed,'of',len(rows),'gap us',gap['duration_us'])
    # Record boundary during write, short header during mount, incomplete CRC at sync.
    for stage,n in [('mount',30),('write',64+32*3),('sync',-1)]:
        prefix=Path(tmp)/stage
        prefix.mkdir()
        sample=prefix/paths[0].name
        sample.write_bytes(paths[0].read_bytes()[:n])
        assert run([sample],prefix/'out',100)[0]['review'],stage
    print('PASS 11 stop phases, two boots, rollover, no phase proof, cuts and remount')

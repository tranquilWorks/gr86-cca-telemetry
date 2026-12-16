from rmc_probe import src,code,Writer,run
import subprocess,tempfile,collections,json,csv
from pathlib import Path
test=code+r'''
int main(int argc,char** argv) {
  char body[120];
  int lag=atoi(argv[1]);
  for(int i=0;i<32;i++){
    snprintf(body,sizeof(body),"GPRMC,0000%02u.%d0,A,3345.0,N,11200.0,W,10,0,141226,,,A",10+i/10,i%10);
    sentence(body,4110000ULL+i*100000ULL);
    if(i==10+lag) {
      sentence(argc==3?"GNRMC,000011.00,V,,,,,,,,,,N":"GNRMC,000011.00,V,,,,,,,141226,,,N",4120000ULL+i*100000ULL);
      uint8_t m[12]; wired::sample(REV1_CH_LATITUDE,4120001ULL+i*100000ULL,m);
      assert(m[2]!=REV1_VALID);fprintf(stderr,"live valid %d duplicates %d backward %d\n",m[2]==REV1_VALID,g_gpsDuplicateRmcEpochs,g_gpsBackwardRmcEpochs);
    }
  }
}
'''
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp)
    probe=p/'probe'
    subprocess.run(['c++','-std=c++17','-I',str(src),str(src/'gps_nmea.cpp'),str(src/'protocol/live.cpp'),'-x','c++','-','-o',probe],input=test,text=True,check=True)
    for n in range(6):
        data=subprocess.check_output([probe,str(n%3)]+(["undated"] if n>=3 else []))
        records=[data[i:i+32] for i in range(0,len(data),32)]
        w=Writer(p,n+1,120+n)
        events=[(4000000+i*1000000,'GP1',1,(1000000,1,4+i),'III') for i in range(4)]
        for r in records:events.append((int.from_bytes(r[8:16],'little'),r[:3].decode(),r[3],(r[16:28],),'12s'))
        for t,typ,flag,payload,fmt in sorted(events,key=lambda e:e[0]):w.add(typ,t,flag,*payload,fmt=fmt)
        out=p/str(n)
        idx=run([w.path],out,100)
        with (out/idx[0]['folder']/'channels.csv').open() as f:rows=list(csv.DictReader(f))
        assert idx[0]['review'] and not rows[30]['value'] and 'withdrawn' in rows[30]['quality']
        assert any(r['value']=='33.75' for r in rows[33:]) and 'withdrawn' not in rows[33]['quality']
        print('PASS delayed void',n%3*100+10,'ms','undated' if n>=3 else 'dated')

    test=code+r'''
int main(){
  sentence("GPRMC,235959.90,A,3345.0,N,11200.0,W,10,0,141226,,,A",4110000);
  sentence("GPRMC,000000.00,A,3345.0,N,11200.0,W,10,0,151226,,,A",4210000);
  sentence("GNRMC,235959.90,V,,,,,,,151126,,,N",4220000);
  sentence("GNRMC,235959.90,V,,,,,,,141226,,,N",4230000);
  sentence("GPRMC,000000.10,A,3345.0,N,11200.0,W,10,0,151226,,,A",4310000);
  recording::mount=2;
  sentence("GNRMC,000000.00,V,,,,,,,151226,,,N",4320000);
}
'''
    subprocess.run(['c++','-std=c++17','-I',str(src),str(src/'gps_nmea.cpp'),str(src/'protocol/live.cpp'),'-x','c++','-','-o',probe],input=test,text=True,check=True)
    data=subprocess.check_output([probe])
    voids=[data[i:i+32] for i in range(0,len(data),32) if data[i:i+4]==b'GZ1\0']
    assert len(voids)==1 and int.from_bytes(voids[0][8:16],'little')==4230000
    print('PASS midnight, wrong day and delayed withdrawal after remount')

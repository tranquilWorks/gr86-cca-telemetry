"""Production parser, epoch tracker, INO branch through first three SD captures and live.cpp. Capture sealed by synthetic GR1 writer."""
from pathlib import Path
import csv,sys,tempfile,subprocess
sys.dont_write_bytecode=True
root=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(root/'desktop'))
from test_replay import Writer,run
src=root/'firmware-source/firmware/rev1/cca_telemetry/src'
ino=(src.parent/'cca_telemetry.ino').read_text()
def between(start,end):
    s=ino.index(start)
    return ino[s:ino.index(end,s)]
nmea=(src.parents[1]/'tests/test_gga_quality.py').read_text().split('PROGRAM = r"""')[1].split('int main()')[0]
code=nmea+r'''
#include <cstring>
gps::SolutionEpoch g_gpsSolutionEpoch; gps::GgaEpoch g_ggaEpoch;
bool g_gpsHaveRmcCadence=false, g_gpsConfigured=false,g_gpsValidFix=false;
int g_gps10HzIntervals=0,g_gpsDuplicateRmcEpochs=0,g_gpsReacquiredClocks=0,g_gpsBackwardRmcEpochs=0,g_gpsRmcSequence=0;
namespace diagnostics {void saturatingAdd(int& a,int b){a+=b;}}
namespace recording {void capture(const Record& r){assert(std::fwrite(r.data(),1,r.size(),stdout)==r.size());}}
uint64_t instant;
uint64_t esp_timer_get_time(){return instant;}
uint32_t millisSinceMidnight(int h,int m,int s,int ms){return (((h*60+m)*60+s)*1000+ms);}
void sentence(const char* body,uint64_t stamp){
 instant=stamp;
 std::string text=nmea(body); char* work=text.data(); bool parsed=false;
''' + between('  if (strstr(work, "GPRMC")','        if (rmc.has_time) {')+r'''
      }
    }
  }
 assert(parsed);
}
int main() {
 sentence("GPRMC,000010.00,A,3345.0,N,11200.0,W,10,0,141226,,,A",1110000);
 uint8_t m[12]; wired::sample(REV1_CH_LATITUDE,1110001,m);
 assert(m[2]==REV1_VALID);
 sentence("GNRMC,000010.00,V,,,,,,,141226,,,N",1120000);
 wired::sample(REV1_CH_LATITUDE,1120001,m);
 assert(m[2]==REV1_UNAVAILABLE && g_gpsDuplicateRmcEpochs==1);
 fprintf(stderr,"live channel after duplicate = unavailable, duplicate count %d, RMC epochs saved %d\n",g_gpsDuplicateRmcEpochs,g_gpsRmcSequence);
 sentence("GPRMC,000010.00,A,3345.0,N,11200.0,W,10,0,141226,,,A",1130000);
 wired::sample(REV1_CH_LATITUDE,1130001,m);
 assert(m[2]==REV1_UNAVAILABLE && g_gpsRmcSequence==1);
 sentence("GPRMC,000011.00,A,3345.0,N,11200.0,W,10,0,141226,,,A",2110000);
 sentence("GNRMC,000011.00,A,3345.0,N,11200.0,W,10,0,141226,,,A",2120000);
 wired::sample(REV1_CH_LATITUDE,2120001,m);
 assert(m[2]==REV1_VALID && g_gpsRmcSequence==2);
 sentence("GPRMC,000012.00,A,3345.0,N,11200.0,W,10,0,141226,,,A",3110000);
 sentence("GPRMC,000013.00,V,,,,,,,141226,,,N",4110000);
 sentence("GNRMC,000013.00,A,3345.0,N,11200.0,W,10,0,141226,,,A",4120000);
 wired::sample(REV1_CH_LATITUDE,4120001,m);
 assert(m[2]==REV1_UNAVAILABLE && g_gpsRmcSequence==4);
}
'''
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp)
    subprocess.run(['c++','-std=c++17','-I',str(src),str(src/'gps_nmea.cpp'),str(src/'protocol/live.cpp'),'-x','c++','-','-o',str(p/'probe')],input=code,text=True,check=True)
    output=subprocess.check_output([p/'probe'])
    w=Writer(p,1,123)
    for i in range(0,len(output),32):
        raw=output[i:i+32]
        if raw[:3]==b'GT2':
            t=int.from_bytes(raw[8:16],'little')-110000
            w.add('GP1',t,1,1000000,1,t//1000000)
        w.add(raw[:3].decode(),int.from_bytes(raw[8:16],'little'),raw[3],raw[16:28],fmt='12s')
    out=p/'data'
    idx=run([w.path],out,100)
    folder=out/idx[0]['folder']
    with (folder/'channels.csv').open() as f: rows=list(csv.DictReader(f))
    assert idx[0]['review'] and not rows[0]['value'] and 'withdrawn' in rows[0]['quality']
    assert len(rows)==12 and float(rows[3]['value'])==33.75 and not rows[-1]['value']
    print('index.review',idx[0]['review'],'first latitude',rows[0]['value'],'quality',rows[0]['quality'])

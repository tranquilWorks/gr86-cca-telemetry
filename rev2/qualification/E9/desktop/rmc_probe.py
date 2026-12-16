"""Host adapter for the real sketch RMC branch and 32-byte capture stream."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
root=Path(__file__).resolve().parents[1]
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
namespace recording {
uint32_t mount=1;
void capture(const Record& r){assert(std::fwrite(r.data(),1,r.size(),stdout)==r.size());}
uint32_t captureFix(Record (&g)[3]){if(mount)for(auto &r:g) capture(r);return mount;}
void captureDisposition(Record r,uint32_t token){if(token && token==mount)capture(r);}
}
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
'''

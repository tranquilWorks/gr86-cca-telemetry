"""Run python lcd_stall.py /path/to/rev2/qualification/E9. Host only, ideal fresh conversion at each 10 ms sample. Stall affects whole CPU, nominal 1 ms schedule."""
from pathlib import Path
import sys,tempfile,subprocess
e9=Path(sys.argv[1]).resolve()
s=(e9/'display/rate.py').read_text().split('    import sys,csv,bisect')[0]
s=s.replace('#include "endpoint.h"','#include "endpoint.h"\n#include "../runtime_timing.h"\n#include "../oil_fault_recovery.h"\nint rejected=0,total=0;')
s=s.replace('assert(msg.payload[6]==REV1_VALID && msg.payload[7]==0);','if(busy>=1000000&&busy<61000000){++total;if(msg.payload[6]!=REV1_VALID || msg.payload[7]!=0)++rejected;}')
s=s.replace('uint64_t stallAt=100000;', '''uint64_t stallAt=100000;
 timing::ServiceGapMonitor gapmon(5000);
 oil::FaultRecovery rec;
 timing::PeriodicSchedule sample,publish;
 uint32_t skipped=0;
 oil::Reading reading{};
 uint64_t acquired=1;''')
s=s.replace('update(REV1_CH_OIL_PRESSURE, (src%100+1)*6895, src ? src*20000-age : 1);','')
s=s.replace('update(REV1_CH_OIL_PRESSURE,(delayed%100+1)*6895,delayed*20000-age);','')
s=s.replace('displayService(T,state);','''const bool overrun=gapmon.observe(T);
 if(overrun){ reading.flags|=128; reading=rec.apply(reading,T-age); }
 if(sample.due(T/1000,10,skipped)){
   acquired=T-age; reading=rec.apply(oil::Reading{},acquired);
 }
 if(publish.due(T/1000,20,skipped)||overrun){
   update(REV1_CH_OIL_PRESSURE,(T/20000%100+1)*6895,acquired,reading.flags ? REV1_SENSOR_FAULT : REV1_VALID);
 }
 displayService(T,state);''')
s=s.replace('assert(batches.size()>1','printf("RESULT maxGapUs=%u misses=%llu invalid=%d/%d\\n",gapmon.maximumUs(),(unsigned long long)gapmon.violations(),rejected,total); assert(batches.size()>1')
s=s.replace('pressures[i]!=pressures[i-1]', 'pressures[i]!=0 && pressures[i]!=pressures[i-1]').replace('pressures[i]!=pressures[(previous','pressures[i]!=0 && pressures[i]!=pressures[(previous')
exec(s)
with tempfile.TemporaryDirectory() as tmp:
    run(e9,Path(tmp))
    for hold in [0,3000,6000]:
        data=subprocess.check_output([tmp+'/rate','1000','0','32',str(hold),'30000','1000','2','5500','1'],text=True)
        print(hold,[a for a in data.splitlines() if 'RESULT' in a or 'TEST' in a])
        assert 'RESULT maxGapUs=' in data and 'TEST 1000 1000' in data
        if hold==6000:
            assert 'maxGapUs=7000' in data and 'invalid=754/1875' in data and 'TEST 1000 1000 125 14 ' in data
        else:
            assert 'invalid=0/1875' in data

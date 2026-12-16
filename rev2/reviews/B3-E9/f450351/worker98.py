"""Print the logger worker stamps used by bench98.py.

Run python3 worker98.py <path/to/rev2/qualification/E9>.
Only the host fixture is instrumented. No firmware changes are made.
"""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('e9',type=Path)
source=parser.parse_args().e9.resolve()
sys.dont_write_bytecode=True
sys.path.insert(0,str(source/'firmware-source/firmware/rev1/tests'))
import test_storage_worker as harness

# Use the normal-case 200 ms clock origin so the attempt times do not
# saturate. Keep the contact closed long enough to observe the first sync.
def patch(old, new):
    assert harness.FIXTURE.count(old)==1, old
    harness.FIXTURE=harness.FIXTURE.replace(old,new)

patch('scenario=="normal" ? UINT64_C(200000)','true ? UINT64_C(200000)')
patch('>1750','>2300')
patch('socketPower=v;',r'printf("SD enabled=%u t=%lld\n",v,(long long)esp_timer_get_time()); socketPower=v;')
marker='if(scenario=="power-bounce" || scenario=="detect-bounce"){'
patch(marker,r'''
 printf("worker,detect,enable,access,mount,write,sync\n");
 for(size_t i=0;i<attemptCount;++i) {
   const auto& a=attempts[i];
   printf("%u,%u,%u,%u,%u,%u,%u\n",workerUs.load(),a.detect.load(),a.enable.load(),
          a.access.load(),a.mounted.load(),a.data.load(),a.sync.load());
 }
 '''+marker)
harness.StorageWorker.setUpClass()
try:
    with tempfile.TemporaryDirectory() as d:
        (Path(d)/'AABBCCDD.GR1').write_text('old')
        subprocess.run([harness.StorageWorker.e9,'power-bounce'],cwd=d,check=True)
finally:
    harness.StorageWorker.tearDownClass()

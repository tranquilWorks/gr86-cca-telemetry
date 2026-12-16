"""Host-only E9.5 checks. Run with the trusted checkout root as sole argument."""
from pathlib import Path
import subprocess,sys,tempfile,shutil,hashlib
source=Path(sys.argv[1]).resolve()
e9=Path('rev2/qualification/E9')
assert hashlib.sha256((source/e9/'SHA256SUMS').read_bytes()).hexdigest()=='85a7618087a943cf4a134afa94dc78dac3973279d33655e16a569293759f8daa'
with tempfile.TemporaryDirectory() as work:
    d=Path(work)
    e=d/e9
    for name in ('rev2/qualification/procurement.py','rev2/ASC-R2C/production/factory-catalog.json','rev2/ASC-R2C/production/cost-25x2.csv'):
        (d/name).parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(source/name,d/name)
    shutil.copytree(source/e9,e,ignore=shutil.ignore_patterns('__pycache__'))
    def inject(file,marker,body):
        path=e/file
        pre,found,_=path.read_text().partition(marker)
        assert found
        t=path.with_name('station_probe.py')
        t.write_text(pre+body)
        subprocess.run([sys.executable,t],cwd=e,check=True)
    inject('station/corners.py','    results=list(exercise())',r"""
    import hashlib
    from uart import J201
    class Port:
        timeout=.1
        write_timeout=1
        def reset_input_buffer(self):pass
        def write(self,x):
            self.buffer=self.raw.splitlines(keepends=True)
            return len(x)
        def read_until(self,*args):return self.buffer.pop(0)
    f=Corner()
    report={}
    run(f.device,f,report,True)
    link=J201()
    link.port=Port()
    link.port.raw=lib.command(b'CAL SHOW', 0,4,1000,5)
    normalized=link.command('CAL SHOW').encode()
    result=report['pre_cycle'].encode()
    print('Post-reboot raw wire',len(link.port.raw), repr(link.port.raw[-10:]),hashlib.sha256(link.port.raw).hexdigest())
    print('J201 and station canonical',len(normalized),repr(normalized[-10:]),hashlib.sha256(normalized).hexdigest())
    assert normalized==result==link.port.raw.rstrip(b'\n')
    assert hashlib.sha256(normalized).hexdigest()==report['readback_sha256']!=hashlib.sha256(link.port.raw).hexdigest()
""")
    inject('bench/first-article/test.py','    def bad_file(k,transform,why):',r"""
    station=json.loads((folder/'station').read_text())
    print('Supplied synthetic full-inspection control reaches manual review without',sorted({'readings','commands','residuals','retest'}-set(station)))
    p=folder/'loom'
    loom=p.read_text()
    data=loom.replace('.508,.498,.1016,0','.3995,.3895,.0799,0',1)
    assert data!=loom
    p.write_text(data)
    run['artifacts']['loom']['sha256']=digest(p)
    plan=folder/'pressure_plan'
    settings=json.loads(plan.read_text())
    settings['limit_psi']=4
    plan.write_text(json.dumps(settings))
    run['artifacts']['pressure_plan']['sha256']=digest(plan)
    run['measured_bounds'].update(installed_error_psi=3.86875,installed_limit_psi=4)
    print('Ratio 0.0799, reference 0 psi, allowed 4 psi, installed error 3.86875:',review()['status'])
    cli(True,'MANUAL REVIEW REQUIRED')
""")
    source=r"""
#include "oil_model.h"
#include <cstdio>
int main(){
  oil::Calibration cal;
  for (auto c:{&cal.signal,&cal.excitation}) {
    c->points=3;c->raw[0]=0.4f*oil::kNominalGain;c->raw[1]=5.1f*oil::kNominalGain;
    c->volts[0]=.4f;c->volts[1]=5.1f;c->maxError=.003f;
  }
  for(float ratio : {.1016f,.0799f,.096f}) {
      auto r=oil::evaluate(5*ratio*oil::kNominalGain,5*oil::kNominalGain,cal);
      printf("Firmware ratio %.6f flags %d output %.5f psi\n",r.ratio,r.flags,r.psi);
  }
}"""
    binary=d/'pressure'
    subprocess.run(['c++','-include','initializer_list','-I',e/'firmware-source/firmware/rev1/cca_telemetry/src','-std=c++17','-x','c++','-','-o',binary],input=source,text=True,check=True)
    subprocess.run([binary],check=True)

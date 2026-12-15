#!/usr/bin/env python3
"""E9 qualification probes. Run against a trusted E9 tree. No hardware needed.
Each OBSERVED identifies the behavior under review. A change calls for review,
not an automatic pass. Compiled probes and all output go to a temp directory.
"""
from pathlib import Path
import argparse,csv,json,subprocess as sp,sys,tempfile
sys.dont_write_bytecode=True
cli=argparse.ArgumentParser(description=__doc__)
cli.add_argument('E9',type=Path,help='path to rev2/qualification/E9')
e=cli.parse_args().E9.resolve()
fw=e/'firmware-source/firmware/rev1'
src=fw/'cca_telemetry/src'
sample=e/'desktop/example/inputs'
reader=fw/'tools/read_session.py'
sys.path.insert(0,str(e/'station'))
import calibrate as station

def run(*cmd):
    return sp.run(cmd,stdout=sp.PIPE,stderr=sp.PIPE,text=True)
def checked(*cmd):
    p=run(*cmd)
    if p.returncode: raise RuntimeError(p.stderr or p.stdout)
    return p.stdout
def report(title,observed,detail):
    print(('OBSERVED' if observed else 'REVIEW CHANGE')+'  '+title+'  '+detail,flush=True)

def recording(tmp):
    merged=tmp/'merged.GR1'
    checked(sys.executable,'-B',reader,sample/'00000001.GR1','--family','--recover',merged)
    reread=run(sys.executable,'-B',reader,merged)
    report('R1  Merged file fails its own reader',reread.returncode!=0 and 'misplaced recording identity' in reread.stderr, str(reread.returncode)+' '+reread.stderr.strip()[:250])
    dst=tmp/'desktop'
    # The bundle includes intentional corruptions. A review status of 1 is expected.
    p=run(sys.executable,'-B',e/'desktop/reconstruct.py',sample,dst,'--verified-edge-bound-us','100')
    if p.returncode not in (0,1) or not (dst/'index.json').exists(): raise RuntimeError(p.stderr)
    first=dst/'000-00000001'
    with (first/'timeline.jsonl').open() as f:
        oil=next(v for v in map(json.loads,f) if v['kind']=='oil')
    with (first/'channels.csv').open() as f:
        raw=next(r for r in csv.DictReader(f) if r['stream']=='raw' and int(r['sequence'])==oil['sequence'])
    sig=oil['inputs']['signal_us']
    plotted=int(raw['boot_us'])
    report('R2  Oil time provenance',plotted==oil['mono_us'] and plotted!=sig,
           f"signal={sig} reference={oil['inputs']['reference_us']} calculation={oil['filter']['mono_us']} raw_export={plotted} offset_us={plotted-sig}")
def display(tmp):
    # Reuse the release's own BLE negotiation through its first complete snapshot.
    seed=(fw/'tests/test_monitor.cpp').read_text()
    token='assert(rev1_get_i32(lap+12)==-123 && rev1_get_u32(lap+24)==1);'
    prefix=seed[:seed.index(token)+len(token)]
    p=tmp/'lap.cpp'
    p.write_text('#include "dash.h"\n#include <cstdio>\n'+prefix+r"""
    Dash display; display.known=true; display.lastHello=1000;
    wired::FrameView frame{REV1_MONITOR_LAP,0,100,1,lap,28};
    wired::Packet reply;
    for(int i=0;i<2;i++){
        if(i) rev1_put_u16(lap,15); // positive control, never used on the device
        display.frame(frame,1001+i,reply);
        printf("flags=0x%02x valid=0x%02x in=%d,%d accepted=%d,%d\n",
          rev1_get_u16(lap),rev1_get_u16(lap+2),rev1_get_i32(lap+4),
          rev1_get_i32(lap+12),display.lap,display.delta);
    }
}
""")
    checked('c++','-std=c++17','-I'+str(e/'display/dash'),'-I'+str(fw/'tests'),'-I'+str(src/'protocol'),p,src/'monitor.cpp',src/'protocol/frame.cpp','-o',tmp/'lap')
    result=checked(tmp/'lap').strip().splitlines()
    report('D1  Logger to dash','accepted=0,0' in result[0] and 'accepted=2,-123' in result[1],result[0]+' | control '+result[1])

def station_probes(tmp):
    class BadStore(station.Simulation):
        def command(self,s):
            ans=super().command(s)
            if s.startswith('CAL VERIFY '): self.bounds[s.split()[2]]=0.001
            return ans
    f=BadStore()
    out={}
    try:station.run(f.device,f,out,True)
    except ValueError as exc:print('Station rejected readback',exc)
    report('C1  Wrong persistent bounds accepted',out['verdict']=='electrical sweep only' and f.bounds!=out['bounds'],
           f"requested={out.get('bounds')} stored={f.bounds} result={out['verdict']}")
    # Exercise the actual excitation guard against rounded ADC values. Simulated
    # resistors only, no ADC offset, amplifier error, temperature or noise.
    cpp=tmp/'exc.cpp'
    cpp.write_text(r"""
#include "oil_model.h"
#include <iostream>
#include <iomanip>
int main(){
  double g=4020*.999/(1e6*1.001+4020*.999)*(1+200000*.999/(1000*1.001));
  double v,h;
  oil::Calibration c{};
  while(std::cin>>v>>h){
    float r=std::round(v*g*4000)/4000;
    float y=std::round(h*g*4000)/4000;
    float est=r/oil::kNominalGain;
    std::cout<<std::setprecision(9)<<v<<" "<<est<<" "<<y-r<<" "<<oil::excitationValid(c,est)<<"\n";
  }
}
""")
    checked('c++','-std=c++17','-I'+str(src),cpp,'-o',tmp/'exc')
    def pair(v):
        return [station.predict(v,.8,4990,1000,*station.choose(v,station.voltage(m))) for m in ('low','high')]
    samples=[pair(mv/1000) for mv in range(4920,5090)]+[pair(station.Simulation().base)]
    ins=''.join(f'{lo} {hi}\n' for lo,hi in samples)
    result=sp.run([tmp/'exc'],input=ins,text=True,capture_output=True,check=True).stdout.splitlines()
    bad=sum(line.split()[3]=='0' and float(line.split()[2])>=0.1 for line in result[:-1])
    report('C2  Tolerance corner rejected despite span',bad==170,f'{bad}/170 baselines at one corner. Example low_V estimated_V raw_span_V guard_ok = '+result[-1])

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:
        for probe in (recording,display,station_probes):probe(Path(d))

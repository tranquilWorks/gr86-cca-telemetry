"""Run E9.4 host scenarios with source timestamps and 1 s visible counts."""
import sys, shutil, tempfile, subprocess, re
from pathlib import Path

base=Path(sys.argv[1]).resolve()
sweep='--sweep' in sys.argv
trial='--trial' in sys.argv
period=32 if trial else 35
s=(base/'display'/'rate.py').read_text()
def replace_once(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
s=replace_once(s,'std::vector<uint64_t> batches;', 'std::vector<uint64_t> batches,sources;')
s=replace_once(s,'batches.push_back(busy);','batches.push_back(busy); sources.push_back(T-rev1_get_u32(msg.payload+12));')
s=replace_once(s,' int count=0,maxgap=0;', ' int count=0,maxgap=0,duplicates=0,wire_bins[60]={};')
s=replace_once(s,'   count++;maxgap', r'''   if(sources[i]==sources[i-1])duplicates++;
   if(batches[i]<61000000 && pressures[i]!=pressures[i-1]) wire_bins[batches[i]/1000000-1]++;
   count++;maxgap''')
s=replace_once(s,' for(int phase=0;', ' int low=100,wphase=-1,wsec=-1,below=0;for(int phase=0;')
s=replace_once(s,'   int changes=0;', '   int bins[60]={};int changes=0;')
s=replace_once(s,'])changes++;','] && *(last-1)>=1000000) {changes++; bins[render/1000000-1]++;}')
s=replace_once(s,'   worst=std::min', '''
   for(int i=0;i<60;++i){
     if(bins[i]<low){low=bins[i];wphase=phase;wsec=i;}
     if(bins[i]<20)below++;
   }
   worst=std::min''')
s=replace_once(s,' if(testPeriod==35) assert(worst>=1200 && count>=1200);', r''' printf("TEST %d %d %d %d %d %d %d %d %d %d\n",base,base+jitter,duplicates,low,wphase,wsec,below,worst,best,*std::min_element(wire_bins,wire_bins+60));''')
s=replace_once(s,'for period in (50,35):',f'for period in ({period},):')
s=replace_once(s,'"c++", "-std=c++17"', '"c++", "-O3", "-std=c++17"')
s=replace_once(s,'(1000,5050)]', '(1000,5050),(4970,4970)]')
if sweep:
    s=replace_once(s,'[(1000,1000),(950,1050),(1000,1300),(3000,3000),(5050,5050),(1000,5050),(4970,4970)]','[(i,i) for i in range(3600,5050,10)]')
with tempfile.TemporaryDirectory() as temp:
    directory=Path(temp)
    e=directory/'trial'
    for name in ('display','firmware-source'):
        shutil.copytree(base/name,e/name)
    if trial:
        d=e/'firmware-source/firmware/rev1/cca_telemetry/src/protocol'
        p=d/'endpoint.h'
        p.write_text(replace_once(p.read_text(),'  uint8_t lastStorage_', '  uint64_t lastOil_=0;\n  uint8_t lastStorage_'))
        p=d/'endpoint.cpp'
        code=replace_once(p.read_text(),'  helloAt_ = monitorAt_', '  lastOil_=0;\n  helloAt_ = monitorAt_')
        code=replace_once(code,'  period_ = period;', '  lastOil_=0; period_ = period;')
        p.write_text(replace_once(code,'    const uint64_t period =', '''    if(display_ && ids_[0]==REV1_CH_OIL_PRESSURE && period_<=35) {
       uint8_t stamp[12];sample(ids_[0],t,stamp);
       if(stamp[2]==REV1_VALID) {
           const uint32_t age=rev1_get_u32(stamp+8);
           if(lastOil_!=0 && t-age==lastOil_ && age<25000) return false;
           lastOil_=t-age;
       } else lastOil_=0;
    }
    const uint64_t period ='''))
    path=directory/'timing.py'
    path.write_text(s)
    log=subprocess.check_output([sys.executable,path,e],text=True)
print('period_ms',period,'model only')
rows=[tuple(map(int,line.split()[1:])) for line in log.splitlines() if line.startswith('TEST ')]
assert len(rows)==(145 if sweep else 7)
for lo,hi,dup,worst,phase,sec,below,total,best,wire in rows:
    if not sweep or lo==4970:
        print(f'service {lo}-{hi} us, duplicates {dup}, wire min {wire}, visible min {worst} at phase {phase} us second {sec}, below 20 {below}/24000, average {total/60:.3f}-{best/60:.3f} Hz')
print(f'{sum(r[2]>0 for r in rows)}/{len(rows)} cases with repeat acquisitions, {sum(r[6]>0 for r in rows)}/{len(rows)} with sub-20 visible bins, {sum(r[9]<20 for r in rows)}/{len(rows)} with sub-20 wire bins')

"""Rebuild routed warm events, command pressures and Y-retention controls."""
import argparse,sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
sys.dont_write_bytecode=True
import overlay,roll,starts,cut,validate,control,tap
from overlay import HERE,require,read,write
from roll import sha

LINKED=['../'+name+'/inputs-outputs.sha256'for name in ('rebound','reservoir','rearm','feed')]
INPUTS=LINKED+tap.FILES+['../'+arm+'-paths-HOLD.csv'for arm in ('mixed','paired','precision')]+[
    '../../buck/input_recovery.py','../../buck/sensor_port.py']
SOURCES=['tap.hpp','tap.py','bridge.hpp','testbridge.cpp','control.py','validate.py','overlay.py','ports.py','starts.py',
         'roll.py','cut.py','verify.py','README.md']
OUTPUTS=roll.TABLES+['tap-HOLD.csv','loop-HOLD.csv','restores-HOLD.csv','restore-witness-HOLD.csv','shutoff-HOLD.csv']
SEAL=INPUTS+SOURCES+OUTPUTS+[roll.ARCHIVE]

def check(file,expected=None):
    done=set()
    for row in file.read_text().splitlines():
        digest,relative=row.split('  ')
        require(relative not in done and sha(file.parent/relative)==digest,'changed '+relative)
        done.add(relative)
    if expected is not None:require(done==set(expected),'receipt scope')

def pins():
    check(HERE/'inputs-outputs.sha256',SEAL)
    for entry in LINKED:check(HERE/entry)
    require(sha(HERE/'../../cad/GR86_Rev1.kicad_pcb')=='6336da91507fb06dad61b83387dd0f436b414441b2adaa2e6e4bb6bb765d7328','256')
    for arm,prefix in [('mixed','01039ca08736'),('paired','f5942ae05961'),('precision','3c8c02be5cb0')]:
        require(sha(HERE.parent/(arm+'-paths-HOLD.csv')).startswith(prefix),'trial '+arm)
    starts.recorder.timing()

def worker(args):
    target,slot,workers=args
    overlay.worker((target/'r',slot,workers))
    for i,a in enumerate(starts.jobs()):
        if i%workers==slot:starts.simulate(target/'s'/str(slot),i,a)
    cut.run(target/'c',slot,workers)

def replay(target,jobs):
    plan=[(target,k,jobs) for k in range(jobs)]
    if jobs==1:worker(plan[0])
    else:
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            list(pool.map(worker,plan))

def build(dest,r=None,s=None,c=None,jobs=1):
    table,slices=roll.reduce(dest,r,jobs)
    profile=roll.collect_start(dest,s)
    restored=cut.collect(dest,c,jobs)
    bridge,ac=validate.run(dest)
    direct=control.run(dest)
    return table,slices,profile,restored,bridge,ac,direct

def spot(dest,table,slices,profile,restored,bridge,ac,direct):
    require(len(table)==182 and len(slices)==1456 and sum(r['samples']for r in table)==84448,'schedule')
    require(len(profile)==150 and len(restored)==88,'commands')
    require(len(direct)==192 and all(r['within']for r in direct),'closed loop')
    require(len(ac)==3*len(bridge) and max(r['maximum_return']for r in ac)<.04 and
             max(r['max_A']for r in bridge)<1.e-9,'independent MNA')
    ref=read(dest/'radial-HOLD.csv')
    require(len(ref)>32 and max(abs(float(r['margin_mA']))for r in ref)<1.e-5,'radial calibration')
    ix={(r['name'],r['path'],r['C409_uF']):r for r in slices}
    def m(label,c=5.148):return ix[label,'installed',c]['margin_mA']
    require(3.<m('pair_life_300')<3.04 and m('solo_life_300')<-1.25 and m('pair_life_300',7.332)<-.50,
            'warm movement')
    require(m('pair_critical_316',4.1745)>.15 and m('step2_critical_316',4.1745)<0 and
            m('pair_aged_300')<-4 and m('guard_life_300')<0,'keep adverse')
    require(all(r['error_A']<1.e-8 for r in slices) and
            any(r['current_miss']>0 and r['path']=='empty525' for r in slices),'legacy stress')
    require(profile[0]['start_spare_mA']>225. and profile[3]['start_spare_mA']<-26. and
            profile[4]['start_spare_mA']>40. and profile[65]['start_spare_mA']>1. and
            profile[64]['start_spare_mA']<0. and profile[79]['start_spare_mA']<0. and
            profile[80]['start_spare_mA']>18.,'ramp sensitivity')
    require(min(float(r['spare_930_ms'])for r in read(dest/'timing-HOLD.csv'))<0.,'sensor timing trade')
    require(sum(row['rail_miss'] for row in table)==457 and
            sum(row['current_miss'] for row in table)==31987 and
            sum(row['controller_miss'] for row in table)==0,'event classifications')
    hot=[r for r in slices if r['path']=='installed']
    require(sum(row['rail_miss']for row in hot)==0 and sum(row['current_miss']for row in hot)==30924,'short lag')
    require(len(bridge)==113 and len(ac)==339 and sum(r['supplement']for r in profile)==106,
            'probe membership and counts')
    limits=read(dest/'tap-HOLD.csv')
    require(len(limits)==88*12 and min(float(r['R164_mV'])for r in limits)>0. and
            max(float(r['joined_uC'])for r in limits)>290.,'retention exposure')
    require(min(x['gps_after_V']for x in restored)<4.40 and
            max(x['gps_after_V']for x in restored)>4.62,'recovery controls')
    print(len(table),'histories,',sum(r['samples']for r in table),'events,',
          sum(r['current_miss']for r in table),'current misses,',sum(r['rail_miss']for r in table),
          'rail misses and',sum(r['controller_miss']for r in table),'controller misses.')
    print(len(profile),'starts,',len(restored),'interruptions,',len(direct),
          'AC controller checks. Unfitted and on HOLD.')

def main():
    cmd=argparse.ArgumentParser(description=__doc__)
    cmd.add_argument('--deep',action='store_true')
    cmd.add_argument('--jobs',type=int,choices=(1,2),default=1)
    a=cmd.parse_args()
    pins()
    with TemporaryDirectory() as tmp:
        dest=Path(tmp)
        args={}
        if a.deep:
            replay(dest,a.jobs)
            args=dict(r=dest/'r',s=lambda i:dest/'s'/str(i%a.jobs),c=dest/'c',jobs=a.jobs)
        spot(dest,*build(dest,**args))
        for k in OUTPUTS+([roll.ARCHIVE]if a.deep else []):
            require(sha(HERE/k)==sha(dest/k),'different result '+k)
    pins()

if __name__=='__main__':main()

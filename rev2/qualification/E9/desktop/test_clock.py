"""Synthetic dated GT2 streams including the nine f450351 PPS cases.

The oracle enumerates all pairs of observed intervals. It does not call
the decoder's propagation routine or use its inferred anchor decisions.
"""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from test_replay import Writer, P, record, run
from trip import coverage


def capture(folder, family, boot, start, stop, base, origin, bumps, count_start=0):
    """10 Hz GT2 with 110 ms latency. Return expected pulses and the tail."""
    w=Writer(folder,family,boot)
    header=record('GH2',1,w.chain,origin-10000,P('<III',1,2,7+2**17))
    w.path.write_bytes(header+w.path.read_bytes()[32:])
    events=[]
    anchors=[]
    for i in range((stop-start)*10+2):
        s=start+i//10
        t=origin+i*100000+sum(delta for k,delta in bumps.items() if k<=s)
        if i%10==0:
            change=bumps.get(s,0)
            events.append((t,'GP1',(1000000+change,1,(count_start+s)&0xffffffff),'III'))
            if abs(change)<=250:
                anchors.append((boot,t,(base+s)*1000000))
        ms=(base+start)*1000+i*100
        if i:
            events.append((t+110000,'GZ1',(20261214,ms-100,i),'III'))
        events += [(t+110000,'GT2',(20261214,ms,i+1),'III'),
                   (t+110000,'GL1',(332000000,-1120000000,i+1),'iiI'),
                   (t+110000,'GV1',(10000,0,i+1),'III')]
    for stamp,magic,fields,fmt in sorted(events,key=lambda e:e[0]):
        w.add(magic,stamp,1,*fields,fmt=fmt)
    return anchors, max(e[0] for e in events)


def compatible(points, ends):
    # Common integer denominator. For each pair compare the extreme
    # measured UTC separation with the whole oscillator path between them.
    scale=4000*4001
    for j,(_,_,u) in enumerate(points):
        for i in range(j):
            low=high=0
            for k in range(i,j):
                a,left,_=points[k]
                b,right,_=points[k+1]
                if a!=b:
                    low+=(ends[a]-left+right)*4000**2
                    high=None
                else:
                    low+=(right-left)*3999*4001
                    if high is not None:high+=(right-left)*4001**2
            delta=u-points[i][2]
            if low>(delta+700)*scale or high is not None and high<(delta-700)*scale:
                return False
    return True


def scenario(name, specs, expected=None):
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        source=root/'card'
        source.mkdir()
        sessions=[]
        tails={}
        for i,spec in enumerate(specs,1):
            points,tail=capture(source,i,*spec)
            sessions.append(points)
            tails[spec[0]]=tail
        local=[compatible(seg,tails) for seg in sessions]
        valid=compatible(sum(sessions,[]),tails)
        if expected is not None:
            assert expected==valid,(name,expected,valid)
        out=root/'out'
        idx=run(source.glob('*.GR1'),out,100)
        assert [r['review'] for r in idx]==[not x for x in local], (name,idx,local)
        for entry,ok,points in zip(idx,local,sessions,strict=True):
            folder=out/entry['folder']
            report=json.loads((folder/'manifest.json').read_bytes())
            if ok:
                assert [p['boot_us'] for p in report['clock_points']]==[t for _,t,_ in points]
            else:
                assert report['clock_conflicts'] and not report['verified_blocks']
                assert not report['clock_points'] and 'first_verified' not in report
                for row in map(json.loads,(folder/'timeline.jsonl').read_text().splitlines()):
                    assert row.get('utc_us') is None
                    assert all(x['utc_us'] is None for x in row.get('timing',{}).values())
        plan=json.loads((out/'trip-template.json').read_bytes())
        plan.update(trip='drive',unit='0000000000000005')
        for item in plan['sessions']:
            item['trip']='drive'
        account=root/'trip.json'
        account.write_text(json.dumps(plan))
        cli=root/'cli'
        cmd=[sys.executable,str(Path(__file__).with_name('reconstruct.py')),str(source),str(cli),
             '--verified-edge-bound-us','100','--trip',str(account)]
        proc=subprocess.run(cmd,capture_output=True,text=True)
        assert proc.returncode==(0 if valid else 2),(name,proc.returncode,proc.stderr)
        for suffix in ('json','svg'):
            assert (cli/('coverage.'+suffix)).is_file()==valid
            (out/('coverage.'+suffix)).write_text('stale')
        if valid:
            assert coverage(out,plan)
            assert (cli/'coverage.json').read_bytes()==(out/'coverage.json').read_bytes()
            # Removing a retained interior constraint must invalidate a retry.
            f=out/idx[0]['folder']/'manifest.json'
            doc=json.loads(f.read_bytes())
            doc['clock_points'].pop(1)
            f.write_text(json.dumps(doc))
            reason='changed session manifest'
        else:
            reason=json.loads((cli/'join-rejected.json').read_bytes())['reason']
            assert any(k in reason for k in ('incompatible','disputed session','inconsistent clock')),reason
        try:
            coverage(out,plan)
        except ValueError as exc:
            assert str(exc)==reason
            assert not list(out.glob('coverage.*'))
        else:
            raise AssertionError('stale or contradictory evidence admitted')
        print('E99','T1 '+name, 'COVERAGE' if valid else 'REJECT', 'all-pairs oracle',
              'CLI '+str(proc.returncode),sep=' | ')
        return valid


def main():
    for bump in (0,975,976,1125,1201,-974,-975,-1125,-1201):
        expected=abs(2*bump)*4000<=5000000+2*bump+700*4000
        scenario(f'PPS {bump:+d} us',[(121,0,13,10,10000000,{2:bump,5:bump}),
                                      (122,0,13,100,10000000,{})],expected)
    # Neither family alone is contradictory. Each has enough slack
    # for its *neighbor* but not necessarily for the whole boot.
    for bump in (975,976,-974,-975):
        scenario(f'remount {bump:+d} us',[(121,0,4,10,10000000,{2:bump}),
                                          (121,6,10,10,16000000+2*bump,{})],
                 bump in (975,-974))
    for head in (1790825,1790826):
        scenario(f'tight cross-boot head {head}',[(121,0,4,10,10000000,{2:1125}),
                                                  (122,0,5,16,head,{})],head==1790825)
    scenario('drift reversals and counter wrap',
             [(121,0,10,10,10000000,{2:1100,5:-1100,8:1100},0xfffffffa),
              (122,0,5,55,1000000,{})],True)


def challenge():
    # Unequal steps flank a gap of four good observations. The tight
    # pair spans six seconds. Reversing the last step cannot fix its past.
    for delta in (2200,2201,-2199,-2200):
        first=1031 if delta>0 else -1031
        scenario(f'2 separated changes {delta:+d}',
                 [(21,0,12,8,9100000,{2:first,6:delta-first,10:-first},0xfffffffc),
                  (22,0,6,30,1000000,{})], abs(delta)*4000<=6000000+delta+700*4000)
    # Head of the next boot has a one-microsecond pass/fail transition.
    # Distribute the first boot over two card families and add a third
    # boot with independent re-acquisition and a wrapping pulse counter.
    for head in (1790825,1790826):
        scenario(f'2 split boot and restart {head}',
                 [(31,0,4,10,10000000,{2:1125}),
                  (32,0,2,16,head,{}),
                  (32,3,8,16,head+3000000,{}),
                  (33,0,10,60,5432100,{4:-1100,8:950},0xfffffffb)],head==1790825)
    for step in (1950,1951,-1949,-1950):
        first=1001 if step>0 else -1001
        scenario(f'2 remount accumulated {step:+d}',
                 [(41,0,4,12,2000000,{2:first},0xfffffffc),
                  (41,6,11,12,8000000+step,{},0xfffffffc),
                  (42,0,7,51,1000000,{2:975,5:-1000})],
                 abs(step)*4000<=5000000+step+700*4000)


if __name__=='__main__':
    (challenge if '--challenge' in sys.argv else main)()

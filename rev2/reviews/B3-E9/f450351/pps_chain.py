"""Synthesise clean CRC-chained GT2 sessions and test PPS feasibility.
From rev2/qualification/E9 run PYTHONPATH=desktop python3 /path/pps_chain.py.
Only writes to temporary directories. Exit nonzero on a wrong CLI decision.
"""
from test_replay import Writer,run,record,P
from pathlib import Path
from tempfile import TemporaryDirectory
import json,subprocess,sys
import reconstruct

def capture(p,session,base,bump):
    # The logger has been on for 10s when the first observed PPS arrives.
    w=Writer(p,session,120+session)
    header=record('GH2',1,w.chain,9900000,P('<III',1,2,7+2**17))
    w.path.write_bytes(header+w.path.read_bytes()[32:])
    events=[]
    for i in range(132):
        s=i//10
        delta=bump*((s>=2)+(s>=5))
        t=10000000+i*100000+delta
        if i%10==0:
            events.append((t,'GP1',(1000000+bump*(s in (2,5)),1,s+10),'III'))
        if i:events.append((t+110000,'GZ1',(20261214,base*1000+(i-1)*100,i),'III'))
        events.append((t+110000,'GT2',(20261214,base*1000+i*100,i+1),'III'))
        events.append((t+110000,'GL1',(332000000,-1120000000,i+1),'iiI'))
        events.append((t+110000,'GV1',(10000,0,i+1),'III'))
    for stamp,magic,fields,fmt in sorted(events,key=lambda e:e[0]):
        w.add(magic,stamp,1,*fields,fmt=fmt)

def probe(bump):
    with TemporaryDirectory() as tmp:
        p=Path(tmp)
        src=p/'card'
        src.mkdir()
        capture(src,1,10,bump)
        capture(src,2,100,0)
        out=p/'out'
        idx=run(src.glob('*.GR1'),out,100)
        plan=json.loads((out/'trip-template.json').read_text())
        plan.update(trip='drive',unit='0000000000000005')
        for item in plan['sessions']:item['trip']='drive'
        # At seconds 1 and 6 a valid 1 s interval touches each edge.
        # Two bad pulses sit in between. All other periods are nominal.
        boot_dt=5000000+2*bump
        err=abs(2*bump)
        valid=err*4000<=boot_dt+4000*700
        attestation=p/'trip.json'
        attestation.write_text(json.dumps(plan))
        cli=p/'cli'
        proc=subprocess.run([sys.executable,str(Path(reconstruct.__file__)),
            str(src),str(cli),'--verified-edge-bound-us','100','--trip',str(attestation)],
            capture_output=True,text=True)
        assert not idx[1]['review']
        if valid:
            ok=not idx[0]['review'] and proc.returncode==0 and (cli/'coverage.json').exists()
        else:
            ok=(idx[0]['review'] and proc.returncode==2 and (cli/'join-rejected.json').exists()
                and not any(cli.glob('coverage.*')))
        print(f'{"PASS" if ok else "FAIL"} {bump:+} us  drift={err} us  limit={boot_dt/4000+700:.4f} us  expect_review={not valid}  actual_review={idx[0]["review"]}  CLI={proc.returncode}')
        return ok

if __name__=='__main__':
    sys.exit(int(not all([probe(b) for b in [0,975,976,1125,1201,-974,-975,-1125,-1201]])))

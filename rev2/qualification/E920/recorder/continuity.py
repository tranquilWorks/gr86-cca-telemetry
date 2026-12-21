"""Compare a live sequence ledger to actual committed prefixes across two mounts."""
from contextlib import redirect_stderr
from hashlib import sha256
import csv
import json
from prior import restore
import io
import subprocess
import sys
import tempfile
from pathlib import Path
import recovery as r

sys.path.insert(0,str(r.d.F/"tools"))
import read_session


def adapt():
    fixture=r.adapter.split('bool kind(const char* prefix){')[0]
    def edit(old,new):
        nonlocal fixture
        assert fixture.count(old)==1,old
        fixture=fixture.replace(old,new)
    origin=fixture.index("int64_t esp_timer_get_time(){")
    end=fixture.index("uint32_t esp_random()",origin)
    fixture=fixture[:origin]+"""extern uint64_t wallZero;
unsigned confirmed[3]{};
int64_t esp_timer_get_time(){return wallZero+1000ULL*uint32_t(clockMs-started);}
"""+fixture[end:]
    edit('if(produce++<50){twai_message_t can{};can.identifier=0x321;capture(can);}',"")
    edit(' return __real_fsync(fd);',''' const int rc=__real_fsync(fd);
 assert(!rc);
 if(session.load()){
   const auto bytes=lseek(fd,0,SEEK_CUR);
   assert(bytes>=96 && bytes%32==0 && session<=2 && media::valid());
   confirmed[session]=unsigned(bytes/32)-2;
 }
 return rc;''')
    return fixture+(r.here/"continuity.cpp").read_text()


def control(folder):
    """Reconstruct only the prior worker in a temporary, separately hashed input tree."""
    tree=restore(folder)
    worker=tree/"cca_telemetry/src/recording/recorder.cpp"
    subprocess.run(["patch","--batch","--fuzz=0",worker.name,r.here/"pre-group-commit-control.patch"],
                   cwd=worker.parent,check=True,capture_output=True)
    assert sha256(worker.read_bytes()).hexdigest()=="a8d1673e3734075249574938def67955b83d7fb6aadc8124593b5f8aaacde200"
    subprocess.run([sys.executable,"-B",tree/"tools/update_manifest.py","--write"],check=True,capture_output=True)
    assert json.loads((tree/"SOURCE_MANIFEST.json").read_bytes())["input_sha256"]==OLD
    return tree


OLD="6dc5f472d50f6dfa0493690d5906bc63bb48f1977a19e7d440a03b7bc8de0f0c"


def check_recovery(data,complete,ack):
    """Compare the production reader to an independent boundary inventory."""
    def check(blob,limit):
        error=io.StringIO()
        prefix=io.BytesIO()
        valid=max(end for end in complete if end<=limit)
        with redirect_stderr(error):
            rc=read_session.read(io.BytesIO(blob),prefix,None,family=read_session.FamilyState())
        assert prefix.getvalue()==data[:valid],(valid,len(blob),error.getvalue()[-250:])
        assert rc==int(len(blob)!=valid)
        if rc:
            assert "verified prefix "+str(valid)+" bytes" in error.getvalue()
        return valid

    # Test the last actual fsync and any surviving later writes independently.
    end=64+ack*32
    accepted=check(data[:end],end)
    recovered=check(data,len(data))
    n=2
    if end<len(data):
        for stop in sorted({end+1,end+31,end+32,len(data)-1}):
            check(data[:stop],stop)
            n+=1
        damaged=bytearray(data)
        damaged[end+17]^=0x80
        check(bytes(damaged),end)
        n+=1
    return (end-accepted)//32,(recovered-accepted)//32,n


def inspect(path,generation,ack,source):
    data=path.read_bytes()
    assert len(data)>=64+ack*32 and len(data)%32==0
    header=read_session.decode(data[:32])
    assert header["source_id"]==source[:16]
    seed=header["chain_seed"]
    complete=[64]
    identity=read_session.decode(data[32:64])
    assert identity["start"]==("initial" if generation==1 else "remount")
    assert int(identity["boot"],16)==0xabcdef
    records=[]
    fragment=0
    end=0
    for i in range((len(data)-64)//32):
        sample=data[64+32*i:96+32*i]
        number=int.from_bytes(sample[4:8],"little")
        crc=int.from_bytes(sample[-4:],"little")
        assert read_session.record_checksum(sample[:28],seed)==crc
        if sample[:3]!=b"GD1":
            row=read_session.decode(sample,seed)
            assert row["sequence"]==number
        seed=crc
        if sample[1]==ord('F'):
            assert not fragment and sample[27]==6
            fragment=6
            first=number
            source=sample[8:16]
        elif sample[1]==ord('D'):
            assert fragment and sample[3]==6-fragment
            assert number==(first+sample[3]+1)%2**32 and sample[8:16]==source
            assert sample[16:28]==bytes(range(64))[sample[3]*12:sample[3]*12+12].ljust(12,b"\0")
            fragment-=1
        else:
            assert not fragment and row['kind']=='can1'
        if not fragment:
            complete.append(96+32*i)
        if i<ack:
            records.append(number)
            end=fragment
    assert generation==1 or not fragment
    lost,extra,checks=check_recovery(data,complete,ack)
    assert lost==(7-end if end else 0)
    return records,lost,extra,checks


def run(root,name,cut,width,source):
    with tempfile.TemporaryDirectory(dir=root) as at:
        folder=Path(at)
        original=folder/"AABBCCDD.GR1"
        original.write_bytes(b"previous session")
        cmd=[root/"worker",name,str(cut),str(width)]
        out=subprocess.run(cmd,cwd=at,text=True,capture_output=True,timeout=8)
        assert not out.returncode,(name,cut,width,out.stderr[-400:])
        assert original.read_bytes()==b"previous session"
        rows=list(csv.reader(out.stdout.splitlines()))
        record=rows[-1]
        assert record[0]=="COVER" and len(record)==15
        v=list(map(int,record[1:]))
        raw,groups,pre,entered,ack1,ack2,*_=v
        envelope=list((2**32-64+pre+j)%2**32 for j in range(entered))
        files=sorted(folder.glob("0000*.GR1"))
        assert len(files)==2
        prefix,tail,extra,n=inspect(files[0],1,ack1,source)
        current,pending,more,k=inspect(files[1],2,ack2,source)
        assert not more
        actual=prefix+current
        assert raw+7*groups==pre+entered and not pending
        assert len(set(actual))==len(actual) and set(actual)<=set(envelope)
        assert entered-len(actual)==v[10] and sum(v[6:10])==v[10]
        unique=set(actual)
        assert [x for x in envelope if x in unique]==actual
        hb=r.StorageHeartbeat()
        fragments=[(int(line[1]),bytes.fromhex(line[2])) for line in rows if line[0]=="BLE"]
        assert len(fragments)==5
        for i,(pid,payload) in enumerate(reversed(fragments)):
            hb.accept(pid,payload,i*.01)
        snap=hb.latest(.05)
        assert snap["state"]==2 and snap["dropped"]==v[10]
        assert hb.latest(2) is None
        return [name,cut,width,*v,extra,n+k,tail]


def sweep(prior):
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        tree=control(root) if prior else r.d.F
        source=json.loads((tree/"SOURCE_MANIFEST.json").read_bytes())["input_sha256"]
        r.build(root,adapt(),tree)
        trials=[]
        for edge in ("pg","cd"):
            for wrap in ("us","ms"):
                for load in ("steady","burst"):
                    for cut in (755,756,758,769,775,800,827,933,1250,1738,1753,1754,1755,1756,1775,1999,2010,2501,2777,3244):
                        trials.append(run(root,"-".join((edge,wrap,load)),cut,1 if cut%2 else 80,source))
        stream=io.StringIO()
        table=csv.writer(stream,lineterminator="\n")
        table.writerow("trial edge_worker_ms width_ms singles CAN_FD_groups diagnostic_before_admission admitted_or_lost confirmed_1 confirmed_2 offline_after_start overflow abandoned unconfirmed losses boot_sync_us current_sync_us recovery_ms readable_beyond_confirmed recovery_checks incomplete_prefix_fragments".split())
        table.writerows(trials)
        file=r.here/("continuity-control-HOLD.csv" if prior else "continuity-HOLD.csv")
        if sys.argv[1:]:file.write_text(stream.getvalue())
        assert file.read_text()==stream.getvalue()
        assert len(trials)==160 and any(row[7] for row in trials)
        assert all(any(row[i] for row in trials) for i in range(9,13))
        assert all(row[13]+row[-1]>0 for row in trials)
        assert sum(bool(row[-1]) for row in trials)==(16 if prior else 0)
        assert any(row[-3] for row in trials)
        print("CONTROL" if prior else "PASS",source[:16],len(trials),"continuous traffic cases,",
              sum(row[-2] for row in trials),"reader checks. Max return-to-sync",
              max(row[16]for row in trials),"ms. Partial committed groups",
              sum(bool(row[-1])for row in trials),"HOLD.")
        return trials


if __name__=="__main__":
    earlier=sweep(True)
    current=sweep(False)
    for a,b in zip(earlier,current,strict=True):
        assert a[:7]==b[:7] and b[16]<=5000

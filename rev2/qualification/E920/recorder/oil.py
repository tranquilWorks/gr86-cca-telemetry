"""Replay cold-start and withdrawal through the real ADS112C04 and production publication path."""
import csv
import io
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from prior import pre_oil

HERE=Path(__file__).resolve().parent
FW=HERE.parent/"firmware-source/firmware/rev1"
HEALTHY=2757082
CONTROL="183ca597d35020522da3655815406d0aa6931d355b317d068f648b91c7784656"
CANDIDATE="562e93d69e09d2adf4c67828ba381d4ad3514a40a890bd30bec985d00d000d85"
COLS=("reset_us local_valid_us last_calculation_us report_us last_invalid_us duplicate "
      "service_errors valid_frames emitted driver_faults local_fault_us report_fault_us "
      "local_recovered_us report_recovered_us").split()


def build(tree,tmp,expected):
    tmp.mkdir()
    assert json.loads((tree/"SOURCE_MANIFEST.json").read_bytes())["input_sha256"]==expected
    subprocess.run([sys.executable,"-B",tree/"tools/update_manifest.py"],check=True,capture_output=True)
    src=tree/"cca_telemetry"
    s=(src/"cca_telemetry.ino").read_text()
    assert s[s.index("static void loopImpl()"):s.index("}  // namespace cca")].count("serviceOil(")==12
    assert "rate < 10u || rate > 2000u" in s and "OIL_SERVICE_LIMIT_US = 5000u" in s
    pieces=["#define OIL_WITNESS "+str(int(expected==CANDIDATE))]
    for left,right in (("static uint16_t g_oilPublishPeriodMs",";\n"),
                       ("static constexpr uint32_t OIL_SAMPLE_PERIOD_MS","static void invalidatePreviousOilCalibration"),
                       ("static void invalidateOilTiming()","// -----")):
        a=s.index(left)
        pieces.append(s[a:s.index(right,a)]+(";" if right==";\n"else ""))
    kit=runpy.run_path(str(tree/"tests/sensor_bus_fixture.py"))
    (tmp/"actual.inc").write_text("\n".join(pieces)+"\n")
    (tmp/"Wire.h").write_text(kit["WIRE"])
    (tmp/"Arduino.h").write_text(kit["ARDUINO"])
    binary=tmp/"trial"
    subprocess.run(["g++","-std=c++17","-Wall","-Wextra","-Werror","-O2",
                    "-fsanitize=undefined","-fno-sanitize-recover=all","-I",tmp,"-I",src/"src",
                    HERE/"oil_worker.cpp",src/"src/ads112c04.cpp","-o",binary],check=True)
    return binary


def run(binary,rate=20,*,epoch=0,ready=HEALTHY,loop=1460000,idle=100,call=15,
        conversion=560,fail=0,phase=0):
    params=(epoch,ready,loop,idle,call,conversion,rate,fail,phase)
    sample=subprocess.check_output([binary,*map(str,params)],text=True)
    values=list(map(int,sample.split()))
    assert len(values)==len(COLS)
    d=dict(zip(COLS,values))
    if d["local_valid_us"]:
        assert d["local_valid_us"]>=ready and d["report_us"]>=d["local_valid_us"]
    if binary.parent.name=="candidate":
        assert not d["duplicate"] and d["report_us"]==d["local_valid_us"],(params,d)
        assert d["local_fault_us"]==d["report_fault_us"] and d["local_recovered_us"]==d["report_recovered_us"],(params,d)
    return d


def main(write):
    with tempfile.TemporaryDirectory()as root:
        temp=Path(root)
        old=build(pre_oil(temp),temp/"before-loop",CONTROL)
        new=build(FW,temp/"candidate",CANDIDATE)
        out=io.StringIO()
        report=csv.writer(out,lineterminator="\n")
        report.writerow(["stimulus","image","count","late_or_absent","interruptions",
                         "max_local_us","max_report_us","remaining_us","first_fault_us",
                         "first_alert_us","first_recovery_us","first_valid_again_us",
                         "duplicate_frames","service_faults","adc_faults"])
        def record(label,image,series):
            r=list(series)
            late=sum(not 0<d["report_us"]<=3000000 for d in r)
            gaps=sum(bool(d["local_fault_us"])for d in r)
            latest=max(d["report_us"] for d in r)
            item=r[0]
            report.writerow([label,image,len(r),late,gaps,max(d["local_valid_us"]for d in r),
                latest,3000000-latest if latest and all(d["report_us"]for d in r) else "",
                *[item[k] if len(r)==1 else ""for k in COLS[10:]],
                *[sum(d[k]for d in r) for k in ("duplicate","service_errors","driver_faults")]])
            return late,gaps,latest
        for binary,tag in ((old,"control"),(new,"candidate")):
            def rows(label,it):
                return record(label,tag,it)
            rates=[run(binary,p)for p in range(10,2001)]
            late,drop,latest=rows("RATE 10 to 2000 at 2757082 us",rates)
            assert not drop
            if binary==new:
                assert not late and latest<=HEALTHY+180000
            else:
                assert late and rates[-1]["report_us"]==3460269
            print("Accepted RATE values",tag,len(rates),"late",late,"latest us",latest)
            for rate in (10,20,33,200,500,1000,2000):
                rows("RATE "+str(rate),[rates[rate-10]])
            for healthy in (150000,250000,2000000,2150000):
                rows("release "+str(healthy)+" us at RATE 2000",
                     [run(binary,2000,loop=100000,ready=healthy)])
            for rate in (10,20,250,500,1000,2000):
                warm=[run(binary,rate,phase=phase,loop=100000,ready=250000) for phase in range(12)]
                _,_,latest=rows("150 ms after service at RATE "+str(rate),warm)
                if binary==new:assert latest<=430000 and all(d["report_us"] for d in warm)
            fault=run(binary,500,fail=8)
            rows("50 ms signal fault at RATE 500",[fault])
            assert fault["local_fault_us"] and fault["local_recovered_us"]
            assert bool(fault["report_fault_us"])==(binary==new)
            for idle in (10,100,450,750,920,1120,1330,1500,1660,1900,2200,4500):
                counts=rows(str(idle)+" us idle per call",
                            [run(binary,idle=idle,phase=k)for k in range(12)])
                if binary==new and idle<=1900:
                    assert counts[:2]==(0,0) and counts[2]<=HEALTHY+180000,(idle,counts)
                if binary==old and idle==1330:assert counts[0]==12
                if idle==4500:assert counts[0]==12
        for name,mode in (("CRC",1),("6 ms stall",2),("absent signal",3),
                          ("signal grounded",4),("uncalibrated",5),
                          ("absent excitation",6),("PORT loss",7),
                          ("signal short",8),("excitation absent with FLT high",9),
                          ("next START NACK",10),("PG in next START",11),
                          ("12 ms stall",12),("early CORE low 100 ms, FLT and port high",13),
                          ("early CORE low 250 ms, FLT and port high",14),
                          ("late CORE low 100 ms, FLT and port high",15),
                          ("late CORE low 250 ms, FLT and port high",16)):
            cases=[run(new,2000,phase=k,fail=mode)for k in range(12)]
            misses,_,_=record(name,"candidate",cases)
            if mode in (4,5,9):assert misses==12 and not any(x["local_valid_us"]for x in cases)
            elif mode in (13,14):assert misses==12 and all(d["report_us"] for d in cases)
            elif mode in (2,12):assert misses and all(d["service_errors"]for d in cases)
            else:assert not misses,(name,misses)
            if mode in (7,8,15,16):
                assert all(d["local_fault_us"] and d["local_recovered_us"]for d in cases)
            if mode in (1,10):assert all(d["driver_faults"]==1 for d in cases)
        for stamp in ((1<<32)-2700000,1000*(1<<32)-2700000):
            cases=[run(new,p,epoch=stamp,phase=k) for p in (10,20,2000)for k in range(12)]
            assert record("timer epoch "+str(stamp),"candidate",cases)[:2]==(0,0)
        for loop in (1460000,2200000,2757082,2810000,2870000,2980000):
            cases=[run(new,2000,loop=loop,phase=k) for k in range(12)]
            late,_,_=record("first loop "+str(loop)+" us","candidate",cases)
            assert late==(12 if loop==2980000 else 0)
    target=HERE/"oil-HOLD.csv"
    expected=out.getvalue().encode()
    if write:target.write_bytes(expected)
    assert expected==target.read_bytes(),"stale oil replay"
    print("PASS actual pressure logic, control failures retained, electrical and timing qualification HOLD")


if __name__=="__main__":
    if not __debug__ or sys.argv[1:] not in ([],["--write"]):raise SystemExit("use [--write] with assertions")
    main(bool(sys.argv[1:]))

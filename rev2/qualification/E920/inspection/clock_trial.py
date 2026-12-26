"""Synthetic checks against a sample-by-sample rational reference."""
from copy import deepcopy
import csv
from fractions import Fraction as Fr
import io
import random
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"operator"))
import clock_capture as c


def case():
    runs=[(140,5000,620,3,0),(240,2500,1050,0,0),(23200,1250,890,0,0)]
    key=dict(cycle="A",clock="CAL",acquisition_id="SCOPE")
    row=dict(key,enable_lo_ns=-2920000,enable_hi_ns=-2919000,enable_err_ns=150,alignment_ns=300,
        sw_err_ns=1,ss_err_ns=1500,clock_ppm=20,ph_upper_fF=5000,ss_upper_fF=25000,
        error_uv=10000,vin_min=4590000,vin_enable=4680000,vin_loaded=4710000,vin_max=5090000,
        en_min=-290000,pg_min=-290000,pg_max=3310000,boot_abs_min=-290000,
        ctrl_min=-290000,ctrl_max=2990000,rt_min=-290000,rt_max=6990000,
        en_low=890000,en_high=1660000,en_max=6990000,prebias_max=90000,pg_low=290000,
        fb_ready=764230,fb_min=780450,fb_max=835300,
        ph_min=-1990000,ph_max=6990000,boot_min=-290000,boot_max=6990000,
        ss_reset=29999,ss_200_ns=-2260000,ss_600_ns=-880000,ss_1100_ns=830000,
        fb_300_ns=-2100000,fb_550_ns=-1240000,fb_85_ns=-790000,fb_err_ns=1500,
        valley_ua=-730000,peak_ua=2879999,current_err_ua=20000,
        cap_lo_pf=9950,cap_hi_pf=10050,rises=1,lost=0,withdrawals=0,slips=0,
        trace=c.encode(-2830000,runs))
    return dict(key,regulator=row),dict(en_lo=21120000,en_err_ns=150,vdd_lo=-50000,vdd_err_ns=250,
        pg_lo=2000000,mr_lo=21100000,core_err_ns=250,core_min=2690000,error_uv=10000,through=27460000,tp_err_ns=500),dict(
        gate=-3000,recording_ready=27300,capture_start=-5000,closing_end=27500)


def raw(runs):
    out=io.StringIO()
    write=csv.writer(out,lineterminator='\n').writerow
    write(c.LABELS)
    t=-2830000
    for n,period,high,below,above in runs:
        for _ in range(n):
            write([t,t+high,below,above])
            t+=period
    write([t,'','',''])
    return out.getvalue()


def direct(lines,d):
    it=csv.reader(io.StringIO(lines))
    assert next(it)==c.LABELS
    rows=[tuple(int(x) if x else None for x in row)for row in it]
    ppm=d['clock_ppm']
    err=d['sw_err_ns']
    def upper(p):
        return Fr((p+2*err)*(1000000+ppm),1000000)
    def lower(p):
        return Fr((p-2*err)*(1000000-ppm),1000000)
    def bound(p,n=1):
        return Fr(n*10**9,upper(p)),Fr(n*10**9,lower(p))
    first=None
    mode=4
    intervals=[]
    dip=peak=False
    for i,(a,b) in enumerate(zip(rows[:-1],rows[1:])):
        rise,fall,neg,pos=a
        bottom=lower(fall-rise)
        top=lower(b[0]-fall)
        if bottom<=0 or top<=0:
            return False
        if max(neg,pos) and upper(max(neg,pos))>10:
            return False
        dip|=neg>0
        peak|=pos>0
        f,g=bound(b[0]-rise)
        options=[z for z in (1,2,4) if 570000<=f*z<=g*z<=1090000]
        if len(options)!=1 or options[0]>mode:
            return False
        mode=options[0]
        intervals.append((f*mode,g*mode))
        if mode==1:
            if first is None:
                first=i
            if bottom<135 or top<100:
                return False
    if first is None or dip!=(d['ph_min']-d['error_uv'] < -600000) or peak!=(d['ph_max']+d['error_uv']>7000000):
        return False
    ml,mh=bound(rows[-1][0]-rows[first][0],len(rows)-1-first)
    return (580000<=ml<=mh<=1075000 and
            all(a>=mh*Fr(99,100) and b<=ml*Fr(101,100) for a,b in intervals))


def compare():
    prng=random.Random(57112)
    votes=[0,0]
    for _ in range(256):
        d=case()[0]["regulator"]
        nominal=prng.choice([921,932,949,1249,1480,1718,1740])
        d["clock_ppm"]=prng.randint(1,45)
        rows=[]
        for i,mode in enumerate([4,4,2,1,1]):
            period=mode*nominal+prng.randint(-2,2)
            rows.append([prng.randint(1,5),period,period//2,3 if not i else 0,0])
        n=prng.randrange(5)
        k=prng.choice([1,1,1,2,3,4])
        if k==1:
            rows[n][k]+=prng.randint(-50,50)
        elif k==2:
            rows[n][k]=prng.randint(130,145)
        else:
            rows[n][k]=prng.randint(1,10)
        sample=raw(rows)
        d["trace"]=c.from_csv(io.StringIO(sample))
        expected=direct(sample,d)
        try:
            c.measurements(d)
            answer=True
        except ValueError:
            answer=False
        assert answer==expected,(rows,answer,expected)
        votes[int(answer)]+=1
    assert min(votes)>0
    print("PASS 256 compressed versus rational edge trials, refused",votes[0],"within screen",votes[1])


def challenge():
    bus,sensor,edge=case()
    row=bus["regulator"]
    c.verify(bus,sensor,edge,10)
    runs=list(c.decode(row["trace"]))
    source=raw(runs)
    assert c.from_csv(io.StringIO(source))==row["trace"]
    for bad in (source.split('\n',1)[1],source.replace('3,0','x,0',1),source.rsplit('\n',2)[0],
                source+'0,0,,\n',source.replace(',,,',',,,0',1)):
        assert bad!=source
        try:
            c.from_csv(io.StringIO(bad))
        except (ValueError,OverflowError,c.struct.error):
            continue
        raise AssertionError('malformed CSV accepted')
    print("PASS 23580-cycle conversion and five malformed CSV refusals")
    count=0
    def expect(why,cb):
        nonlocal count
        b,d,e=deepcopy((bus,sensor,edge))
        cb(b["regulator"],d,e)
        try:
            c.verify(b,d,e,10)
        except ValueError as exc:
            assert str(exc).startswith("U151 "+why),(why,str(exc))
            count+=1
            return
        raise AssertionError(why)
    for k,v,reason in (
        ("en_min",-290001,"control pin"),("pg_min",-290001,"control pin"),
        ("pg_max",6990001,"control pin"),("pg_max",2400000,"inconsistent PG"),
        ("boot_abs_min",-290001,"control pin"),("ctrl_min",-290001,"control pin"),
        ("ctrl_max",2990001,"control pin"),("rt_min",-290001,"control pin"),("rt_max",6990001,"control pin"),
        ("en_low",890001,"enable"),("en_high",1659999,"enable"),("en_max",6990001,"enable"),
        ("prebias_max",90001,"enable"),("prebias_max",190000,"enable"),
        ("current_err_ua",0,"L151 current"),("valley_ua",-730001,"L151 current"),
        ("peak_ua",2880000,"L151 current"),("fb_err_ns",0,"foldback threshold"),
        ("fb_err_ns",9701,"foldback threshold"),("fb_85_ns",-1800000,"foldback threshold"),
        ("fb_300_ns",-2134000,"foldback too late"),("fb_550_ns",-1532000,"foldback too late"),
        ("prebias_max",290001,"enable"),("pg_low",290001,"PG qualification"),
        ("fb_ready",764229,"PG qualification"),("fb_min",780449,"PG qualification"),
        ("fb_max",835301,"PG qualification"),("ph_min",-1990001,"PH or bootstrap"),
        ("ph_max",9990001,"PH or bootstrap"),("ph_min",0,"PH transient accounting"),
        ("ph_max",6990001,"PH transient accounting"),("ph_max",2200000,"missing PH swing"),
        ("boot_min",-290001,"PH or bootstrap"),("boot_max",6990001,"PH or bootstrap"),
        ("ss_reset",30000,"soft start reset"),("ss_reset",49999,"soft start reset"),("ss_reset",50000,"soft start reset"),("ss_200_ns",-2920000,"soft start order"),
        ("ss_600_ns",-1000000,"soft start current"),("ss_1100_ns",-1100000,"soft start order"),
        ("ss_1100_ns",700000,"soft start crossover"),("ss_1100_ns",4400000,"soft start crossover"),
        ("ss_200_ns",-2850000,"impossible soft start onset"),
        ("ctrl_min",70000,"inconsistent control"),("ctrl_max",1089999,"inconsistent control"),
        ("boot_abs_min",5030001,"inconsistent bootstrap"),
        ("cap_lo_pf",9399,"soft start reset"),("cap_hi_pf",10601,"soft start reset"),
        ("vin_min",4589999,"supply"),("vin_max",5090001,"supply"),
        ("vin_enable",4679999,"supply"),("vin_loaded",4709999,"supply"),
        ("ph_upper_fF",5001,"probe loading"),("ss_upper_fF",25001,"probe loading"),
        ("clock_ppm",False,"capture identity"),("clock_ppm",0,"uncertainty"),
        ("alignment_ns",8501,"uncertainty"),("rises",2,"interrupted capture"),
        ("slips",1,"interrupted capture"),("error_uv",0,"supply")):
        expect(reason,lambda r,d,e:r.__setitem__(k,v))
    expect("inconsistent bootstrap",lambda r,d,e:r.update(boot_min=2500000))
    for k,v,reason in (
        ("periods",row["trace"]["periods"]+"=",""),
        ("periods","not/base64","packing"),
        ("digest","0"*64,"trace integrity"),("cycles",1,"trace integrity"),
        ("cycles",23581,"incomplete trace"),("cycles",True,"packed trace"),
        ("tail_sync",80,"packed trace"),("tail_sw",1700,"packed trace")):
        expect(reason,lambda r,d,e:r["trace"].__setitem__(k,v))
    for i,j,val,reason in (
        (0,0,0,"empty run"),(2,1,1800,"PH frequency"),(1,1,5000,"capture window"),
        (2,2,137,"PH pulse"),(2,2,1148,"PH pulse"),(2,2,0,"empty run"),
        (1,2,2,"pulse uncertainty"),(0,3,8,"PH transient duration"),
        (1,4,8,"PH transient duration"),(2,0,500,"clock coverage"),(0,0,900,"capture window"),
        (0,1,5100,"PH modulation")):
        values=[list(r)for r in runs]
        values[i][j]=val
        expect(reason,lambda r,d,e:r.update(trace=c.encode(-2830000,values)))
    for period,why in ((1261,"PH modulation"),(2500,"late foldback"),(1800,"PH frequency")):
        seq=runs[:2]+[(23199,1250,890,0,0),(1,period,890,0,0)]
        expect(why,lambda r,d,e:r.update(trace=c.encode(-2830000,seq)))
    expect("PH startup order",lambda r,d,e:d.update(pg_lo=-1600000))
    expect("clock coverage",lambda r,d,e:d.update(through=27470000))
    expect("capture window",lambda r,d,e:e.update(closing_end=27471))
    expect("capture identity",lambda r,d,e:r.update(sync_upper_fF=20000))
    # Old 500 kHz candidate, a trace with pulse frequencies inside
    # the instantaneous band but mean outside the supported RT range,
    # and late full-rate despite both previous phase transitions.
    expect("PH frequency",lambda r,d,e:r.update(trace=c.encode(-2830000,
        [(150,8000,620,3,0),(200,4000,1400,0,0),(14150,2000,1450,0,0)])))
    for outside in (927,1741):
        expect("mean frequency",lambda r,d,e:r.update(trace=c.encode(-2830000,
            [(1,outside,400,3,0),(23200,outside,400,0,0)])))
    expect("foldback too late",lambda r,d,e:r.update(fb_550_ns=-1530000,fb_85_ns=-1527000,
                                                       fb_err_ns=1500,alignment_ns=900))
    print("PASS",count,"independent TPS57112C refusals. Both lots HOLD.")


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    compare()
    challenge()

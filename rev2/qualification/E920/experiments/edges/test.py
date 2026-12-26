"""Read-only regression entry point. Disposable trace files, no hardware I/O."""
import argparse
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import tempfile

import alias
import envelopes as calc
import fixture
import review


class Denials:
    def __init__(self):
        self.count = 0

    def __call__(self, why, operation, *args):
        try:
            operation(*args)
        except ValueError as exc:
            assert why in str(exc), (why, str(exc))
            self.count += 1
        else:
            raise AssertionError(why)


def arithmetic():
    """Independent rational oracle including exact ties and moving thresholds."""
    grid = tuple(F(i,32) for i in range(8,21))
    checked = 0
    for c0, step, v0, dv, t, mc in product(
            (699999,750000,1499800,1875001), (-82000,-5001,-5000,-1,0,1,71000),
            (2800000,3000000), (-91320,0,50000), (111,1000,1309), (1,4000,10000)):
        c1, v1 = c0+step, v0+dv
        ec, ev, mv = 17, 193, 10
        duration = F(t,1000)
        bc, bv = mc*duration**2/8, mv*duration**2/8
        low = max(F(c)+ec+bc-(v-ev-bv)/4 for c,v in ((c0,v0),(c1,v1))) < 0
        high = min(F(c)-ec-bc-(v+ev+bv)*5/8 for c,v in ((c0,v0),(c1,v1))) > 0
        negative = all((step+2*ec-q*(dv-2*ev))/duration + (mc+q*mv)*duration/2 < 0
                       for q in grid)
        assert calc.falling(c0,c1,v0,v1,ec,ev,mc*t*t,mv*t*t) == (low,high,low or high or negative)
        checked += 1

    def bound(a,b):
        return calc.falling(a,b,3000000,3000000,0,0,10000*1000**2,0)
    assert bound(748749,748749) == (True,False,True)
    assert bound(748750,748750) == (False,False,False)
    assert not bound(1500000,1495000)[2] and bound(1500000,1494999)[2]
    # Equal 0.7 V readings can conceal 0.9 V at the midpoint under
    # c(t) = 700000 + 200000*t*(2-t) in µV with t in ns.
    assert not calc.falling(700000,700000,3000000,3000000,0,0,400000*2000**2,0)[2]
    assert not calc.falling(1500000,1490000,3300000,2900000,0,0,0,0)[2]
    crossing = calc.Rise()
    crossing.push(0,1500000,3300000,100,100)
    crossing.push(1,1490000,2900000,100,100)
    assert crossing.pair is not None
    # Check the streaming maximum against all ordered pairs, with distinct
    # time-varying rail errors. The nearest point need not be the limiting pair.
    wave = [(i, 390000+(i*134411)%2280000, 2850000+(i*117771)%560000, 73*i,1009+i)
            for i in range(61)]
    def clip(q):
        return max(F(1,4),min(q,F(5,8)))
    minmax = [(clip(F(c-ec,v+ev)),clip(F(c+ec,v-ev))) for _,c,v,ec,ev in wave]
    expected = max(lo-top for i,(_,top) in enumerate(minmax) for lo,_ in minmax[i+1:])
    rising = calc.Rise()
    for point in wave:
        rising.push(*point)
    assert expected > 0 and F(*rising.best) == expected
    # Test adjacent chord compatibility at the exact curvature knee.
    a,ok = calc.secants(None,0,0,1000,0,5000)
    assert ok and calc.secants(a,5000,0,1000,0,5000)[1]
    assert not calc.secants(a,-5001,0,1000,0,5000)[1]
    for t, dv, e in product((100,1000,8000),(-20000,-10,0,10,20000),(1,100)):
        (l,b,h,d,span,_,_),ok = calc.secants(None,dv,e,t,3,4)
        choices = [F(dv+offset,t+jitter) for offset in (-2*e,2*e) for jitter in (-6,6)]
        assert (F(l,b),F(h,d),span,ok) == (min(choices),max(choices),t+6,True)
    return checked


def cycle(high=0, direction=0, speed=20000):
    d = dict(fixture.original.sample("held"), clk_open_high=high,
             host_rises=198 if speed==20000 else 99)
    if not high:
        d["clock_vil_ns"] = d["clock_open_ns"]+(9 if direction==-1 else 0)
    if direction:
        d.update(host_turn=direction,turn_begin_ps=-4870,turn_end_ps=4870,turn_err_ps=130)
    review.gate.trial(d,"held","actual")
    opened = d["clock_open_ns"]*1000
    mark = (opened-240,opened-160,20)
    return list(fixture.witness(d,speed,0)),d,speed,fixture.LIMIT,mark


def simulation(path, deny):
    wave = alias.replay(path)
    # There are even decimation phases on which every visible sample
    # falls. An independent lower bound follows from the original samples
    # at 10 ps. Check for ambiguity at that floor with ideal observations.
    interval = [y for t,y in wave if 0<=t<=30000]
    floor = F(max(abs(a-2*b+c) for a,b,c in zip(interval,interval[1:],interval[2:]))-4,F(1,10000))
    assert floor == 8549250000
    for stride in (125,250):
        monotone = 0
        for phase in range(stride):
            y = interval[phase::stride]
            if all(a>b for a,b in zip(y,y[1:])):
                assert all(a-b < floor*F(stride,100)**2/2 for a,b in zip(y,y[1:]))
                monotone += 1
        assert monotone == {125:11,250:40}[stride]
    # Replay the modeled socket gap into the active numerical reader.
    # The preamble, local rail, falling tail and unrelated host clock are
    # synthetic controls, not additional measured or simulated board data.
    rows,d,s,l,m = cycle(direction=-1)
    t0 = d["clock_open_ns"]*1000
    d = dict(d,clock_vil_ns=1288)
    review.gate.trial(d,"held","actual")
    host = {t-t0:h for t,_,_,h in rows}
    def upstream(t):
        a = t//1000 * 1000
        return host[a]+(host[a+1000]-host[a])*(t-a)//1000
    joined = [(t,1800000,3410000,h) for t,_,_,h in rows if t<t0]
    joined += [(t0+t,(y+500)//1000,3410000,upstream(t))
               for t,y in wave if 0<=t<=30000]
    joined += [(t,c,3410000,h) for t,c,_,h in rows if t>t0+30000]
    deny("definite rise",calc.inspect,joined,d,s,l,m)


def numerical(deny):
    for speed in (10000,20000):
        for high,direction in ((0,0),(1,0),(0,-1),(0,1)):
            result = calc.inspect(*cycle(high,direction,speed))
            assert result["samples"] == len(fixture.GRID)
            assert 0 < result["selector_to_low_ps"] <= 80000
    rows,d,s,l,m = cycle(1)
    opened = d["clock_open_ns"]*1000
    def refuse(msg, data=rows, event=d, limits=l, mark=m, bands=None):
        deny(msg,calc.inspect,data,event,s,limits,mark,bands)

    for field in calc.FIELDS:
        refuse("positive integer", limits=dict(l,**{field:0}))
    refuse("positive integer",limits=dict(l,host_uv=True))
    refuse("positive integer",limits=dict(l,rogue=1))
    refuse("first break bracket",mark=(opened-240,opened-200,20))
    refuse("first break bracket",mark=(opened-240,opened-160,7))
    refuse("first break order",mark=(opened-240,opened+5981,20))
    refuse("first break order",mark=(opened-13000,opened-110,20))
    refuse("VIL precedes",event=dict(d,clock_vil_ns=1247))
    refuse("parent span",event=dict(d,through_ns=d["bus_open_ns"]+9999))
    refuse("prehistory",rows[12:])
    refuse("short guarded clock tail",rows[:-13])
    refuse("aliased or unordered",rows[:1]+rows)
    refuse("aliased or unordered",rows[:150]+rows[151:])
    refuse("aliased or unordered",limits=dict(l,gap_ps=5003))
    refuse("reported high",[(t,140000,v,h) for t,c,v,h in rows])
    refuse("steady low",[(t,3000000,v,h) for t,c,v,h in cycle()[0]],dict(d,clk_open_high=0))
    refuse("clock summary",event=dict(d,clk_pin_high_uv=2800000))
    refuse("supply summary",event=dict(d,clock_supply_max_uv=3200000))
    refuse("late or ambiguous",event=dict(d,clock_vil_ns=d["clock_open_ns"]+17))
    refuse("VIL summary later",event=dict(d,clock_vil_ns=d["clock_open_ns"]+40))
    refuse("selector to sustained",event=dict(d,clock_sel_ns=d["clock_sel_ns"]-11))
    refuse("curvature contradicted",limits=dict(l,socket_uv_per_ns2=1))
    refuse("curvature contradicted",event=dict(d,level_err_uv=1000),limits=dict(l,socket_uv_per_ns2=1))
    refuse("host challenge",[(t,c,v,3000000) for t,c,v,h in rows])
    refuse("driven plateau",[(t,c,v,200000) for t,c,v,h in rows])
    refuse("host challenge",event=dict(d,host_rises=0))
    refuse("host slew summary",event=dict(d,slew_mv_ns=100))
    refuse("host sample voltage",[(t,c,v,-1) for t,c,v,h in rows])
    refuse("socket voltage envelope",[(t,-100 if t>opened+80000 else c,v,h) for t,c,v,h in rows])
    refuse("partial power",[(t,c,2700000 if t>opened+100000 else v,h) for t,c,v,h in rows])
    refuse("unresolved threshold",limits=dict(l,socket_uv=71000))
    refuse("VIL summary mismatch",event=dict(d,vil_margin_uv=790000))
    refuse("off summary mismatch",event=dict(d,off_clk_uv=60000))
    refuse("late clock voltage",[(t,305000 if t==opened+900000 else c,v,h) for t,c,v,h in rows],
           dict(d,off_clk_uv=290000))
    # An isolated narrow excursion almost ten microseconds after release.
    refuse("VIL summary mismatch",[(t,2100000 if t==opened+9990000 else c,v,h) for t,c,v,h in rows])
    bands = [dict(start_ns=0,end_ns=1300,card_min_uv=3150000,card_max_uv=3170000)]
    refuse("socket-sag summary",bands=bands)
    refuse("no socket-sag overlap",bands=[dict(bands[0],end_ns=100)])
    turnrows,event,*_ = cycle(direction=-1)
    refuse("handoff localization",turnrows,dict(event,turn_err_ps=59))
    refuse("direction at first break",turnrows,dict(event,host_turn=1))
    refuse("direction at first break",turnrows,event,dict(l,host_uv_per_ns2=990000))
    # A crossing confined to a few hundred ps cannot be witnessed by
    # merely asserting the nominal transition over an unsampled interval.
    refuse("host handoff direction",turnrows,dict(event,turn_begin_ps=-380,turn_end_ps=380))
    # Opposing endpoint errors permit a false transition even though there
    # is a real, much smaller negative slope in the samples.
    assert not calc.falling(1000000,999999,3300000,3300000,1,1,0,0)[2]


def parser(temp, root, doc, groups, deny):
    desc = doc["scopes"][0]
    assert len(desc["events"]) == 1
    path = root/(desc["scope"]+".scope")
    raw = path.read_bytes()
    target = temp/"numeric.scope"
    key = desc["events"][0].encode()
    segment = raw[raw.index(key):]
    head,records = segment.split(review.HEADER)
    row = records.splitlines(keepends=True)[0]
    t = row.split(b",")[1]

    def modified(why, payload, reuse=None, pinned=False):
        target.write_bytes(payload)
        d = desc if pinned else dict(desc,scope=sha256(payload).hexdigest())
        seen = set() if reuse is None else {reuse}
        deny(why,review.stream_capture,target,d,groups[0],doc["limits"],seen)

    # Even if the outer hash is recomputed, the inner cardinality, hashes,
    # labels and channel order must match the actual case and sample count.
    modified("missing original export",b"vendor bytes only\n")
    modified("native capture length",fixture.prefix(b"")+segment)
    prefix = bytearray(raw[:-len(segment)])
    prefix[-2] ^= 1
    modified("native capture digest",bytes(prefix)+segment)
    modified("native delimiter",raw.replace(b"\n"+key,b"!\n"+key))
    modified("wrong segment",raw.replace(key,b"a"*64))
    modified("sample count or channels",raw.replace(review.HEADER,review.HEADER.replace(b"_5_",b"_9_")))
    modified("sample sequence",raw.replace(row,b"1"+row[1:]))
    modified("noncanonical integer",raw.replace(row,row.replace(t,b"+"+t)))
    modified("truncated or long line",raw[:-1])
    modified("undeclared bytes",raw+segment)
    modified("sample count",raw.replace(head,head.rsplit(b",",1)[0]+b",1\n"))
    modified("first break bracket",raw.replace(head,b",".join(head.split(b",")[:3]+[b"0",head.split(b",")[4]])))
    modified("duplicate payload",raw,sha256(records).hexdigest())
    native = raw.partition(b"\n")[2].partition(b"\n")[0].partition(b",")[2].decode()
    modified("duplicate payload",raw,native)
    modified("scope changed",fixture.prefix(b"other native data")+segment,pinned=True)
    target.write_bytes(raw)
    link = temp/"ref"
    link.symlink_to(target)
    deny("missing or linked",review.stream_capture,link,desc,groups[0],doc["limits"],set())
    link.unlink()
    link.hardlink_to(target)
    deny("file or link count",review.stream_capture,target,desc,groups[0],doc["limits"],set())
    link.unlink()


def registration(run, sag, index, doc, deny):
    root = index.parent

    def altered(why, **replacements):
        obj = fixture.put(root,dict(doc,**replacements))
        deny(why,review.review,run,sag,obj)

    wrong = "wrong identity, owner or event index"
    altered(wrong,identity=dict(doc["identity"],serial="second unit"))
    altered(wrong,acquisition_id="a"*32)
    altered(wrong,run_sha256="a"*64)
    altered(wrong,socket_index="a"*64)
    altered(wrong,channels=doc["channels"][::-1])
    altered(wrong,disposition="PASS")
    altered(wrong,scopes=doc["scopes"][:-1])
    first,second,*other = doc["scopes"]
    altered(wrong,scopes=[first,first,*other])
    altered(wrong,scopes=[dict(first,slot=False),second,*other])
    altered(wrong,scopes=[first,dict(second,events=second["events"][:-1]),*other])
    altered(wrong,scopes=[first,dict(second,events=second["events"][::-1]),*other])
    altered("duplicate payload",qualification_sha256=first["scope"])
    altered("duplicate payload",qualification_sha256=None)
    altered("missing qualification",qualification_sha256="b"*64)
    altered("qualification does not cover",limits=dict(doc["limits"],alignment_ps=1))
    altered("qualification does not cover",limits=dict(doc["limits"],card_uv_per_ns2=1))
    altered("positive integer",limits=dict(doc["limits"],time_ps=0))
    proof = root/(doc["qualification_sha256"]+".qualification")
    raw = proof.read_bytes()
    proof.write_bytes(raw+b"extra text")
    deny("qualification digest",review.review,run,sag,index)
    proof.write_bytes(raw)
    header = review.calibration(doc)
    key = sha256(header).hexdigest()
    (root/(key+".qualification")).write_bytes(header)
    altered("qualification does not cover",qualification_sha256=key)
    duplicate = b'{"limits":null,'+index.read_bytes()[1:]
    path = root/(sha256(duplicate).hexdigest()+".json")
    path.write_bytes(duplicate)
    deny("duplicate property",review.review,run,sag,path)
    index_bytes = index.read_bytes()
    index.write_bytes(index_bytes+b" ")
    deny("index digest",review.review,run,sag,index)
    index.write_bytes(index_bytes)
    # Independently corrupt each of the ordinary and U801 owner paths.
    for scope in (first["scope"], other[-1]["scope"]):
        owner = root/(scope+".owner.json")
        old = owner.read_bytes()
        owner.write_text(json.dumps(dict(json.loads(old),slot=500)))
        deny("scope owner",review.review,run,sag,index)
        owner.write_bytes(old)
        file = root/(scope+".scope")
        raw = file.read_bytes()
        file.write_bytes(raw[:-33])
        deny("waveform digest",review.review,run,sag,index)
        file.write_bytes(raw)
    original = run.read_bytes()
    run.write_bytes(original+b" ")
    deny("parent or inventory",review.review,run,sag,index)
    run.write_bytes(original)


def main(trace):
    deny = Denials()
    cases = arithmetic()
    simulation(trace,deny)
    numerical(deny)
    with tempfile.TemporaryDirectory(prefix="clock-evidence-") as directory:
        temp = Path(directory).resolve()
        run,sag,index = fixture.build(temp)
        root,plan,groups = review.inventory(run,sag)
        assert plan["qualification_sha256"] is None and all(v is None for v in plan["limits"].values())
        doc = json.loads(index.read_bytes())
        parser(temp,root,doc,groups,deny)
        registration(run,sag,index,doc,deny)
        result = review.review(run,sag,index)
        assert (result["disposition"],result["index"]) == ("HOLD",index.stem)
        assert (result["scopes"],result["events"],result["samples"]) == (258,1212,2501568)
        assert {k:v["ps"] for k,v in result["worst"].items()} == dict(
            interval_ps=5004,selector_to_low_ps=69008,tail_spare_ps=60992)
    print(f"HOLD. {cases} interval comparisons, {deny.count} refusals, 258 synthetic scopes, "
          "1212 events, 2501568 samples. 24 modeled rises. No physical credit.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--trace",default=alias.REFERENCE,type=Path)
    if not __debug__:
        cli.error("Run without optimization")
    main(cli.parse_args().trace)

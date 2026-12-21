"""Independent offline regressions on GR86 E9.18 at 4633528.

From a trusted checkout root run python3 -B /path/to/this.py [group ...].
Groups are rails sd pg inspect cad en. The last two need kicad-cli and
ngspice respectively. Set NGSPICE to an absolute batch executable if needed.
Python 3.11+, GNU C++17, OpenSSL and the project test dependencies are assumed.
A successful exit reproduces the defects. No release or live station activity.
"""
import ast
import collections
import csv
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

sys.dont_write_bytecode = True
os.environ.pop("GR86_I05_CUSTODY", None)
ROOT = Path.cwd()
E = ROOT / "rev2/qualification/E918"
B = E / "buck"
A = E / "auxiliary"
sys.path[:0] = [str(B), str(A)]
FLAGS = ["g++", "-std=c++17", "-O3", "-ffp-contract=off"]


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def load(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def rails(tmp):
    """Keep the exact 108 C170-fitted long-hold cases. Change only specified inputs."""
    import experiment as x
    run(*FLAGS, A/"pcmc.cpp", "-o", tmp/"sim")
    base = [k for mode, k in x.corners() if mode == "settling" and k["cff"]]
    assert len(base) == 108
    for cs, cb, card, ppm in [(40,38,12,500), (40,38,12,1000),
                              (40,38,8,500), (40,38,22.1,1000), (44,42,12,1000), (48,46,12,1000)]:
        trials = [x.trial("T"+str(i), cs=cs, cb=cb, card=card,
                          vref=x.divider(k["level"], age=ppm*1e-6), **k)
                  for i,k in enumerate(base)]
        (tmp/"inputs").write_text("\n".join(line for _,line in trials)+"\n")
        run(tmp/"sim", "inputs", "results", "trace", cwd=tmp)
        data = []
        for (info,_), row in zip(trials, load(tmp/"results"), strict=True):
            assert info["id"] == row["id"]
            info.update({k:float(v) for k,v in row.items() if k != "id"})
            data.append(x.margins(info))
        fail = sum(not d["rail_screen"] for d in data)
        low, high = [min(d[k+"_guard_mV"] for d in data) for k in ("lower","upper")]
        print(f"U151 {cs}/{cb} uF, card {card} uF, {ppm} ppm. Misses {fail}/108. "
              f"Low {low:+.6f}, high {high:+.6f} mV", flush=True)
        if (cs, cb, card) == (40, 38, 12):
            assert fail == (0 if ppm == 500 else 108)


def sd(tmp):
    import recorder
    src = recorder.harness()
    origin = {r["case"]:r for r in load(B/"stimuli.csv")}
    for reduction in (0, 30):
        model = src
        if reduction:
            assert model.count("(.240+.230+rush)") == 1
            model = model.replace("(.240+.230+rush)", "(.210+.230+rush)")
        (tmp/"rec.cpp").write_text(model)
        run(*FLAGS, tmp/"rec.cpp", "-o", tmp/"rec")
        tests = []
        for name, ns, esr in [("hot16",100,.098), ("upperLowC16",100,.098),
                              ("upperLowC16",100,.057), ("upperLowC16",10,.098)]:
            tests.append(dict(origin[name],case=f"{name}_{ns}_{esr}", study="1X",
                              maxstep_us=ns/1000, Rpoly_plus_link_ohm=esr, sd_edge=1960))
        recorder.write(tmp/"cases.csv", tests)
        run(tmp/"rec", tmp/"cases.csv", tmp, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        phases = {r["case"]:r for r in load(tmp/"phases-HOLD.csv") if r["phase"] == "charge"}
        for test, result in zip(tests,load(tmp/"runs-HOLD.csv"),strict=True):
            assert result["case"] == test["case"]
            peak = float(result["peak_A"])
            q = phases[test["case"]]
            print(f"SD {test['case']} reduction {reduction} mA. Winding {peak:.8f} A, "
                  f"transfer {float(q['load_peak_mA']):.3f} mA, cuts {result['limit_hits']}", flush=True)
            assert (peak > 1.25) == (not reduction and test["case"].startswith("upper"))


def en(tmp):
    import protection
    ref, = [c for c in protection.cases() if c[0] == "stress" and c[2] == 50]
    for i, (vt,kp,dt,cap) in enumerate([(.8,.10,.05,"double"), (2.4,.10,.05,"double"),
           (2.,.04,.025,"max"), (2.,.04,.025,"double"), (2.,.04,.0125,"double")]):
        case = (*ref[:7],dt,cap,vt,ref[10],kp,*ref[12:])
        row,_ = protection.ramp(tmp,i,case)
        print(f"16 V fall in 50 us, MOS {cap}, Vth {vt}, KP {kp}, dt {dt} us. "
              f"EN minimum {row['EN_low']:.6f} V, max EN-VIN {row['above_VIN_V']:.6f} V", flush=True)
        if cap == "double" and vt >= 2.:
            assert row["EN_low"] < -.30


def cad(tmp):
    from xml.etree import ElementTree as ET
    copy = tmp/"cad"
    shutil.copytree(E/"cad",copy)
    pcb = copy/"GR86_Rev1.kicad_pcb"
    source = pcb.read_text()
    cli = os.environ.get("KICAD_CLI","kicad-cli")
    run(cli,"sch","erc","--severity-all","--format","json","-o",tmp/"erc.json",
        pcb.with_suffix(".kicad_sch"))
    assert not any(s["violations"] for s in json.loads((tmp/"erc.json").read_text())["sheets"])
    run(cli,"sch","export","netlist","--format","kicadxml","-o",tmp/"native.xml",
        pcb.with_suffix(".kicad_sch"))
    def nets(p):
        return {n.get("name"):sorted((x.get("ref"),x.get("pin")) for x in n.findall("node"))
                for n in ET.parse(p).findall(".//nets/net")}
    match = nets(tmp/"native.xml")
    assert match == nets(E/"checks/native.xml") and len(match) == 276
    for size in ("1.55","1.64","1.70"):
        text, count = re.subn(r"\(size 1\.55 1\.55\)(?=\s*\(drill 1\.02\))",
                              f"(size {size} {size})",source)
        assert count == 42
        pcb.write_text(text)
        run(cli,"pcb","drc","--severity-all","--schematic-parity","--all-track-errors",
            "--refill-zones","--format","json","-o",tmp/"drc.json",pcb)
        drc = json.loads((tmp/"drc.json").read_text())
        items = drc["violations"]
        if size == "1.55":
            gaps = collections.Counter(re.search(r"\[(.*?)\]",v["items"][0]["description"])[1]
                                       for v in drc["unconnected_items"])
            assert not items and not drc["schematic_parity"]
            assert gaps == {r["net"]:int(r["open_connections"])
                            for r in load(E/"checks/unrouted-HOLD.csv")}
            print(f"Native connectivity {len(match)} nets. {sum(gaps.values())} opens on {len(gaps)} nets.")
        pairs = [v for v in items if v["type"]=="clearance"]
        def num(prefix):
            return len({a["uuid"] for v in pairs for a in v["items"] if a["description"].startswith(prefix)})
        mask = sum(v["type"]=="solder_mask_bridge" for v in items)
        rules = [sum(n in v["description"] for v in pairs) for n in ("Logic","Protected","Raw")]
        print(f"Header OD {size}. Clearance pairs {len(pairs)}, tracks {num('Track')}, "
              f"pins {num('PTH pad')}, logic/protected/raw {rules}, mask flags {mask}")
        if size == "1.70":
            assert rules == [31,10,7] and (num("Track"),num("PTH pad"),mask) == (40,20,7)


def pg(tmp):
    """Change only the host stimulus and observers for the frozen E9 worker."""
    fixture = E.parent/"E9/firmware-source/firmware/rev1/tests/test_storage_worker.py"
    spec = importlib.util.spec_from_file_location("fixture",fixture)
    f = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(f)

    def change(a,b):
        assert f.FIXTURE.count(a) == 1
        f.FIXTURE = f.FIXTURE.replace(a,b)

    change('int digitalRead(int pin){', r"""
unsigned pgReads=0;
bool pg() {
 auto t=uint32_t(clockMs-started);
 return t<std::stoul(getenv("DROP")) || t>=std::stoul(getenv("RISE"));
}
void observePG(const char* event){
 printf("%s at %u ms, PG=%d\n",event,unsigned(clockMs-started),int(pg()));
}
int digitalRead(int pin){
 if(pin==board::coreRailsGood){++pgReads;return pg()?HIGH:LOW;}
""")
    for anchor,name in [(' ++powerUps;', 'enable'), (' ++mountAttempts;', 'mount'),
                        (' ++writeCount;', 'write'), (' assert(fd==fdActive);++syncCount;', 'fsync')]:
        change(anchor,anchor+' observePG("'+name+'");')
    change(' try{callback(nullptr);return 2;}catch(const Finished&){}',r"""
#ifdef GR86_E9
 recording::identify(0x123456,0xabcdef,5);
#endif
 try{callback(nullptr);return 2;}catch(const Finished&){}
 printf("total PG reads %u\n",pgReads);
""")
    worker = f.StorageWorker
    worker.setUpClass()
    try:
        for case,drop,rise,marker in [
            ("normal",0,0,"fsync at 664 ms, PG=1"),
            ("normal",630,700,"write at 664 ms, PG=0"),
            ("normal",640,655,"write at 664 ms, PG=1"),
            ("retry-good",800,940,"mount at 879 ms, PG=0"),
            ("normal",1600,1800,"fsync at 1672 ms, PG=0")
        ]:
            path = tmp/str(drop)
            path.mkdir()
            (path/"AABBCCDD.GR1").write_bytes(b"previous session")
            env = dict(os.environ,DROP=str(drop),RISE=str(rise))
            proc = subprocess.run([worker.e9,case],cwd=path,env=env,text=True,
                                  capture_output=True,timeout=15,check=True)
            print(f"{case} PG low [{drop},{rise}) ms from worker start\n{proc.stdout}")
            assert marker in proc.stdout and "total PG reads 0" in proc.stdout
    finally:
        worker.tmp.cleanup()


def i918_custody(tmp):
    import receipt_test as rt
    key, pub = tmp/"synthetic.private", tmp/"synthetic.pub"
    rt.openssl("genpkey", "-algorithm", "Ed25519", "-out", key)
    rt.openssl("pkey", "-in", key, "-pubout", "-out", pub)
    unit = rt.station(tmp, pub)
    unit.begin("logger")
    # Same short erased logger case as receipt_test.erased_short, with
    # an extra nonblank, incomplete display read present at preflight.
    short = b"\xff"*((rt.PROFILES["logger"][1] << 20)-1)
    cap = dict(unit.read("logger", "capture"), initial_sha256=rt.sha256(short).hexdigest())
    unit.file("logger", "initial.bin").write_bytes(short)
    unit.file("logger", "capture.json").write_bytes(rt.encode(cap))
    unit.file("display", "initial.bin").write_bytes(bytes([0, 255]))
    unit.cmd("preflight", *unit.opt("logger"), why="full dump length")
    hold, = unit.station.glob("*/hold.json")
    evidence = json.loads(hold.read_bytes())["files"]["display-initial.bin"]
    assert evidence["status"] == "preserved" and evidence["bytes"] == 2 and not evidence["all_ff"]
    # An independent reviewer signed a mistaken, fresh reacquisition.
    second = rt.authorized(unit, 2, hold, key)
    for target in ("logger", "display"):
        second.ok_target(target)
    archive = tmp/"simulated.zip"
    second.cmd("pack", str(archive))
    with zipfile.ZipFile(archive) as z:
        assert len(z.namelist()) == 9 and z.testzip() is None
    print("I05 reproduced. A held nonblank display read still allowed signed reacquisition, two claims and pack.")


def i918_retention(tmp):
    import bench
    staged = bench.scope["stage"](tmp/"E918")
    sys.path.insert(0, str(staged))
    import inspect_run
    # Reuse just the two trace generators from the staged test, without its CLI.
    tree = ast.parse((staged/"test.py").read_text())
    tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef)
                 and n.name in {"artificial", "old_trace"}]
    fixture = {}
    exec(compile(tree, "E918 synthetic trace", "exec"), fixture)
    rows = list(fixture["artificial"]("retained"))
    assert rows[-1]["end_s"] == 1800
    for label, change in [
        ("control", {}),
        ("U405 powered throughout outage", dict(u405_in_min_V=4.8, u405_out_min_V=3.55, u405_out_max_V=3.65)),
        ("empty C407 throughout outage", dict(c407_max_V=0.01)),
    ]:
        trial = [dict(r, **change) if r["start_s"] >= 0 else r for r in rows]
        minimum = inspect_run.retention(trial, "retained", 0.01)
        assert minimum == 2.14
        print(f"A03 {label} accepted at {minimum:.2f} V guarded minimum.")


def inspect_station(tmp):
    sys.path.insert(0,str(E/"tools"))
    i918_custody(tmp)
    i918_retention(tmp)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    groups = dict(rails=rails, sd=sd, pg=pg, cad=cad, en=en, inspect=inspect_station)
    assert (B/"recorder.py").is_file(), "Run at repository root"
    tree = subprocess.check_output(["git","rev-parse","HEAD:rev2/qualification/E918"],text=True).strip()
    assert tree=="bf6eb7ee88afca31bd975e3e44716900ba6991bd","Use the 4633528 study"
    selected = sys.argv[1:] or list(groups)
    if not set(selected) <= groups.keys():
        raise SystemExit("Choose from "+" ".join(groups))
    for item in selected:
        with tempfile.TemporaryDirectory(prefix="gr86-e918-") as d:
            tmp = Path(d).resolve()
            assert not tmp.is_relative_to(ROOT), "Use TMPDIR outside the checkout"
            groups[item](tmp)
    print("Selected historical observations reproduced. No hardware approval.")

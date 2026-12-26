"""Exercise the actual filtered notification scheduler with an observed radio boundary."""
from collections import Counter, defaultdict
import csv
from io import StringIO
from hashlib import sha256
from argparse import ArgumentParser
from pathlib import Path
import subprocess
import sys
import tempfile
from prior import pre_admission, pre_priority

HERE = Path(__file__).resolve().parent
FW = HERE.parent/"firmware-source/firmware/rev1"
sys.path.insert(0, str(FW/"protocol"))
from rev1_codec import StorageHeartbeat


def compile_trial(src, root):
    root.mkdir(exist_ok=True)
    source = subprocess.check_output([sys.executable, "-B", src/"tools/update_manifest.py"], text=True).strip()
    fw = src/"cca_telemetry"
    ino = (fw/"cca_telemetry.ino").read_text()

    def block(left, right):
        assert ino.count(left) == 1, left
        start = ino.index(left)
        return ino[start:ino.index(right, start)]

    # Reject a changed production call order before using the host adapter.
    loop = block("static void loopImpl() {", "}  // namespace cca")
    pos = [loop.index(k+"(") for k in ("serviceBleEvents", "serviceMonitor",
           "serviceCanReceive", "serviceGjpPhone", "publishDiagnostics",
           "serviceGps", "serviceCanForwarding")]
    assert sorted(pos)==pos
    receive = block("static void serviceCanReceive(", "static bool sendCanSlot(")
    assert receive.index("recording::capture(frame)") < receive.index("!routeDecision(frame.identifier).allowed") < receive.index("cacheCanFrame(")
    assert "void loop() {\n  storageHeartbeat();\n  cca::loopImpl();" in ino
    # Extract each source by its own declarations, never by line number.
    pieces = [
        "#define CHECK_ADMISSION" if "static bool admissionTurn(" in ino else "",
        block("static bool g_profileEnabled =", "static void loadRuntimeConfig"),
        block("static NimBLEServer* g_bleServer", "static void startAdvertisingIfNeeded"),
        block("enum class BleEventType", "static void queueBleEvent"),
        block("static void handleRaceChronoFilterWrite", "class FilterCallbacks"),
        block("static void serviceMonitor(", "static void initBle("),
        block("static uint32_t g_canSlotEvictions", "static uint32_t g_virtualIdCollisionCount"),
        block("struct CanSlot {", "static void updateCanStatus("),
        block("static bool sendCanSlot(", "// -----------------------------------------------------------------------------"),
    ]
    (root/"priority.inc").write_text("\n".join(pieces))
    (root/"publish.inc").write_text(block("static void storageHeartbeat() {", "void loop() {"))
    subprocess.run(["g++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-Wno-unused-variable",
                    "-Wno-unused-function", "-O2", "-fsanitize=undefined", "-fno-sanitize-recover=all",
                    "-I", root, "-I", fw, HERE/"priority.cpp", fw/"src/monitor.cpp", fw/"src/gjp_flex.cpp", fw/"src/protocol/live.cpp", "-o", root/"trial"],
                   check=True)
    return source, root/"trial"


def cases():
    for n in (0, 11, 21):
        for dt, jitter in ((1, 0), (2, 0), (4, 0), (1, 4)):
            for phase in (3, 5):
                yield "burst", dt, jitter, 1, 20, n, phase, 60000, 0
    for rate in (10, 20, 50, 2000):
        for gps in (0, 1):
            for n in (0, 21, 100):
                yield "steady", 1, 4, gps, rate, n, 3, 32000, 0
    for name in ("steady", "wrap", "chatter"):
        for rate in (10, 20):
            yield name, 1, 4, 1, rate, 21, 3, 60000, 1
    for name in ("deny", "partial", "filter", "reconnect", "unsub", "pause", "outage", "air",
                 "fault0", "fault1", "fault2", "fault3", "fault4"):
        yield name, 1, 4, 1, 20, 21, 3, 18000, 0
    for name in ("late","async","alias"):
        yield name, 1, 4, 1, 20, 21, 3, 18000, 0
    for name in ("gjp-fault","gjp-select","gjp-65535"):
        yield name, 1, 0, 1, 20, 0, 3, 70000 if name=="gjp-65535" else 12000, 0
    # Include both sides of the 89 ordinary / 7 local capacity boundary.
    # Allow-All is big endian. Zero means a ten-millisecond minimum.
    for count in (88, 89, 90, 100):
        for interval in (0, 1, 10, 20, 40, 50, 100, 2000, 65535):
            yield "all-"+str(interval), 1, 4, 1, 20, count, 3, 70000 if interval==65535 else 10000, 0
    yield "all-65535", 1, 4, 1, 20, 100, 3, 295000, 0
    for name in ("steady","chatter"):
        for dt in (1, 2, 4, 5):
            for n in (21, 100):
                yield name, dt, 0, 1, 10, n, 3, 70000, 1
    for phase in (5, 7, 11):
        yield "steady", 1, 0, 1, 10, 100, phase, 70000, 1
    yield "steady", 1, 0, 1, 10, 128, 3, 120000, 1
    yield "all-65535", 1, 4, 1, 20, 128, 3, 150000, 0
    yield "all-65535", 1, 4, 1, 20, 128, 3, 295000, 0
    yield "sequence", 2, 0, 1, 20, 0, 0, 265000, 0


class Peak:
    """Largest n - rate * elapsed over all closed windows, in thousandths."""
    def __init__(self, rate):
        self.rate = rate
        self.count = self.peak = self.floor = 0

    def spend(self, t):
        start = self.count*1000 - self.rate*t
        self.floor = min(start, self.floor)
        self.count += 1
        self.peak = max(self.peak, start + 1000 - self.floor)


def longest(times, start, end):
    times = [start, *(x for x in times if x >= start), end]
    return max(y - x for x, y in zip(times, times[1:]))


def evaluate(binary, params, candidate):
    mode, dt, jitter, gps, rate, count, phase, duration, monitor = params
    all_rate = (int(mode[4:]) or 10) if mode.startswith("all-") or mode=="gjp-65535" else None
    proc = subprocess.run([binary, *map(str, params)], capture_output=True, text=True, timeout=12)
    assert not proc.returncode, (params, proc.stderr)
    stamps = defaultdict(list)
    sessions = []
    can_pass = Counter()
    spent = Counter()
    failures, unheard, reissued = [], [], []
    snapshots, sources, old_parts, intervals = [], {}, set(), []
    observed = 0
    gate = 0
    high_lag = 0
    success_gap = []
    post_async = []
    inhibited = 0
    for line in proc.stdout.splitlines():
        kind, when, *args = line.split()
        t = int(when)
        assert observed <= t
        observed = t
        if kind == "Z":
            sends, errors, rate_drop, stale, evictions, configured = map(int, args)
            continue
        if kind == "C":
            decoder = StorageHeartbeat()
            shared, storage = Peak(120), Peak(6)
            sessions.append((shared, storage))
            live = True
            last = {}
            epoch = t
            continue
        if kind == "D":
            live = False
            continue
        if kind == "N":
            post_async.append(t)
            inhibited = t+100
            continue
        if kind == "F":
            gate = int(args[0])
            continue
        assert live
        shared.spend(t)
        if kind != "M":
            assert t >= inhibited, (mode,t,inhibited)
        if kind == "G":
            spent["gps"] += 1
            continue
        if kind == "M":
            spent["monitor"] += 1
            spent["refresh"] += int(args[0] == "4")
            continue
        assert kind == "T" and gate in (0, 1, 2)
        pid, built, ok, heard = map(int, args[:4])
        assert epoch <= built <= t <= built+500
        assert not failures or t-failures[-1] >= 100, (mode, t, failures[-1])
        can_pass[t] += 1
        oil, diagnostic = pid == 0x710, pid == 0x777
        beat = 0x778 <= pid <= 0x77c
        if beat:
            storage.spend(t)
        if gate == 1:
            if beat:
                assert mode == "filter" or (mode == "partial" and pid == 0x779), (mode, pid, t)
            else:
                assert (oil or diagnostic) and mode != "unsub"
        if not ok:
            inhibited = t+100
            failures.append(t)
            continue
        if oil:
            assert can_pass[t] == 1
        minimum = rate if oil else 2000 if diagnostic else 100 if beat else 40
        if mode.startswith("gjp") and pid == 1802:
            minimum = 100
        if all_rate is not None:
            minimum = all_rate
        if gate == 1 and beat and mode == "filter":
            minimum = 1500
        if gate == 2 and mode != "unsub":
            minimum = 10
        if pid in last and not (oil or diagnostic or beat):
            success_gap.append(t-last[pid])
        if pid in last and t-last[pid] < minimum:
            assert not candidate and (count>89 or mode=="alias" or mode.startswith("gjp")) and not oil and not diagnostic and not beat, (params, t, pid, last[pid], minimum)
            reissued.append(t-last[pid])
        last[pid] = t
        if not heard:
            unheard.append(t)
            continue
        stamps[pid].append(t)
        if not beat:
            continue
        packet = bytes.fromhex(args[4])
        assert len(packet) == 8
        seq = packet[0]
        old_parts.add((epoch,built))
        high_lag = max(high_lag,t-built)
        decoder.accept(pid, packet, t/1000)
        value = decoder.latest(t/1000)
        if value is not None:
            # All five fragments must refer to the same publication, with
            # the exact acquisition loss count and the new connection only.
            assert all(sources.get((epoch, seq, x)) == built
                       for x in range(0x778, 0x77d) if x != pid), (mode,t)
            expected = 0 if built < 2010 else 8 if built >= 2090 else (built-2010)//10
            assert value["dropped"] == expected and value["restart_count"] == 42
            assert (epoch, built) in old_parts
            old_parts.remove((epoch, built))
            snapshots.append((t, built, value["state"], expected))
            if gate == 1:
                assert mode == "filter"
                intervals.append(t)
        sources[epoch, seq, pid] = built

    assert max(can_pass.values()) <= 4
    assert sum(can_pass.values()) + spent["gps"] == sends + len(failures)
    assert len(failures) + len(post_async) == errors
    assert all(shared.peak <= 24000 for shared, _ in sessions)
    if candidate:
        assert all(storage.peak <= 10000 for _, storage in sessions)
    if mode=="async":
        assert not candidate or len(unheard) == len(post_async) == 1
    elif mode=="air":
        assert len(unheard) == 1 or not candidate
    elif mode.startswith("fault"):
        assert len(failures) == 1 or not candidate
    elif mode=="outage":
        assert len(failures) >= 5
    else:
        assert not unheard and not failures
    if mode=="reconnect":
        assert len(sessions)==2
    if mode=="filter" and candidate:
        assert len(intervals)>=2
    if mode=="partial":
        assert (not candidate or len([t for t in stamps[0x779] if 6100<=t<=12000])>=5)
    if monitor and candidate:
        assert configured==31 and spent['refresh'] >= 8
    valid = [t for t,built,state,loss in snapshots if built>=3540 and loss==8 and state==2]
    interrupted = [t for t,built,state,_ in snapshots if 2010<=built<3540 and state!=2]
    # Profile IDs are listed independently from the mock. Count how many
    # different PIDs actually got through after the initial burst.
    regular = {pid:[t for t in times if t>=4000] for pid,times in stamps.items()
               if pid!=0x710 and not 0x777<=pid<=0x77c}
    counts = [len(v) for v in regular.values() if v]
    worst = max((longest(v,4000,duration) for v in regular.values()),default=0)
    all_reports = [t for t,built,state,loss in snapshots]
    # Include both edges of the run and all irregular state changes.
    largest = longest(all_reports, epoch if len(sessions) == 1 else 0, duration)
    return dict(case=mode, tick_ms=dt, jitter_choices=jitter, gps=gps, oil_ms=rate, ids=count,
                phase=phase, duration_ms=duration, monitor=monitor, connects=len(sessions),
                reports=len(snapshots), partial=len(old_parts), alert_ms=interrupted[0] if interrupted else "",
                recovered_ms=valid[0] if valid else "", longest_ms=longest(valid,3540,duration),
                all_gap_ms=largest, fresh_age_ms=high_lag, reconnect_ms=next((t-epoch for t in valid if epoch and t>=epoch),""),
                loss_after_ms=next((t for t in valid if t>=(5650 if mode=="outage" else 5200)),""),
                alerts_unheard=len(unheard), errors=errors, gps_sends=spent["gps"], oil_sends=len(stamps[0x710]),
                diagnostics=len(stamps[0x777]), refresh=spent["refresh"],
                ids_total=len(regular), all_first_ms=max((times[0] for pid,times in stamps.items()
                            if times and pid!=0x710 and not 0x777<=pid<=0x77c), default=0),
                min_ordinary_ms=min(success_gap,default=""), ids_after_4s=len(counts), least=min(counts,default=0), most=max(counts,default=0),
                pid_gap_ms=worst, short_ordinary=len(reissued), min_short_ms=min(reissued,default=""), sends=sends, stale=stale, evictions=evictions, rate_refused=rate_drop,
                max_can_pass=max(can_pass.values()), max_all_milli=max(a.peak for a,b in sessions),
                max_status_milli=max(b.peak for a,b in sessions),
                transcript_sha256=sha256(proc.stdout.encode()).hexdigest())


CANDIDATE = "a8d94ee8db2e86e2c29ce0a75b0e98557f4a9a70e27ea1afa97a2842a8d8c638"


def qualify(r):
    """Regress these particular trajectories, without claiming a radio deadline."""
    mode, n, dt = r["case"], r["ids"], r["duration_ms"]
    assert r["reports"] and not r["short_ordinary"], r
    if mode in ("burst", "steady", "wrap", "sequence", "chatter"):
        assert 2010 <= r["alert_ms"] <= 2250 and 3540 <= r["recovered_ms"] <= 3800, r
        assert r["fresh_age_ms"] <= 450 and r["longest_ms"] <= (22000 if mode=="chatter" else 1050)
        assert r["all_gap_ms"] <= (2000 if mode=="chatter" else 1200), r
        if mode != "chatter":
            assert not r["partial"] and r["reports"] >= dt//1000
        assert r["ids_after_4s"] == r["ids_total"] == n, r
        if n and n <= 89:
            assert r["most"]-r["least"] <= 1 and r["least"] > 0
        assert r["gps_sends"] == r["gps"]*11*(dt//1000), r
        assert r["oil_sends"] >= (dt-1)//(r["oil_ms"]+4), r
        assert r["diagnostics"] >= dt//2000-1
        if r["monitor"]:
            assert r["refresh"] >= dt//1000-2
    if mode in ("partial","deny","unsub","filter"):
        assert r["reports"] >= 12 and r["all_gap_ms"] < 7500
    if mode in ("reconnect","late"):
        assert 0 < r["reconnect_ms"] <= 1000
    if mode=="late":
        assert 3800 <= r["recovered_ms"] < 5000
    if mode=="pause":
        assert r["stale"] >= 1 and r["partial"] >= 1
    if mode in ("outage","async","pause","reconnect","air") or mode.startswith("fault"):
        assert r["loss_after_ms"] <= 6000 and r["all_gap_ms"] <= 2100
    if mode.startswith("all-"):
        assert r["diagnostics"] and r["oil_sends"] and not r["partial"]
        if n==128 and dt==150000:
            # Explicit 65535 ms plus more IDs than cache slots. Some
            # arrivals are necessarily delayed by more than one turn.
            assert 89 < r["ids_total"] < 128
        else:
            assert r["ids_total"] == n
    if mode.startswith("gjp"):
        assert r["ids_total"] == 1
        assert r["min_ordinary_ms"] >= (65535 if mode=="gjp-65535" else 100)
    if mode=="alias":
        assert r["ids_total"] == 21 and r["min_ordinary_ms"] >= 40


def main():
    parser = ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        parser.error("assertions required")
    streams = list(cases())
    rows = []
    with tempfile.TemporaryDirectory() as root:
        base = Path(root)
        for name, restore in (("before", pre_priority), ("interval-only", pre_admission),
                              ("candidate", None)):
            src = restore(base/name) if restore else FW
            sha, binary = compile_trial(src, base/(name+"-test"))
            if not restore:
                assert sha == CANDIDATE
            for params in streams:
                mode, tick, jitter, gps, rate, count, phase, duration, monitor = params
                if name == "interval-only" and not (
                    (mode == "steady" and tick==1 and not jitter and count==100 and rate==10) or
                    (mode == "all-65535" and count==100)):
                    continue
                r = evaluate(binary, params, not restore)
                if not restore:
                    qualify(r)
                rows.append(dict(image=name, source_sha256=sha, **r))
    before = [r for r in rows if r["image"]=="before"]
    mid = [r for r in rows if r["image"]=="interval-only"]
    after = [r for r in rows if r["image"]=="candidate"]
    assert len(before)==len(after)==133 and len(mid)==6
    assert any(r["case"]=="burst" and r["recovered_ms"]>20000
               for r in before if r["recovered_ms"])
    assert any(r["case"]=="steady" and r["ids"]==21 and not r["reports"] for r in before)
    for mode in ("alias","gjp-fault","gjp-select","gjp-65535","all-65535"):
        assert any(r["case"]==mode and r["short_ordinary"] for r in before)
    assert all(not r["short_ordinary"] for r in mid)
    assert any(r["ids_total"] < r["ids"] for r in mid if r["case"]=="steady")
    target = HERE/"priority-HOLD.csv"
    out = StringIO()
    table = csv.DictWriter(out, list(rows[0]), lineterminator="\n")
    table.writeheader()
    table.writerows(rows)
    raw = out.getvalue().encode()
    if args.write:
        target.write_bytes(raw)
    assert target.read_bytes()==raw, target
    print("PASS BLE scheduler", len(after), "candidate and", len(before)+len(mid),
          "control trials. Phone and timing remain on HOLD.")


if __name__=="__main__":
    main()

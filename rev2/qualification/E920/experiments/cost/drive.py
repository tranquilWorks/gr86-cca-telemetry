"""Current and handoff at the U1403 / Q1401 / Q1402 shunt. No schematic writes."""
from pathlib import Path
import csv
from hashlib import sha256
import sys

BUCK = Path(__file__).resolve().parents[2] / "buck"
sys.path.insert(0, str(BUCK))

COLUMNS = """vdd X CG_pF CE_pF Q1_Ciss_pF Q1_Cgd_pF Q2_Ceq_pF threshold
             g_mS rail_sign VOL tilt_sign pull_sign cap_sign bleed_sign
             gate_sign en_sign""".split()


def independent():
    """Reuse the pinned integrator. Replace one tied sign and add two observations."""
    import input_shunt

    path = BUCK / "input_shunt.py"
    assert sha256(path.read_bytes()).hexdigest() == "361c0f339cffd05bb6c10845e68704a686ec60089675b601d3b6b6284a3164aa"
    text = path.read_text()
    changes = [
        ("rin=rinv*(1+cal*.033)", "rin=np.full_like(cal,rinv)"),
        ("max_rebound=np.zeros(m)", "max_rebound=np.zeros(m)\n    q1=np.full(m,100.)"),
        ("np.maximum(max_rebound,h", "np.minimum(q1,a,out=q1,where=e+.030>=.77)\n            np.maximum(max_rebound,h"),
        ("late_gate_V=max_rebound)", "late_gate_V=max_rebound,q1_deficit_V=2.-q1)"),
        ("late_gate_V=.15)", "late_gate_V=.15,q1_deficit_V=0.,gg=12.)"),
    ]
    for a,b in changes:
        assert text.count(a) == 1, a
        text = text.replace(a,b)
    module = {"__name__":"sensitivity"}
    exec(compile(text,str(path),"exec"),module)
    stages = [row for row in input_shunt.trial() if row[-1]]
    assert len(stages) == 8 and len({r for stage in stages for r in stage[1]}) == 65536
    return module["summarize"], stages


def run():
    summarize, sweep = independent()
    with (BUCK/"watch-shunt-HOLD.csv").open() as f:
        stock = list(csv.DictReader(f))
    assert any(r["within"]=="False" and r["design"]=="False" for r in stock)
    carry = [tuple(float(r[k]) for k in COLUMNS) for r in stock if r["test"].startswith("refine-")]
    assert carry
    summary = []
    for width in (.005,.0125,.033):
        results = []
        for side in (-1.,1.):
            witnesses = carry.copy()
            for label,rows,args,buf,step,guard in sweep:
                assert args==(12.,1.,1500.,33.,47.) and buf==1 and step==.010 and guard
                trial = (args[0],1.+side*width,*args[2:])
                data, extremes = summarize(label,rows,trial,buf,step,True)
                witnesses.extend(extremes)
                results.extend(data)
            witnesses = list(dict.fromkeys(witnesses))
            passes = []
            for step in (.002,.001):
                data,_ = summarize(f"refine-{step:g}",witnesses,trial,buf,step,True)
                results.extend(data)
                passes.append(data)
            for a,b in zip(*passes,strict=True):
                assert a["location"]==b["location"] and abs(a["worst"]-b["worst"])<.015
            print("Independent R1407",trial[1],"kOhm. 65536 corners and",len(witnesses),"refinements.",flush=True)
        assert all(r["within"] and r["design"] for r in results)
        for key in sorted({r["location"] for r in results}):
            rows = [r for r in results if r["location"]==key]
            limit = min(rows,key=lambda r:r["margin"])
            fine = min((r for r in rows if r["dt_us"]==.001),key=lambda r:r["margin"])
            # Preserve the coarser timing penalty as a separate worst case.
            debit = 1 if key=="gg" else 0
            worst = min(x["margin"]-debit*x["dt_us"] for x in rows)
            assert worst > 0 and abs(fine["worst"]-limit["worst"])<.09
            summary.append(dict(R1407_total_fraction=width,metric=key,bound=fine["bound"],
                                guarded_spare=worst,worst_at_1ns=fine["worst"],
                                R1407_at_1ns_k=fine["R1407_k"],sample_1ns=fine["index"],
                                **{k:fine[k] for k in COLUMNS},status="HOLD"))
    return summary


def high_gate():
    """Check the separate pre-EN bleed dwell. Channel leakage is a condition."""
    import input_relay

    rows = list(input_relay.gate())
    live = [r for r in rows if r["design"]]
    assert len(live)==32 and all(r["within"] for r in live)
    adverse = [r for r in rows if r["phase"]=="held" and r["VDD"]>=3.11605 and
               r["X"]>=4.65 and r["BSS_leak_uA"]==40]
    assert any(not r["within"] for r in adverse)
    last = max(r["time_us"] for r in live)
    assert 12000.-last>11000.
    return [dict(held_corners=len(live),min_Q2_VGS_V=min(r["V_high"] for r in live),
                 min_Q2_spare_mV=min(r["Q2_high_margin_mV"] for r in live),
                 last_2V5_us=last,dwell_after_RC_us=12000.-last,
                 min_BSS_allowance_uA=min(r["max_BSS_uA"] for r in live),
                 control_40uA_worst_V=min(r["V_high"] for r in adverse),
                 control_40uA_failures=sum(not r["within"] for r in adverse),
                 status="HOLD")]


def issued_controls():
    import input_shunt

    path = BUCK/"watch-shunt-HOLD.csv"
    assert sha256(path.read_bytes()).hexdigest()=="a4bbf95cfa5e6b7728cdbd81f08384b4983c7d143d755222d12d79e66a6b7421"
    with path.open() as f:
        original = {(r["test"],r["location"]):r for r in csv.DictReader(f)}
    failed = {key for key,r in original.items() if r["within"]=="False"}
    assert all(original[key]["design"]=="False" for key in failed)
    assert {"weak-0","fastDump","slowEN","original"} <= {label for label,key in failed}
    # Re-run the passive, slow and failed transconductance cases exactly.
    actual = set()
    for trial in input_shunt.trial():
        if trial[-1]:
            continue
        results,_ = input_shunt.summarize(*trial)
        for r in results:
            key = r["test"],r["location"]
            assert abs(r["worst"]-float(original[key]["worst"]))<2e-6
            if not r["within"]:
                actual.add(key)
    assert actual==failed


def witness(rows):
    """Repeat the 1 ns maxima and minima at the recorded independent signs."""
    summarize,_ = independent()
    assert len(rows)==33
    for width in (.005,.0125,.033):
        items = [r for r in rows if float(r["R1407_total_fraction"])==width]
        assert len({r["metric"] for r in items})==11
        assert all(float(r["guarded_spare"])>0 and r["status"]=="HOLD" for r in items)
        for value in (1.-width,1.+width):
            subset = [r for r in items if abs(float(r["R1407_at_1ns_k"])-value)<1e-10]
            assert subset
            samples = [tuple(float(r[k]) for k in COLUMNS) for r in subset]
            data,_ = summarize("one-ns",samples,(12.,value,1500.,33.,47.),1,.001,True)
            for r in subset:
                item, = (i for i in data if i["location"]==r["metric"])
                assert item["within"] and abs(item["worst"]-float(r["worst_at_1ns"]))<1e-8

"""Vary R203 in the issued reset, charger and SD permission models."""
import csv
from hashlib import sha256
from itertools import product
from math import log
from pathlib import Path
import sys

E = Path(__file__).resolve().parents[2]
SOURCE = E/"buck/input_relay.py"
RAW = E/"interlock/reset_gate.py"
sys.path.insert(0, str(SOURCE.parent))


def variant(text, substitutions):
    for old,new,count in substitutions:
        assert text.count(old)==count, old
        text = text.replace(old,new)
    return text


def evaluate(width):
    # Alter model parameters in memory. Keep every original control intact,
    # limiting tolerance changes to the 12k, 1.25% pull-up combination.
    import input_relay
    text = SOURCE.read_text()
    relay = variant(text[text.index("def reset():"):text.index("def gate():")], [
        ("for v,opp,group,bias,cap,drop in","for v,opp,group,bias,cap,drop,side in",1),
        ("(-.03,.03)):","(-.03,.03),(-1.,1.)):",1),
        ("r203=1.+w*opp","r203=1.+w*side",1),
        ("(12.,.0125,.005)",f"(12.,.0125,{width})",2),
    ])
    charger = variant(text[text.index("def charger("):text.index("def gps_off(")], [
        ("(rawLeak+1.)*1.005",f"(rawLeak+1.)*{1+width}",1),
    ])
    text = RAW.read_text()
    raw = variant(text[text.index("def raw("):text.index("    bare=[r for r in data")], [
        ("(12000.,.0125,.005)",f"(12000.,.0125,{width})",1),
    ])
    namespace = dict(vars(input_relay))
    exec(compile(relay+charger, str(SOURCE), "exec"),namespace)
    design = [r for r in namespace["reset"]() if r["design"]]
    charge = [r for r in namespace["charger"]() if r["design"]]
    namespace = {"product":product,"log":log}
    exec(compile(raw,str(RAW),"exec"),namespace)
    rows = []
    namespace["raw"](lambda name,data:rows.extend(data))
    return design, charge, rows


def upper(rows,key):
    return max(r[key] for r in rows)


def lower(rows,key):
    return min(r[key] for r in rows)


def summary(width):
    qualified,charge,raw = evaluate(width)
    live = [r for r in qualified if r["VDD"]>=3.]
    with (E/"buck/watch-enablecpu-HOLD.csv").open() as stream:
        issued = [r for r in csv.DictReader(stream) if r["design"]=="True"]
    assert len(qualified)==2*len(issued)==1536 and len(live)==576
    assert len({(r["R201"],r["R203"]) for r in qualified})==4
    assert all(r["within"] for r in qualified+charge)
    selection = [r for r in raw if r["ESP_load_uA"]<=15.5 and r["R201_ohm"]==12000.
                 and r["R203_fraction"]==width and not r["probe_pullup_k"]
                 and not r["CT_at_EN_uF"] and r["RAW_pF"]<=40.]
    rated = [r for r in selection if r["logic_V"]>=1.5]
    operating = [r for r in rated if r["logic_V"]>=1.7]
    valid = [r for r in operating if r["logic_V"]>=3.]
    # The old 10k wide trim, fixture capacitance, unpowered limits and a
    # fixed 425mV independent of VDD must remain adverse.
    assert any(r["A08_mV"]<0. for r in raw if r["ESP_load_uA"]==15.5 and not
               r["probe_pullup_k"] and r["R201_ohm"]==10000 and r["R203_fraction"]==.033)
    assert max(r["discharge_us"] for r in raw if r["CT_at_EN_uF"] and r["logic_V"]>=3.)>100.
    assert min(r["low_EN_spare_mV"] for r in rated if r["logic_V"]==1.5)<0
    assert min(r["rated_spare_uA"] for r in selection if r["logic_V"]==1.)<0
    assert lower(qualified,"absolute_425_mV")<0
    assert lower(operating,"low_EN_spare_mV")>0 and lower(rated,"rated_spare_uA")>0
    assert lower(rated,"selector_off_mV")>0 and upper(live,"rise_us")<2.
    assert min(lower(valid,k) for k in ("U406_trigger_mV","high_EN_spare_mV",
                                           "SEL1_high_mV","A08_mV"))>0
    assert upper(valid,"discharge_us")<.3
    if width==.005:
        # A small excess on *both* fixture capacitances can lose the release.
        # Verify the high-high resistance corner directly, independently of
        # argmax ties, and keep this as a negative near the 2 us boundary.
        import input_relay
        edges = []
        for en_pf,raw_pf in ((50,40),(51,40),(50,41),(51,41),(52,40),(50,42)):
            e,*_ = input_relay.response(0.,0.,2.97,12.15,1.005,
                                        en_pf*.001,raw_pf*.001,-.01875,-.001)
            edges.append(input_relay.cross(e,.75*3.03,True))
        assert abs(edges[0]-upper(live,"rise_us"))<1e-9
        assert max(edges[:3])<2.<min(edges[3:])
    return dict(R203_total_fraction=width,design_rows=len(qualified),release_rows=len(live),
                fixed425_mV=lower(qualified,"absolute_425_mV"),
                EN_low_spare_mV=lower(qualified,"low_mV"),EN_600_spare_mV=lower(qualified,"pad_mV"),
                EN_high_spare_mV=lower(live,"high_mV"),static_uA=upper(qualified,"static_sink_mA")*1000,
                static_spare_uA=min((r["max_sink_mA"]-r["static_sink_mA"])*1000 for r in qualified),
                stuck_host_mA=upper(qualified,"stuck_host_mA"),stuck_host_mW=3.63*upper(qualified,"stuck_host_mA"),
                fall25_us=upper(qualified,"fall_us"),fall60_us=upper(qualified,"fall60_us"),
                fall_RAW_us=upper(qualified,"raw_fall_us"),rise75_us=upper(live,"rise_us"),
                RAW_to1V8_us=upper(live,"raw_rise_us"),static_low_spare_mV=lower(operating,"low_EN_spare_mV"),
                RAW_load_spare_uA=lower(rated,"rated_spare_uA"),RAW_peak_uA=upper(rated,"sink_uA"),
                discharge_us=upper(valid,"discharge_us"),U406_trigger_spare_mV=lower(valid,"U406_trigger_mV"),
                charger_spare_mV=lower(charge,"input_spare_mV"),
                rising_2us_spare_ns=1000*(2-upper(live,"rise_us")),
                use="installed bound" if width==.005 else "outside I02",status="HOLD")


def run():
    assert sha256(SOURCE.read_bytes()).hexdigest()=="32064dd019efc2f60135f07121d2b6889df063e034905b3d6ff06cf9c56d68f5"
    assert sha256(RAW.read_bytes()).hexdigest()=="4165b65295249573b13d1d1907689810bced18a73f4544bf843b334cf4663281"
    assert "±0.5% for R203" in (E/"tools/forms.py").read_text()
    assert 'd["esp_delay_ns"]+dt<=2000' in (E/"operator/sensor.py").read_text()
    return [summary(width) for width in (.005,.0125,.033)]

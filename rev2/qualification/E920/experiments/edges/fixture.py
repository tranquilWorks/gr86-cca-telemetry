"""Synthetic format examples for the disposable A08 replay. No hardware interface."""
import csv
from hashlib import sha256
from itertools import groupby
import os
from pathlib import Path

import review
from review import card_sag, gate
import card_sag_trial as sag_test
import interlock_trial as original
from interlock_prepare import dump

# Numbers for constructed polynomials only. No instrument inherits these bounds.
LIMIT = dict(time_ps=2, alignment_ps=6, gap_ps=5100,
             socket_uv=450, card_uv=400, host_uv=400,
             socket_uv_per_ns2=18000, card_uv_per_ns2=10, host_uv_per_ns2=700000)
MARKER = (-240, -160, 20)
GRID = [*range(-12000,40000,1000), *range(40000,10100000,5000)]


def witness(d, speed, serial):
    """Smooth falling socket, a constant or linear supply, and periodic upstream drive."""
    turn, high = d["host_turn"], d["clk_open_high"]
    opened = d["clock_open_ns"]*1000
    period = 10**9//speed
    slope = d.get("gate_slew_uv_us", 0)
    for t in GRID:
        absolute = opened+t
        # A linear loss in the card-origin sweep. A retained plateau otherwise.
        rail = 3_106_000-(absolute*slope)//1_000_000 if slope else 3_280_000
        low = 140000+serial
        if high or turn == -1:
            # Cubic with flat ends. Its bounded piecewise second derivative
            # is sufficient for a Lipschitz first derivative at the two joins.
            x = min(32, max(0, (t-(1000 if high else -16000))//1000))
            clock = low + 2800000*(32**3-3*32*x*x+2*x**3)//(32**3)
        else:
            clock = low
        host = low
        if d["host_rises"]:
            if turn:
                phase = t+200-d["turn_begin_ps"]
                width = d["turn_end_ps"]-d["turn_begin_ps"]
                invert = turn == -1
            else:
                phase, width, invert = t+period//4, 5000, not high
            phase %= period
            ramp = min(width, phase % (period//2))
            if (phase >= period//2) != invert:
                ramp = width-ramp
            host += 2850000*ramp**2*(3*width-2*ramp)//width**3
        yield absolute, clock, rail, host


def block(key, event, speed, serial, marker=MARKER):
    opened = event["clock_open_ns"]*1000
    header = f"{key},{opened+marker[0]},{opened+marker[1]},{marker[2]},{len(GRID)}\n".encode()
    rows = b"".join(f"{i},{t},{c},{r},{h}\n".encode() for i,(t,c,r,h)
                    in enumerate(witness(event,speed,serial)))
    return header + review.HEADER + rows


def prefix(native):
    header = f"{review.VERSION}\n{len(native)},{sha256(native).hexdigest()}\n"
    return header.encode()+native+b"\n"


def build(root):
    """Register every original slot and every supplemental sweep in a disposable vault."""
    home = root/"run"
    home.mkdir()
    vault = root/"waveforms"
    os.environ["GR86_A08_RAW"] = str(vault)
    os.environ["GR86_I05_CUSTODY"] = str(root/"independent")
    token = "7"*32
    meta = dict({k:"synthetic-"+k for k in gate.BIND}, artifacts=dict(
        interruption_review=dict(acquisition_id=token)))
    meta.update(card_sag.product.run_fields())
    run = home/"run.json"
    run.write_bytes(dump(meta))
    table = home/"controls.csv"
    original.rows(table)
    serial = 0
    with table.open(newline="") as f:
        rows = list(csv.DictReader(f))
    for (phase, slot, raw), subset in groupby(rows, lambda r:(r["phase"], int(r["slot"]), r["raw"])):
        file = home/raw
        native = file.read_bytes()
        with file.open("wb") as out:
            out.write(prefix(native))
            for i, row in enumerate(subset):
                env = {k:row[k] for k in ("speed_khz","stimulus","mode","trigger_nv")}
                for k in ("speed_khz","trigger_nv"):
                    env[k] = int(env[k])
                # Match the actual synthetic low-clock envelope.
                if row["clk_open_high"] == "0":
                    extra = 9 if row["host_turn"] == "-1" else 0
                    row["clock_vil_ns"] = str(int(row["clock_open_ns"])+extra)
                event = {k:int(row[k]) for k in original.prep.HEAD[7:] if row[k] != ""}
                label = review.label(meta, token, phase, slot, i, env, event)
                out.write(block(label,event,env["speed_khz"],serial))
                serial += 1
    with table.open("w",newline="") as f:
        w = csv.DictWriter(f,fieldnames=original.prep.HEAD,lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    ids = original.prep.stage(run,table,vault)
    cuts = "phase,t_us,interlock_index\n"+"".join(f"{phase},0,{key}\n" for phase,key in ids.items())
    for name,data in (("power_cuts",cuts.encode()), ("interruption_review",b"fixture only")):
        (home/name).write_bytes(data)
        meta["artifacts"].setdefault(name,{}).update(file=name, sha256=sha256(data).hexdigest())
    run.write_bytes(dump(meta))
    doc = card_sag.audit(run)
    for slot, (case, recipe) in enumerate(zip(doc["cases"], card_sag.recipe(),strict=True)):
        case.update(sag_test.healthy(recipe))
        event = case["event"]
        event["clock_vil_ns"] = event["clock_open_ns"]
        env = {k:v for k,v in case.items() if k not in ("scope","event")}
        label = review.label(meta,token,review.VETO,slot,0,env,event)
        content = prefix(dump(["synthetic",slot,recipe]))+block(label,event,recipe["speed_khz"],serial)
        serial += 1
        case["scope"] = sha256(content).hexdigest()
        (vault/(case["scope"]+".scope")).write_bytes(content)
    sag = put(vault,doc)
    for slot,case in enumerate(doc["cases"]):
        owner = dict(slot=slot,index=sag.stem,parent=doc["run_sha256"],step=review.VETO)
        (vault/(case["scope"]+".owner.json")).write_bytes(dump(owner))
    plan = review.review(run,sag)
    plan["limits"] = LIMIT
    proof = review.calibration(plan) + b"Synthetic polynomial challenge only. No instrument qualification."
    key = sha256(proof).hexdigest()
    (vault/(key+".qualification")).write_bytes(proof)
    plan["qualification_sha256"] = key
    assert serial == 1212
    return run, sag, put(vault,plan)


def put(root, document):
    data = dump(document)
    path = root/(sha256(data).hexdigest()+".json")
    path.write_bytes(data)
    return path

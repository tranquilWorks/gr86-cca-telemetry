"""Independent archive checks for the fitted DCL and delayed-isolation challenge."""
import json
import math
import tempfile
from pathlib import Path
import sys
import zipfile

from charge import TAGS
from reduce import P,E,write,check,pack,require,records,csvdata,path16,close
from replay import PINS,METER,FLAGS

DEST=P/"charge"
DEFAULT="1d4d5990a9721223e4ddce0b45096cd8b24a17c67a94bd8d7ba7add800eca626"
RETAIN="98ae05e858bbe3b15656772cf56c6e1c02f16fe3adc55d5e9c461de7b22ed878"


def sample(tag):
    row,case,ph,a=check(tag,{},None,None,DEST)
    with zipfile.ZipFile(path16(tag,DEST)) as z,zipfile.ZipFile(path16(tag)) as original:
        before,data=(json.loads(f.read("solver.json")) for f in (original,z))
        states=records(z.read("states.csv"))
        pairs=records(z.read("pairs.csv"))
        old=records(original.read("case.csv"))[0]
        require(all(case[k]==old[k] for k in list(case)[:list(case).index("external_A")]),"geometry or command")
        expected=RETAIN if tag in ("ride5","workFine","late5") else DEFAULT
        require(before["cases"][0]["env"]==data["cases"][0]["env"] and data["build"]["source"]==expected and
                data["build"]["parent"]==METER and data["build"]["flags"]==FLAGS and
                data["build"]["dependencies"]==PINS and "12.2.0" in data["build"]["compiler"],"matched model")
    dt=float(row["dt_ns"])
    spec=1001+2*dt
    # End-event windows and complete start-pair windows have different boundaries.
    begin=row["origin_us"]*1000+7e6
    end=begin+1e6
    event_cuts=whole_cuts=0
    for edge in pairs:
        if int(edge["cut"]):
            t=int(edge["tick"])*dt
            event_cuts+=begin<=t+float(edge["end_ns"])<end
            whole_cuts+=begin<=t<int(edge["next"])*dt<end
    require(event_cuts==float(row["write_cuts"]),"write end window")
    if tag=="issued":
        require((event_cuts,whole_cuts,row["write_periods"])==(189,187,566),"issued window recount")
    require(a["C162_DCL_A"]==470e-6 and a["C206_DCL_A"]==428.4e-6 and a["bleed_ohm"]==997.5
            and a["off_KCL_A"]<1e-7 and a["max_5V_loss_A"]>.0014,"leakage or rail KCL")
    prev=0
    fall=[]
    low=[]
    ready=[]
    openings=[]
    connections=[]
    flows=0
    for r in states:
        m=int(r["state"])
        t=int(r["tick"])*dt/1e6
        if prev&32768 and not m&32768:
            fall.append(t)
        if prev&16384 and not m&16384:
            openings.append(t)
            opened=r
        if m&16384 and not prev&16384:
            connections.append(t)
            connected=r
        if m&131072 and not prev&131072:
            require(float(r["buck_V"])<=.300001 and not m&32768,"wrong discharge transition")
            low.append(t)
        if m&512 and not prev&512:
            ready.append(t)
        require(all(int(r[k])==bool(m&bit) for k,bit in
                    (("conduct",16384),("U151_on",32768),("traffic",65536))),"state mismatch")
        bank=float(r["C206_V"])
        current=float(r["bulk_A"])
        net=float(r["net_charge_A"])
        drain=float(r["drain_A"])
        # Drain sees voltage one integration step before the state snapshot.
        cap=.00143208 if tag=="late5" else .00068
        pre=bank-dt*1e-9*net/cap
        require(abs(current-drain-net)<1e-8 and (m&16384 or not current) and
                abs(pre/997.5+439.4e-6*min(1,max(0,pre/.1))-drain)<1e-8,"branch accounting")
        if m&512:
            require(m&16384 and abs(net)<=.000500001 and 0<=current<=.005000001 and
                    abs(float(r["buck_V"])-bank)<.002001,"false ready")
        if m&65536:
            flows+=1
            require(m&32 and m&32768 and current<=a["traffic_A"]+1e-9 and net<=a["charge_A"]+1e-9,"traffic audit")
        prev=m
    outage=case["sag_V"]=="5.0"
    loaded=outage and tag!="idle5"
    require(flows and a["traffic_ms"]>0 and (a["post_ms"]>0)==loaded and
            len(fall)==a["falls"]==a["resets16"]==int(outage) and
            len(low)==a["reached_300mV"] and len(openings)==len(fall) and
            len(connections)==a["connections"]==1+len(fall) and
            close(ready[0],1000*a["cold_s"]) and close(connections[-1],1000*a["last_connect_s"]),"event counts")
    estimate=retained=transfer=tail_error=None
    if outage:
        # Independent continuous RC solutions from the actual switch opening.
        # R168 sees constant leakage above 0.1 V. Include every isolated step
        # except the first forward-conducting sample at the other end.
        tau=997.5*cap
        span=(int(connected["tick"])-int(opened["tick"])-1)*dt*1e-9
        offset=997.5*439.4e-6
        estimate=(float(opened["C206_V"])+offset)*math.exp(-span/tau)-offset
        retained=float(connected["C206_V"])-float(connected["net_charge_A"])*dt*1e-9/cap
        transfer=1e6*(retained-estimate)
        local=312e-6 if tag=="late5" else 127.5e-6
        exact=4.8*local*math.log(float(opened["buck_V"])/.30)
        tail_error=((low[0]-openings[0])/1e3-exact)*1e9
        require(retained>.1 and abs(transfer)<.1 and abs(tail_error)<2*dt,
                ("independent charge/discharge",tag,transfer,tail_error))
        require(len(low)==1 and close(low[0]-fall[0],a["fall_to_300_ms"]) and
                fall[0]<openings[0]<low[0]<connections[-1]<ready[-1] and
                close(ready[-1],1000*a["restart_s"]) and close(openings[0],1000*a["last_open_s"])
                and a["C206_fall_uC"]>0 and a["C206_reverse_A"]<0,"fall and restart")
    require(abs(float(case["external_A"])-float(case["requested_A"]))<2e-5,"write allocation")
    startup=ph[0]
    summary=dict(case=tag,dt_ns=dt,service_or_stress_mA=round(float(case["requested_A"])*1000,6),
        original_cuts=old["cuts"],DCL_cuts=event_cuts,whole_pair_cuts=whole_cuts,whole_periods=row["write_periods"],start_mA=row["start_mA"],step_mA=row["step_mA"],
        write_mA=row["write_mA"],fall_mV=row["fall_mV"],min_project_slack_ns=row["total_min_slack_ns"],
        period_guard_ns=spec,PG5_us=row["after_PG5_us"],guard_us=row["guard_us"],post_PG5=row["post_PG5"],
        post_guard=row["post_guard"],post_CORE=row["core_on"],short_in_return=row["sub_1us"],
        cold_ready_ms=ready[0],off_to_open_ms=openings[0]-fall[0] if outage else None,
        discharge_ms=low[0]-fall[0] if outage else None,
        discharge_spare_ms=4.2-a["fall_to_300_ms"] if outage else None,
        restart_from_return_ms=ready[-1]-row["origin_us"]/1000-24 if outage else None,
        post_reconnect_to_ready_ms=ready[-1]-connections[-1] if outage else None,
        retained_at_reconnect_V=retained,independent_bank_V=estimate,stored_error_uV=transfer,
        tail_error_ns=tail_error,recovered_traffic_ms=a["post_ms"],bulk_spare_mA=5-a["traffic_A"]*1000,
        charge_spare_mA=.5-a["charge_A"]*1000,invalid_ms=a["invalid_traffic_ms"],
        early_start=startup["early"],regulation_or_dip_mV=case["rail_margin_mV"],
        final_min_V=row["final_min_V"],final_max_V=row["final_max_V"],status="HOLD")
    return summary,row,dict(case=tag,**a)


def allowances():
    # High-rail C206 allocation vs DCL. Reserve the entire allowed net charge.
    # X input floor is normally inside the digital command. Add it once more
    # as a separate adverse challenge to dependence on that allocation.
    for factor in (1,2,3):
        drain=3460/997.5+.011+.4284*factor
        x=5099.5/7271+.300+.470*factor
        yield dict(DCL_multiplier=factor,bleed_plus_leak_mA=drain,charge_allowance_mA=.5,
                   bulk_spare_before_error_mA=5-drain-.5,stacked_X_mA=x,
                   service_reserve_mA=930-839.1421481744062-x,stress_reserve_mA=-x,
                   status="STATIC SENSITIVITY HOLD")


def reseal(root):
    import physical,charge,replay
    with tempfile.TemporaryDirectory() as scratch:
        workspace=Path(scratch)
        for tag in TAGS:
            model=root/("c-"+tag)/"power"
            require(replay.digest(model/"meter15.cpp")==METER,"parent source")
            generated=replay.instrument((model/"meter15.cpp").read_text())
            generated=charge.modify(physical.modify(generated,replay.replace,tag),replay.replace)
            require(generated.encode()==(model/"meter16.cpp").read_bytes(),("solver source",tag))
            pack(tag,root,workspace)
            require(path16(tag,workspace).read_bytes()==path16(tag,DEST).read_bytes(),("repack",tag))
    print("PASS 10 regenerated C++ sources and 10 byte-identical independent repacks")


def main():
    if sys.argv[1:2] in (["pack"],["reseal"]):
        root=Path(sys.argv[2]).resolve()
        require(not root.is_relative_to(E.parents[2]),"external scratch only")
        if sys.argv[1]=="reseal":
            return reseal(root)
        DEST.mkdir(exist_ok=True)
        for tag in sys.argv[3:] or TAGS:
            require(tag in TAGS,tag)
            pack(tag,root,DEST)
        return
    save=sys.argv[1:]==["--write"]
    require(set(TAGS)=={f.stem for f in (DEST/"pulses").glob("*.zip")},"archive coverage")
    summary,rows,audits=zip(*(sample(k) for k in TAGS))
    for name,table in (("comparison",summary),("timing",rows),("audit",audits),("allowances",list(allowances()))):
        write(DEST/(name+"-HOLD.csv"),csvdata(table),save)
    require(float(rows[0]["write_cuts"])>0 and float(rows[0]["write_mA"])<0 and
            float(rows[2]["fall_mV"])>0 and rows[7]["post_guard"]>0,"missing adverse controls")
    print("PASS recount of",len(rows),"DCL challenges,",sum(r["pairs"] for r in rows),"indexed pairs.",
          "Min 300 mV spare ms",min(r["discharge_spare_ms"] for r in summary if r["discharge_ms"]),
          "Max bulk mA",max(a["traffic_A"] for a in audits)*1000,"HOLD")


if __name__=="__main__":
    main()

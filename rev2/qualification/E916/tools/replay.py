"""Reproduce the blinded E915 controls or run the stateful E916 sensitivity.
Use the unmodified E915 evaluator and solve the pinned E913 CAM network in scratch.
"""
from pathlib import Path
import hashlib
import json
import subprocess
import sys

HERE = Path(__file__).resolve().parent
G = HERE.parents[1]/"E915/tools"
PINS = {
    "timing.py": "faf928938f53975617e9c68254ae76141d80abd6062b3f6e6d0a24e08a1734c3",
    "observe.py": "7cd5d91f4f725e69c856a2778427cdc527454a57581ed24d72f59d03aea05ac0",
    "bindings.py": "8aa9998e7daba43d2d696d2d1f00805461318097f978b3179a4765efc0c86944",
}
METER = "7d0de47e260cdcb584ebd68b02e5b6152e5b3a000d72fcddf180c967c312ed53"
FLAGS = ["g++", "-std=c++17", "-O3", "-ffp-contract=off"]
digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()


def replace(src, old, new):
    if src.count(old) != 1:
        raise ValueError(("anchor drift", old))
    return src.replace(old, new)


def instrument(s):
    s = replace(s, "    for (long tick=0;", r'''
    const std::string report(std::getenv("EDGE16"));
    std::ofstream pairs(report+".csv"), check16(report+".audit");
    pairs << "tick,next,planned_ns,end_ns,off_ns,cut,detect,latch,blocked_ticks,IL_A,P_V,A_V,S_V,T_V,FB_V,VIN_V,PG5,state,T_A,oil_A,digital_A,GPS_A,link_A,can_A,fb_A,C206_V\n";
    pairs<<std::setprecision(11); check16<<std::setprecision(14);
    long last16=-1,blocked16=0;
    int state16=-1;
    double initial16[17]={}, minimum16[6]={}, timer16=0, end16=0, retained16=-1;
    bool early16=false, detected16=false, latch16=false;
    for (long tick=0;''')
    s = replace(s,"        if (filtered_vin<en_fall) {",'''        if(filtered_vin<en_fall && start>=0 && t<on_until) end16=t;
        if (filtered_vin<en_fall) {''')
    s = replace(s,"if(detected<0){if(!m.hits++)","detected16=true; if(detected<0){if(!m.hits++)")
    s = replace(s,"if(!m.cuts++)m.cut", "end16=t;early16=true; if(!m.cuts++)m.cut")
    s = replace(s,"if(!m.veto++)m.first_block", "++blocked16; if(!m.veto++)m.first_block")
    s = replace(s,"        if (!limit_latched && start>=0",'''        latch16|=limit_latched;
        if (!limit_latched && start>=0''')
    s = replace(s,"            pulse_start=t; detected=-1;",r'''
            if(last16>=0){
                pairs << last16 << ',' << tick << ',' << (timer16-pulse_start)*1e9 << ','
                      << (end16-pulse_start)*1e9 << ',' << (t-end16)*1e9 << ','
                      << early16 << ',' << detected16 << ',' << latch16 << ',' << blocked16;
                for(double v:initial16) pairs << ',' << v;
                pairs << '\n';
            }
            early16=detected16=latch16=false; blocked16=0;
            timer16=end16=t+ton; last16=tick;
            double x16[]={il,tap[0],tap[1],tap[6],tap[7],fb,vin,double(output_high[1]),double(state16),
                prev[1],prev[2],prev[3],prev[4],prev[1]+prev[2]+prev[3]+prev[4]+amps[3]+amps[4]+amps[5]+amps[6]+amps[7]+amps[8]+amps[9],prev[0],prev[5],retained16};
            static_assert(sizeof(x16)==sizeof(initial16)); std::copy_n(x16,17,initial16);
            pulse_start=t; detected=-1;''')
    s = replace(s,"        if(was_on)z15.ipk", """        for(int j=0;j<6;j++)minimum16[j]=std::min(minimum16[j],prev[j]);
        if(was_on)z15.ipk""")
    return replace(s,'    std::ofstream log15(',r'''    check16 << "KCL_A," << balance << "\n";
    for(int k=1;k<=4;k++)check16 << "min" << k << "_A," << minimum16[k] << "\n";
    std::ofstream log15(''')


def main(extension=None):
    work = Path(sys.argv[1]).resolve()
    group = sys.argv[3]
    reference = group == "reference"
    for p, pin in PINS.items():
        if digest(G/p) != pin:
            raise ValueError(p)
    sys.path.insert(0, str(G))
    script = (G/"timing.py").read_text()
    # Run just the requested subset, retaining the inherited bindings, meters,
    # reference equivalence test and full judge. No file in E915 is edited.
    script = replace(script,'    detail=group in ("refine","legs")','    detail=True')
    script = replace(script,'    for key in selections:', '''    selections = [(CONTROL,23700,100)] if group=="issued" else ([(CONTROL,23700,100)] if is_reference else []) + [(LEAD,21500,10)]
    for key in selections:''')
    script = replace(script,'            if sag is not None:', '''            knobs.update(knobs16(name,dt,work))
            if sag is not None:''')
    script = replace(script,'            run_case("control")','            run_case("control") if is_reference else run_case(group,**plan(group,ron)[0][1])')
    ns = dict(__file__=str(G/"timing.py"), __name__="e915", is_reference=reference)
    exec(compile(script,ns["__file__"],"exec"),ns)
    original = ns["equip"]
    plan = dict((name+"-"+str(kw["dt"]),kw) for name,kw in ns["plan"]("refine",21500))
    selected = [(name,plan[name+"-"+str(dt)]) for name,dt in
                (("low-slow-soft",.625),("low-reserve",.3125))]
    for name in ("orig","balanced"):
        for dt in (1.25,.625):
            selected.append((name,dict(plan["high-short-crank-1.25"],dt=dt)))
    if not reference:
        import physical
        selected = physical.cases(group,plan,ns)

    def equip(model, delayed, detail):
        if original(model,delayed,detail) != METER:
            raise ValueError("parent meter")
        path = model.iso.exe.with_suffix(".cpp")
        code = instrument(path.read_text())
        if reference:
            code = replace(code, "    bool connected=false;", '    bool connected=false; const bool redistribute=knob("BALANCED16",0)>0;')
            code = replace(code, "            active.advance(",'''            if(redistribute && sag && t>=.010 && load<initial){
                demand[1]=load*27/150;demand[2]=0;demand[3]=load*68/150;demand[4]=load*55/150;
            }
            active.advance(''')
        else:
            code = physical.modify(code,replace,group)
            if extension is not None:
                code = extension(code,replace)
        path = path.with_name("meter16.cpp")
        path.write_text(code)
        model.iso.exe = path.with_suffix("")
        subprocess.run([*FLAGS, path, "-o", model.iso.exe], check=True)
        meta = dict(parent=METER,source=digest(path),flags=FLAGS,dependencies=PINS,
                    compiler=subprocess.check_output(["g++","--version"],text=True).splitlines()[0])
        (work/"build.json").write_text(json.dumps(meta,indent=2)+"\n")
        return digest(path)

    def knobs(name,dt,work):
        env = {"BALANCED16":str(int(name=="balanced"))} if reference else physical.knobs(name)
        return dict(env, EDGE16=str(work/(name+"-"+str(dt))))

    ns.update(plan=lambda g,r:selected,equip=equip,knobs16=knobs)
    ns["main"]()
    record = work/"solver-HOLD.json"
    evidence = json.loads(record.read_text())
    for row in evidence["cases"]:
        row["env"]["EDGE16"] = Path(row["env"]["EDGE16"]).name
    evidence["build"] = json.loads((work/"build.json").read_text())
    record.write_text(json.dumps(evidence,indent=1,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()

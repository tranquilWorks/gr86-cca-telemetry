"""Replay the native U151 copper and SD interlock using current E920 exports."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from os import environ
from pathlib import Path
import json
import subprocess
import sys
from board_readback import E,open_counts
from report import HERE,require,table

LOCK=E/"interlock"

def binding(mesh=False):
    # The electrical solver and geometry are separate from the historical
    # activation trials. Regeneration dates in Eeschema and DRC do not affect
    # a port matrix. Native pins are rechecked by interlock/check.py.
    inputs=[E/"cad"/"GR86_Rev1.kicad_pcb",E/"design/probe.py",E/"design/foil.cpp",
            E/"design/foil.py",E.parents[1]/"reviews/ASC-R2D-B3-E6-engineering/tools/extract.py"]
    inputs += [HERE/f for f in ("rail_mesh.py","board_readback.py")]
    inputs += [LOCK/"copper.py"]
    if not mesh:
        inputs += [HERE/f for f in ("routed.py","report.py","retune.py","parasitic.py","balance.py","pcmc.cpp","launch.cpp","starting.py","limits.py","pickup.py","consumer.py","b_sweep.py",
                 "switching.py","route_control.py","crossed.py","experiment.py","frequency.py","witness.py")]
        inputs += [LOCK/f for f in ("native_tracking.py","tracking.py","fields.cpp","fields.py","coupling.py","response.py","spi_power.py","veto.py")]
    rows=[dict(item=str(p.relative_to(E.parents[1])),kind="input",sha256=sha256(p.read_bytes()).hexdigest())
          for p in inputs]
    rows.append(dict(item="opens by net",kind="input",
         sha256=sha256(json.dumps(open_counts(),sort_keys=True).encode()).hexdigest()))
    return rows

def results(mesh_only=False,waves=False):
    paths=[]
    for folder,patterns in ((HERE,("source-mesh","return-mesh","comp-wire","comp-pressure","bank-pressure","forced-*","extended-*","ramp","ramp-fine","retune","terminals","R415-route","ground-*","reroute")),
             (LOCK,("copper","clock-load","loads","parallel","reference","sensor-coupling","comparator-pads","tracking-native","tracking-extended"))):
        for name in patterns:
            if mesh_only and name in ("comp-wire","comp-pressure","bank-pressure"):continue
            if waves and name not in ("forced-*","extended-*","ramp","ramp-fine","tracking-native","tracking-extended"):continue
            if mesh_only and name not in ("source-mesh","return-mesh","copper","clock-load","loads","parallel","reference","sensor-coupling","comparator-pads"):
                continue
            hits=sorted(folder.glob(name+"-HOLD.csv"))
            require(hits,("missing routed output",folder,name))
            paths.extend(hits)
    if mesh_only:
        keep=("source-mesh","return-mesh","copper","clock-load","loads","parallel","reference","sensor-coupling","comparator-pads")
        paths=[p for p in paths if p.name.removesuffix("-HOLD.csv") in keep]
        require(len(paths)==len(keep),"incomplete extracted copper")
    return [dict(item=str(p.relative_to(E.parents[1])),kind="result",
                 sha256=sha256(p.read_bytes()).hexdigest()) for p in paths]

def main():
    cli=ArgumentParser(description=__doc__)
    cli.add_argument("--write",action="store_true",help="replace routed tables and bind completed replay")
    cli.add_argument("--quick",action="store_true",help="require existing binding and skip field and time solvers")
    cli.add_argument("--jobs",type=int,default=4,choices=range(1,6))
    cli.add_argument("--legacy",action="store_true",help="verify archived earlier interlock and rail controls")
    phases=cli.add_mutually_exclusive_group()
    phases.add_argument("--geometry-only",action="store_true",help="extract and verify the fresh route matrices only")
    phases.add_argument("--from-geometry",action="store_true",help="require exact extracted inputs and rerun all electrical solvers")
    phases.add_argument("--from-waveforms",action="store_true",
            help="verify solver inputs/results, recompute consumer and upstream evidence")
    stages={"step":("b_sweep.py","forced-"),"launch":("starting.py","ramp-"),
            "tracking":("../interlock/native_tracking.py","tracking-native-"),
            "extended":("b_sweep.py","extended-"),
            "tracking-extended":("../interlock/native_tracking.py","tracking-extended-")}
    phases.add_argument("--stage",choices=tuple(stages)+("combine",),
                  help="verify extraction and checkpoint one electrical solver, or verify all stages and finish")
    args=cli.parse_args()
    require(not(args.quick and (args.geometry_only or args.from_geometry or args.from_waveforms or args.stage)),"incompatible phases")
    require(not(args.quick and args.write),"readback cannot replace tables")
    before=binding(args.geometry_only)
    geo=binding(True)
    flags=["--write"] if args.write else []
    def call(script,*extra,cam=False,read=False):
        cmd=[environ.get("CAM",sys.executable) if cam else sys.executable,"-B",script,*extra]
        if not read and "--readback" not in extra:
            cmd+=flags
        print("Starting "+" ".join(cmd),flush=True)
        subprocess.run(cmd,cwd=HERE,check=True)
    def group(items):
        with ThreadPoolExecutor(min(args.jobs,len(items))) as pool:
            tests=[pool.submit(one) for one in items]
            for f in tests:
                f.result()
    def checkpoint(key,write):
        # Every stage is bound to the same complete source + extraction.
        # Refuse to combine prior-board outputs with a new native input.
        script,prefix=stages[key]
        directory=LOCK if key.startswith("tracking") else HERE
        paths=sorted(directory.glob(prefix+"*HOLD.csv"))
        expected={"step":6,"launch":2,"tracking":1,"extended":6,"tracking-extended":1}
        require(len(paths)==expected[key],("incomplete stage",key,len(paths)))
        files=[dict(item=str(p.relative_to(E.parents[1])),kind="result",
                sha256=sha256(p.read_bytes()).hexdigest()) for p in paths]
        require(before==binding(),"electrical source changed")
        frozen=results(mesh_only=True)
        table("extracted",geo+frozen,False)
        table("stage-"+key,before+frozen+files,write)
    def waveforms():
        wanted=tuple(prefix for _,prefix in stages.values())
        return [r for r in results(waves=True) if Path(r["item"]).name.startswith(wanted)]
    def solve(key,n):
        extra=["--extended"] if key.endswith("extended") else []
        call(stages[key][0],"--jobs",str(n),*extra)
        checkpoint(key,args.write)
    if args.stage in stages:
        table("extracted",geo+results(mesh_only=True),False)
        solve(args.stage,args.jobs)
        print("Verified one solver. Combined verification pending.")
        return
    if args.quick or args.from_waveforms or args.stage=="combine":
        table("extracted",geo+results(mesh_only=True),False)
        for key in stages:checkpoint(key,False)
        table("waveforms",before+results(mesh_only=True)+waveforms(),args.stage=="combine" and args.write)
        if args.quick:table("routed",before+results(),False)
        call("b_sweep.py","--readback")
        call("starting.py","--readback")
        call("../interlock/native_tracking.py","--readback")
        call("b_sweep.py","--readback","--extended")
        call("../interlock/native_tracking.py","--readback","--extended")
    else:
        if not args.from_geometry:
            require("PY" in environ,"PY must select KiCad 9 Python")
            group([lambda:call("../interlock/copper.py",cam=True),
                   lambda:call("rail_mesh.py","--ground",cam=True),
                   lambda:call("rail_mesh.py",cam=True)])
            require(geo==binding(True),"geometry changed during extraction")
        frozen=geo+results(mesh_only=True)
        table("extracted",frozen,args.write and not args.from_geometry)
        if args.geometry_only:
            print("Copper extracted. Electrical verification pending.")
            return
        # Weight by trial count. Two concurrent solvers divide the worker
        # budget. Below two workers run each solver consecutively.
        ramp_workers=max(1,min(args.jobs//2,2))
        specs=((("step","extended"),args.jobs-ramp_workers),
               (("launch","tracking","tracking-extended"),ramp_workers))
        def sequence(scripts,workers):
            for key in scripts:
                solve(key,workers)
        if args.jobs>=2:
            group([lambda p=p,n=n:sequence(p,n) for p,n in specs])
        else:
            for p,_ in specs:
                sequence(p,args.jobs)
        require(frozen==binding(True)+results(mesh_only=True),"geometry changed while solving")
        require(before==binding(),"electrical source changed during replay")
        for key in stages:checkpoint(key,False)
        table("waveforms",before+results(mesh_only=True)+waveforms(),args.write)
    if args.quick:
        call("retune.py","--readback")
        call("parasitic.py","--readback")
    else:
        call("retune.py","--jobs",str(args.jobs))
        call("parasitic.py","--jobs",str(args.jobs))
    call("consumer.py")
    call("route_control.py")
    call("../interlock/check.py",*([] if args.quick else ["--full"]))
    if args.legacy:
        subprocess.run(["bash","replay.sh","--quick"],cwd=E/"controls/117/auxiliary",check=True)
    require(before==binding(),"geometry or model changed during replay")
    table("routed",before+results(),args.write)
    print("Routed binding and readback OK. Physical verification outstanding. Both lots HOLD.")

if __name__=="__main__":
    main()

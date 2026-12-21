"""Replay the native U151 copper and SD interlock using current E920 exports."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from os import environ
import json
import subprocess
import sys
from board_readback import E,open_counts
from report import HERE,require,table

LOCK=E/"interlock"

def binding():
    # The electrical solver and geometry are separate from the historical
    # activation trials. Regeneration dates in Eeschema and DRC do not affect
    # a port matrix. Native pins are rechecked by interlock/check.py.
    inputs=[E/"cad"/"GR86_Rev1.kicad_pcb",E/"design/probe.py",E/"design/foil.cpp",
            E/"design/foil.py",E.parents[1]/"reviews/ASC-R2D-B3-E6-engineering/tools/extract.py"]
    inputs += [HERE/f for f in ("rail_mesh.py","board_readback.py","pcmc.cpp","limits.py",
             "pickup.py","consumer.py","spread.py","modulation.py","route_control.py","crossed.py","experiment.py","frequency.py",
             "report.py","witness.py")]
    inputs += [LOCK/f for f in ("copper.py","native_tracking.py","tracking.py")]
    rows=[dict(item=str(p.relative_to(E.parents[1])),kind="input",sha256=sha256(p.read_bytes()).hexdigest())
          for p in inputs]
    rows.append(dict(item="opens by net",kind="input",
         sha256=sha256(json.dumps(open_counts(),sort_keys=True).encode()).hexdigest()))
    return rows

def results(mesh_only=False):
    paths=[]
    for folder,patterns in ((HERE,("source-mesh","return-mesh","pickup-*","terminals","ground-*",
                                    "rt-life","rt-spread","spread-*","modulation","modulation-*","reroute")),
             (LOCK,("copper","loads","parallel","reference","sensor-coupling","tracking-native"))):
        for name in patterns:
            if mesh_only and name not in ("source-mesh","return-mesh","copper","loads","parallel","reference","sensor-coupling"):
                continue
            hits=sorted(folder.glob(name+"-HOLD.csv"))
            require(hits,("missing routed output",folder,name))
            paths.extend(hits)
    if mesh_only:
        keep=("source-mesh","return-mesh","copper","loads","parallel","reference","sensor-coupling")
        paths=[p for p in paths if p.name.removesuffix("-HOLD.csv") in keep]
        require(len(paths)==len(keep),"incomplete extracted copper")
    return [dict(item=str(p.relative_to(E.parents[1])),kind="result",
                 sha256=sha256(p.read_bytes()).hexdigest()) for p in paths]

def main():
    cli=ArgumentParser(description=__doc__)
    cli.add_argument("--write",action="store_true",help="replace routed tables and bind completed replay")
    cli.add_argument("--quick",action="store_true",help="require existing binding and skip field and time solvers")
    cli.add_argument("--jobs",type=int,default=4,choices=range(1,6))
    cli.add_argument("--legacy",action="store_true",help="repeat the earlier interlock 2048-case controls")
    phases=cli.add_mutually_exclusive_group()
    phases.add_argument("--geometry-only",action="store_true",help="extract and verify the fresh route matrices only")
    phases.add_argument("--from-geometry",action="store_true",help="require exact extracted inputs and rerun all electrical solvers")
    args=cli.parse_args()
    require(not(args.quick and (args.geometry_only or args.from_geometry)),"incompatible phases")
    require(not(args.quick and args.write),"readback cannot replace tables")
    before=binding()
    flags=["--write"] if args.write else []
    def call(script,*extra,cam=False,read=False):
        cmd=[environ.get("CAM",sys.executable) if cam else sys.executable,"-B",script,*extra]
        if not read:
            cmd+=flags
        print("Starting "+" ".join(cmd),flush=True)
        subprocess.run(cmd,cwd=HERE,check=True)
    def group(items):
        with ThreadPoolExecutor(min(args.jobs,len(items))) as pool:
            tests=[pool.submit(one) for one in items]
            for f in tests:
                f.result()
    if args.quick:
        table("extracted",before+results(mesh_only=True),False)
        table("routed",before+results(),False)
        call("pickup.py","--readback")
        call("../interlock/native_tracking.py","--readback")
    else:
        if not args.from_geometry:
            require("PY" in environ,"PY must select KiCad 9 Python")
            group([lambda:call("../interlock/copper.py",cam=True),
                   lambda:call("rail_mesh.py","--ground",cam=True),
                   lambda:call("rail_mesh.py",cam=True)])
            require(before==binding(),"geometry changed during extraction")
        frozen=before+results(mesh_only=True)
        table("extracted",frozen,args.write and not args.from_geometry)
        if args.geometry_only:
            print("Copper extracted. Electrical verification pending.")
            return
        # Weight by trial count. Three concurrent solvers divide the worker
        # budget. Below three workers run each solver consecutively.
        specs=((("pickup.py",),args.jobs-2),(("../interlock/native_tracking.py",),1),
               (("spread.py","modulation.py"),1))
        def sequence(scripts,workers):
            for script in scripts:
                call(script,"--jobs",str(workers))
        if args.jobs>=3:
            group([lambda p=p,n=n:sequence(p,n) for p,n in specs])
        else:
            for p,_ in specs:
                sequence(p,args.jobs)
        require(frozen==binding()+results(mesh_only=True),"geometry changed while solving")
    call("consumer.py")
    call("route_control.py")
    call("../interlock/check.py",*(["--full"] if args.legacy else []))
    require(before==binding(),"geometry or model changed during replay")
    table("routed",before+results(),args.write)
    print("Routed binding and readback OK. Physical verification outstanding. Both lots HOLD.")

if __name__=="__main__":
    main()

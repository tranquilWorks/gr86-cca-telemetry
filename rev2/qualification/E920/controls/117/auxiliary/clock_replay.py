"""Regenerate U151 external clock, startup, stability and launch evidence.

Run routed.py --geometry-only first. Generate the pulse table before running
buck/input_pfm.py. Add --connected when both independent buck tables exist.
"""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from sys import executable
from subprocess import run
from os import environ
from report import table,require,HERE
from routed import binding,results
from pins import check

LOCAL=("bias","bias-edges","bias-power","drift","edge","filter","input","retained",
    "span","adjacent","local","returns","balance","balance-limits","coil","fit","loop",
    "loop-refined","packet","packet-refined","phase","phase-refined","refined","response",
    "train","turnover","turnover-limits","windows")
COUPLED=("replayed","coupled")
SOURCES=("clock_layout.py","oscillator.py","sync_bias.py","synchronize.py","lock_loop.py",
         "packet.py","pulse_train.py","packet_balance.py","lock_phase.py","turnover.py",
         "packet.inc","turnover.inc","sync_timeline.py","clock_replay.py","storage.py",
         "pins.py","interlock.py","routed.py")


def identify(item,kind="clock model"):
    name=item.relative_to(HERE.parent)
    return dict(item=str(name),kind=kind,sha256=sha256(item.read_bytes()).hexdigest())


def model():
    frozen=binding()+results(mesh_only=True)
    table("extracted",frozen,False)
    return frozen+[identify(HERE/s) for s in SOURCES]


def outputs(names):
    return [identify(HERE/f"sync-{x}-HOLD.csv","screen") for x in names]


def main():
    cli=ArgumentParser(description=__doc__)
    cli.add_argument("--jobs",type=int,choices=range(1,6),default=3)
    cli.add_argument("--write",action="store_true")
    cli.add_argument("--quick",action="store_true",help="compare bindings without long simulations")
    cli.add_argument("--connected",action="store_true",help="verify paired independent buck data after locally replaying")
    cli.add_argument("--pair-only",action="store_true",help="use verified local clock tables, then pair independent buck data")
    opts=cli.parse_args()
    require(not (opts.write and opts.quick),"readback cannot overwrite")
    check(lambda k,r:None)
    def call(name,*args,cam=False):
        cmd=[environ.get("CAM",executable) if cam else executable,"-B",name,*args]
        if opts.write:cmd.append("--write")
        print("Starting "+" ".join(cmd),flush=True)
        run(cmd,check=True,cwd=HERE)
    before=model()
    workers=["--jobs",str(opts.jobs)]
    if not (opts.quick or opts.pair_only):
        call("pulse_train.py")
        call("oscillator.py","--spice")
        call("sync_bias.py")
        call("clock_layout.py",cam=True)
        for s in ("synchronize.py","lock_phase.py","lock_loop.py","packet.py","packet_balance.py","turnover.py"):
            call(s,*workers)
        call("sync_timeline.py")
    require(before==model(),"clock model or board changed during replay")
    base=before+outputs(LOCAL)+[identify(HERE/"sync-edge.cir","transient deck")]
    table("oscillator",base,opts.write and not opts.pair_only)
    if opts.connected or opts.pair_only:
        def upstream():
            return [identify(HERE.parent/"buck"/f"{s}-pfm-HOLD.csv","independent rail")
                 for s in ("pwm","pwm80")]
        refs=upstream()
        if not opts.quick:call("sync_timeline.py",*workers,"--connected")
        require(refs==upstream() and before==model(),"input changed while pairing")
        table("oscillator",base,False)
        table("paired-oscillator",base+refs+outputs(COUPLED),opts.write)
    print("Clock evidence reproduced. Startup and lock adverse results are retained. Both lots HOLD.")

if __name__=="__main__":main()

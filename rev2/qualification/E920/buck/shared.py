#!/usr/bin/env python3
"""Local shared-library replay for audited NGspice decks in a fresh scratch cwd."""
import ctypes as ct
import os
from pathlib import Path
import sys

runtime=os.environ.pop("NGSPICE_RUNTIME","")
if runtime:
    # Optional matching dynamic loader for a separately extracted distribution.
    loader=Path(runtime)/"ld-linux-x86-64.so.2"
    os.execv(loader,[loader,"--library-path",runtime,sys.executable,"-B",*sys.argv])
lib=ct.CDLL(os.environ["NGSPICE_SHARED"])
failed=False


@ct.CFUNCTYPE(ct.c_int,ct.c_char_p,ct.c_int,ct.c_void_p)
def show(s,index,handle):
    print(s.decode("utf8",errors="replace"))
    return 0


@ct.CFUNCTYPE(ct.c_int,ct.c_int,ct.c_bool,ct.c_bool,ct.c_int,ct.c_void_p)
def finish(status,immed,quit,index,handle):
    global failed
    if status:
        failed=True
        print('aborted',status)
    return 0


if lib.ngSpice_Init(show,None,finish,None,None,None,None)!=0:
    sys.exit("shared ngspice init failed")
cmd=lib.ngSpice_Command
if sys.argv[1:]==["--version"]:
    sys.exit(cmd(b"version"))
if sys.argv[1:3]!=["-n","-b"] or len(sys.argv)!=4:
    sys.exit("Expected -n -b and a local deck")
deck=Path(sys.argv[-1])
if deck.parent!=Path('.') or not (deck.stem.startswith('input') or (deck.stem.startswith('slew') and deck.stem[4:].isdigit())) or deck.suffix!='.cir':
    sys.exit("Expected an audited local input deck")
# Batch 'quit' detaches the library and would return an error from source.
# Drop only this terminal action. The dedicated Python process exits instead.
s=deck.read_text()
if s.count('\nquit\n.endc\n.end\n')!=1:
    sys.exit("Unrecognized command ending")
Path('shared.cir').write_text(s.replace('\nquit\n.endc\n.end\n','\n.endc\n.end\n'))
status=cmd(b'source shared.cir')
sys.exit(status or int(failed))

"""Check the paired publication sites and producer paths in the linked logger."""
import argparse
import csv
from hashlib import sha256
import io
from pathlib import Path
import subprocess

from route import follows, need, rows

HERE=Path(__file__).resolve().parent
BASE="_ZN9recording12_GLOBAL__N_1"
READ=BASE+"9admissionEv"
WRITE=BASE+"6workerEPv"
LOCK="<"+BASE+"8markLockE>"
SESSION="<"+BASE+"7sessionE>"
LATCH="<"+BASE+"16admissionStartedE>"
VALID="<_ZN9recording5media5validEv>"
LOAD="<_ZNKSt6atomicIbE4loadESt12memory_order>"


def reviewed(code,terms):
    # No intervening jump or additional driver/RTOS call can fit in the
    # protected region. Match both the load destination and literal symbol.
    need(len(code)==len(terms),"unexpected instruction count")
    for (pc,ins),required in zip(code,terms,strict=True):
        if isinstance(required,tuple):
            need(ins.startswith(required[0]) and required[1] in ins,(hex(pc),ins,required))
        else:
            need(ins==required,(hex(pc),ins,required))


def inspect(parts):
    hot,cold,worker=parts
    lock=("l32r a10, ",LOCK)
    enter=[lock,"movi.n a11, -1",("l32r a8, ","<xPortEnterCriticalTimeout>"),"callx8 a8"]
    leave=[lock,("l32r a8, ","<vPortExitCritical>"),"callx8 a8"]
    load=[("l32r a8, ",LOAD),"callx8 a8"]
    reviewed(hot,["entry a1, 48",("l32r a6, ",LATCH),"movi a11, 5","or a10, a6, a6",*load,
                  "addi a7, a1, 8",("beqz.n a10, "+format(cold[0][0],"x")+" ","<"+READ+"+0x29>"),
                  ("call8 ","<"+BASE+"13activeSessionEv>"),"movi.n a8, 1","s32i.n a10, a7, 0",
                  "s8i a8, a7, 4","l32i.n a2, a7, 0","l32i.n a3, a7, 4","retw.n"])
    def target(op,pc,offset):
        return (op+format(pc,"x")+" ","<"+READ+"+"+offset+">")
    reviewed(cold,[*enter,"memw",("l32r a8, ",SESSION),"mov.n a10, a6","memw","l32i.n a5, a8, 0",
                   "movi.n a11, 5","memw",*load,"mov.n a6, a10",*leave,
                   target("beqz.n a5, ",cold[20][0],"0x5e"),("call8 ",VALID),
                   target("bnez.n a10, ",cold[21][0],"0x60"),"movi.n a5, 0","s32i.n a5, a7, 0",
                   "s8i a6, a7, 4",target("j ",hot[12][0],"0x21")])
    # a6 is set to true on successful header + media validation. The
    # generation value is the same stack slot already copied to sessionMark.
    follows(worker,VALID,"beqz a10,","movi.n a6, 1","<"+BASE+"11sessionMarkE>","l32i.n a8, a1, 36",
            "s32i.n a8, a9, 0","<vPortExitCritical>")
    # Identical stack word in the two adjacent transactions. No other
    # control transfer is permitted before the second critical section.
    reviewed(worker[:-18],[
        ("call8 ",VALID),"s32i.n a10, a1, 40",("beqz a10, ","<"+WRITE+"+0x466>"),
        "memw",("l32r a9, ","<"+BASE+"11hasProgressE>"),"movi.n a11, -1",
        "memw","s8i a4, a9, 0","memw","memw",("l32r a9, ","<"+BASE+"7hasSyncE>"),
        "movi.n a6, 1","memw","s8i a4, a9, 0","memw","memw",
        ("l32r a9, ","<"+BASE+"10recoveringE>"),"memw","s8i a4, a9, 0","memw",
        lock,*enter[2:],("l32r a9, ","<"+BASE+"11sessionMarkE>"),"l32i.n a8, a1, 36",
        "movi.n a10, 0","s32i.n a10, a9, 8","s32i.n a10, a9, 12",lock,
        "s32i.n a8, a9, 0",*leave[1:]])
    reviewed(worker[-18:],[lock,"movi a11, -1",*enter[2:],"memw","l32i.n a8, a1, 36",("l32r a9, ",SESSION),
                           "memw","s32i.n a8, a9, 0","memw","memw",("l32r a10, ",LATCH),
                           "memw","s8i a6, a10, 0","memw",*leave])
    return [(name,block[i][0]) for name,block,i in [
            ("worker enter",worker,-15),("publish generation",worker,-10),("publish latch",worker,-5),
            ("worker exit",worker,-1),("producer latch",hot,5),("hot path",hot,8),
            ("producer enter",cold,3),("snapshot generation",cold,8),("snapshot latch",cold,12),
            ("producer exit",cold,16),("test media",cold,18)]]


def run(elf,tools):
    digest=sha256(elf.read_bytes()).digest()
    need(digest==(HERE/"cca_telemetry.ino.bin").read_bytes()[176:208],"ELF differs from logger")
    obj=tools/"esp-x32/2511/bin/xtensa-esp32s3-elf-objdump"
    def decode(*args):return rows(subprocess.check_output([obj,*args,elf],text=True,timeout=45))
    def skip(name,branch,offset,length):
        # Disassemble at the branch target. A linear dump from before an
        # Xtensa alignment byte can give a different first instruction.
        full=decode("--disassemble="+name)
        matches=[(pc,op) for pc,op in full if op.startswith(branch) and op.endswith("<"+name+"+"+offset+">")]
        need(len(matches)==1,"ambiguous branch")
        pc,op=matches[0]
        dst=int(op.split(", ")[1].split()[0],16)
        need(dst==full[0][0]+int(offset,16),"unexpected branch")
        return full,decode("-d",f"--start-address={dst}",f"--stop-address={dst+length}")
    read,cold=skip(READ,"beqz.n a10, ","0x29",0x3f)
    header,worker=skip(WRITE,"bnez a10, ","0x54d",0x8c)
    follows(header,"<"+BASE+"11writeHeaderEiymmj>","bnez a10, "+format(worker[0][0],"x"))
    parts=[read[:15],cold,worker]
    evidence=inspect(parts)
    count=0
    for which,indices in ((0,(1,7,8,9)),(1,(0,3,5,8,11,12,16,18,22)),(2,range(len(worker)))):
        for i in indices:
            broken=[list(code) for code in parts]
            broken[which][i]=(broken[which][i][0],"nop")
            try:inspect(broken)
            except ValueError:count+=1
            else:raise AssertionError((which,i))
    need(count==63,"lost negative control")
    out=io.StringIO()
    writer=csv.writer(out,lineterminator="\n")
    writer.writerow(("elf_sha256","path","pc_hex"))
    for name,pc in evidence:writer.writerow((digest.hex(),name,format(pc,"08x")))
    return out.getvalue().encode()


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("elf",type=Path)
    parser.add_argument("tools",type=Path)
    parser.add_argument("--record",action="store_true")
    args=parser.parse_args()
    result=run(args.elf,args.tools)
    p=HERE/"worker-lock-HOLD.csv"
    if args.record:p.write_bytes(result)
    else:need(result==p.read_bytes(),"publication readback changed")
    print("PASS linked first-admission lock, live path and 63 altered witnesses. HOLD.")

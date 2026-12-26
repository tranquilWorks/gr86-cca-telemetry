"""Witness IDF slot-one pin configuration relative to first clock setup in a rebuilt S3 ELF."""
import argparse
import csv
from hashlib import sha256
import io
from pathlib import Path
import re
import subprocess

HERE=Path(__file__).resolve().parent
RECORD=HERE/"matrix-HOLD.csv"


def need(ok,label):
    if not ok:
        raise ValueError(label)


def rows(text):
    return [(int(m[1],16)," ".join(m[2].split())) for m in
            re.finditer(r"^ *([a-f0-9]+):[ \t]+[a-f0-9]+[ \t]+(.+)$",text,re.M)]


def follows(code,*terms):
    i=0
    points=[]
    for term in terms:
        while i<len(code) and term not in code[i][1]:
            i+=1
        need(i<len(code),"missing ordered instruction "+term)
        points.append(code[i][0])
        i+=1
    return points


def witness(parts):
    mount,vfs,invoke,slot,pin,width,success=parts
    # Xtensa call8 uses outgoing a10.. for parameters passed in a2..
    fat=follows(mount,"movi.n a8, 1","s8i a8, a1, 68",
        "movi.n a8, 39","s32i.n a8, a1, 20","movi.n a8, 38",
        "s32i.n a8, a1, 24","movi.n a8, 41","s32i a8, a1, 28",
        "addi a12, a1, 20","<esp_vfs_fat_sdmmc_mount>")[-1]
    # The successful host-init branch skips alignment bytes. Decode its
    # target separately to avoid consuming the first instruction as padding.
    init=follows(invoke,"l32i a11, a1, 4","l32i a10, a3, 4","<sdmmc_host_init_slot>")[2]
    follows(vfs,"beqz.n a10, "+format(invoke[0][0],"x"),"<sdmmc_card_init>")
    follows(slot,"l32i.n a9, a3, 0","movi.n a5, 0","bnez.n a9,",
            "movi.n a8, -1","xor a5, a5, a8","extui a5, a5, 0, 1",
            "s8i a5, a8, 76","beqz a5,","s32i.n a9, a8, 36",
            "l32i.n a9, a3, 4","s32i.n a9, a8, 40","l32i.n a9, a3, 8","s32i.n a9, a8, 44")
    call="<configure_pin$isra$0>"
    terms=["<sdmmc_slot_gpio_sig>","addx2 a8, a6, a6","slli a8, a8, 4","add a3, a3, a8"]
    for selector,offset,mode in ((8,36,2),(12,40,3),(16,44,3)):
        terms.extend((f"l8ui a11, a3, {selector}",f"l8ui a10, a7, {offset}",
                      "mov.n a13, a5",f"movi.n a12, {mode}",call))
    starts=follows(slot,*terms)
    calls=[pc for pc,ins in slot if ins.endswith(call)]
    need(calls[:3]==starts[8::5],"unexpected pre-clock pin order")
    one,hop,join,rate,clock=follows([(pc,line) for pc,line in slot if pc>calls[2]],
        "bgeui a2, 4,","j ","<sdmmc_slot_info>","movi a11, 0x190","<sdmmc_host_set_card_clk>")
    ins=dict(slot)
    need("j "+format(join,"x")+" " in ins[hop] and
         all(hop<pc<join for pc in calls[3:]),"one-bit route jumps over extra data pins")
    need([pc for pc,line in slot if line.endswith("<sdmmc_host_set_card_clk>")]==[clock],
         "clock setup is unique")
    # Both absent CD/WP options bypass pad selection. Their matrix setup
    # uses the controller's CD/WP/interrupt selectors, never CMD/D0.
    follows(slot,"l32i.n a8, a3, 40","s32i.n a8, a1, 20",
            "l32i.n a8, a3, 44","s32i.n a8, a1, 24")
    mid=[(p,op) for p,op in slot if join<=p<clock]
    follows(mid,"l8ui a11, a8, 3","a10, 56","<esp_rom_gpio_connect_in_signal>",
            "l32i.n a8, a1, 20","a7, 60","beqi a8, -1,","<gpio_set_direction>",
            "l8ui a11, a8, 1","<esp_rom_gpio_connect_in_signal>",
            "l32i.n a8, a1, 24","a7, 56","beqi a8, -1,","<gpio_set_direction>",
            "l8ui a11, a8, 2","<esp_rom_gpio_connect_in_signal>")
    branches=[(pc,int(line.split(", ")[-1].split()[0],16)) for pc,line in mid
              if line.startswith("beqi a8, -1,")]
    possible=[op for p,op in mid if not any(lo<p<hi for lo,hi in branches)]
    need(len(branches)==2 and sum("esp_rom_gpio_connect_in_signal" in op for op in possible)==3
         and all("gpio_" not in op or "esp_rom_gpio_connect_in_signal" in op for op in possible),
         "unreviewed GPIO configuration")
    # Wider buses may stage DAT3 as a GPIO and reconfigure it later.
    # Their out-of-line block is placed after clock setup in the ELF
    # but returns to the pre-clock join, outside the one-bit execution.
    d3,branch=follows(slot,"l32i.n a10, a7, 56","beqz a8,")
    dst=int(ins[branch].split(", ")[1].split()[0],16)
    follows([(p,x) for p,x in slot if p>=dst],"bltz a10,","mov.n a12, a10",
            "<__ashldi3>","<gpio_config>","l32i.n a10, a7, 56","<gpio_set_level>")
    need(calls[4]<d3<calls[5],"expected DAT3 branch")
    follows(slot,"beqz a10, "+format(success[0][0],"x"))
    bus=follows(success,"movi.n a11, 1","mov.n a10, a6","<sdmmc_host_set_bus_width>")[-1]
    extra=follows(width,"<sdmmc_slot_gpio_sig>","l8ui a11, a8, 28","l8ui a10, a9, 56",
                  "movi.n a12, 3",call)[-1]
    need([p for p,x in width if x.endswith(call)]==[extra] and
         not any("gpio_config>" in x for _,x in width),"unexpected width reinitialization")
    # For mode 3 (CMD/DAT0) the input is connected without inversion.
    setup=follows(pin,"beqz a5,", "<gr86_sd_pin_reset>","<gpio_set_direction>",
        "<gpio_pulldown_dis>","bnei a4, 3,","movi.n a12, 0","mov.n a11, a3",
        "mov.n a10, a2","<esp_rom_gpio_connect_in_signal>","callx8 a8",
        "<esp_rom_gpio_connect_out_signal>")
    return [("mount passes one-bit slot pins 39 38 41",fat),("VFS initializes slot",init),
            ("CLK selector 173 output",calls[0]),("CMD selector 179 input and output",calls[1]),
            ("D0 selector 213 input and output",calls[2]),("matrix input call for mode 3",setup[-2]),
            ("one-bit skip over extra channels",one),("probe request 400 kHz before cap",rate),
            ("first card-clock setup",clock),("one-bit width after initial setup",bus),
            ("wider bus reconfiguration confined to DAT3",extra)]


def run(elf,tools):
    code=elf.read_bytes()
    digest=sha256(code).digest()
    need(digest==(HERE/"cca_telemetry.ino.bin").read_bytes()[176:208],"stale ELF")
    objdump=tools/"esp-x32/2511/bin/xtensa-esp32s3-elf-objdump"
    def read(*args):
        return rows(subprocess.check_output([objdump,*args,elf],text=True,timeout=45))
    def dis(symbol):
        return read("--disassemble="+symbol)
    def branch(code,marker):
        points=[int(op.split(", ")[1].split()[0],16) for _,op in code if marker in op]
        need(len(points)==1,"branch target")
        return read("-d",f"--start-address={points[0]}",f"--stop-address={points[0]+12}")
    vfs=dis("esp_vfs_fat_sdmmc_mount")
    slot=dis("sdmmc_host_init_slot")
    parts=(dis("_ZN9recording5media5mountEj"),vfs,branch(vfs,"<esp_vfs_fat_sdmmc_mount+0x88>"),
           slot,dis("configure_pin$isra$0"),dis("sdmmc_host_set_bus_width"),
           branch(slot,"<sdmmc_host_init_slot+0x518>"))
    # Recover the linked slot defaults from the actual memcpy literal,
    # not an assumed SDK header. Check all unrelated constant input selectors.
    sections=subprocess.check_output([objdump,"-h",elf],text=True,timeout=45)
    ro=re.search(r"\.flash\.rodata\s+(\w+)\s+(\w+)\s+\w+\s+(\w+)",sections)
    need(ro,"missing rodata")
    size,addr,off=[int(n,16) for n in ro.groups()]
    def literal(line,length):
        i=int(line.split("(")[1].split()[0],16)-addr
        need(0<=i<=size-length,"constant outside rodata")
        return code[off+i:off+i+length]
    mount=parts[0]
    ref=follows(mount,"<memcpy>","l32r a11,","movi.n a12, 56","addi a10, a1, 20","<memcpy>")[1]
    need(literal(dict(mount)[ref],56)[40:48]==b"\xff"*8,"CD or WP aliases an active GPIO")
    slotmap=literal(next(op for _,op in slot if "<sdmmc_slot_info>" in op),8)
    need(slotmap[4:]==bytes([8,195,197,199]),"unexpected CD/WP/IRQ indices")
    evidence=witness(parts)
    # Isolate each hazard in decoded records. The real ELF stays untouched.
    tests=((0,"movi.n a8, 41","movi.n a8, 38"),(2,"<sdmmc_host_init_slot>","<unexpected>"),
           (3,"l8ui a11, a3, 12","l8ui a11, a3, 8"),(3,"l8ui a10, a7, 44","l8ui a10, a7, 40"),
           (3,"movi.n a12, 3","movi.n a12, 2"),(3,"movi a11, 0x190","movi a11, 0x140"),
           (4,"movi.n a12, 0","movi.n a12, 1"),(5,"l8ui a10, a9, 56","l8ui a10, a9, 40"),
           (6,"movi.n a11, 1","movi.n a11, 4"))
    for n,before,after in tests:
        altered=list(parts)
        altered[n]=[(pc,op.replace(before,after)) for pc,op in parts[n]]
        try:
            witness(altered)
        except ValueError:
            continue
        raise ValueError("mutation accepted "+before)
    out=io.StringIO()
    csvout=csv.writer(out,lineterminator="\n")
    csvout.writerow(("firmware_elf_sha256","linked_observation","instruction_address"))
    csvout.writerows((digest.hex(),label,f"0x{pc:08x}") for label,pc in evidence)
    return out.getvalue().encode()


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("elf",type=Path)
    parser.add_argument("tools",type=Path)
    parser.add_argument("--record",action="store_true")
    args=parser.parse_args()
    result=run(args.elf,args.tools)
    if args.record:
        RECORD.write_bytes(result)
    need(result==RECORD.read_bytes(),"matrix route witness differs")
    print("PASS linked CMD and DAT0 before first clock, DAT3 exclusion and nine altered witnesses. HOLD.")

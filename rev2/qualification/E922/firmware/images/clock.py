"""Cross-check the pinned Xtensa driver and the ELF actually embedded by the logger build.

The bit setting, requested frequency and callback order can be checked offline.
Actual J801 clock continuity during early host setup remains a measurement.
"""
from argparse import ArgumentParser
from hashlib import sha256
from itertools import product
from pathlib import Path
import subprocess
import re
from tempfile import TemporaryDirectory

import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"E920/auxiliary"))
from report import require,table

PINNED={
    "lib/libesp_driver_sdmmc.a":"15157a1c1be09f29a811858f840557eae7099260cca317eaf98a25516125fcd0",
    "lib/libsdmmc.a":"d8a4eb2b50608ae0c3b7e0ab7f453049f092a751ef7ab6606a16eade62e19516",
    "include/soc/esp32s3/register/soc/gpio_reg.h":"f8302ac3dffdf5d4b4f987ac76aec780c5130b489529b22d8f59f371b552df3f",
    "include/soc/esp32s3/register/soc/io_mux_reg.h":"1f409189248d612c028a16a604caadb37e2266347054180edd3432901bb21768",
    "include/soc/esp32s3/register/soc/sdmmc_struct.h":"4c2f873d588245927ee19e6f32b55cdb2f84713ff8c1cf973b6492573069d347"
}

def configured(request_khz):
    # ESP-IDF v5.5.2, components/esp_driver_sdmmc/src/sdmmc_host.c.
    # A probing special case and the custom low-frequency path differ.
    if request_khz==400:
        return 10,20
    if request_khz==20000:
        return 8,0
    # The ESP-IDF custom path chooses the primary divider before rounding
    # up. At 10,000 kHz that comparison changes the phase relationship.
    if 160000//request_khz>15:
        return 2,(40000+request_khz-1)//request_khz
    return (160000+request_khz-1)//request_khz,0


def startup(emit):
    require(configured(10000)==(2,4) and configured(10001)==(16,0)
            and configured(20000)==(8,0),"host divider controls")
    data=[]
    for (request,via),ppm,unc,clocks in product(((300,"stock"),(320,"stock"),(400,"stock"),
          (320,"candidate"),(400,"candidate")),(-5000.,0.,250.,5000.),(0.,5.,25.,100.),(73,74,75,80)):
        orig_h,orig_d=configured(request)
        hd,cd=(10,25) if via=="candidate" else (orig_h,orig_d)
        require(request!=400 or (orig_h,orig_d)==(10,20),"stock setup")
        require(request!=320 or (orig_h,orig_d)==(2,125),"stock 320 kHz challenge")
        require(0<cd<256,"ESP32-S3 divider")
        readback=160000//hd//(2*cd)
        period=1e6/(160000/hd/(2*cd)*(1+ppm*1e-6))
        short=period-2*unc
        long=period+2*unc
        eligible=short>=2500 and long<=1e4 and clocks>=75
        data.append(dict(path=via,request_kHz=request,host_div=hd,card_div=cd,readback_kHz=readback,
            stock_H=orig_h,stock_D=orig_d,stock_quarter_ns=orig_h*6.25/4,
            candidate_quarter_ns=hd*6.25/4,
            oscillator_ppm=ppm,timestamp_error_ns=unc,guarded_short_ns=short,
            guarded_long_ns=long,fast_margin_ns=short-2500.,slow_margin_ns=1e4-long,
            edges_with_CMD_high=clocks,complete_intervals=clocks-1,
            complete_margin=clocks-1-74,pass_clock_window=eligible))
    require(all(r["pass_clock_window"] and r["readback_kHz"]==320 for r in data
                if (r["request_kHz"]==320 or r["path"]=="candidate") and r["edges_with_CMD_high"]>=75)
            and not any(r["pass_clock_window"] for r in data if r["edges_with_CMD_high"]<75)
            and not any(r["pass_clock_window"] for r in data if r["request_kHz"]==400 and r["path"]=="stock"
                        and r["oscillator_ppm"]>=0 and r["timestamp_error_ns"]>0),"startup clock")
    emit("slot-clock",data)


def qualify(elf,tools,application):
    root=tools/"esp32s3-libs"/"3.3.6"
    objdump=tools/"esp-x32"/"2511"/"bin"/"xtensa-esp32s3-elf-objdump"
    for name,digest in PINNED.items():
        require(sha256((root/name).read_bytes()).hexdigest()==digest,name)
    hdr=(root/"include/soc/esp32s3/register/soc/sdmmc_struct.h").read_text()
    require("send_init: 1;" in hdr and "80 clocks" in hdr and "div1: 8;" in hdr,"hardware header")
    driver=root/"lib/libesp_driver_sdmmc.a"
    digest=sha256(elf.read_bytes()).digest()
    # ESP image header, first segment header, app description up to app_elf_sha256.
    image=application.read_bytes()
    require(image[176:208]==digest,"ELF and application differ")
    def dis(file,name):
        text=subprocess.check_output([objdump,"-dr","--disassemble="+name,file],
                                     text=True,timeout=60)
        require("<"+name+">:" in text,name)
        return text
    def order(text,*steps):
        end=0
        for step in steps:
            found=text.find(step,end)
            require(found>=0,("missing control in linked code",step))
            end=found+len(step)
    mount="_ZN9recording5media5mountEj"
    startup="_ZN9recording5media7startupEi"
    command="_ZN9recording5media7commandEiP15sdmmc_command_t"
    valid="_ZN9recording5media5validEv"
    program="_ZN9recording5media12programClockEim"
    data="_ZN9recording5media9dataClockEim"
    pattern="_ZN9recording5media12clockPatternEim"
    readback="_ZN9recording5media13clockReadbackEi"
    order(dis(elf,mount),command,data,"_ZN9recording5media5probeE","esp_vfs_fat_sdmmc_mount",readback,valid)
    cmd=dis(elf,command)
    order(cmd,valid,pattern,valid,"sdmmc_host_do_transaction",valid,pattern)
    require("<"+startup+">" in cmd,"startup hook")
    order(dis(elf,startup),"0x140",valid,readback,"0x140",program,"<memset>",", 100",valid,
          "sdmmc_host_do_transaction",valid,pattern)
    order(dis(elf,program),valid,"sdmmc_host_set_card_clk",valid,readback,valid)
    d=dis(elf,data)
    order(d,"_ZN9recording5media5probeE","beqi")
    success=re.search(r"beqi\s+a8, 2, ([0-9a-f]+) <"+data+r"\+",d)
    require(success,"selected transfer")
    addr=int(success[1],16)
    ok=subprocess.check_output([objdump,"-dr","--start-address="+hex(addr),
                                     "--stop-address="+hex(addr+24),elf],text=True,timeout=60)
    order(ok,"_ZN9recording5media12requestedKHzE","bne",program,"beqz")
    # Verify this binary's slot, clock enable and the three readbacks.
    # PHASE_DOUT alone changes. PHASE_DIN and core phase must stay zero.
    expected="_ZN9recording5media15registerPatternEmj"
    arm="_ZN9recording5media14prepareDividerEv"
    state="_ZN9recording5media9clockStepE"
    khz="_ZN9recording5media6busKHzE"
    configured="_ZN9recording5media17receiveConfiguredE"
    routes="_ZN9recording5media13receiveRoutesEv"
    checkrx="_ZN9recording5media14receivePatternEv"
    setrx="_ZN9recording5media15setReceiveEdgesEm"
    prepare="_ZN9recording5media14prepareReceiveEv"
    # CMD GPIO38, DAT0 GPIO41. Require the IO_MUX input enable and
    # GPIO function, filter off, input-matrix enable, no inversion,
    # exactly 80 MHz APB. Xtensa labels follow the closest ELF symbol.
    order(dis(elf,routes),"esp_clk_apb_freq","callx8","4c4b400","bne","6000909c",
          "a10, 121","a10, a10, 9","a9, 9","and","a9, a9, 9","bne",
          "600090a8","and","bne","60004420","a9, 166","0, 8","bne",
          "600044a8","a8, -169","0, 8","add","nsau","srli")
    order(dis(elf,checkrx),configured,"l8ui","bnez",routes,"beqz","6000410c",
          "a9, 27","and","bnei","a8, 10,","60004118","and","a2, a2, -10","nsau","srli")
    # Only bits 4:3 and 1:0 (mask 0x1b) are programmed. The linked
    # value is 0x0a, falling first synchronizer then rising second.
    change=dis(elf,setrx)
    order(change,"a7, a2, 0",valid,"bnez","60028000 <SDMMC>","a8, a9, 16",
          "0, 16","bnez","a8, -28","a10, 10","and","a8, a7, a8",
          "a8, a8, a10","s32i.n\ta8, a2, 0","a10, a2, 0","bne",
          "a8, a9, 16","0, 16","bnez",valid)
    require(len(re.findall(r"\bs32i(?:\.n)?\s",change))==1,"extra GPIO store")
    order(dis(elf,prepare),configured,"l8ui","bnez",khz,"0x140","bne",routes,"beqz",
          "6000410c",setrx,"beqz","60004118",setrx,"beqz","a8, 1","s8i",checkrx)
    symbols=subprocess.check_output([objdump,"-t",elf],text=True)
    def pinned_function(name,size):
        code=re.search(r"^([0-9a-f]+)\s+g\s+F\s+\.flash\.text\s+([0-9a-f]+)\s+"+
                       re.escape(name)+r"$",symbols,re.M)
        require(code and int(code[2],16)==size,"linked span "+name)
        return int(code[1],16)
    # Resume at the branch for slot 1, since linear decoding can treat
    # linker alignment before the success edge as a long instruction.
    selected=dis(elf,pattern)
    origin=pinned_function(pattern,0x45)
    order(selected,"entry","a1, 32","mov.n","a10, a3",
          f"{origin+5:x}:","beqi",f"a2, 1, {origin+13:x} <{pattern}+0xd>",
          "movi.n","a2, 0","retw.n")
    selected=subprocess.check_output([objdump,"-dr","--start-address="+hex(origin+13),
        "--stop-address="+hex(origin+0x45),elf],text=True,timeout=60)
    order(selected,state,"bnez",khz,"bne","60028000 <SDMMC>",
          "a8, a8, 16","a8, a8, 0, 16","bnei","a8, 2,","a8, 32","0x4e00",
          "a11, 1","bne","a11, 4",expected,"beqz",checkrx)
    order(dis(elf,expected),"60028000 <SDMMC>","0x800","a11, 12","a11, 8","2, 2","bnei",
          "bbci","23,","a8, 0, 3","bne","0x1f8","and","bnez","13, 4","17, 4","9, 4",
          "0x140",", 10,","8, 8",", -25","0x2700",", 16,","8, 8","0x4e00",", -7","8, 8")
    # A masked read-modify-write of only bits [2:0] at clock+0x800.
    # Verify enable clear before and after, plus the requalification
    # following the delay. A mismatched level must branch to refusal.
    write=dis(elf,arm)
    # Xtensa objdump can disassemble alignment padding before an internal
    # label as data and lose the instruction boundary. Restart at the
    # proven 20 MHz branch, then require the actual opcodes on that edge.
    h8=re.search(r"\bbeq\s+a8, a5, ([0-9a-f]+) <",write)
    require(h8,"20 MHz arm")
    branch=int(h8[1],16)
    # Link relaxation moves the branch body by two bytes and the
    # final jump by one. Bind each measured layout to its function end.
    base=int(re.search(r"^([0-9a-f]+) <"+arm+r">:",write,re.M)[1],16)
    width={0x4f:0x8e,0x51:0x8f}.get(branch-base)
    require(width and pinned_function(arm,width)==base,"divider branch layout")
    end=base+width
    edge=subprocess.check_output([objdump,"-dr","--start-address="+hex(branch),
           "--stop-address="+hex(end),elf],text=True,timeout=60)
    require(edge.count("s32i.")==1,"20 MHz arm single store")
    write="\n".join(s for s in write.splitlines() if not re.match(r"^[a-f0-9]+:",s) or int(s.split(":")[0],16)<branch)+"\n"+edge
    order(write,"60028000 <SDMMC>","a8, a2, 16","beqz","a11, 1",expected,
          "beqz",prepare,"beqz","0x4e00","beq","a8, a2, 16","bnez","a11, 1","bne","a11, 4",expected,
          "0x800","a7, a4, 0",valid,"beqz","a8, a2, 16","bnez","a8, -8",
          "a7, a7, a8","a8, 4","a7, a7, a8","s32i.n\ta7, a4, 0","a10, 10",
          "esp_rom_delay_us","callx8","a8, a4, 0","beq","a8, a7,")
    require(len(re.findall(r"\bs32i(?:\.n)?\s",write))==1,"extra clock store")
    # The successful equality branch returns to the clock-off
    # recheck. A mismatch must reach the zero-result epilogue.
    order(write,f"{base+0x10:x}:","movi.n","a2, 0",f"{base+0x12:x}:","retw.n",
          f"{base+0x32:x}:","memw","a8, a2, 16","bnez",f"{base+0x10:x} <{arm}+0x10>")
    order(edge,f"{end-9:x}:","beq",f"a8, a7, {end-3:x} <{arm}+{width-3:#x}>",
          f"{end-6:x}:","j",f"{base+0x10:x} <{arm}+0x10>",
          f"{end-3:x}:","j",f"{base+0x32:x} <{arm}+0x32>")
    require(re.search(r"\bbnez\s+a8, [0-9a-f]+ <"+arm+r"\+0x10>",write),
            "clock enable must remain low")
    # Distinct barriers for command and update-clock paths. Require the
    # command path AND the clock-update helper to hit the checked shim.
    start="sdmmc_host_start_command"
    order(dis(elf,"sdmmc_host_clock_update_command"),"<"+start+">")
    barrier=dis(elf,start)
    # Xtensa's 16/24-bit stream may be misaligned by a padding byte
    # after a jump. Restart at the actual target of BOTH transition
    # branches instead of accepting an absent divider-state comparison.
    require(barrier.count("<gr86_native_sdmmc_start>")==1,"raw command count")
    branch=re.search(r"\bor\s+a8, a5, a7\s*\n[^\n]*\bbnez\s+a8, ([0-9a-f]+)",barrier)
    require(branch,"reached clock-state target")
    target=int(branch[1],16)
    # The separate H8 path also starts after an alignment byte. Require
    # the original branch instruction and resume from its exact address.
    origin=pinned_function(start,0x130)
    require(target==origin+0xc9,"command branch target")
    entry=origin+0x11c
    order(barrier,f"{origin+0x9c:x}:","beqi",f"a7, 1, {origin+0xa2:x} <{start}+0xa2>",
          f"{origin+0x9f:x}:","j",f"{entry:x} <{start}+0x11c>")
    tail="\n".join(subprocess.check_output([objdump,"-dr","--start-address="+hex(a),
            "--stop-address="+hex(b),elf],text=True,timeout=60)
            for a,b in ((target,entry),(entry,origin+0x130)))
    order(tail,"a7, 2,","bnez","a5,",arm,"bnez",khz,pattern,"beqz","a7, 1,",checkrx,
          "bnez",khz,"a7, 3,","a5, 2,","4e20","a11, 1","a11, 4",expected,"beqz",
          "a7, 0","a7, 3","4e20","a11, 1","a11, 4",expected,"bnez")
    drive="_ZN9recording5media10driveValidEv"
    front="\n".join(s for s in barrier.splitlines() if not re.match(r"^[a-f0-9]+:",s) or int(s.split(":")[0],16)<target)
    order(front,state,"a8, 1,", "a3, 28,",drive,"beqz",valid,"a7, 4","0x103",
          "60028000 <SDMMC>","a5, a4, 16","0, 16","a3, 21,","bnez","a8, 249",
          "a8, a8, 13","a9, 9","a9, a9, 13","bne","a8, a5, a7","bnez",khz,"a7, 1",
          valid,"a8, a4, 16","bne","<gr86_native_sdmmc_start>",valid,"a8, a4, 16",
          "bne",khz,"a7, 1,",checkrx,"beqz","21, 1","a9, 4","moveqz")
    # The target branch at +0xc9 precedes the divider stage. Both
    # matched prepareDivider and H8 clock updates return to the
    # receivePattern check before the sole native start command.
    for op,offset in (("bnez",0x116),("beqz",0x24),("bnez",0x68),("j",0x24),
                      ("j",0xe9),("j",0xe9),("bnez",0xa4),("j",0x24)):
        hit=re.search(r"\b"+op+r"\s+[^\n]+<"+start+r"\+0x"+format(offset,"x")+r">",tail)
        require(hit,("command transfer branch",op,offset))
        tail=tail[hit.end():]
    require(front.count("<gr86_native_sdmmc_start>")==1,"multiple raw command paths")
    order(dis(elf,"sdmmc_host_set_card_clk"),"sdmmc_host_clock_update_command",
          "<sdmmc_host_get_clk_dividers>","<sdmmc_host_calc_freq>","<sdmmc_host_set_clk_div>",
          "sdmmc_host_clock_update_command","sdmmc_ll_enable_card_clock_low_power",
          "sdmmc_host_clock_update_command")
    shim=dis(elf,"sdmmc_host_get_clk_dividers")
    order(shim,"<gr86_native_sdmmc_dividers>",", 6,",valid,"0x190",", 10,",", 20",
          ", 25","a8, a4, 0","0x140",khz,"a8, 2","a8, 2,","a8, 125","a8, 10","a8, a3, 0",
          "0x2700","a8, 2,","a8, 4,","a8, 16","a8, a3, 0","a7, a4, 0",
          "0x4e00","a8, 8,","a8, a4, 0","beqz")
    order(dis(elf,"gr86_native_sdmmc_dividers"),"esp_clk_tree_src_get_freq_hz","0x190",", 10",", 20")
    # Restart disassembly at an actual branch target. Unaligned, variable
    # width Xtensa instructions following literal data may otherwise hide
    # the getter. Decode flash bytes for the actual linked command path.
    text=dis(elf,readback)
    order(text,pattern,"bnez")
    branch=re.search(r"bnez(?:\.n)?\s+a10, ([0-9a-f]+) <"+readback+r"\+",text)
    require(branch,"clockPattern branch")
    def symbol(name):
        match=re.search(r"^([0-9a-f]+) <"+name+r">:",dis(elf,name),re.M)
        require(match,"ELF symbol "+name)
        return int(match[1],16)
    sections=subprocess.check_output([objdump,"-h",elf],text=True)
    flash=re.search(r"\.flash\.text\s+(\w+)\s+(\w+)\s+\w+\s+(\w+)",sections)
    require(flash,"ELF flash section")
    size,base,offset=[int(q,16) for q in flash.groups()]
    def raw(head,span):
        start=head-base+offset
        require(base<=head and head+span<=base+size,"flash span")
        with TemporaryDirectory() as temp:
            rawfile=Path(temp)/"text.bin"
            rawfile.write_bytes(elf.read_bytes()[start:start+span])
            return subprocess.check_output([objdump,"-D","-b","binary","-m","xtensa",
                                            "--adjust-vma="+hex(head),rawfile],text=True,timeout=60)
    order(raw(int(branch[1],16),26),"call8\t"+hex(symbol("sdmmc_host_get_real_freq")),"bnez","sub")
    # Floating CLK can inject an edge while the transfer gate connects.
    # Verify remapping in both directions of the actual platform binary.
    # Clock parking includes a successful pad read after a 10 us dwell.
    pin="_ZN9recording5media9parkClockEv"
    hand="<gr86_sd_pin_reset>"
    pads="_ZN9recording5mediaL6sdPadsE"
    drive="_ZN9recording5media10driveValidEv"
    # Read the linked array bytes to prove the three actual pin numbers.
    dref=re.search(r"^([0-9a-f]+).*?\.flash\.rodata\s+0000000c\s+"+pads+"$",symbols,re.M)
    ro=re.search(r"\.flash\.rodata\s+(\w+)\s+(\w+)\s+\w+\s+(\w+)",sections)
    require(dref and ro,"drive readback data")
    length,addr,offs=[int(q,16) for q in ro.groups()]
    index=int(dref[1],16)-addr
    require(index>=0 and index+12<=length and
            elf.read_bytes()[offs+index:offs+index+12]==b"".join(
                pinno.to_bytes(4,"little") for pinno in (39,38,41)),"GPIO CLK, CMD, DAT0")
    iomap=re.search(r"^([0-9a-f]+).*?\.flash\.rodata\s+00000060\s+sdmmc_slot_gpio_sig$",symbols,re.M)
    require(iomap,"native SDMMC slot map")
    i=int(iomap[1],16)-addr+0x30+8
    require(i>=0 and i+12<=length and elf.read_bytes()[offs+i:offs+i+12]==b"".join(
        signal.to_bytes(4,"little") for signal in (173,179,213)),"slot1 matrix CLK, CMD and D0")
    order(dis(elf,drive),pads,"a7, 0","<gpio_get_drive_capability>","bnez",
          "a7, a7, 4","bnei","a8, 2,","bnei","a7, 12,","a2, 1")
    order(dis(elf,start),drive,"beqz","gr86_native_sdmmc_start")
    order(dis(elf,mount),drive,"beqz","<esp_vfs_fat_sdmmc_mount>")
    force=dis(elf,pin)
    order(force,pads,"a11, 2","<gpio_set_drive_capability>","a11, 3","a10, 39","<gpio_set_pull_mode>","a11, 0","a10, 39",
          "<gpio_set_level>","a11, 3","a10, 39","<gpio_set_direction>",
          "a10, 10","<esp_rom_delay_us>","a10, 39","<gpio_get_level>")
    reset=dis(elf,"gr86_sd_pin_reset")
    order(reset,"a8, 39","bne","11expectClockE","11clockRoutedE","beqz",valid,
          "beqz",drive,"beqz","a10, 39","<gpio_get_level>","bnez","s8i","retw")
    for helper in ("configure_pin$isra$0","reset_pin_if_valid"):
        used=dis(elf,helper)
        require(used.count(hand)==1 and "<gpio_reset_pin>" not in used,
                ("matrix pin override",helper))
    order(dis(elf,"configure_pin$isra$0"),hand,"<gpio_set_direction>","<gpio_pulldown_dis>",
        "esp_rom_gpio_connect_in_signal","callx8","esp_rom_gpio_connect_out_signal","callx8")
    worker="_ZN9recording12_GLOBAL__N_16workerEPv"
    run=dis(elf,worker)
    # The E922 latch is tested low before power and must have stayed
    # high for 20 ms after the first 90 ms before arming software.
    head=symbol(worker)
    def pc(offset):return hex(head+offset)
    order(run,"contactStaysClosed","bnez.n",f"a10, {head+0x124:x} <{worker}+0x124>")
    on=raw(head+0x124,0xa6)
    order(on,"call8",hex(symbol(pin)),"beqz","a10, "+pc(0x1cd),"a10, 47",
          "call8",hex(symbol("__digitalRead")),"bnez","a10, "+pc(0x1cd),
          "call8",hex(symbol("_ZN9recording5media6stableEv")),"beqz","a10, "+pc(0x1cd),
          "a9, 1","s8i","a11, 1","a10, 42","call8",hex(symbol("__digitalWrite")),
          "a10, 90","call8",hex(symbol("_ZN9recording12_GLOBAL__N_118contactStaysClosedEj")),
          "beqz","a10, "+pc(0x250),"call8",hex(symbol("_ZN9recording5media17isolationReleasedEv")),
          "beqz","a10, "+pc(0x250),"a10, 20","call8",hex(symbol("_ZN9recording12_GLOBAL__N_18deadlineEj")))
    wait=raw(head+0x1a3,0x27)
    order(wait,"call8",hex(symbol("_ZN9recording5media17isolationReleasedEv")),"beqz","a10, "+pc(0x250),
          "blt","beq","j",pc(0xae0),"bltu","j",pc(0xae0),"a10, 5","call8",hex(symbol("delay")),"j",pc(0x1a3))
    order(raw(head+0xae0,16),"call8",hex(symbol("_ZN9recording5media3armEv")),"bnez.n",
          "a10, "+pc(0xae8),"j",pc(0x250),"call8",hex(symbol(valid)),"bnez.n",
          "a10, "+pc(0xaf0),"j",pc(0x250))
    # Xtensa places the active socket withdrawal after the shared tail.
    # Follow both jumps. A linear search alone can prove a dead sequence.
    isolate="_ZN9recording12_GLOBAL__N_113isolateSocketEv"
    stop=dis(elf,isolate)
    order(stop,"15socketRequestedE","l8ui","bnez")
    target=re.search(r"\bbnez(?:\.n)?\s+a7, ([0-9a-f]+) ",stop)
    require(target,"requested withdrawal branch")
    active=stop[stop.index(target[1]+":"):]
    order(active,"a11, 3","a10, 39","<gpio_set_pull_mode>","bnez",
          "a11, 0","a10, 39","<gpio_set_level>","bnez",
          "a11, 3","a10, 39","<gpio_set_direction>","bnez")
    failed=re.findall(r"\bbnez(?:\.n)?\s+a10, ([0-9a-f]+) ",active)
    require(len(failed)==3 and len(set(failed))==1,"withdrawal error convergence")
    join=re.search(r"\bj\s+([0-9a-f]+) <",active)
    require(join and int(join[1],16)>int(failed[0],16),"withdrawal success join")
    fall=stop[stop.index(join[1]+":"):stop.index(target[1]+":")]
    order(fall,"a10, 38","<__pinMode>","a10, 41","<__pinMode>",
          "a11, 0","a10, 42","<__digitalWrite>","l8ui","beqz","s8i","beqz",
          "a10, 10","<esp_rom_delay_us>","callx8","a10, 39","<gpio_get_level>",
          "beqz","6usableE","s8i","a11, 1","a10, 39","<__pinMode>","retw")
    require("a10, 39" not in fall.split("<esp_rom_delay_us>")[0],"early GPIO39 teardown")
    tx=raw(symbol("sdmmc_host_do_transaction"),480)
    order(tx,"l32i.n\ta4, a3, 0","bnez\ta4, ","a9, 1","a9, 0","slli\ta9, a9, 15","or\ta7, a7, a9",
         "call8\t"+hex(symbol("sdmmc_host_start_command")))
    order(dis(elf,"gr86_native_sdmmc_start"),"a8, 1","slli\ta8, a8, 29","or\ta9, a9, a8")
    order(dis(elf,"sdmmc_card_init"),"sdmmc_io_reset","sdmmc_send_cmd_go_idle_state")
    order(dis(driver,"sdmmc_host_init_slot"),"a11, 0x190","ASM_EXPAND\tsdmmc_host_set_card_clk")
    # Pin exact S3 archive and inspect its opcode test, 1 / 0 branch, bit 15
    # insertion and submission. Relocations are resolved in the ELF.
    order(dis(driver,"sdmmc_host_do_transaction"),"l32i.n\ta4, a3, 0","bnez\ta4, 8e",
        "a9, 1","a9, 0","slli\ta9, a9, 15","or\ta7, a7, a9",
        "ASM_EXPAND\tsdmmc_host_start_command")
    print("ELF",digest.hex(),"application",sha256(image).hexdigest())
    print("Clock disabled before H8 phase write, DOUT 4 on the 20 MHz path and 1 otherwise.")
    print("Three GPIO drive-2 checks, GPIO39 LOW before GPIO42 high, alias verified on configure and cleanup.")
    print("Active withdrawal keeps CLK LOW through request removal and 10 us before GPIO39 input.")
    print("GPIO38/41 linked falling/rising APB sync and readbacks, ELF divider shim, phase readback, hold-register path and transaction bit 15 present.")
    print("Clock gate before forwarded command. CMD0 sets bit 15 for 80 idle clocks.")
    print("Measure all clocks and CMD at J801, including possible slot-init pulses. HOLD.")


if __name__=="__main__":
    p=ArgumentParser(description=__doc__)
    p.add_argument("elf",type=Path)
    p.add_argument("tools",type=Path,help="data/packages/esp32/tools under Arduino cache")
    p.add_argument("--app",type=Path,default=HERE.parent/"images"/"cca_telemetry.ino.bin")
    args=p.parse_args()
    startup(lambda n,d:table(n,d,False))
    qualify(args.elf,args.tools,args.app)

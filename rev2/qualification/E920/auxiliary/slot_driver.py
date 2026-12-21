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

from report import HERE,require,table

PINNED={
    "lib/libesp_driver_sdmmc.a":"15157a1c1be09f29a811858f840557eae7099260cca317eaf98a25516125fcd0",
    "lib/libsdmmc.a":"d8a4eb2b50608ae0c3b7e0ab7f453049f092a751ef7ab6606a16eade62e19516",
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
    port=re.search(r"beqi\s+a2, 1, ([0-9a-f]+) <"+pattern+r"\+",dis(elf,pattern))
    require(port,"clockPattern S3 slot")
    where=int(port[1],16)
    reads=subprocess.check_output([objdump,"-dr","--start-address="+hex(where),
                                     "--stop-address="+hex(where+120),elf],text=True,timeout=60)
    order(reads,"60028000 <SDMMC>","0x800","a10, 12","a10, 8","8001ff","800001",
          "13, 4","17, 4","9, 4","0x140","8, 8",", -25",", 10,","0x2700",", 16,",
          "8, 8","0x4e00",", 7,")
    order(dis(elf,"sdmmc_host_set_card_clk"),"sdmmc_host_clock_update_command",
          "<sdmmc_host_get_clk_dividers>","<sdmmc_host_calc_freq>","<sdmmc_host_set_clk_div>",
          "sdmmc_host_clock_update_command","sdmmc_ll_enable_card_clock_low_power",
          "sdmmc_host_clock_update_command")
    shim=dis(elf,"sdmmc_host_get_clk_dividers")
    order(shim,"<gr86_native_sdmmc_dividers>",", 6,","0x190",", 10,",", 20",", 25","a8, a4, 0")
    target=re.search(r"bne\s+a2, a9, ([0-9a-f]+) <sdmmc_host_get_clk_dividers\+",shim)
    require(target,"stock-only divider branch")
    alt=int(target[1],16)
    custom=subprocess.check_output([objdump,"-dr","--start-address="+hex(alt),
                                     "--stop-address="+hex(alt+46),elf],text=True,timeout=60)
    order(custom,", 2,","0x140",", 125",", 10","a8, a3, 0",
          "<sdmmc_host_get_clk_dividers+0x28>",", 16","0x2700",", 4,",", 16","a8, a3, 0",", 0",
          "<sdmmc_host_get_clk_dividers+0x2a>")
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
    tx=raw(symbol("sdmmc_host_do_transaction"),480)
    order(tx,"l32i.n\ta4, a3, 0","bnez\ta4, ","a9, 1","a9, 0","slli\ta9, a9, 15","or\ta7, a7, a9",
         "call8\t"+hex(symbol("sdmmc_host_start_command")))
    order(dis(elf,"sdmmc_host_start_command"),"a8, 1","slli\ta8, a8, 29","or\ta9, a9, a8")
    order(dis(elf,"sdmmc_card_init"),"sdmmc_io_reset","sdmmc_send_cmd_go_idle_state")
    order(dis(driver,"sdmmc_host_init_slot"),"a11, 0x190","ASM_EXPAND\tsdmmc_host_set_card_clk")
    # Pin exact S3 archive and inspect its opcode test, 1 / 0 branch, bit 15
    # insertion and submission. Relocations are resolved in the ELF.
    order(dis(driver,"sdmmc_host_do_transaction"),"l32i.n\ta4, a3, 0","bnez\ta4, 8e",
        "a9, 1","a9, 0","slli\ta9, a9, 15","or\ta7, a7, a9",
        "ASM_EXPAND\tsdmmc_host_start_command")
    print("ELF",digest.hex(),"application",sha256(image).hexdigest())
    print("ELF divider shim, phase readback, hold-register path and transaction bit 15 present.")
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

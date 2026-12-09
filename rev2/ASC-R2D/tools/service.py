"""Program one GR86 logger on an isolated fixture and save a serial-specific traveler."""
import argparse
import binascii
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import secrets
import select
import socket
import struct
import subprocess
import sys
import tempfile
import termios
import time
import tty

ROOT=Path(__file__).resolve().parents[1]
TOOLS=ROOT.parents[1]/"firmware/rev1/tools"
FW=ROOT/"firmware"
FLASH_SIZE=8*1024*1024
sys.path.insert(0,str(TOOLS))


def require(test, why):
    if not test:
        raise ValueError(why)


def partitions(table):
    entries={}
    for i in range(0,len(table),32):
        magic,kind,sub,offset,size,name,_flags=struct.unpack_from("<HBBII16sI",table,i)
        if magic in (0xffff,0xebeb): break
        require(magic==0x50aa and offset+size<=FLASH_SIZE and size>0,"Invalid partition table")
        key=name.partition(b"\0")[0].decode("ascii")
        require(key not in entries,"Repeated partition name")
        entries[key]=(offset,size,kind,sub)
    return entries


def selected_slot(ota):
    require(len(ota)==8192,"Unexpected OTA partition size")
    if ota==b"\xff"*8192: return 0
    viable=[]
    for sector in (ota[:4096],ota[4096:]):
        seq,_,state,crc=struct.unpack_from("<I20sII",sector)
        if seq in (0,0xffffffff): continue
        require(binascii.crc32(sector[:4],0xffffffff)==crc,"OTA selector CRC mismatch")
        require(state in (2,0xffffffff),"OTA selector has an unconfirmed or rejected image")
        viable.append(seq)
    require(viable,"Could not identify the active application")
    return (max(viable)-1)%2


def write_plan(mode, flash, merged, app, table, identity):
    def digest(data):return sha256(data).hexdigest()
    hashes=identity["products"]
    for data,suffix in ((merged,"merged.bin"),(app,"bin"),(table,"partitions.bin")):
        require(digest(data)==hashes["cca_telemetry.ino."+suffix],f"Wrong issued {suffix} digest")
    require(len(flash)==len(merged)==FLASH_SIZE,"N8 flash size mismatch")
    # The complete build includes one aligned copy of the issued IDF table.
    loc=merged.find(table)
    require(loc>=0 and loc%4096==0 and merged.find(table,loc+1)<0,"Partition table location is ambiguous")
    parts=partitions(table)
    nvs,nvlen,kind,sub=parts["nvs"]
    require((kind,sub)==(1,2),"Missing typed NVS partition")
    if mode=="blank":
        require(flash==b"\xff"*FLASH_SIZE,"Factory full image would erase previously used flash")
        return 0,merged,(nvs,nvlen)
    require(flash[loc:loc+len(table)]==table,"Field update requires the matching on-device partition table")
    off,size,kind,sub=parts["otadata"]
    require((kind,sub)==(1,0),"Missing typed otadata partition")
    index=selected_slot(flash[off:off+size])
    start,length,kind,sub=parts[f"app{index}"]
    require((kind,sub)==(0,0x10+index) and len(app)<=length and start%4096==0,"Image/slot mismatch")
    require((start+len(app)<=nvs or start>=nvs+nvlen) and flash[start]==0xe9,"Active slot or NVS overlap invalid")
    return start,app,(nvs,nvlen)


def command(cmd):
    result=subprocess.run([str(x) for x in cmd],text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=300)
    require(not result.returncode,result.stdout[-1600:])
    return result.stdout


def uart(port,request,marker,seconds=5):
    fd=os.open(port,os.O_NOCTTY|os.O_RDWR|os.O_NONBLOCK)
    try:
        previous=termios.tcgetattr(fd)
        tty.setraw(fd)
        attr=termios.tcgetattr(fd);attr[4]=attr[5]=termios.B115200
        termios.tcsetattr(fd,termios.TCSANOW,attr)
        termios.tcflush(fd,termios.TCIFLUSH)
        os.write(fd,(request+"\n").encode())
        until=time.monotonic()+seconds
        raw=bytearray()
        while time.monotonic()<until:
            if select.select([fd],[],[],min(.2,max(0,until-time.monotonic())))[0]:
                raw.extend(os.read(fd,8192))
            lines=raw.decode(errors="replace")
            if re.search(marker,lines,re.M): return lines
        raise ValueError(f"UART0 {request} did not return expected response: "+lines[-240:])
    finally:
        if 'previous' in locals():termios.tcsetattr(fd,termios.TCSANOW,previous)
        os.close(fd)


def calibration(port,mac):
    data=uart(port,"CAL SHOW",r"^  EXC .*verified=\w+\r?$")
    wanted=("Device base MAC:","Oil calibration device binding:","Rev1 oil model v5:","  SIG ","  EXC ")
    values=[next((line.rstrip() for line in data.splitlines() if line.startswith(key)),"") for key in wanted]
    require(all(values) and values[0].endswith(mac) and values[1].endswith("matches")
            and "ready=yes" in values[2] and all(line.endswith("verified=yes") for line in values[-2:]),
            f"U201 MAC or saved SIG/EXC calibration mismatch: {values}")
    return values


def measured(prompt,lo,hi):
    value=float(input(prompt+" "))
    require(lo<=value<=hi,f"{prompt} outside {lo:g}..{hi:g}: {value}")
    return value


def calibrate(port):
    for channel in ("SIG","EXC"):
        for index in (0,1):
            v=measured(f"Apply {channel} point {index}. Enter meter reading in V.",0,5.5)
            uart(port,f"CAL ADC {channel} {index} {v:.7f}","ADC point saved")
        error=measured(f"Sweep independent {channel} check points. Enter measured max absolute residual in V (use 0.001 floor).",.001,.025)
        uart(port,f"CAL VERIFY {channel} {error:.7f}","ADC measured error bound saved")


def pressure_endpoints(port, spec):
    uncertainty=float(spec["expanded_uncertainty_psi"])
    tolerance=float(spec["endpoint_tolerance_psi"])
    require(0<=uncertainty<tolerance and spec["approval_id"].strip() and spec["instrument"].strip(),
            "Missing pressure calibration approval, instrument or tolerance")
    readings=[]
    for index,nominal in enumerate((0.,150.)):
        actual=measured(f"Apply {nominal:g} psi sealed-gauge reference. Enter measured psi.",
                        nominal-tolerance+uncertainty,nominal+tolerance-uncertainty)
        uart(port,f"CAL {index}","Pressure ratio endpoint saved")
        readings.append(actual)
    return dict(approval=spec["approval_id"],instrument=spec["instrument"],reference_psi=readings,
                expanded_uncertainty_psi=uncertainty,tolerance_psi=tolerance)


def display_status(path):
    """Act as the display client on a Linux auto-direction RS485 adapter."""
    import fcntl
    from dataclasses import asdict
    from read_live import Link,wire
    fd=os.open(path,os.O_NOCTTY|os.O_RDWR|os.O_NONBLOCK)
    try:
        previous=termios.tcgetattr(fd)
        tty.setraw(fd)
        # Linux termios2 BOTHER is needed for the board's nonstandard 250000 baud.
        layout=struct.Struct("=IIIIB19sII")
        buf=bytearray(layout.size)
        fcntl.ioctl(fd,0x802c542a,buf,True)
        fields=list(layout.unpack(buf))
        fields[2]=(fields[2]&~0o10017)|0o10000
        fields[-2:]=[wire.RS485_BAUD,wire.RS485_BAUD]
        fcntl.ioctl(fd,0x402c542b,layout.pack(*fields))
        link=Link(fd)
        deadline=time.monotonic()+8
        request_id=secrets.randbits(30)+1
        sent=False
        while time.monotonic()<deadline:
            frame,value=link.receive(deadline)
            if (not sent and frame.message_type==wire.MessageType.COMMAND and value.opcode==wire.Opcode.POLL
                    and frame.flags==wire.FLAG_REQUEST_REPLY):
                received=time.monotonic_ns()
                wire.validate_command(value,sender="logger")
                window_us,max_bytes,_=struct.unpack("<IHH",value.body)
                cmd=wire.Command(request_id,wire.Opcode.GET_STATUS,b"")
                packet=wire.encode_frame(wire.Frame(wire.MessageType.COMMAND,1,0,wire.encode_command(cmd),wire.FLAG_REQUEST_REPLY))
                if len(packet)>max_bytes:continue
                time.sleep(wire.RS485_GUARD_US/1e6)
                elapsed_us=(time.monotonic_ns()-received)/1000
                if elapsed_us+40*len(packet)+wire.RS485_GUARD_US>window_us:continue
                require(os.write(fd,packet)==len(packet),"Incomplete J705 poll response")
                sent=True
            if sent and frame.flags==wire.FLAG_RESPONSE:
                if frame.message_type==wire.MessageType.ACK and value.request_id==request_id:
                    require(value.opcode==wire.Opcode.GET_STATUS and value.status==wire.AckCode.OK,"J705 rejected fixture request")
                if frame.message_type==wire.MessageType.STATUS:return asdict(value)
        raise ValueError("J705 did not complete its poll and status transaction")
    finally:
        if 'previous' in locals():termios.tcsetattr(fd,termios.TCSANOW,previous)
        os.close(fd)


def send_challenge(interface,data):
    with socket.socket(socket.AF_CAN,socket.SOCK_RAW,socket.CAN_RAW) as channel:
        channel.bind((interface,))
        for _ in range(4):
            channel.send(struct.pack("=IB3x8s",0x5a5,8,data))
            time.sleep(.15)


def verify_record(path,identity,challenge):
    # Use the same family decoder and CRC chain that read_session.py --family uses.
    reader=command([sys.executable,TOOLS/"read_session.py","--family",path])
    rows=[json.loads(l) for l in reader.splitlines() if l.strip()]
    headers=[r for r in rows if r["kind"]=="header"]
    require(len(headers)==1 and headers[0]["source_id"]==identity["input_sha256"][:16] and
            (headers[0]["board_profile"],headers[0]["harness_contract"])==(5,2),"Wrong GR1 build, profile or loom")
    cals=[r for r in rows if r["kind"]=="oil_calibration" and r["device_bound"] and r["ready"]]
    require(cals,"Missing ready device-bound GR1 calibration")
    good=[r for r in rows if r["kind"]=="oil" and r["psi"] is not None and not r["fault_bits"]
          and r["calibration_crc32"]==cals[-1]["calibration_crc32"]]
    require(good,"Missing healthy calibrated oil reading")
    def can_match(r):
        if r["kind"]!="can1":return False
        ident=r["can_id"]
        return (int(ident,0) if isinstance(ident,str) else ident)==0x5a5 and r["data_hex"].lower()==challenge
    require(any(can_match(r) for r in rows),"CAN1/SD did not record this run's challenge")
    require(any(r["kind"]=="gga" and r["fix_quality"] for r in rows) and
            any(r["kind"]=="pps" for r in rows),"U401 fix/PPS missing")
    require(any(r["kind"]=="imu_fifo" and r["fifo_words"] for r in rows),"U1301 motion FIFO missing")
    return dict(header=headers[0],calibration=cals[-1],last_oil=good[-1],records=len(rows),family=str(path))


def service(a,travel):
    identity=json.loads((FW/"build-identity.json").read_text())
    station=json.loads(a.station.read_text())
    device=station["serials"][a.serial]
    mac=device["mac"].upper()
    require(device["board"]=="ASC-R2D" and device["module"]=="ESP32-S3-WROOM-1-N8R2"
            and device["harness"]=="H2" and re.fullmatch(r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}",mac),"Unexpected physical traveler or MAC")
    require(input(f"Scan the physical board label for {a.serial} on the isolated fixture: ").strip()==a.serial,"Board serial mismatch")
    travel.update(board=device["board"],module=device["module"],mac=mac,loom=device["harness"],lot=device["lot"],
                  operator=station["operator"],fixture=station["fixture"],instrument=station["meter"],firmware=identity["products"]["cca_telemetry.ino.bin"])
    if a.mode=="field":travel["cal_before"]=calibration(a.port,mac)
    base=[a.esptool,"--chip","esp32s3","--port",a.port,"--after","no-reset"]
    require(mac in command([*base,"read-mac"]).upper(),"ROM MAC mismatch")
    require(re.search(r"Detected flash size:\s*8MB",command([*base,"flash-id"]),re.I),"Flash ID is not 8 MB")
    with tempfile.TemporaryDirectory() as temporary:
        work=Path(temporary)
        merged,app=[subprocess.check_output(["zstd","-dc",FW/f"ASC-R2D-{n}.bin.zst"]) for n in ("merged","app")]
        table=(FW/"cca_telemetry.ino.partitions.bin").read_bytes()
        snapshot=work/"device.bin"
        command([*base,"read-flash",0,FLASH_SIZE,snapshot])
        flash=snapshot.read_bytes()
        start,data,(nvs,nvlen)=write_plan(a.mode,flash,merged,app,table,identity)
        image=work/"image.bin";image.write_bytes(data)
        command([*base,"write-flash",hex(start),image])
        command([*base,"read-flash",0,FLASH_SIZE,snapshot])
        after=snapshot.read_bytes()
        expected=bytearray(flash)
        expected[start:start+len(data)]=data
        # esptool erases whole sectors up to the image boundary.
        end=start+len(data);aligned=(end+4095)&~4095
        expected[end:aligned]=b"\xff"*(aligned-end)
        require(bytes(expected)==after,"U201 full readback differs from expected flash")
        travel.update(write_offset=start,written_bytes=len(data),readback_sha256=sha256(after[start:end]).hexdigest(),
                      nvs_offset=nvs,nvs_length=nvlen,nvs_before_sha256=sha256(flash[nvs:nvs+nvlen]).hexdigest(),
                      nvs_after_sha256=sha256(after[nvs:nvs+nvlen]).hexdigest())
    input("Power-cycle the board into normal operation. Wait for acquisition, then press Enter. ")
    if a.mode=="blank":
        calibrate(a.port)
        if device.get("pressure_calibration"):
            travel["pressure_endpoints"]=pressure_endpoints(a.port,device["pressure_calibration"])
        input("Power-cycle again to verify NVS persistence. Press Enter when UART0 is ready. ")
    travel["cal_after"]=calibration(a.port,mac)
    if device.get("pressure_calibration"):
        require("sensor_points=3" in travel["cal_after"][2],"Missing saved pressure endpoints")
    if a.mode=="field":require(travel["cal_after"]==travel["cal_before"],"Post-update calibration changed")
    travel["core_5V"]=measured("TP122 to TP123 in V",4.90,5.10)
    travel["board_excitation_V"]=measured("Active sensor port pin 1 to pin 2 in V",4.90,5.10)
    travel["remote_excitation_V"]=measured("Sensor B to A in V",4.75,5.25)
    text=command([sys.executable,TOOLS/"read_live.py",station["usb_port"],"status"])
    rows=[json.loads(x) for x in text.splitlines()]
    require(any(r.get("type")=="status" for r in rows),"J1201 USB missing status reply")
    travel["usb"]=rows
    travel["rs485"]=display_status(station["rs485_port"])
    payload=secrets.token_bytes(8)
    send_challenge(station["isolated_can1"],payload)
    travel["can1_challenge"]=payload.hex()
    input("Wait for a GNSS fix and PPS. Stop the logger, mount the card read-only, then press Enter. ")
    first=Path(input("Path to this run's first .GR1 file: ").strip())
    travel["recording"]=verify_record(first,identity,payload.hex())
    # Reconcile the recorded model with all six values printed by CAL SHOW for each ADC channel.
    for key,line in zip(("signal","excitation"),travel["cal_after"][-2:]):
        values=re.search(r"ADC ([\d.]+)/([\d.]+)V -> connector ([\d.]+)/([\d.]+)V E=([\d.]+)V",line)
        cal=travel["recording"]["calibration"][key]
        require(values and all(abs(float(a)-b)<=.0000011 for a,b in zip(values.groups(),cal["adc_V"]+cal["connector_V"]+[cal["max_error_V"]])),key+" UART/GR1 calibration mismatch")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=("blank","field"))
    p.add_argument("serial")
    p.add_argument("port")
    p.add_argument("--station",type=Path,required=True)
    p.add_argument("--travelers",type=Path,required=True)
    p.add_argument("--esptool",default="esptool")
    a=p.parse_args()
    require(re.fullmatch(r"[A-Za-z0-9_-]{1,64}",a.serial),"Invalid traveler serial")
    a.travelers.mkdir(parents=True,exist_ok=True)
    now=datetime.now(timezone.utc)
    target=a.travelers/(a.serial+"-"+now.strftime("%Y%m%dT%H%M%S%fZ")+".json")
    travel=dict(serial=a.serial,started=now.isoformat(),mode=a.mode,result="INCOMPLETE")
    with target.open("x") as out:
        try:
            service(a,travel)
            travel["result"]="PASS"
        except (Exception,KeyboardInterrupt) as error:
            travel.update(result="FAIL",reason=str(error) or type(error).__name__)
        finally:
            json.dump(travel,out,indent=2);out.write("\n")
    print(target,travel["result"],travel.get("reason",""))
    raise SystemExit(travel["result"]!="PASS")

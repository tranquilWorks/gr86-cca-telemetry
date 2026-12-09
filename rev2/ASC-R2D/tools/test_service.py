"""Exercise the issued images, partition selection and programming refusal paths in memory."""
from hashlib import sha256
import binascii
import json
from pathlib import Path
import struct
import subprocess
import sys
from unittest.mock import patch
from service import pressure_endpoints,FW,FLASH_SIZE,write_plan,selected_slot

def main():
    identity=json.loads((FW/"build-identity.json").read_text())
    table=(FW/"cca_telemetry.ino.partitions.bin").read_bytes()
    full,app=[subprocess.check_output(["zstd","-dc",FW/f"ASC-R2D-{kind}.bin.zst"]) for kind in ("merged","app")]
    erased=b"\xff"*FLASH_SIZE
    start,data,(nv,nlen)=write_plan("blank",erased,full,app,table,identity)
    assert start==0 and data==full
    device=bytearray(full);device[nv:nv+nlen]=(b"fixture-calibration-"*nlen)[:nlen]
    start,data,span=write_plan("field",device,full,app,table,identity)
    assert start==0x10000 and data==app
    before=sha256(device[nv:nv+nlen]).hexdigest()
    device[start:start+len(app)]=app
    assert before==sha256(device[nv:nv+nlen]).hexdigest()
    cases={"blank_factory_write":True,"app0_field_NVS_preserved":True}
    ota=bytearray(b"\xff"*8192)
    for seq,offset in ((1,0),(2,4096)):
        value=struct.pack("<I",seq)
        ota[offset:offset+32]=struct.pack("<I20sII",seq,b"\xff"*20,2,binascii.crc32(value,0xffffffff))
    assert selected_slot(ota)==1
    device[0xe000:0x10000]=ota;device[0x340000]=0xe9
    assert write_plan("field",device,full,app,table,identity)[0]==0x340000
    cases["app1_selected_from_valid_OTA_record"]=True
    broken=bytearray(device);broken[full.index(table)]^=1
    ota[4096+28]^=1
    for name,task in {"used_board_full_flash_refused":lambda:write_plan("blank",device,full,app,table,identity),
                      "changed_partition_refused":lambda:write_plan("field",broken,full,app,table,identity),
                      "bad_OTA_CRC_refused":lambda:selected_slot(ota),
                      "wrong_application_digest_refused":lambda:write_plan("field",device,full,app+b"x",table,identity)}.items():
        try:task()
        except ValueError as e:cases[name]=str(e)
        else:raise AssertionError(name)
    spec=dict(approval_id="fixture-test",instrument="synthetic-reference",expanded_uncertainty_psi=.1,endpoint_tolerance_psi=.25)
    with patch("builtins.input",side_effect=["0.02","149.98"]),patch("service.uart") as serial:
        captured=pressure_endpoints("host",spec)
        assert captured["reference_psi"]==[.02,149.98]
        assert [c.args[1] for c in serial.call_args_list]==["CAL 0","CAL 1"]
    cases["optional_traceable_endpoint_sequence"]=True
    with patch("builtins.input",return_value="0.20"),patch("service.uart") as serial:
        try:pressure_endpoints("host",spec)
        except ValueError:pass
        else:raise AssertionError("unguarded pressure point")
        serial.assert_not_called()
    cases["out_of_guard_endpoint_refused"]=True
    print(json.dumps(dict(scope="Host flash-memory tests using the issued images. Physical station demonstration pending.",cases=cases,
                          nvs_start=nv,nvs_size=nlen,nvs_sha256_before_and_after=before),indent=2))
if __name__=="__main__":main()

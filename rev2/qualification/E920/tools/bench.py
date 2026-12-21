"""Stage historical inspectors in scratch and bind the E9.20 native design before any CLI."""
from pathlib import Path
import importlib.util
import json
import shutil
import sys

HOME = Path(__file__).resolve().parents[1]
F = HOME.with_name("E914")
sys.path.insert(0,str(F/"tools"))
from windings import check, digest

source = F/"tools/bench.py"
check(__debug__ and digest(source)=="4f519d94378a98364402073eac10ed5248c89e5195d18bdbfa41e395bfe35a89"
      and digest(F/"operator/flash_check.py")=="398249cb2214b148526a880a2b857aa3d2c7fe80c67fe15037c03fdc5efcc37b",
      "wrong inspection or programmer reference")
spec=importlib.util.spec_from_file_location("held14",source)
base=importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
text=base.text.replace("b3-914-","b3-920-").replace('Path(scratch)/"E914"','Path(scratch)/"E920"')
text=text.replace("meta[\"inspection\"]==\"E9.14\"","meta[\"inspection\"]==\"E9.17\"")
text=text.replace("'E9.12','E9.13'):bad","'E9.12','E9.13','E9.14','E9.15','E9.16'):bad").replace("27 refused","33 refused")
text=text.replace('"challenge","routine-check")','"challenge","routine-check","sequence")').replace(
    '"routine-check":["--only","routine"]','"routine-check":["--only","routine"],"sequence":["--only","sequence"]')
text=text.replace("if i>=4:","if i>=2:").replace("4 drafts and 8 invalid","2 drafts and 10 invalid")
text=text.replace("PASS two exact E9.14","PASS two exact E9.17").replace("PASS D101 E9.14","PASS D101 E9.17")
text=text.replace("for owners,d,count in (('U401','','366'),('C407 U401','fallback','365')):",
    "bad(population,dict(doc,owner_refs='C407 U401'))\nfor owners,d,count in (('U401','','366'),):")
text=text.replace('two exact E9.17 populations and 33 refused','U401-only E9.13 control population and 25 refused')
NEW = ("blank_currents","provision","postflash","gap_proof")


def patch(f, a, b, count=1):
    s=f.read_text()
    check(s.count(a)==count,(f.name,a,s.count(a)))
    f.write_text(s.replace(a,b))


def stage_code(p):
    for f in ("inspect_run","test","review_test","routine","traveler","routine_test"):
        path=p/(f+".py")
        path.write_text(path.read_text().replace("E9.14","E9.17"))
    shutil.copyfile(HOME/"operator/custody.py",p/"custody.py")
    patch(p/"custody.py",'Path(__file__).resolve().parents[4]',"Path("+repr(str(HOME.parents[2]))+")")
    patch(p/"test.py","options=parser.parse_args()","options=parser.parse_args()\nimport dry_unit\ndry_unit.synthetic_station()")
    shutil.copyfile(HOME/"operator/prewrite.py",p/"prewrite.py")
    shutil.copyfile(HOME/"operator/sequence.py",p/"sequence.py")
    for module in ("gap.py","gap_archive.py"):
        shutil.copyfile(HOME/"operator"/module,p/module)
    patch(p/"gap.py",'Path(__file__).resolve().parents[2]/"E9/desktop/reconstruct.py"',
          'Path('+repr(str(HOME.with_name("E9")/"desktop/reconstruct.py"))+')')
    # The old canned prefixes always used family #4, even on later reboots.
    # Derive distinct names for the two synthetic GR1 recordings on one card.
    patch(p/"sd_test.py","seed=zlib.crc32(struct.pack('<IQ',4,mount))",
          "family=token%0xfffffffe+1\n    seed=zlib.crc32(struct.pack('<IQ',family,mount))")
    patch(p/"sd_test.py","raw(b'GB1',1,4,token","raw(b'GB1',1,family,token")
    shutil.copyfile(HOME/"images/flash_check.py",p/"flash_check.py")
    shutil.copyfile(HOME/"tools/dry_unit.py",p/"dry_unit.py")
    for k in ("logger","display"):
        shutil.copyfile(HOME/"images"/(k+"-blank-HOLD.zip"),p/(k+"-blank-HOLD.zip"))
    shutil.copyfile(HOME/"tools/sequence_test.py",p/"sequence_test.py")
    patch(p/"sequence_test.py",'Path(__file__).resolve().parents[1]/"operator/gap_archive.py"',
          "Path("+repr(str(HOME/"operator/gap_archive.py"))+")")
    patch(p/"inspect_run.py","meta['owner_refs'] in ('U401','C407 U401')","meta['owner_refs']=='U401'")
    patch(p/"test.py","'--owner','C407','U401'","'--owner','U401'")
    patch(p/"test.py","draft['owner_refs']=='C407 U401'","draft['owner_refs']=='U401'")
    patch(p/"test.py","r['factory_qty']=='365'","r['factory_qty']=='366'")
    patch(p/"test.py","'setup','sd'","'setup','sequence','sd'")
    patch(p/"test.py","    trial=Trial(folder,run,cli)", """    if options.only=='sequence':
        from sequence_test import challenge as blank_controls
        blank_controls(folder,run,cli)
        sys.exit(0)
    trial=Trial(folder,run,cli)""")
    patch(p/"routine_test.py","    original=json.loads((unit/'startup').read_bytes())",
          "    from sequence_test import routine_cases\n    routine_cases(unit,changed)\n    original=json.loads((unit/'startup').read_bytes())")
    patch(p/"inspect_run.py", "required='display_runs", "required='blank_currents provision postflash gap_proof display_runs")
    patch(p/"acquisitions.py","('rails','branch_currents')","('rails','blank_currents')")
    patch(p/"acquisitions.py","('station','power_cycle')","('station','power_cycle','provision')")
    patch(p/"acquisitions.py","'scope_power','startup_uart')","'scope_power','startup_uart','postflash','gap_proof','branch_currents')")
    patch(p/"dispositions.py","\ndef routine_digest(meta):",
          "    from sequence import review_history\n    review_history(generations)\n\n\ndef routine_digest(meta):")
    r=p/"routine.py"
    patch(r,"artifacts=steps|{","artifacts=steps|{'blank_currents','provision','postflash',")
    patch(r,"    read('I07',latest)",
          "    from sequence import serial\n    display=serial(folder,record,phase)\n    read('I07',latest)\n    return display")
    patch(r,"    for member in sorted(", """    from sequence import unpack_verified
    display_macs={loads(unpack_verified(paths['provision'].read_bytes()))['targets']['display']['mac']}
    for member in sorted(""")
    patch(r,"        routine_order(member,record,grant,receipts)", """        display=routine_order(member,record,grant,receipts)
        check(display not in display_macs and display not in seen['MAC'] and display_macs.isdisjoint(seen['MAC']),
              'lot display identity reuse')
        startup=loads((member/'startup').read_bytes())['uart']
        commands={startup['commands'][0].strip(),startup['close_command'].strip()}
        check(len(commands)==2 and seen['nonce'].isdisjoint(commands),'functional challenge replay')
        seen['nonce'].update(commands)
        display_macs.add(display)""")
    patch(r,"    # inspect(first)", """    for pkt in loads(paths['startup_uart'].read_bytes()).values():
        seen['boot'].add(pkt['boot_reply'].split()[-1])
        seen['nonce'].update((pkt['commands'][0].strip(),pkt['close_command'].strip()))
    # inspect(first)""")
    # Extend the synthetic test fixtures only. Never derive missing fields when validating evidence.
    # Each synthetic timing perturbation has its own SD prefix. Keep the
    # disposable paired card synchronized, without touching inspector logic.
    patch(p/"fixture99.py", "            if renew:", """            if changes and 'startup_uart' in changes and 'gap_proof' not in changes:
                from dry_unit import paired_cards
                card=self.folder/'gap_proof'
                saved[card]=card.read_bytes()
                packets=self.doc('startup_uart')
                if set(packets)=={'A','B'} and all('prefix_hex' in a.get('bus',{}) and 'mapping' in a for a in packets.values()):
                    paired_cards(self.folder,self.run,packets)
                    self.run['artifacts']['gap_proof']['sha256']=digest(card)
            if renew:""")
    patch(p/"test.py", "    cli(True,'MANUAL REVIEW REQUIRED')\n    profile.write_bytes(before)",
          """    gap_original=(folder/'gap_proof').read_bytes()
    dry_unit.paired_cards(folder,run,loads((folder/'startup_uart').read_bytes()))
    run['artifacts']['gap_proof']['sha256']=digest(folder/'gap_proof')
    cli(True,'MANUAL REVIEW REQUIRED')
    profile.write_bytes(before)
    (folder/'gap_proof').write_bytes(gap_original)
    run['artifacts']['gap_proof']['sha256']=digest(folder/'gap_proof')""",2)
    patch(p/"test.py","        if k=='attempts':refresh(folder,run)","""        if k=='attempts':
            refresh(folder,run)
            dry_unit.paired_cards(folder,run,loads((folder/'startup_uart').read_bytes()))
            run['artifacts']['gap_proof']['sha256']=digest(folder/'gap_proof')""")
    patch(p/"test.py","    refresh(folder,run)\n    from box_test",
          "    refresh(folder,run)\n    import dry_unit\n    dry_unit.representative(folder,run,records,True)\n    from box_test")
    patch(p/"test.py","('reset_and_bulk','scope_power','startup_uart','phase','pressure')",
          "('reset_and_bulk','scope_power','startup_uart','postflash','gap_proof','branch_currents','phase','pressure')")
    patch(p/"routine_test.py","        r['files']={k:digest(unit/k)",
          "        import dry_unit\n        dry_unit.serial(unit,r,station)\n        r['files']={k:digest(unit/k)")
    patch(p/"utc_test.py","        if not failed:\n            next", """        if not failed:
            import dry_unit
            dry_unit.utc_partial(folder,meta,rows,station)
            next""")
    patch(p/"retest_test.py","scope_power reset_and_bulk startup_uart",
          "scope_power reset_and_bulk startup_uart postflash gap_proof branch_currents",3)
    patch(p/"retest_test.py","    refresh(folder,meta)", """    refresh(folder,meta)
    import dry_unit
    dry_unit.representative(folder,meta,rows)
    branch=folder/"branch_currents"
    lines=branch.read_text().splitlines()
    lines[1]=str(-hour)+","+lines[1].split(",",1)[1]
    branch.write_text("\\n".join(lines)+"\\n")
    meta["artifacts"]["branch_currents"]["sha256"]=digest(branch)""")


def finish(p):
    base.finish(p)
    stage_code(p)
    d=p/"run-template.json"
    doc=json.loads(d.read_text())
    doc["inspection"]="E9.17"
    for k in NEW:
        doc["artifacts"][k]=dict(file="",sha256="")
    d.write_text(json.dumps(doc,indent=2)+"\n")
    rows=scope["read"](p/"record.csv")
    edits={}
    for r in rows:
        old=r["acceptance"]
        s=old.replace("E9.14 RFQ","archived RFQ").replace("E9.14 inspection","E9.17 inspection").replace("../../sourcing/README.md","../../../E916/manufacturing/README.md")
        if r["test_id"]=="I04":
            s=s.replace("and first SD enable against CAPTURES.md","without card, BOX or application firmware")
            i=s.index("Capture reset, worker")
            j=s.index("Capture F101",i)
            s=s[:i]+"Record the unpowered zero and blank current upper bounds in blank_currents. "+s[j:]
            s=s.replace("Hold on any evidence of write limiting","Hold on any evidence of limiting")
            s+=" Verify shutdown and receipt I04 before provisioning."
        if r["test_id"]=="I05":
            s=("After I04 bind the S3 MAC, SKU, probe and writable state. For each target require begin, fresh full read, all-FF preflight and one-use claim before write. Record claim_sha256 in the write log. Require logger release before logger_power_removed_utc before display first read. "
               "Hold ROM through complete pre-boot readback of each target and compare all bytes before release. Keep the untouched capture and quarantine snapshot. A failed, missing, short, oversized or nonblank capture locks the pair in station custody across fresh folders. Preserve the first observation and its metadata. "
               "Retain the [provision archive](../../operator/SEQUENCE.md). Record power_removed_utc after display release and before station startup. Then boot the logger for the sweep. "+s)
            s=s.replace("Remove the stimulus and connect the sensor or functional setup while off. ","")
            s=s.replace("Check IMU orientation, storage, passive CAN, screen, phone and navigation startup in their approved configurations. ","")
            s=s.replace("Challenge the fresh boot at each end of the [separate phase](CAPTURES.md#station-shutdown-and-fresh-phase). ","")
            s=s.replace("Record time to first sync and BLE from the original F1 crossing.",
                        "Receipt only after power removal and verified K1/K2 open. Next run A01 or the routine functional phase.")
        if r["test_id"]=="A01":
            s=("After I05 connect required loads and media while off. Trigger before fresh power. Record postflash, off-state zeros before and after, "
               "loaded currents, reset, worker, detect, enable, independent SD traffic, ready, first write, durable telemetry sync and BLE for cold and restored cycles. "
               "Both deadlines are 5 s from each F1 crossing including retries and uncertainty. Attach gap_proof with the raw GR1 captures, trip and calibrated scope bounds. For each reset require a [fresh gap decode](../../operator/SEQUENCE.md#timestamped-recovery) and the independent UTC outage interval. Require every local record, its uncertainty and the UART close inside that boot’s measured powered reset-released span. Keep coverage duration separate. "
               "Scope U153 isolation and R165 decay to 0.30 V within 4.2 ms without rebound. Verify IMU orientation, storage, passive CAN, navigation, pressure, screen and phone. "+s)
        if r["test_id"]=="I07":
            s+=" Reject incomplete postflash evidence, stale challenges or a failed deadline."
        s=s.replace("Owner fit is U401 alone, or C407 and U401 only on approved exception.","Owner fit is U401 alone. C407 requires factory assembly.")
        edits[old]=s
        r["acceptance"]=s
    scope["table"](p/"record.csv",rows)
    for name in ("ITP","ATP","CAPTURES","ROUTINE","README"):
        f=p/(name+".md")
        s=f.read_text()
        for old,new in edits.items():
            s=s.replace(old,new)
        s=s.replace("E9.14 RFQ","archived RFQ").replace("E9.14","E9.17")
        s=s.replace("rails branch_currents","rails blank_currents").replace("`station power_cycle`","`station power_cycle provision`")
        s=s.replace("`reset_and_bulk scope_power startup_uart`","`reset_and_bulk scope_power startup_uart postflash gap_proof branch_currents`")
        s=s.replace("I05 calibration and functional tests","I05 programming and calibration, fresh functional tests")
        s=s.replace("I07, instruments, station, pre, post","I07, blank_currents, provision, postflash, instruments, station, pre, post")
        s=s.replace("E9.13 board only. No physical passes.",
            "frozen E9.13 synthetic regression only. All hardware remains blocked including redesigned E9.17.\n\nFollow the [blank and postflash evidence contract](../../operator/SEQUENCE.md). "
            "I04 is electrical only. Program and read back before first boot at I05. Receipt after station shutdown. "
            "Use a fresh powered cycle for A01 or the routine functional run. Keep A06, installed phase and A07 in that order.")
        s=s.replace("../../sourcing/README.md","../../../E916/manufacturing/README.md#purchase-gates")
        s=s.replace("../../VERIFICATION.md","../../inspection/README.md")
        s=s.replace("E9.17 has no dedicated series footprint","E9.13 has no dedicated series footprint")
        s=s.replace("1. Approve the pressure plan and instrument ranges.","1. For a representative, first complete the fresh A01 cycles and A02 through A06. Start a separate installed boot after A06. Approve the pressure plan and instrument ranges.")
        s=s.replace("Use [routine.py](../../../E9/bench/first-article/routine.py)","Use [the E9.17 adapter](../../tools/bench.py) as python3 -B ../../tools/bench.py routine")
        s=s.replace("successful telemetry sync_us and edge_error_us.","successful telemetry sync_us and edge_error_us. Include ble_us, ble_clock, ble_boot, ble_automatic and synced using the [powered evidence contract](../../operator/SEQUENCE.md).")
        s=s.replace("Nonnegative simultaneous branches.","A01 after I05. Record nonnegative simultaneous loaded branches.")
        s=s.replace("Only an approved exception for the underside supercapacitor permits C407 U401.","The factory must fit C407.")
        s=s.replace(" On an approved exception append "+chr(96)+"--owner C407 U401"+chr(96)+" in place of "+chr(96)+"--owner U401"+chr(96)+".","")
        s=s.replace(" or E913/assembly/fallback/BOM.csv for C407 U401","")
        s=s.replace("I04 is electrical only.","I04 is electrical only. Require both preflight and claim records, untouched dumps and logger shutdown between the two targets.")
        f.write_text(s)


    native_stage.apply(p,scope)


import native_stage
text=native_stage.adapter(text)
scope=dict(forms_home=HOME,finish=finish,__name__="e920_inspection")
exec(compile(text,"E920/inspection-adapter","exec"),scope)
if __name__=="__main__":
    scope["main"](sys.argv[1:])

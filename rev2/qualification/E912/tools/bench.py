"""Stage the sealed inspection tools in private scratch and bind them to B3-E9.12.

Run from the same working directory as the evidence paths. No device I/O in the
regression suite. Only an explicit operator subcommand may write a real traveler.
"""
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from results import HOME,BASE,fitted,read,require,sha,table
from sourcing import population

Q=Path("bench/first-article")
BOARD=Path("cad/GR86_Rev1.kicad_pcb")
PLOTS=Path("checks/plots-HOLD.zip")
TOOLS={"traveler","inspect_run","routine","dispositions","phase","box_capture","sd_start"}
EXTRA={
    "I01":"Require a signed JLCPCB offer for the exact suffixes, losses and both lots. No consignment. Keep both feedback parts and all nine top manual sites at the factory. Reject a C407 exception without evidence of a supply, fit or shipping failure and signed approval.",
    "I02":"Verify the TDK code C3833292 on both sites, the manufacturer and polarity marks against the actual reels, the positive bands of C1404 and C1405 and the negative bands of C131, C136 and C507. Verify WSL1206R0200FEA at R128 and WSL1206R1500FEA at R151 by separate four-wire tests. Require 18 to 23 mΩ at R128 and 142 to 159 mΩ at R151. Do not bridge either link. Inspect filled and capped holes, paste prints and the actual reflow profile. Require approval of the 885 footprint on the actual foil, four printed windows per terminal, pulse life and derating. Require signed TDK flux and cleaning disposition for no slit, supporting pins under the assembly, verified reflow only, strain and depanel records. Confirm all nine factory headers, pin and hole gauges, latch and harness clearance, and four factory soldered USB shell joints. See the interface limits before insertion. D101 uses two anodes on pin 2 and a six-window cathode on pin 1. Confirm the band, centering, paste, heat path, void map and dry handling against the approved SDT15150VP5-13D drawing. D1111 stays S5J.",
    "I03":"Verify each harness cavity against the [interface map](../../checks/interfaces-HOLD.csv) and mating key before connecting. Confirm open spares, both returns, the separate CAN buses, BOX A/B and sense-only ports. Confirm R131 and R136 are separate 33 mΩ returns, L121 is 6 µH, U122 is A grade and both channels use 12.7 kΩ, 1 kΩ, 10 kΩ and 1 kΩ. At R153 confirm WSLP0603R0500FEA and measure 46–54 mΩ. At R155 and R156 check 4.70 and 2.00 kΩ in the correct positions. Verify U154 pin one, Q152 and Q153 N-channel G1 S2 D3 and both 68 nF CT capacitors. Confirm DMG2302UKQ at Q152 and low-leakage DMN2056U at Q153. Reject swapped reels. Attach magnified photographs before power.",
    "I04":"Capture F101 from first connection. Require ≤0.800 A including error. At 12–16 V on F1 use the shared D101 rule at every sample. Qualify the new diode lot through 0.800 A with VF ≤0.700 V and ≤20 mV additional error across temperature. Prove monotonicity and check every edge before and after U202.5 becomes valid. Include gate-only returns and the 12.5 V transition. For a 55 mA GNSS branch with up to 0.93 A total require at least 4.800 V at U403.1 including measurement uncertainty and the return path. Check CT and SNS, U152 PG only on ISO_PG to U154.3, 140–560 ms RUN timeout, R159 to 3V3_ENABLE and U153 PG tied to ground. Do not enable the display or write the card before the corresponding checks.",
    "I05":"Use a fresh paired calibration. Do not transplant coefficients. Confirm the approximately 4.015 V REF monitor output at 5 V, then exercise the full permitted trim span and cold reboot.",
    "A01":"Apply the E9.12 electrical limits and actual load sequence. Check 3V3_SOURCE DC ≥3.28 V and upper bound 3.46 V including ripple and load release. Verify the initial state within 5 mV of the modeled DC ceiling before the high-side release test. Require at least 25 µF effective on each side of R153 and compare loaded and unloaded 3V3_SOURCE at minimum effective capacitance, both sense links, the PG and supervisor handoff, and every write interruption. Check FB ripple ≥12 mV plus at least 1 mV measurement reserve with low probe loading, U121 full load response at TP122, turn-on, both return currents, switch on and off times, fault recovery, capacitor lot corners and surge energy. Capture L121.2, C127.1, the distribution junction and the feedback takeoff concurrently. Measure the TP122 offset from C127.1 separately. Require 4.90–5.10 V at all four, including measurement uncertainty. Require 4.55 V minimum at U151 on 25 µs windows. Record both edge rates and active-bank connection. Qualify the measured step and handoff against the matching tests with uncertainty. Reject bulk transfer under 15 ns or full branch load edges under 10 ns. The separate switched current test includes 2 ns edges. Verify 4.50–5.70 V at the enabled switch input and supervisor. Verify 360–440 kHz and PWM terminal margins at both U151 inputs, U152, U154, R164 and U403 EN. Verify R160.1 mean ≥4.60 V in 25 µs windows during PWM and prove SNS pickup with the switcher off. Confirm every rising and falling SNS threshold, pulse width and PG response under load. Capture actual ringing at the ends of the branches. Check 7.7 µF minimum each at C1401 and C151 under bias and aging. Verify C127 and C128 together across tolerance, voltage, temperature and time. The modeled combined limits are 13.2 and 102.96 µF. Require the bias and aging curves, individual sharing, path loss, loop inductance and RMS heat rise to be bounded. Reject abrupt redistribution and transients beyond the validated envelope. Verify compensation by injection on a protected qualification sample. Measure F101 and F1101 true RMS at worst duty, at most 0.600 and 0.750 A respectively and within the actual hot fuse curves. Demonstrate pulse life, fault clearing and thermal stability. Check stationary 32 V reverse stress on an isolated diode test coupon with leakage ≤1 mA, slope ≤100 µA/K and thermal gain below one. Require a signed vehicle pulse and retention envelope before transient testing.",
    "A02":"Inspect C407 vent clearance, leakage and polarity before use. Record post-reflow installation and shipping disposition. Use a controlled iron below 400 °C for at most 3 s per joint under the approved process. No reflow or dip. Support the case without bending the leads. Check both plated slots, lead spacing, no body force, rear clearance and cured support. Verify 20 U401 pads, NRESET open and clear antenna.",
    "A03":"Retest after temperature soak and storage. Verify charge and leakage at the actual PA1616D pins. Capture the empty-store step, current into C407, 30 minute leakage and repeated key interruptions. Require explicit pulse approval before testing. Qualify startup from empty even while VBACKUP is below 2 V. Include a five-minute charge and actual repeated crank duty. Compare the [cycle cases](../../checks/power/FMR-periodic.csv) to real on and off times. Test multiple successive starts with no assumed return to full charge. Require positive margin on 150 µA continuous and 30 minute limits after uncertainty. Verify no backfeed. Verify hot and cold fix behavior with no retention credit.",
    "A04":"Require 81–99 Ω including uncertainty for L4 and L6 and the launch evidence. Inspect C532.2 and USB shell slot cross-sections. Record skew and eye. Measure both VBUS edges at the connector with every uncertainty included. Require 4.40–4.70 V initially and 4.35–4.75 V through life. Require USB_REF 1.225–1.254 V over the full service range. Verify the logic input goes low within 3 ms after unplug. Document all drift and leakage evidence in the hardware matrix.",
    "A06":"Record 250 kbaud at the far receiver, polarity, idle bias, guard intervals, peer supply, cable and both terminations. Keep acquisition and visible-frame evidence separate.",
    "A07":"Include hot and cold channels, transfer impedance, shared loads, sensor source impedance and the return voltage at the far end. Verify C1409 loop margin ≥45 degrees and ≥6 dB with crossover ≤210 kHz on the actual assembly. Check both pressure and ratio at every paired point. Measure the source under the 13.7 kΩ load and record wire resistance separately. For the reference 15 ft 20 AWG oil loom verify ≤10 Ω additional source resistance, ≤1 µA external leakage and ≤10 mA branch draw with 75 mA shared. Re-analyze deviations before acceptance. Include transducer total error and uncertainty separately.",
    "A09":"Keep the order, physical release and annual production decisions separate. Review every adverse control and disposition with raw evidence."
}

def transform(sentence):
    # Keep the E9.11 clock, retention, logger, display and acquisition procedures.
    pairs=[
        ("with J401 empty.", "with J401 fitted and the antenna port open."),
        ("Confirm J401 is empty.", "Confirm the socket at J401 is fitted. Keep the external antenna disconnected."),
        ("Leave J401 empty.", "J401 is factory populated. Leave the external antenna unplugged."),
        ("E9.11","E9.12"),("B3-E9 ","B3-E9.12 "),
        ("Reject substitutions or more than three owner placements.",
         "Reject substitutions. Owner fit is U401 alone, or C407 and U401 only on approved exception."),
        ("profile 7 and H2 identity","profile 7, the GR86 R2D E9.12 marking and B3-E9.12 inspection identity"),
        ("The 33 Ω simulation is a potential rework only.","The 33 Ω option is limited to an engineering sample pending a new ECO."),
        ("the H2 board hash","the E9.12 board hash"),
        ("Fit missing owner positions.","Fit only the approved owner positions after inspection."),
        ("R122 1.33 kΩ and R123 15.8 kΩ","R122 22 kΩ and R123 261 kΩ"),
        ("Use 0.90 A as a provisional operating ceiling. Treat 1 A as stress.",
         "Limit peak including uncertainty to 0.90 A and hot continuous RMS to 0.75 A or less per the qualified curves. Treat 1 A as stress."),
        ("For F1_lower_V below 12.5 V, D101_upper_V must stay ≤0.75 V before and during gate turn-on until SENSE asserts with the gate already conducting. From that SENSE edge, or on a sample at or above 12.5 V, allow ≤1.15 V.",
         "E9.12 [also enforces](../../tools/bench.py) 0 < D101_upper_V ≤0.720 V at every such sample, including after SENSE and at or above 12.5 V. Independently qualify the lot for VF ≤0.700 V and the measurement for ≤20 mV additional error. Reject either violation even when the sum passes."),
        ("(../../HARDWARE.md)","(../../REVISION.md#harness)"),
        ("(../../station/","(../../../E9/station/"),
        ("(../procurement/RFQ.md)","(../../sourcing/README.md)"),
        ("(../retention/README.md)","(../../../E9/bench/retention/README.md)"),
        ("(../../VERIFICATION.md#first-article-record--all-rows-blocked)","(../../VERIFICATION.md)"),
        ("(../../checks/routing/access.json)","(../../checks/fit.csv)"),
        ("(SD-CAPTURE.md","(../../../E9/bench/first-article/SD-CAPTURE.md"),
        ("(trace/","(../../../E9/bench/first-article/trace/")]
    for old,new in pairs:sentence=sentence.replace(old,new)
    return sentence

def manuals(path):
    for name in ("README.md","ROUTINE.md","CAPTURES.md"):
        src=transform((BASE/Q/name).read_text())
        src=src.replace("The owner list contains U401 and up to two approved exceptions from C407, R122 and R123.",
            "Set owner_refs to U401. Only an approved exception for the underside supercapacitor permits C407 U401. Both feedback resistors must be factory installed.")
        src=src.replace("For U401-only use SHA-256 of the controlled review ZIP as the stencil identifier. For an approved split use the hash of the issued replacement stencil packet.",
            "Use SHA-256 of checks/plots-HOLD.zip for stencil for either split. C407 is manual and has no paste. Use the SHA-256 of assembly/BOM.csv for parts or assembly/fallback/BOM.csv for C407 U401. Preserve both the actual stencil approval and supplier lot records separately.")
        src=src.replace("Use E9 with C407","Use E9.12 with C407").replace("qualify E9.","qualify E9.12.")
        src=src.replace("E9 has no dedicated","E9.12 has no dedicated").replace("Trial **33 Ω at the source** first",
            "For a separate controlled engineering sample only, trial **33 Ω at the source** first")
        src=src.replace("No change to E9 copper or USB geometry is implied.",
            "Run that historical control in E9/bench/first-article. The table is a prior sensitivity study. Remeasure the new board and hold for an ECO on failure.")
        src=src.replace("## Thermal and signal integrity priorities",
            "## Thermal and signal integrity priorities\n\n"
            "The two examples below are the earlier E9 controls. Apply the [E9.12 limits](../../REVISION.md) to the measured unit. "
            "Measure U154 and the actual CT, PG and RUN sequence, 5 V at U403 and both buck returns. "
            "Preserve scope records, the current-probe zero, test conditions and uncertainty for each acceptance row.")
        src=src.replace("[Existing thermal model]","[Baseline thermal example]")
        src=src.replace("Use the exact split from the issued assembly packet.",
            "Use the exact split from the issued assembly packet. On an approved exception append `--owner C407 U401` in place of `--owner U401`.")
        src=src.replace("In the full run, configuration is a JSON object with exactly the keys listed in [routine.py](../../tools/bench.py) under fields.",
            "In the full run, configuration is a JSON object with exactly the keys listed in the [base routine](../../../E9/bench/first-article/routine.py) under fields. The [E9.12 adapter](../../tools/bench.py) enforces this revision's parts and stencil identities.")
        for t in sorted(TOOLS):
            src=src.replace("python3 "+t+".py","python3 ../../tools/bench.py "+t)
        src=src.replace("python3 test.py","python3 ../../tools/bench.py integrated")
        src=src.replace("from E9 with the actual","from the sealed E9 sibling with the actual")
        for k in ("../../checks/","../../firmware-source/","../../display/"):
            src=src.replace("]("+k,"](../../../E9/"+k[6:])
        src=src.replace("](../procurement/README.md)","](../../sourcing/README.md)")
        for t in ("damping.csv","phase.py","input_path.py","dispositions.py"):
            src=src.replace("]("+t+")","](../../../E9/bench/first-article/"+t+")")
        for t in ("routine.py","traveler.py"):
            src=src.replace("]("+t+")","](../../tools/bench.py)")
        pre,body=src.split("\n",1)
        caution=("\n**E9.12 · Physical evidence pending.** Keep the F101 and F1101 hot RMS limits at 0.600 A and 0.750 A or lower per the actual curves. Keep peak limits separate. Use the inspection tools through "
                 "[bench.py](../../tools/bench.py) from this directory. Supply an external records path. "
                 "Examples use illustrative directory names. Preserve the original measurement files outside this repository. "
                 "An accepted data format cannot approve a unit or waive any [hardware limit](../../REVISION.md).\n")
        require("up to two approved exceptions" not in src and "replacement stencil packet" not in src,name)
        (path/name).write_text(pre+"\n"+caution+body)


def forms(path):
    parts,_=fitted()
    require({r:parts[r]["MPN"] for r in ("R122","R123","C407","C1404","C1405")}==
        dict(R122="TNPW080522K0BEEA",R123="TNPW0603261KBEEA",C407="FMR0H104ZF",C1404="TCJB476M010R0070",C1405="TCJB476M010R0070"),
        "new hardware needs a reviewed traveler")
    require(len(read(BASE/Q/"record.csv"))==16,"ITP and ATP control")
    for kind in ("ITP","ATP"):
        lines=[]
        for row in (BASE/Q/(kind+".md")).read_text().splitlines():
            row=transform(row)
            if row.startswith("| ") and row[2:5] in EXTRA:
                require(row.endswith("|"),row)
                row=row[:-1].rstrip()+" "+EXTRA[row[2:5]]+" |"
            lines.append(row)
        (path/(kind+".md")).write_text("\n".join(lines)+"\n")
    rows=read(BASE/Q/"record.csv")
    for r in rows:
        r["step"]=transform(r["step"])
        r["acceptance"]=transform(r["acceptance"])
        if r["test_id"] in EXTRA:r["acceptance"]=r["acceptance"].rstrip()+" "+EXTRA[r["test_id"]]
        require(r["result"]=="BLOCKED" and not r["measured"] and not r["sign_date"],r["test_id"])
    table(path/"record.csv",rows)
    template=json.loads((BASE/Q/"run-template.json").read_text())
    require(template["inspection"]=="E9.11" and template["board_sha"]==sha(BASE/BOARD),"prior template")
    template.update(inspection="E9.12",board_sha=sha(HOME/BOARD),logger_board="B3-E9.12")
    (path/"run-template.json").write_text(json.dumps(template,indent=2)+"\n")

def patch(path,old,new):
    src=path.read_text()
    require(src.count(old)==1,(path.name,old))
    path.write_text(src.replace(old,new))

def stage(root):
    # Preserve all signed controls. Let the original scripts write disposable
    # fixture examples only inside the temporary copy, never into the control.
    require(not any(f.is_symlink() for f in BASE.rglob("*")),"unexpected control link")
    shutil.copytree(BASE,root,ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
    p=root/Q
    for sub in (BOARD,PLOTS):shutil.copyfile(HOME/sub,root/sub)
    shutil.rmtree(root/"assembly")
    shutil.copytree(HOME/"assembly",root/"assembly")
    for f in ("inspect_run.py","routine.py","traveler.py","routine_test.py","review_test.py","test.py"):
        code=p/f
        s=code.read_text()
        require("E9.11" in s,f)
        code.write_text(s.replace("E9.11","E9.12").replace("'B3-E9'","'B3-E9.12'"))
    v=p/"inspect_run.py"
    # The E9.11 driver still runs its original rule on the sealed control.
    # Enforce the stricter E9.12 drop at every relevant F1 sample as well.
    patch(v,"check(d101_ok(f1,drop,prev is not None",
            "check(drop <= D('0.720') and d101_ok(f1,drop,prev is not None")
    # Challenge the historical ramp profiles without changing the E9 copies.
    # A 0.75 or 1.15 V synthetic ramp that passed there now fails. Exercise
    # the same timing landmarks with a new independently specified 0.72 V ramp.
    startup=p/"startup_test.py"
    patch(startup,"    trial(ramp)","""    trial(ramp,drop)
    def boundary(rows):
        return [dict(r,D101_upper_V='0.720') for r in rows]
    trial(boundary(ramp))
    for t in (-39000,-3000,-2000,-1000,0,1000):
        trial(boundary(ramp),drop,t,D101_upper_V='0.720001')
    trial(boundary(ramp),drop,0,D101_upper_V='0')""")
    patch(startup,"trial(ramp,at=0","trial(boundary(ramp),at=0")
    patch(startup,"trial(ramp,'local input floor',0","trial(boundary(ramp),'local input floor',0")
    patch(startup,"    trial(step)","""    trial(step,drop)
    trial(boundary(step))
    trial(boundary(step),drop,-47000,D101_upper_V='0.720001')""")
    patch(startup,"    trial(trace('14','1000','0.75','sense'))",
          """    trial(trace('14','1000','0.75','sense'),drop)
    trial(boundary(trace('14','1000','0.75','sense')))
    trial(boundary(trace('14','1000','1.15','sense')),drop,0,D101_upper_V='0.720001')""")
    patch(startup,"PASS D101 CLI,","PASS D101 E9.12 CLI at 0.720 V and rejects 0.720001 V,")
    patch(v,"""    check(refs==sorted(set(refs)) and 'U401' in refs and len(refs)<=3 and
          set(refs)<={'U401','R122','R123','C407'},'invalid owner split')""",
         """    check(meta['owner_refs'] in ('U401','C407 U401'),'invalid owner split')""")
    patch(v,"'PROHIBITED - feedback incomplete' if set(refs)&{'R122','R123'} else 'requires approved procedure'",
            "'PROHIBITED until R122 and R123 are verified and the procedure is approved'")
    patch(v,"    # Retain an unpowered failure even when a MAC cannot yet be read.",
        """    # Bind stopped and unpowered units too, including all ancestors.
    check(meta['logger_board']=='B3-E9.12' and meta['backup_part']=='FMR0H104ZF' and
          meta['board_sha']==digest(root/'cad/GR86_Rev1.kicad_pcb'),'partial board identity')
    check(meta['logger_sha']==digest(root/'checks/images/cca_telemetry.ino.bin') and
          meta['display_sha']==digest(root/'checks/images/dash.ino.bin'),'partial image identity')""")
    patch(p/"routine.py","""    check(config['stencil']==digest(root/'checks/plots-HOLD.zip') if config['owner_refs']=='U401' else
          re.fullmatch('[0-9a-f]{64}',config['stencil']),'stencil identity')""",
        """    check(config['stencil']==digest(root/'checks/plots-HOLD.zip'),'stencil identity')
    folder=root/'assembly'/('fallback' if config['owner_refs']=='C407 U401' else '')
    check(config['parts']==digest(folder/'BOM.csv'),'BOM identity')""")
    patch(p/"test.py","cfg.update(stencil=","cfg.update(parts=digest(root/'assembly/BOM.csv'),stencil=")
    patch(p/"test.py","'--owner','R122','U401'","'--owner','C407','U401'")
    patch(p/"test.py","draft['owner_refs']=='R122 U401'","draft['owner_refs']=='C407 U401'")
    # Legacy quote smoke exercises the same counts and parts. It is never
    # offered for operator use. The return gate is tools/receipts.py.
    quote=root/"bench/procurement/quote.py"
    patch(quote,"allowed={'R122','R123','C407'}","allowed={'C407'}")
    patch(quote,"choose at most two distinct exceptions from C407 R122 R123","only C407 may be an exception")
    data=population(False)
    table(root/"assembly/sourcing.csv",[dict(refs=r["refs"],manufacturer=r["maker"],MPN=r["mpn"],
          code=r["code"],net25=r["fitted25"],net50=r["fitted50"],route=r["check_first"]) for r in data])
    # The last four controls check an archival TE listing. The part is absent
    # from the E9.12 design. Verify the original facts against their own ledger
    # after the population exercises, without presenting them as current.
    patch(p/"test.py","leads=quote.read(quote.here/'leads.csv')",
          f"quote.board=type(quote.board)({str(BASE)!r})\nleads=quote.read(quote.here/'leads.csv')")
    forms(p)
    manuals(p)
    return p

PROBES="""
import json,datetime
from inspect_run import population,root,digest
from routine import configuration, fields
from pathlib import Path
def bad(f,*args):
    try:f(*args)
    except ValueError:return
    raise AssertionError(args)
doc=json.loads(Path(__file__).with_name('run-template.json').read_text())
for text in ('U401 R122','R122 U401','R123 U401','R122 R123 U401','C407','C407 R122 U401','U401 U401',
             'U401 C407',' U401','C407  U401','C407\\tU401','u401','U401 ','','U402'):
    bad(population,dict(doc,owner_refs=text))
for owners,d,count in (('U401','','366'),('C407 U401','fallback','365')):
    x=dict(doc,owner_refs=owners,utc_date='2026-12-18',lot='TEST',media='TEST',harness='TEST')
    assert population(x)['factory_qty']==count
    cfg={k:x.get(k,'TEST') for k in fields}
    bound=digest(root/'assembly'/d/'BOM.csv')
    cfg.update(calibration_due='2027-02-01',stencil=digest(root/'checks/plots-HOLD.zip'),parts=bound)
    configuration(x,cfg)
    bad(configuration,x,dict(cfg,stencil='0'*64))
    bad(configuration,x,dict(cfg,parts=digest(root/'assembly'/('' if d else 'fallback')/'BOM.csv')))
    bad(configuration,x,dict(cfg,inspection='E9.11'))
    bad(configuration,x,dict(cfg,board_sha='0'*64))
print('PASS two exact E9.12 populations and 23 refused identity, owner, part and stencil cases')
"""

def check_entry():
    # Exercise the actual wrapper command from its documented directory.
    # Nonexistent paths under private scratch prevent writes to any unit.
    with tempfile.TemporaryDirectory(prefix="traveler-cli-") as temp:
        for i,options in enumerate(([],["U401"],["C407","U401"],["U401","C407"],
                ["R122","U401"],["C407","R123","U401"],["C407"],["U401","U401"],
                ["U401","C407","C407"],["u401"],["U401 "],["U401","X1"])):
            key=f"T{i}"
            folder=Path(temp)/key
            args=[sys.executable,"-B","../../tools/bench.py","traveler",folder,
                  "--start","TEST","SERIAL",key]
            if options:args+=["--owner",*options]
            result=subprocess.run(args,cwd=HOME/Q,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
            if i>=4:
                require(result.returncode and "invalid owner split" in result.stdout and not folder.exists(),
                        ("invalid traveler created",options,result.stdout[-160:]))
                continue
            require(result.returncode==0 and "BLOCKED" in result.stdout,result.stdout[-160:])
            meta=json.loads((folder/"draft.json").read_text())
            rows=read(folder/"record.csv")
            owner="U401" if i<2 else "C407 U401"
            require(len(rows)==16 and meta["inspection"]=="E9.12" and meta["owner_refs"]==owner
                    and meta["logger_board"]=="B3-E9.12" and meta["board_sha"]==sha(HOME/BOARD)
                    and all(t["result"]==("PENDING" if t["test_id"]=="A09" else "BLOCKED") and
                        t["factory_qty"]==str(367-len(owner.split())) and t["owner_refs"]==owner and
                        t["board_sha"]==meta["board_sha"] and not t["measured"] for t in rows),
                    ("incorrect traveler",options))
    print("PASS external traveler entry, 4 drafts and 8 invalid owner groups")


def main(args):
    require(not sys.flags.optimize,"disable -O")
    # Do not allow a change of inspection identity by changing the working directory.
    with tempfile.TemporaryDirectory(prefix="b3-912-") as scratch:
        p=stage(Path(scratch)/"E912")
        env=dict(os.environ,PYTHONPATH=str(BASE.parent),PYTHONDONTWRITEBYTECODE="1",PYTHONUNBUFFERED="1")
        if args==["--write"]:
            (HOME/Q).mkdir(parents=True,exist_ok=True)
            for f in ("ITP.md","ATP.md","record.csv","run-template.json","README.md","ROUTINE.md","CAPTURES.md"):
                shutil.copyfile(p/f,HOME/Q/f)
            return
        for f in ("ITP.md","ATP.md","record.csv","run-template.json","README.md","ROUTINE.md","CAPTURES.md"):
            require((p/f).read_bytes()==(HOME/Q/f).read_bytes(),f)
        if len(args)==1 and args[0] in ("setup","integrated","challenge"):
            check_entry()
            (p/"id_checks.py").write_text(PROBES)
            for entry in (["id_checks.py"],["test.py",*{"setup":["--only","setup"],
                            "integrated":[],"challenge":["--challenge-911"]}[args[0]]]):
                subprocess.run([sys.executable,*entry],cwd=p,env=env,check=True)
        else:
            require(args and args[0] in TOOLS,sorted(TOOLS))
            raise SystemExit(subprocess.run([sys.executable,p/(args[0]+".py"),*args[1:]],env=env).returncode)

if __name__=="__main__":
    main(sys.argv[1:])

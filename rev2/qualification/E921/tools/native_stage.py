"""Build the E9.21 overlay in private scratch only. Frozen E9–E9.19 inputs stay immutable."""
import csv
import io
import json
from pathlib import Path
import shutil
import sys

HOME=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HOME/"operator"))
import product
import rails
import fit_limits
import clock_stage

FIELDS=product.run_fields()
N=FIELDS["factory_qty"]


def change(s,a,b,n=1):
    if s.count(a)!=n:
        raise ValueError((s.count(a),n,a))
    return s.replace(a,b)


def section(s,a,b,text):
    start=s.index(a)
    end=s.index(b,start)
    return s[:start]+text+s[end:]


def update(text):
    return (text.replace("E9.17","E9.21").replace("B3-E9.13","B3-E9.21")
            .replace("FMR0H104ZF","PHV-5R4V474-R").replace("reset_and_bulk","reset_and_rail")
            .replace("c206_case_upper_C","u151_case_upper_C").replace("c206_settle_ms","rail_settle_ms")
            .replace("sd_during_bulk_ramp","sd_before_rail_ready")
            .replace("root/'checks/plots-HOLD.zip'","root/'checks/stencil-input-HOLD.json'"))


def adapter(text):
    # Only change the actual CLI guard and probes. The sealed E9.14 adapter
    # still needs its original transformation strings while staging in scratch.
    start=text.index('PROBES="""')
    checks=update(text[start:])
    checks=change(checks,"('U401','','366')",f"('U401','','{N}')")
    checks=change(checks,"'E9.15','E9.16')","'E9.15','E9.16','E9.17','E9.18','E9.19','E9.20')")
    checks=change(checks,"==sha(HOME/BOARD)","=="+repr(FIELDS["board_sha"]))
    checks=change(checks,"str(367-len(owner.split()))",repr(N))
    checks=change(checks,"PASS U401-only E9.13 control population and 25 refused identity, owner, part and stencil cases",
                  f"PASS U401-only E9.21 native population {N} factory and 29 refused identity, owner, part and stencil cases")
    checks=change(checks,"    assert population(x)['factory_qty']==count",'''    assert population(x)['factory_qty']==count
    for key,val in DATACHANGES:
        bad(population,dict(x,**{key:val}))
    print("PASS refused historical 365, 366, 367, 376 and provisional 388, 389, 390, 396, 397, 398, 399, 400, 401, 404, 405, 408, 409, 410, 411, 412, 413, 416, 417, 418, 419, 433, 434, 435, 438, 439, 440, 443, 444, 445, 446, 448, 449 and 451 controls and all",len(DATACHANGES),"stale native bindings")''')
    old=json.loads((HOME.with_name("E917")/"bench/first-article/run-template.json").read_bytes())
    stale=[("board_sha",old["board_sha"]),("board_sha",product.pin(HOME.with_name("E917")/"cad/GR86_Rev1.kicad_pcb")),
           ("factory_qty","365"),("factory_qty","366"),("factory_qty","367"),("factory_qty","388"),("factory_qty","389"),("factory_qty","390"),("factory_qty","396"),("factory_qty","397"),("factory_qty","398"),("factory_qty","399"),("factory_qty","400"),("factory_qty","405"),("factory_qty","404"),("factory_qty","408"),("factory_qty","409"),("factory_qty","410"),("factory_qty","411"),("factory_qty","412"),("factory_qty","413"),("factory_qty","416"),("factory_qty","418"),("factory_qty","417"),("factory_qty","419"),("factory_qty","433"),("factory_qty","435"),("factory_qty","434"),("factory_qty","438"),("factory_qty","440"),("factory_qty","439"),("factory_qty","443"),("factory_qty","444"),("factory_qty","445"),("factory_qty","446"),("factory_qty","448"),("factory_qty","449"),("factory_qty","451"),("factory_qty","401"),("factory_qty","376"),("backup_part",old["backup_part"]),
           ("logger_board","B3-E9.17"),("logger_board",old["logger_board"]),("inspection","E9.17"),
           ("parts",product.pin(HOME.with_name("E913")/"assembly/BOM.csv")),
           ("stencil",product.pin(HOME.with_name("E913")/"checks/plots-HOLD.zip")),
           ("parts","0"*64),("design_sha256","0"*64),("reference_sha","0"*64),
           ("logger_sha",FIELDS["display_sha"]),("display_sha",FIELDS["logger_sha"])]
    for revision in ("E918","E919"):
        prior=json.loads((HOME.with_name(revision)/"bench/first-article/run-template.json").read_bytes())
        for key in ("inspection","logger_board","logger_sha","board_sha","parts","stencil","design_sha256","reference_sha"):
            product.require(FIELDS[key]!=prior[key],"unchanged "+key)
            stale.append((key,prior[key]))
    previous=json.loads((HOME.with_name("E920")/"bench/first-article/run-template.json").read_bytes())
    for key in ("inspection","logger_board","logger_sha","display_sha","board_sha","parts","stencil","design_sha256"):
        product.require(FIELDS[key]!=previous[key],"stale E920 "+key)
        stale.append((key,previous[key]))
    checks=change(checks,'from routine import configuration, fields',
                  'from routine import configuration, fields\nDATACHANGES='+repr(stale))
    checks=change(checks,"            require(args and args[0] in TOOLS,sorted(TOOLS))",'''            if args and args[0]=="calibrate":
                raise SystemExit(subprocess.run([sys.executable,p.parents[1]/"station/calibrate.py",*args[1:]],env=env).returncode)
            require(args and args[0] in TOOLS,sorted(TOOLS|{"calibrate"}))''')
    return text[:start]+checks


def bind_population(p,table):
    root=p.parents[1]
    # The staging root has just been copied into TemporaryDirectory by the
    # pinned adapter. Replace the complete firmware and synthetic fixtures there.
    product.require(not root.resolve().is_relative_to(HOME.parents[2]),"external scratch required")
    station=root/"station/calibrate.py"
    station.write_text(fit_limits.station_text(station.read_text()))
    product.require(product.pin(station)==product.load()["calibration"]["staged_sha"],"unbound station")
    shutil.rmtree(root/"firmware-source")
    shutil.copytree(product.TREE,root/"firmware-source",ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
    # The historical overlay tested a wired-only BOX. Stage the actual
    # three-mode app and the headers compiled into it, including C++ mocks.
    images=root/"checks/images"
    previous=product.pin(images/"dash.ino.bin")
    product.require(previous==product.pin(HOME.with_name("E920")/"images/dash.ino.bin")
                    and previous!=FIELDS["display_sha"],"wrong display control")
    for old in ("dash.ino.bin","dash.ino.partitions.bin"):
        (images/old).unlink()
    for name in product.IMAGE_IDS.values():
        for segment in (name,name[:-4]+".partitions.bin"):
            shutil.copyfile(product.FW/segment,images/segment)
    sources=json.loads((product.FW/"display-source-HOLD.json").read_bytes())
    for rel,expected in sources.items():
        dest=root/rel
        product.require(dest.resolve().is_relative_to(root.resolve()) and
                        product.pin(HOME/rel)==expected,"BOX source drift")
        dest.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(HOME/rel,dest)
    app=product.FW/product.IMAGE_IDS["display"]
    # GR86RX10 is a separate, instrumented version of the six-channel
    # PHONE receiver. It cannot substitute for the issued three-mode BOX.
    observer=HOME/'characterize'
    profile=observer/'profile.json'
    token='092428d0bc24a6314d6957971731d897ee8a3b590703bc50ecec2b646efeca7f'
    product.require(product.pin(profile)==token,'observer profile')
    cfg=json.loads(profile.read_bytes())
    name='GR86RX10-bench-only.bin'
    binary=observer/name
    product.require(cfg['role']=='characterization only' and
                    cfg['sources']['dash.h']==product.pin(HOME/'display/dash/dash.h') and
                    cfg['application_sha256']==product.pin(binary)!=FIELDS['display_sha'] and
                    cfg['elf_sha256']==binary.read_bytes()[176:208].hex() and
                    cfg['partition_sha256']==product.pin(images/'dash_link.ino.partitions.bin'),
                    'observer receiver or descriptor drift')
    for path in (profile,binary):
        shutil.copyfile(path,p/'trace'/path.name)
    reader=p/'box_trace.py'
    marker="PROFILE=loads((BENCH/'profile.json').read_bytes())"
    reader.write_text(change(reader.read_text(),marker,
        "check(digest(BENCH/'profile.json')=="+repr(token)+",'E9.21 observer identity')\n"+marker))
    issued=product.load()["images"]["display"]
    record=dict(role="issued",sources=sources,files={
        "bin":product.pin(app),"elf":app.read_bytes()[176:208].hex(),
        "bootloader.bin":issued["bootloader_sha"],"partitions.bin":issued["partition_sha"],
        "merged.bin":issued["readback_sha"]})
    (root/"checks/240/issued.json").write_bytes(product.serial(record))
    for path in p.glob("*.py"):
        old=path.read_text()
        if "dash.ino.bin" in old:
            path.write_text(old.replace("dash.ino.bin",product.IMAGE_IDS["display"]))
    shutil.copyfile(product.FW/"worker.csv",root/"checks/82e/worker.csv")
    product.require((product.FW/"worker.csv").read_text().splitlines()[1:]==[clock_stage.HEALTHY],"stale worker clock")
    for rel in ("019/host-station","019/routine-example","019/examples","82e/host-station",
                "240/examples","240/routine-example"):
        path=root/("checks/"+rel+".json")
        content=path.read_text()
        product.require(product.LEGACY_APP in content,"missing synthetic calibration fixture")
        path.write_text(content.replace(product.LEGACY_APP,FIELDS["logger_sha"])
                        .replace(previous,FIELDS["display_sha"]))
    shutil.copyfile(product.BOARD,root/"cad/GR86_Rev1.kicad_pcb")
    shutil.copyfile(product.BOM,root/"assembly/BOM.csv")
    shutil.copyfile(product.STENCIL,root/"checks/stencil-input-HOLD.json")
    (root/"checks/plots-HOLD.zip").unlink()
    (p.parent/"inspection").mkdir(exist_ok=True)
    shutil.copyfile(product.BIND,p.parent/"inspection/binding-HOLD.json")
    shutil.copyfile(HOME/"operator/rails.py",p/"rails.py")
    shutil.copyfile(HOME/"operator/fuse_sweep.py",p/"fuse_sweep.py")
    shutil.copyfile(HOME/"operator/sensor.py",p/"sensor.py")
    shutil.copyfile(HOME/"operator/oil_capture.py",p/"oil_capture.py")
    shutil.copyfile(HOME/"inspection/oil_mock.py",p/"oil_mock.py")
    shutil.copyfile(HOME/"operator/sd_link.py",p/"sd_link.py")
    shutil.copyfile(HOME/"operator/veto.py",p/"veto.py")
    protection=HOME/"operator/interlock.py"
    (p/"interlock.py").write_text(change(protection.read_text(),
        'Path(__file__).resolve().parents[4]',"Path("+repr(str(HOME.parents[2]))+")"))
    shutil.copyfile(HOME/"operator/clock_capture.py",p/"clock_capture.py")
    parts=json.loads(product.PARTS.read_bytes())
    rows=[]
    for ref,item in sorted(parts.items()):
        op=item.get("Assembly")
        if not item["dnp"] and op in ("FACTORY_SMT","FACTORY_THT","OWNER"):
            rows.append(dict(refs=ref,manufacturer=item["Manufacturer"],MPN=item["MPN"],
                             code=item.get("LCSC",""),net25=25,net50=50,route="HOLD"))
    product.require(len(rows)==int(N)+1,"synthetic quote population")
    table(root/"assembly/sourcing.csv",rows)
    quote=p.parent/"procurement/quote.py"
    quote.write_text(change(quote.read_text(),"allowed={'C407'}","allowed=set()")
                     .replace("only C407 may be an exception","factory C407 mandatory"))


def inspector(s):
    s=change(s,"def population(meta):",f"CANDIDATE={FIELDS!r}\n\ndef population(meta):")
    s=change(s,"    return dict(owner_refs=meta['owner_refs'],factory_qty=str(367-len(refs)),",
      """    for key,val in CANDIDATE.items():
        check(meta.get(key)==val,'stale native '+key)
    return dict(owner_refs=meta['owner_refs'],factory_qty=CANDIDATE['factory_qty'],
        design_sha256=CANDIDATE['design_sha256'],parts=CANDIDATE['parts'],reference_sha=CANDIDATE['reference_sha'],
        stencil=CANDIDATE['stencil'],""")
    s=change(s,"def limits(m):","import rails\n\ndef limits(m):")
    s=change(s,"('bulk_at_write_mA',.001,5),","")
    s=section(s,"                    ('bleed_upper_mA',","                    ('sense_run_margin_mV',","")
    s=section(s,"    check(sum(D(m[key])","    a,b,c=[D(m[k])","""    check(rails.ready([D(m[k]) for k in rails.BOUNDS]),'logic rail limits')
    check(0<D(m['rail_error_mV'])<=5,'unresolved rail error')
    check(not {'bleed_upper_mA','leak_upper_mA','charge_upper_mA','branch_error_mA','bulk_at_write_mA',
               'c206_settle_ms','c206_case_upper_C','sd_during_bulk_ramp'}.intersection(m),'obsolete reservoir bounds')
""")
    s=s.replace("C206 still charging at reset release","logic rail not ready at reset release")
    s=s.replace("bulk capture gap","rail capture gap").replace("late bulk settling","late rail settling")
    s=change(s,"    maxima=[]","    maxima=[]\n    switch_peaks=[]")
    s=change(s,"        same(k,max(values)/(1000 if k.endswith('_A') else 1))",
             """        peak=max(values)
        if k in ('sd_peak_mA','u121_total_peak_A'):
            i=int(k=='u121_total_peak_A')
            peak=max(peak,max(v[i] for v in switch_peaks))
        same(k,peak/(1000 if k.endswith('_A') else 1))""")
    s=section(s,"            b,l,c,u,total=","            prev,last=r,t","""            check(r['sd_io_backfeed']=='0','SD I/O backfeed')
            if edge.get('sd')==t:
                check(0<=D(r['sd_pre_enable_upper_V'])<=D('.30'),'SD discharge before enable')
                media=D(r['switch_media_upper_mA'])
                total=D(r['switch_total_upper_mA'])
                check(0<media<=180,'socket media peak')
                check(0<total<=930,'inclusive switch peak')
                switch_peaks.append((media,total))
            values=rails.envelope(r)
            check(values[1]<=D('3.46'),'source rail overshoot')
            if 'sense' in edge:
                if not rails.ready(values):
                    check(stable is None or t-stable<dwell,'lost rail readiness')
                    stable=None
                else:
                    if stable is None:stable=t
                    maxima.append(values)
                if 'reset_n' in edge or 'sd' in edge or 'io_seen' in edge:
                    check(stable is not None and t-stable>=dwell+2*tick,'missing guarded rail dwell')
""")
    s=section(s,"    check(maxima,'missing settled capture')","    amps=[]","    rails.reconcile(m,maxima)\n")
    s=s.replace("'c206_C','tj_C'","'u151_C','tj_C'").replace("'c206_u','tj_u'","'u151_u','tj_u'")
    s=section(s,"        bulk,charge=D(","        peaks.append(","        rails.operating(r)\n")
    s=change(s,"    limits(meta['measured_bounds'])","""    limits(meta['measured_bounds'])
    with paths['power_cuts'].open() as cuts:
        rails.discharge(records(cuts),meta['measured_bounds'])
    from sensor import drops
    with paths['power_cuts'].open() as cuts:
        drops(records(cuts))
    import interlock
    with paths['power_cuts'].open() as cuts:
        interlock.verify(meta,folder,records(cuts))""")
    s=change(s,"check(worst>=2,f'below 2 V","check(worst>=D('2.05'),f'below 2.05 V")
    s=change(s,'bmax<=D("4.3")-err','bmax<=D("4.25")-err')
    s=change(s,"    charge,duration=(2,10) if mode=='first' else (300,1800)",
             "    check(mode in ('first','retained'),'unknown GNSS mode')\n    state={}\n"
             "    charge,duration=(2,10) if mode=='first' else (300,1800+rails.OFF)")
    s=change(s,"        if count==0:", "        rails.reserve(r,mode,a,b,err,state)\n        if count==0:")
    return s


BOUNDS=dict(source_dc_min_V=3.30,source_peak_max_V=3.433,u202_lower_V=3.209,
            return_upper_mV=3,ripple_upper_mV=24,rail_error_mV=1)
SAFE="3.301,3.432,3.210,2,23,1"
LOW="3.251,3.432,3.110,2,23,1"
DROP="3.301,3.432,3.115,2,23,1"
BUS="v5P_lower_V,v5P_upper_V,v5A_lower_V,v5A_upper_V,v5S_lower_V,v5S_upper_V,v5T_lower_V,v5T_upper_V,en_over_vin_upper_V,en_lower_V,vin_upper_V"


def fixture(s):
    s=change(s,"template['artifacts']['record.csv']['file']='record.csv'",
             "template.update(CANDIDATE)\ntemplate['artifacts']['record.csv']['file']='record.csv'")
    s=s.replace("367*n+len(quote.services)",str(int(N)+1)+"*n+len(quote.services)")
    s=s.replace("['U401'],['U152']","['U401'],['C407'],['U152']")
    s=s.replace("',U401,366,'",f"',U401,{N},'").replace("r['factory_qty']=='366'",f"r['factory_qty']=='{N}'")
    s=s.replace("('factory_qty','365')","('factory_qty','376')")
    s=section(s,"def artificial(mode):","for mode in ('first','retained'):", """def artificial(mode):
    yield from dry_unit.charge_trace(mode)

""")
    s=s.replace("retention(rows,mode,.01)==2.14","retention(rows,mode,.01)==(.078 if mode=='first' else 2.14)")
    s=section(s,"assert retention(a[:-1]","print('PASS exact limits", """rails.floor(D('2.06'),D('.01'))
reject(lambda:rails.floor(D('2.0599999'),D('.01')))
""")
    s=s.replace("30-minute floor enforced","guarded 2.05 V 30-minute floor enforced")
    s=section(s,"bulk_at_write_mA=3.75,","       dwell_ms=20,",",".join(k+"="+str(v) for k,v in BOUNDS.items())+",\n")
    s=change(s,"dict(bulk_at_write_mA=3.44),dict(charge_upper_mA=.501)","dict(source_dc_min_V=3.279999),dict(u202_lower_V=3.11605)")
    s=s.replace("bleed_mA,leak_mA,residual_mA,error_mA,total_mA",",".join(rails.FIELDS))
    s=change(s,"U121_lower_V,ignition,gate,io_seen'","U121_lower_V,ignition,gate,io_seen,sd_pre_enable_upper_V,sd_io_backfeed,switch_media_upper_mA,switch_total_upper_mA'")
    s=change(s,"{int(i>=-1)},{int(i>=start+ready)}'","{int(i>=-1)},{int(i>=start+ready)},.11,0,174,919'")
    s=s.replace("3.3,.15,10,.1,13.45",LOW).replace("3.3,.15,.2,.1,3.65",SAFE).replace("3.3,.15,8,.1,11.45",DROP)
    s=s.replace("'),\u0027missing edge')","'),'missing guarded rail dwell')")
    s=s.replace("residual charge and SD uncertainty","U202 traffic margin and SD uncertainty")
    s=s.replace("post-write recharge","post-write loss of rail readiness")
    s=s.replace("c206_C,c206_u,tj_C,tj_u,bulk_upper_mA","u151_C,u151_u,tj_C,tj_u,u202_lower_V")
    s=s.replace("clipped,charge_upper_mA,sd_enabled","clipped,return_upper_mV,"+BUS+",sd_enabled")
    s=s.replace("{4 if j else 80},3.29,3.43","3.20,3.29,3.43")
    s=s.replace("{.2 if j else 76},{int(j>0)}","3,4.98,5.02,4.97,5.03,4.96,5.04,4.95,5.05,-1.2,2.1,16,{int(j>0)}")
    s=change(s,"('116,3,4','116,3,6','write overlap')","('116,3,3.20','116,3,3.110','U202 traffic margin')")
    s=s.replace("charge_upper_mA='.500001'","u202_lower_V='3.11605'")
    s=s.replace("'renewed charging'","'lost rail readiness'")
    s=change(s,"u202_lower_V='3.11605'),'lost rail readiness'","u202_lower_V='3.11605'),'U202 traffic margin'")
    s=change(s,"            assert (evidence.parent/'f45'/('synthetic-'+key+'.csv')).read_bytes()==path.read_bytes()",'''            # Assert every preserved column against the sealed event timeline.
            old=evidence.parent/'f45'/('synthetic-'+key+'.csv')
            if key=='sd_activity':assert old.read_bytes()==path.read_bytes()
            else:
                with old.open() as original,path.open() as candidate:
                    for x,y in zip(csv.DictReader(original),csv.DictReader(candidate),strict=True):
                        assert x.keys()-y.keys()=={'c206_C','c206_u','bulk_upper_mA','charge_upper_mA'}
                        assert all(x[k]==y[k] for k in x.keys()&y.keys())
        elif key=='power_cuts':
            path.write_text(dry_unit.cuts(run,receipt(run,"A08")["acquisition_id"]))''')
    return s


def apply(p,scope):
    bind_population(p,scope["table"])
    old=p.parents[1]/"tools/challenge98.py"
    old.write_text(change(update(old.read_text()),",bulk_upper_mA='4'",""))
    for f in p.glob("*.py"):
        s=update(f.read_text())
        if f.name=="inspect_run.py":
            s=inspector(s)
        elif f.name=="test.py":
            s=fixture(s)
        elif f.name=="sequence_test.py":
            s=change(s,'    table("power_cuts","late SD discharge"', '''    table("power_cuts","U1402 late shutdown",lambda r:r["phase"]=="sync" and r["t_us"]=="0",en_lo_ns="20061")
    table("power_cuts","U1402 late shutdown",lambda r:r["phase"]=="sync" and r["t_us"]=="0",en_lo_ns="20031",run_lost_ns="160")
    table("power_cuts","U1402 late shutdown",lambda r:r["phase"]=="sync" and r["t_us"]=="0",en_lo_ns="19961")
    table("power_cuts","U1402 MR30 shutdown",lambda r:r["phase"]=="sync" and r["t_us"]=="0",en_lo_ns="4481")
    for key,value,why in (("fast_err_ns","0","shutdown reference"),
                           ("run_high_loss_ns","39","RUN origin or residual"),
                           ("disable_from_run_ns","301","RUN signed stop"),
                           ("ph_from_run_ns","1049","RUN signed stop"),
                           ("run_od_ns","39","RUN timing"),
                           ("run_load_na","789001","RUN source loading"),
                           ("run_load_na","0","RUN source loading"),
                           ("run_load_err_na","0","RUN source loading"),
                           ("run_powered_ns","49921","RUN timing"),
                           ("run_err_ff","0","RUN capacitance"),
                           ("run_pad_ff","19501","RUN capacitance"),
                           ("run_wire_ff","29501","RUN capacitance"),
                           ("run_sense_ff","59501","RUN capacitance"),
                           ("run_div_ff","24501","RUN capacitance"),
                           ("run_filter_ff","0","RUN filter"),
                           ("run_filter_ff","26959","RUN filter"),
                           ("run_filter_ff","27041","RUN filter"),
                           ("run_total_ff","50039","RUN filter total"),
                           ("run_total_ff","52041","RUN filter total"),
                           ("run_total_ff","26959","RUN filter total"),
                           ("run_mr_ff","59501","RUN capacitance"),
                           ("run_q153_ff","2799501","RUN capacitance"),
                           ("run_div_min_uv","14999","RUN divider"),
                           ("run_div_min_uv","355401","RUN divider"),
                           ("run_div_high_uv","624999","RUN divider"),
                           ("run_div_max_uv","5485001","RUN divider"),
                           ("run_sense_err_uv","0","RUN thresholds"),
                           ("run_up_min_uv","490999","RUN thresholds"),
                           ("run_up_max_uv","509001","RUN thresholds"),
                           ("run_dn_min_uv","471399","RUN thresholds"),
                           ("run_dn_max_uv","488601","RUN thresholds"),
                           ("run_rise_reverse_uv","14000","RUN hysteresis"),
                           ("run_fall_reverse_uv","14000","RUN hysteresis"),
                           ("run_oper_min_uv","999","RUN input floor"),
                           ("run_partial_drop_uv","299001","RUN input floor"),
                           ("run_spikes","1","RUN divider"),
                           ("run_orphan_na","50099","RUN orphan stress"),
                           ("run_orphan_err_na","0","RUN orphan stress"),
                           ("run_orphan_low_uv","285001","RUN orphan stress"),
                           ("orphan_rebounds","1","RUN orphan stress"),
                           ("orphan_hi_ns","39","RUN orphan sensor"),
                           ("orphan_low_ns","61621","RUN orphan sensor"),
                           ("orphan_low_ns","49921","RUN orphan sensor"),
                           ("orphan_od_ns","12499","RUN orphan sensor"),
                           ("orphan_en_ns","18441","RUN orphan sensor"),
                           ("orphan_buck_ns","31620","RUN orphan converter"),
                           ("orphan_stop_ns","31620","RUN orphan converter"),
                           ("orphan_shunt_ns","19779","RUN orphan converter"),
                           ("orphan_shunt_ns","151621","RUN orphan converter"),
                           ("shunt_floor_uv","2514999","powered shunt continuity"),
                           ("shunt_through_ns","4200279","powered shunt continuity"),
                           ("shunt_pulses","1","powered shunt continuity"),
                           ("shunt_rebounds","1","powered shunt continuity"),
                           ("orphan_floor_uv","2514999","orphan shunt continuity"),
                           ("orphan_through_ns","4249999","orphan shunt continuity"),
                           ("orphan_pulses","1","orphan shunt continuity"),
                           ("orphan_shunt_rebounds","1","orphan shunt continuity"),
                           ("run_high_loss_ns","281","RUN origin or residual"),
                           ("run_vol_uv","285001","RUN origin or residual"),
                           ("legacy_core_to_en_ns","3964","legacy PG readback"),
                           ("legacy_core_late","1","legacy PG readback"),
                           ("primary_low_ns","941","shutdown propagation"),
                           ("timer_mr_ns","1081","shutdown propagation"),
                           ("raw_low_ns","1831","shutdown propagation"),
                           ("cpu_low_ns","99961","reset or permission limit"),
                           ("permission_low_ns","6161","reset permission"),
                           ("on_low_ns","7411","reset permission"),
                           ("manual_permission_ns","4721","independent reset permission"),
                           ("manual_on_ns","5971","independent reset permission"),
                           ("partial_off_ns","5971","independent reset permission"),
                           ("manual_permission_ns","0","independent reset permission"),
                           ("manual_on_ns","0","independent reset permission"),
                           ("partial_off_ns","0","independent reset permission"),
                           ("permission_error_ff","0","permission capacitance"),
                           ("permission_low_ff","24499","permission capacitance"),
                           ("permission_low_ff","28499","permission capacitance"),
                           ("permission_high_ff","41501","permission capacitance"),
                           ("permission_error_ff","5501","permission capacitance"),
                           ("raw_high_uv","1364999","raw reset path"),
                           ("select_vol_uv","435001","raw reset path"),
                           ("raw_failures","1","raw reset path"),
                           ("decoupled_restarts","1","raw reset path"),
                           ("cpu_assert_ns","189","raw reset sample order"),
                           ("manual_end_ns","5299","raw reset sample order"),
                           ("raw_hold_ns","7259","raw reset sample order"),
                           ("observer_ns","8030","independent reset permission"),
                           ("dump_edge_err_ns","0","warm discharge timing"),
                           ("dump_edge_ns","4170","warm discharge timing"),
                           ("dump_on_ns","322000000","warm discharge timing"),
                           ("dump_stop_ns","332000099","warm discharge timing"),
                           ("dump_rebound","1","warm discharge timing"),
                           ("dump_overlap","1","warm discharge timing"),
                           ("dump_gain_uv","2514999","warm discharge levels"),
                           ("dump_residual_uv","335001","warm discharge levels"),
                           ("dump_fb_drop_uv","285000","warm discharge levels"),
                           ("dump_max_uv","135001","warm discharge levels"),
                           ("early_reset","1","early PG ride-through"),
                           ("early_drop","1","early PG ride-through"),
                           ("warning_min_uv","914999","early PG ride-through"),
                           ("warning_min_uv","1285001","early PG ride-through"),
                           ("warning_min_uv","1225001","inconsistent powered enable"),
                           ("sensor_good_min_uv","2370499","early PG ride-through"),
                           ("cpu_min_uv","2538749","early PG ride-through"),
                           ("permission_high_uv","1364999","early PG ride-through"),
                           ("raw_vol_uv","235001","shutdown levels"),
                           ("cpu_vol_uv","410001","shutdown levels"),
                           ("ena_peak_uv","585001","ESP reset hold"),
                           ("ena_peak_uv","250000","ESP reset hold"),
                           ("ena_vil_spare_uv","14999","ESP reset hold"),
                           ("ena_low_ns","2051","ESP reset hold"),
                           ("ena_through_ns","100039","ESP reset hold"),
                           ("ena_rebounds","1","ESP reset hold"),
                           ("gpio42_blocked_uv","718001","reset GPIO permission"),
                           ("gpio42_low_ns","99961","reset GPIO permission"),
                           ("gpio42_through_ns","477000079","reset GPIO permission"),
                           ("raw_return_ns","180001519","reset GPIO permission"),
                           ("permission_blocked_uv","435001","reset GPIO permission"),
                           ("permission_rearms","1","reset GPIO permission"),
                           ("gpio42_pulls","1","reset GPIO permission"),
                           ("held_bus_good","0","held GPIO pressure"),
                           ("held_latched","0","held GPIO pressure"),
                           ("held_reconnects","1","held GPIO pressure"),
                           ("held_capture_ns","180000079","held GPIO pressure"),
                           ("permission_vol_uv","435001","shutdown levels"),
                           ("sensor_vol_uv","385001","shutdown levels"),
                           ("charger_pg_ps","99801","charger veto"),
                           ("charger_raw_ps","99801","charger veto"),
                           ("charger_release_ps","99801","charger veto"),
                           ("charger_brown_ps","1999801","charger veto"),
                           ("charger_skew_ps","0","charger veto"),
                           ("charger_up_min_uv","1890999","charger levels"),
                           ("charger_dn_max_uv","1229001","charger levels"),
                           ("charger_low_uv","890999","charger levels"),
                           ("charger_disabled_uv","389001","charger levels"),
                           ("charger_input_uv","389001","charger levels"),
                           ("charger_raw_uv","239001","charger levels"),
                           ("charger_partial_uv","289001","charger levels"),
                           ("charger_on_uv","2010999","charger levels"),
                           ("charger_pulses","1","charger levels"),
                           ("charger_error_uv","0","charger veto"),
                           ("charger_live_ns","477000089","charger recovery"),
                           ("charger_off_ua_ns","9999901","charger recovery"),
                           ("charger_hold_ns","10000099","charger recovery"),
                           ("charger_steady_ns","479000151","charger recovery"),
                           ("charger_steady_ns","478500151","charger recovery hold"),
                           ("charger_min_uv","2710999","charger recovery hold"),
                           ("charger_steady_uv","4610999","charger recovery hold"),
                           ("charger_source_na","231","charger current"),
                           ("charger_source_error_na","0","charger current"),
                           ("charger_output_ua","480001","charger current"),
                           ("charger_total_ua","912001","charger current"),
                           ("buffer_up_min_uv","1891999","dual buffer levels"),
                           ("buffer_up_max_uv","2308001","dual buffer levels"),
                           ("buffer_dn_min_uv","891999","dual buffer levels"),
                           ("buffer_dn_max_uv","1228001","dual buffer levels"),
                           ("buffer_low_uv","891999","dual buffer levels"),
                           ("buffer_drive_uv","98001","dual buffer levels"),
                           ("buffer_err_uv","0","dual buffer levels"),
                           ("buffer_err_ps","0","dual buffer timing"),
                           ("buffer_load_ff","15001","dual buffer timing"),
                           ("buffer_delay_ps","4701","dual buffer timing"),
                           ("buffer_slope_ps_v","9591","dual buffer timing"),
                           ("buffer_faults","1","dual buffer timing"),
                           ("permit_cross_ff","1451","permission or reset loading"),
                           ("permit_charge_fc","1921","permission or reset loading"),
                           ("permit_charge_err_fc","0","permission or reset loading"),
                           ("permit_leak_na","4381","permission or reset loading"),
                           ("reset_sink_ua","383","permission or reset loading"),
                           ("reset_ground_uv","28501","permission or reset loading"),
                           ("esp_fixture_na","17501","permission or reset loading"),
                           ("permit_spikes","1","reset control pulse"),
                           ("positive_overshoot_uv","5985001","MR absolute limits"),
                           ("sag_primary_ns","46981","forced SENSE limit"),
                           ("sag_cpu_ns","49981","forced SENSE limit"),
                           ("sag_cpu_ns","51400","forced SENSE limit"),
                           ("sag_en_ns","54261","forced SENSE limit"),
                           ("sag_mr_width_ns","1039","forced SENSE limit")):
        table("power_cuts","U1402 "+why,lambda r:r["phase"]=="sync" and r["t_us"]=="0",**{key:value})
    table("power_cuts","U1402 shutdown powered baseline",lambda r:r["phase"]=="loss" and r["t_us"]=="0",core_peak_uv="3140000")
    table("power_cuts","U1402 shutdown powered baseline",lambda r:r["phase"]=="loss" and r["t_us"]=="0",sd_active="1")
    table("power_cuts","U1402 shutdown powered baseline",lambda r:r["phase"]=="loss" and r["t_us"]=="0",reset_n="0")
    table("power_cuts","U1402 shutdown powered baseline",lambda r:r["phase"]=="loss" and r["t_us"]=="0",exc_peak_uv="1290001")
    table("power_cuts","U1402 shutdown powered baseline",lambda r:r["phase"]=="sync" and r["t_us"]=="0",exc_peak_uv="909999")
    table("power_cuts","U1402 ambiguous pre-cut PG state",lambda r:r["phase"]=="loss" and r["t_us"]=="0",core_lo_ns="-99")
    table("power_cuts","U1402 legacy PG readback",lambda r:r["phase"]=="loss" and r["t_us"]=="0",legacy_core_late="0")
    table("power_cuts","U1402 shutdown order",lambda r:r["phase"]=="sync" and r["t_us"]=="0",core_error_ns="0")
    table("power_cuts","U1402 converter stop",lambda r:r["phase"]=="rollover" and r["t_us"]=="0",ph_stop_ns="30120")
    table("power_cuts","U1402 converter stop",lambda r:r["phase"]=="ble" and r["t_us"]=="0",buck_en_low_ns="30120")
    table("power_cuts","U1402 converter discharge shunt",lambda r:r["phase"]=="sync" and r["t_us"]=="0",shunt_strong_ns="150121")
    table("power_cuts","U1402 converter overlap",lambda r:r["phase"]=="write" and r["t_us"]=="0",overlap_ns="90")
    table("power_cuts","U1402 converter rebound",lambda r:r["phase"]=="loss" and r["t_us"]=="150500",buck_en_peak_uv="890001")
    table("power_cuts","U1402 shutdown order",lambda r:r["phase"]=="sync" and r["t_us"]=="0",core_lo_ns="210")
    table("power_cuts","U1402 false enable on shutdown",lambda r:r["phase"]=="sync" and r["t_us"]=="100",exc_peak_uv="660000")
    table("power_cuts","U1402 false enable on shutdown",lambda r:r["phase"]=="write" and r["t_us"]=="150500",core_peak_uv="590001")
    table("power_cuts","late SD discharge"''')
        elif f.name=="phase.py":
            # The unbound acquisition tool still validates its untouched
            # exchanges. Acceptance requires the additional index and raw
            # scope archive in review_history, after normal phase checks.
            s=change(s,"    stages = STAGES[:1] if opening else STAGES", """    if 'oil_index' in proof:
        index=proof['oil_index']
        check(not opening and context.get('purpose')=='installed' and type(index) is str
              and re.fullmatch('[0-9a-f]{64}',index) and int(index,16),'A07 oil index')
        proof={k:v for k,v in proof.items() if k!='oil_index'}
    stages = STAGES[:1] if opening else STAGES""")
        elif f.name=="phase_test.py":
            s=change(s,"    path.write_bytes(previous)","""    from dry_unit import attach_oil
    actual=attach_oil(folder,run,run["artifacts"]["loom"]["acquisition_id"],actual)
    path.write_bytes(previous)""")
        elif f.name=="retest_test.py":
            s=change(s,"    return meta['installed_boot']","""    from dry_unit import attach_oil
    attach_oil(folder,meta,receipt(meta,'A07',hour,15)['acquisition_id'])
    return meta['installed_boot']""")
        elif f.name=="utc_test.py":
            s=change(s,"    with tempfile.TemporaryDirectory() as tmp:\n        folder=Path(tmp)/'stop'",
                     "    from dry_unit import distinct_station\n    with distinct_station(), tempfile.TemporaryDirectory() as tmp:\n        folder=Path(tmp)/'stop'")
        elif f.name=="routine_test.py":
            s=change(s,"    changed('post',(folder/'calibration_readback').read_bytes(),'unit calibration')",
                    """    changed('post',(folder/'calibration_readback').read_bytes(),'unit calibration')
    unguarded=json.loads((unit/'station').read_bytes())
    unguarded['equipment']['uncertainty_V']=.0009
    changed('station',json.dumps(unguarded).encode(),'installed fit ratio exceeds 0.00130')
    print('PASS routine rejected stale installed fit despite unchanged UART')""")
            # The removed THIRD fixture is still registered on its station.
            # Use fresh MACs to isolate the intentional boot and nonce violations.
            s=change(s,"('BOOTS','02:00:00:00:00:0B'","('BOOTS','02:00:00:00:00:0C'")
            s=change(s,"('NONCES','02:00:00:00:00:0B'","('NONCES','02:00:00:00:00:0D'")
        elif f.name=="routine.py":
            s=change(s,"    result=None\n    approval_sha=digest(approval)", """    # Refuse reused identities even before opening a second blank archive.
    # The complete authenticated register below still rechecks every member.
    serials={ref['serial'].strip().casefold()}
    macs={ref['unit']}
    for member in sorted(folder.parent.iterdir(),key=lambda p:p.name):
        check(not member.is_symlink(),'linked lot entry')
        if not member.is_dir():continue
        doc=loads((member/'unit.json').read_bytes())
        serial=doc['serial'].strip().casefold()
        check(serial not in serials,'reused lot serial')
        check(doc['unit'] not in macs,'reused lot MAC')
        serials.add(serial)
        macs.add(doc['unit'])
    result=None
    approval_sha=digest(approval)""")

            s=change(s,'fields="lot board_sha','fields="lot logger_board backup_part design_sha256 reference_sha factory_qty board_sha')
            s=change(s,"    population(meta)","    population(dict(config,**meta))")
        elif f.name=="acquisitions.py":
            s=s.replace("start_s end_s vin_min_V vin_max_V backup_min_V backup_max_V"," ".join(rails.TRACE))
            s=s.replace("bleed_mA leak_mA residual_mA total_mA"," ".join(rails.FIELDS)+" sd_pre_enable_upper_V sd_io_backfeed switch_media_upper_mA switch_total_upper_mA")
        elif f.name=="isolation_test.py":
            s=s.replace("at 80 mA bulk","isolated during boot")
            s=section(s,"    for value,reason in [('.5',''),","    rows=peak(sd_mA='.1')\n    rows[27].update(sd_traffic",'''    for value,reason in [('3.116051',''),('3.11605','U202 traffic margin')]:
        rows=peak(sd_mA='.1')
        rows[27].update(u202_lower_V=value)
        trial('Q2 U202 traffic lower bound '+value+' V',reason,dict(power_peaks=rows))
''')
        f.write_text(clock_stage.adjust(f,s))
    template=p/"run-template.json"
    doc=json.loads(update(template.read_text()))
    doc.update(FIELDS)
    for k in ("bulk_at_write_mA","bleed_upper_mA","leak_upper_mA","charge_upper_mA","branch_error_mA"):
        del doc["measured_bounds"][k]
    doc["measured_bounds"].update(dict.fromkeys(BOUNDS))
    template.write_text(json.dumps(doc,indent=2)+"\n")
    rows=scope["read"](p/"record.csv")
    for r in rows:
        for k in ("board_sha","logger_sha","display_sha","owner_refs","factory_qty","design_sha256","parts","reference_sha","stencil"):
            r[k]=FIELDS[k]
        r["factory_power"]="PROHIBITED until R122 and R123 are verified and the procedure is approved"
    import forms
    forms.alter(rows,N)
    forms.manuals(p,rows,update,BUS)
    scope["table"](p/"record.csv",rows)

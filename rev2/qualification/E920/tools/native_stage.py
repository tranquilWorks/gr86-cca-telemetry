"""Build the E9.20 overlay in private scratch only. Frozen E9–E9.19 inputs stay immutable."""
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
    return (text.replace("E9.17","E9.20").replace("B3-E9.13","B3-E9.20")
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
    checks=change(checks,"'E9.15','E9.16')","'E9.15','E9.16','E9.17','E9.18','E9.19')")
    checks=change(checks,"==sha(HOME/BOARD)","=="+repr(FIELDS["board_sha"]))
    checks=change(checks,"str(367-len(owner.split()))",repr(N))
    checks=change(checks,"PASS U401-only E9.13 control population and 25 refused identity, owner, part and stencil cases",
                  f"PASS U401-only E9.20 native population {N} factory and 28 refused identity, owner, part and stencil cases")
    checks=change(checks,"    assert population(x)['factory_qty']==count",'''    assert population(x)['factory_qty']==count
    for key,val in DATACHANGES:
        bad(population,dict(x,**{key:val}))
    print("PASS refused historical 365, 366, 367, 376 and provisional 388, 389, 390, 396, 397, 398, 399, 400, 401, 404, 405, 408 and 410 controls and all",len(DATACHANGES),"stale native bindings")''')
    old=json.loads((HOME.with_name("E917")/"bench/first-article/run-template.json").read_bytes())
    stale=[("board_sha",old["board_sha"]),("board_sha",product.pin(HOME.with_name("E917")/"cad/GR86_Rev1.kicad_pcb")),
           ("factory_qty","365"),("factory_qty","366"),("factory_qty","367"),("factory_qty","388"),("factory_qty","389"),("factory_qty","390"),("factory_qty","396"),("factory_qty","397"),("factory_qty","398"),("factory_qty","399"),("factory_qty","400"),("factory_qty","405"),("factory_qty","404"),("factory_qty","408"),("factory_qty","410"),("factory_qty","401"),("factory_qty","376"),("backup_part",old["backup_part"]),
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
    checks=change(checks,'from routine import configuration, fields',
                  'from routine import configuration, fields\nDATACHANGES='+repr(stale))
    return text[:start]+checks


def bind_population(p,table):
    root=p.parents[1]
    # The staging root has just been copied into TemporaryDirectory by the
    # pinned adapter. Replace the complete firmware and synthetic fixtures there.
    product.require(not root.resolve().is_relative_to(HOME.parents[2]),"external scratch required")
    shutil.rmtree(root/"firmware-source")
    shutil.copytree(product.TREE,root/"firmware-source",ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
    for name in product.IMAGE_IDS.values():
        shutil.copyfile(product.FW/name,root/"checks/images"/name)
    shutil.copyfile(product.FW/"worker.csv",root/"checks/82e/worker.csv")
    product.require((product.FW/"worker.csv").read_text().splitlines()[1:]==[clock_stage.HEALTHY],"stale worker clock")
    for rel in ("019/host-station","019/routine-example","019/examples","82e/host-station",
                "240/examples","240/routine-example"):
        path=root/("checks/"+rel+".json")
        content=path.read_text()
        product.require(product.LEGACY_APP in content,"missing synthetic calibration fixture")
        path.write_text(content.replace(product.LEGACY_APP,FIELDS["logger_sha"]))
    shutil.copyfile(product.BOARD,root/"cad/GR86_Rev1.kicad_pcb")
    shutil.copyfile(product.BOM,root/"assembly/BOM.csv")
    shutil.copyfile(product.STENCIL,root/"checks/stencil-input-HOLD.json")
    (root/"checks/plots-HOLD.zip").unlink()
    (p.parent/"inspection").mkdir(exist_ok=True)
    shutil.copyfile(product.BIND,p.parent/"inspection/binding-HOLD.json")
    shutil.copyfile(HOME/"operator/rails.py",p/"rails.py")
    shutil.copyfile(HOME/"operator/sensor.py",p/"sensor.py")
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
            s=change(s,'    table("power_cuts","late SD discharge"', '''    table("power_cuts","U1402 late shutdown",lambda r:r["phase"]=="sync" and r["t_us"]=="0",en_lo_ns="20031")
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
        elif f.name=="utc_test.py":
            s=change(s,"    with tempfile.TemporaryDirectory() as tmp:\n        folder=Path(tmp)/'stop'",
                     "    from dry_unit import distinct_station\n    with distinct_station(), tempfile.TemporaryDirectory() as tmp:\n        folder=Path(tmp)/'stop'")
        elif f.name=="routine_test.py":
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

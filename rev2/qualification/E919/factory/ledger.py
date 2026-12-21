"""Reconcile native fit and exact-part demand. Offline only, no accepted orders."""
import copy,csv,io,json,re,sys,unicodedata
from collections import Counter,defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

F=Path(__file__).resolve().parent
E=F.parent
def read(path):
    with path.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def save(name,rows):
    buf=io.StringIO()
    w=csv.DictWriter(buf,rows[0],lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    b=buf.getvalue().encode()
    if sys.argv[1:]==['--write']:(F/name).write_bytes(b)
    else:assert (F/name).read_bytes()==b,name
def validate(parts,xml):
    comps={c.get('ref'):c for c in xml.findall('components/comp')}
    assert len(comps)==len(xml.findall('components/comp')) and set(comps)==set(parts)
    canonical={}
    groups=defaultdict(list)
    counts=Counter()
    identity={}
    codes={}
    for ref,c in sorted(comps.items()):
        p=parts[ref]
        tags={f.get('name')for f in c.findall('property')}
        fields={f.get('name'):f.text or '' for f in c.findall('fields/field')}
        assert c.findtext('footprint')==p['Footprint'] and c.findtext('value')==p['Value']
        assert all(fields.get(k,'')==p.get(k,'') for k in ['Assembly','SupplierMPN','MPN','Manufacturer','LCSC'])
        assert p['Reference']==ref and p['dnp']==('dnp'in tags)
        a=p.get('Assembly')
        if p['dnp'] or 'exclude_from_bom' in tags:
            assert a not in ['FACTORY_SMT','FACTORY_THT','OWNER']
            continue
        counts[a]+=1
        if a=='OWNER':
            assert (ref,p['MPN'])==('U401','PA1616D')
            continue
        assert a in ('FACTORY_SMT','FACTORY_THT')
        m=p['MPN']
        assert m==p['SupplierMPN'] and m==m.strip() and m and p['Manufacturer'].strip(),ref
        normalized=''.join(unicodedata.normalize('NFKC',m).split()).upper()
        assert canonical.setdefault(normalized,m)==m and normalized==m.upper(),ref
        key=(p['Manufacturer'],p['LCSC'],a)
        assert not key[1] or re.fullmatch('C[1-9][0-9]*',key[1]),ref
        assert identity.setdefault(m,key)==key,m
        if key[1]:assert codes.setdefault(key[1],m)==m,key
        groups[m].append(ref)
    assert counts==dict(FACTORY_SMT=357,FACTORY_THT=10,OWNER=1),counts
    return groups
def refresh():
    xml=ET.parse(E/'checks/native.xml')
    parts=json.loads((E/'parts.json').read_bytes())
    rows=read(E.with_name('E914')/'sourcing/preferred-lots-HOLD.csv')
    old={r['mpn']:r for r in rows}
    assert len(old)==len(rows)==162
    groups=validate(parts,xml)
    priorrows=read(E.with_name('E918')/'factory/lots-HOLD.csv')
    prior={r['mpn']:r for r in priorrows}
    assert len(prior)==len(priorrows)==163 and len(groups)==163
    assert set(groups)-set(prior)=={'C0603C331F5GACAUTO','WSLP0603R1000FEA','RNCF0603TKW2K00','RC0603FR-07680KL'}
    assert set(prior)-set(groups)=={'C0603C102F5GACAUTO','C0603C471J5GACTU','RNCF0603TKY2K00','WSLP0603R0500FEA'}
    assert {ref for ref,v in parts.items() if v['dnp']}=={'R306','C203','R1006','D1203','R1217'}
    assert groups['GRM1885C1H472JA01D']==sorted('C513 C523 C802 C805 C913 C923 C933'.split())
    assert groups['C0603C152F5GACAUTO']==['C132']
    assert groups['C0603C331F5GACAUTO']==['C170']
    assert groups['GRM1885C1H102JA01D']==sorted('C134 C141 C1201 C1202'.split())
    assert not {'LM5164DDAR','LM4030AMF-4.096/NOPB','FMR0H104ZF','RNCF0603TKY4K70','6TPE680MI','TPS22918DBVR'}&groups.keys()
    assert {r for r,v in parts.items() if v.get('Assembly','').startswith('FACTORY_')and not v.get('LCSC')}=={'L121','D122'}
    leads=read(F/'public-leads-HOLD.csv')
    references={l['mpn']:l for l in leads}
    assert len(leads)==len(references)
    assert all(l["identity_refresh"] in ("exact and code visible","exact text only") and
               l["refresh_method"] in ("public search result","public listing") for l in leads)
    unknown={m for m,v in prior.items()if not v['historical_stock']}
    single={m for m,v in prior.items()if v['old_stock_minus_A_floor'].startswith('-')}
    pooled_short={m for m,v in prior.items()if v['old_stock_minus_pool_floor'].startswith('-')}
    assert (len(unknown),len(single),len(pooled_short))==(39,11,13)
    notes={
      'R156':'2k W, 0.01% 2 ppm/K. Verify exact suffix and post-install life error together with R155.',
      'R153':'100 mOhm 1% 400 mW WSLP. Verify width, 4-terminal process measurement and pulse behavior. Reject old 50 mOhm stock.',
      'R140':'680k EN bias. Confirm 1% and reverse-current behavior. Quote both setups.',
      'R155':'W grade. Reject Y stock carryover. Verify 2 ppm/K, 0.01%, aging, actual fit and post-reflow drift.',
      'L121':'Exact Global intake only pending a code. Confirm orientation, hot incremental inductance, fault current and nozzle reach.',
      'D122':'Exact QX suffix via Global. Qualify clamp knee, leakage, power, polarity, packaging and supply horizon.',
      'R123':'Confirm 10k W, 0.01%, 2 ppm/K. Qualify with R122, R138, C139, aging and Kelvin return.',
      'R122':'Confirm 2.49k W, 0.01%, 2 ppm/K. Require assembled divider drift evidence.',
      'R138':'15.8 ohm 0.1% 25 ppm/K 0603. Retire 15 ohm reels and quote exact new suffix.',
      'Q121':'Confirm BSS123Q-7 pinout and charge, threshold and tracking under collapse. SOT-23 exact suffix.',
      'C139':'68 pF C0G compensation. Do not fit the old 22 pF grade at this site.',
      'C170':'330 pF 1% C0G automotive grade. Refuse 5% parts. Confirm installed drift and loop margins.',
      'C802':'4.7 nF 5% C0G pair C802 and C805. Verify exact 7-site demand and 9.4 nF timing.',
      'U801':'Require TPS22917DBVR active-high DBV. Verify CT to VIN and reverse blocking before card test.',
      'C407':'Rear factory insertion after SMT. Confirm polarity, vent, packing, selective solder and restraint.',
      'U121':'Confirm Q1 RNP suffix, EP, filled capped vias, X-ray and loop/thermal limits.',
      'U405':'Verify DBV suffix and hot reverse current with staged enable and an empty GNSS store.',
      'D101':'Confirm top SMT processing, band, X-ray, hot drop, pulse duty and both lots.',
      'J1201':'Require GF-A with all 16 contacts and four stakes factory soldered. Gauge and mate.',
      'R503':'36.5k thin-film grade. Refresh historical orderable 49 against 82 pooled. Compare exact preorder and Global channels.',
      'R1205':'Refresh historical loss of 16 per setup and pack multiple. Preserve exact grade.',
      'C127':'Preserve C3833292 pair and preorder lead. Confirm bias, temperature, age and 17-piece historical MOQ.',
      'C162':'Verify actual hot ESR, leakage, inrush and rapid cycling before either lot.',
      'C131':'Confirm polymer grade, measured ESR at temperature and compensation stability.',
      'R165':'Only R165 remains. Keep exact 4R70ELF and validate pulse power and availability for both lots.',
      'C156':'Refresh seven shared sites. Require separate effective capacitance curves at operation and reflow/strain approval.',
      'C140':'New parallel 5 V site. Confirm each 22 uF capacitor under bias and temperature.',
      'R174':'Refresh pooled 1M demand. Confirm divider bias tolerance and life across installed grade.',
      'C132':'1.5 nF automotive 1% C0G now at EN only. Do not carry the old C805 alias into placements.',
      'C141':'1 nF 5% C0G at the Q121 gate, replacing C132 in the four-site family. Confirm pin capacitance.',
      'R125':'18k gate pull-down, 0.1%. Confirm suffix, hot leakage and rating.',
      'R126':'2.2k EN pull-down. Confirm 1% rating and voltage tracking.',
      'F101':'Separate from 1.25 A F1101. Confirm two setups, pulse endurance and hot RMS current.'}
    priority={parts[r]['MPN']:(i,n)for i,(r,n)in enumerate(notes.items(),1)}
    output=[]
    changes=[]
    triage=[]
    for m in sorted(set(prior)|set(groups)):
        hist=old.get(m,{})
        refs=groups.get(m,[])
        prev=sorted(prior.get(m,{}).get('refs','').split())
        origin=prior.get(m,{})
        reason=[]
        if m in unknown:reason.append('E918 unknown')
        if m in single:reason.append('E918 short A')
        elif m in pooled_short:reason.append('E918 short pooled')
        if origin and hist.get("orderable"):
            if int(hist["orderable"])<int(origin["A_floor"]):reason.append("orderable below A")
            elif int(hist["orderable"])<int(origin["pool_floor"]):reason.append("orderable below pool")
        if refs!=prev:reason.append('retire' if not refs else 'new exact MPN' if not prev else 'usage change')
        if reason:
            if refs:
                lead=references[m]
                assert lead['candidate_code']==parts[refs[0]]['LCSC'] and lead['source'].startswith('https://') and lead['status']=='HOLD'
            triage.append(dict(mpn=m,reason=' | '.join(reason),E918_refs=' '.join(prev),E919_refs=' '.join(refs),
                E918_stock=origin.get('historical_stock',''),E918_A_floor=origin.get('A_floor',''),
                public_source=references[m]['source'] if refs else '',E919_A_floor='',E919_pool_floor='',
                action='Remove from both setup lists. No inherited allocation.',status='HOLD'))
        if prev!=refs:
            changes.append(dict(mpn=m,change='retired' if not refs else 'new' if not prev else 'usage',
              old_refs=' '.join(prev),candidate_refs=' '.join(refs),removed=' '.join(sorted(set(prev)-set(refs))),
              added=' '.join(sorted(set(refs)-set(prev))),A_delta=25*(len(refs)-len(prev)),
              B_delta=25*(len(refs)-len(prev)),status='HOLD'))
        if not refs:continue
        p=parts[refs[0]]
        assert not hist or p['LCSC']==hist['code'],m
        per=len(refs)
        lot=25*per
        stock=hist.get('stock','')
        def subtract(n):return int(stock)-n if stock else ''
        loss=hist.get('loss_each','')
        setup=hist.get('assembly_min_each','')
        moq=hist.get('observed_moq','')
        used=max(lot+int(loss or 0),int(setup or 0))
        lower=max(used,int(moq or 0))
        pooled=max(2*used,int(moq or 0))
        if hist and refs==sorted(hist.get('refs','').split()):
            assert (lower,pooled)==(int(hist['A_min_before_pack']),int(hist['pool_min_before_pack'])),m
        if m in priority:rank,action=priority[m]
        elif not hist:rank,action=20,'New line. Confirm exact suffix, package, grade, lifecycle and JLC intake on both dates.'
        elif not stock or int(stock)<pooled:rank,action=30,'Refresh stock and secure both setups via exact JLC intake.'
        elif refs!=prev:rank,action=40,'Requote changed shared demand and both setup losses.'
        else:rank,action=50,'Refresh availability and quote both builds.'
        if reason:
            triage[-1].update(E919_A_floor=lower,E919_pool_floor=pooled,action=action)
        output.append(dict(rank=rank,refs=' '.join(refs),mpn=m,maker=p['Manufacturer'],assembly=p['Assembly'],
          catalog_lead=p['LCSC'],route_lead=hist.get('previous_route','check-library' if p['LCSC'] else 'global'),
          source=p.get('Datasheet',''),
          grade_as_drawn=' | '.join(sorted({parts[r]['Value']for r in refs})),
          lands=' | '.join(sorted({parts[r]['Footprint']for r in refs})),
          owner_work='none',public_identity=references.get(m,{}).get('source',''),observation_date=hist.get('observed',''),historical_stock=stock,
          per_start=per,A_net=lot,B_net=lot,pool_net=2*lot,historical_loss_each=loss,historical_setup_floor=setup,
          historical_moq=moq,A_floor=lower,B_floor=lower,pool_floor=pooled,
          old_stock_minus_A_floor=subtract(lower),old_stock_minus_pool_floor=subtract(pooled),
          next_check=action,current_stock='',lifecycle='',approved_intake='',assembly_approved='',loss_A='',loss_B='',
          pack_multiple='',new_moq='',buy_A='',buy_B='',buy_pool='',allocation_A='',allocation_B='',
          date_code='',shelf_life='',reserve_month_6='',expiry='',landed_A_USD='',landed_B_USD='',status='HOLD'))
    assert Counter(c["change"] for c in changes)=={"usage":3,"retired":4,"new":4}
    assert len(triage)==61 and len(references)==57
    assert all(r["status"]=="HOLD" and r["review_date_UTC"]=="2026-12-21" for r in leads)
    assert references.keys()=={r['mpn']for r in triage if r['E919_refs']}
    assert unknown|single|pooled_short <= {r['mpn']for r in triage}
    assert all(r['assembly'].startswith('FACTORY_')and r['owner_work']=='none'for r in output)
    assert all(r['status']=='HOLD' and not r['approved_intake']and not r['allocation_A']and not r['allocation_B']for r in output)
    for r in output:
        if not r['historical_stock']:
            assert not r['old_stock_minus_A_floor'] and not r['old_stock_minus_pool_floor']
    assert sum(not r['historical_stock'] for r in output)==41
    assert sum(r['per_start'] for r in output if not r['historical_stock'])==52
    assert sum(r['per_start'] for r in output if r['old_stock_minus_A_floor']!='' and r['old_stock_minus_A_floor']<0)==16
    assert [sum(r[k] for r in output) for k in ('A_floor','B_floor','pool_floor')]==[9336,9336,18501]
    assert pooled_short-single=={'0885001.DR','CRM2512-FX-4R70ELF'}
    evidence=read(F/'precision-HOLD.csv')
    by_part={r["mpn"]:r for r in evidence}
    required=[r for r in output if r["refs"].startswith("R") and "/0." in r["grade_as_drawn"]]
    assert len(evidence)==len(required)==len(by_part)==37
    assert sum(r["per_start"] for r in required)==61
    for part in required:
        row=by_part[part["mpn"]]
        assert all(row[k]==part[k] for k in ("refs","grade_as_drawn","catalog_lead"))
        assert row["status"]=="HOLD" and row["source_url"].startswith("https://")
        assert not row["lifecycle_confirmed"] and not row["post_install_drift_confirmed"]
        grade=row["grade_as_drawn"]
        assert all("/"+row["tolerance_pct"]+"%" in text for text in grade.split(" | "))
        assert all(int(v)==int(row["TCR_ppm_K"]) for v in re.findall(r"(\d+)ppm",grade))
        if row["mpn"].startswith("RNCF") and "TKW" in row["mpn"]:
            assert (row["TCR_ppm_K"],row["tolerance_pct"])==("2","0.01")
    print("Matched 37 public precision grades against 61 placements. Installed drift unknown.")
    from offer_review import review
    from process import check
    check(E,parts,save)
    review(E,read,save,output,old)
    save('priority-HOLD.csv',triage)
    output.sort(key=lambda r:(r['rank'],r['mpn']))
    save('lots-HOLD.csv',output)
    save('parts-delta-HOLD.csv',changes)
    assert sum(r['pool_net'] for r in output)==18350
    assert sum(r['A_delta'] for r in changes)==50
    print('Exact lines',len(output),'changes',dict(Counter(x['change']for x in changes)),
      'no ID',sum(not r['catalog_lead'] for r in output),'stock unknown',sum(not r['historical_stock']for r in output))
    print('Historical floors A/B/pool',*[sum(r[k] for r in output)for k in ('A_floor','B_floor','pool_floor')],
      'dated stock below A/pool',*[sum(r[k]!='' and r[k]<0 for r in output)for k in ('old_stock_minus_A_floor','old_stock_minus_pool_floor')])
    print('357 SMT + 10 factory manual + PA1616D. Two builds on HOLD.')
    # Reject substitution, lost connector zero, assembly drift and DNP loading against the native witness.
    for ref,k,v in [('R155','MPN','RNCF0603TKY4K70'),('F1','MPN','430451202'),('C407','Assembly','OWNER'),
                    ('C203','dnp',False),('U121','LCSC','C477928'),('R123','SupplierMPN','RNCF0603TKW10K0 '),('U801','MPN','TPS22918DBVR'),('C170','Assembly','OWNER'),
                    ('C170','MPN','C0603C331J5GACTU'),('C802','MPN','C0603C102F5GACAUTO'),
                    ('R156','MPN','RNCF0603TKY2K00'),('R153','MPN','WSLP0603R0500FEA'),
                    ('R140','LCSC','C137691'),('C141','MPN','GRM1885C1H472JA01D')]:
        bad={**parts,ref:{**parts[ref],k:v}}
        try:validate(bad,xml)
        except AssertionError:continue
        raise AssertionError((ref,k,'unexpected acceptance'))
    duplicate=copy.deepcopy(xml)
    duplicate.find('components').append(copy.deepcopy(xml.find('components/comp')))
    try:validate(parts,duplicate)
    except AssertionError:pass
    else:raise AssertionError('duplicate reference')
    print('Fifteen population mutations refused.')
if __name__=='__main__':
    if not __debug__ or sys.argv[1:] not in ([],['--write']):raise SystemExit('Run unoptimized with optional --write')
    refresh()

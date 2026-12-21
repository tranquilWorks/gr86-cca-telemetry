"""Reconcile native fit and exact-part demand. Offline only, no accepted orders."""
import copy,csv,io,json,re,sys,unicodedata
from hashlib import sha256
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
    assert counts==dict(FACTORY_SMT=399,FACTORY_THT=10,OWNER=1),counts
    return groups
def refresh():
    # Keep the authenticated historical inputs distinct from catalog leads.
    base=E.parents[1]/'reviews/B3-E9/3e4f6ba/jlc/offers'
    for f,digest in [
        (base/'global.csv','0b3037bd3691aa5673914e090965db5d1dfd081da6dbf3ee236b063294a6884e'),
        (base/'library.csv','626123d632d49b8ab8ab8d3825834dc098af80952c6aa6c85d2069d048f95f81'),
        (E.with_name('E914')/'sourcing/preferred-lots-HOLD.csv','9ef13dc5a019f38e5416ae1aae2ac76edebb160a8cce31e05178e8f94d362997'),
        (E.with_name('E919')/'factory/lots-HOLD.csv','e37871a91cb69ea4a8766df33d4234ad81340941db15ff840d41378bd570f700')]:
        assert sha256(f.read_bytes()).hexdigest()==digest,f
    xml=ET.parse(E/'checks/native.xml')
    parts=json.loads((E/'parts.json').read_bytes())
    rows=read(E.with_name('E914')/'sourcing/preferred-lots-HOLD.csv')
    old={r['mpn']:r for r in rows}
    assert len(old)==len(rows)==162
    groups=validate(parts,xml)
    priorrows=read(E.with_name('E919')/'factory/lots-HOLD.csv')
    prior={r['mpn']:r for r in priorrows}
    assert len(prior)==len(priorrows)==163 and len(groups)==186
    assert groups["CRCW040256R0FKED"]==["R1007","R1008","R1009","R1010"]
    assert all(parts[r]["LCSC"]=="C482209" and parts[r]["Footprint"]=="RevB:E920_CRCW0402"
               for r in groups["CRCW040256R0FKED"])
    assert set(groups)-set(prior)=={'TNPW06034K53BEEA', 'GCM1885C1H160FA16J', '7443551221', '74LVC1G175GV,125', 'AR05BTCW4003', 'BAV170,215', 'BZT52H-A24-QX', 'C0603C221F5GACAUTO', 'C0603C750F1GACTU', 'C0603X472F5GACAUTO', 'CGA3E2C0G1H390JT0Y0N', 'CRCW040256R0FKED', 'CRCW06031K30FKEA', 'CRCW06032K00FKEA', 'CRCW06032K70FKEA', 'CRCW0603680RFKEA', 'ERA-3VEB7501V', 'GCM1885C1H151FA16D', 'GCM1885C1H182FA16J', 'GCM1885C1H471FA16D', 'GCM2195C1K512FA16J', 'GRM1885C1H222JA01D', 'RN73H1JTTD3322A05', 'PLTU0805U1003LST5', 'RT0603BRD0719K1L', 'RT0805BRD07232KL', 'RTT032005FTP', 'SN74LVC2G17DBVR', 'TLV9022QDRQ1', 'TMUX1511PWR', 'TNPU06032K87AZEN00', 'TNPU120619K1BZEN00', 'TNPW060340K2BEEA', 'TPS57112CQRTERQ1', 'WSL1206R0390FEA', 'WSLP0603R0470FEA'}
    assert set(prior)-set(groups)=={'CRCW06036K80FKEA', 'BZT52H-C24-QX', '7443551181', 'C0603C331F5GACAUTO', 'CRCW06031M50FKEA', 'GRM1885C1H220JA01D', 'GRM1885C1H680JA01D', 'LM63625DQPWPRQ1', 'RNCF0603TKW4K70', 'RT0603BRD0710KL', 'RT0603BRD0711KL', 'RT1206BRD0718KL', 'WSL1206R0200FEA'}
    assert parts['R810']['Footprint']=='RevB:E920_ERA3V_0603'
    assert groups['CGA3E2C0G1H390JT0Y0N']==['C139'] and parts['C139']['LCSC']=='C445758'
    assert groups['WSLP0603R0470FEA']==['R131','R136'] and groups['WSLP0603R0330FEA']==['R176','R177']
    assert groups['RN73C2A6K34BTDF']==['R160'] and groups['RT0603BRD0736K5L']==['R503']
    assert groups['TNPW060340K2BEEA']==['R816'] and parts['R816']['LCSC']=='C2088702'
    assert groups["TNPW06034K53BEEA"]==["R811"] and parts["R811"]["LCSC"]=="C2075111"
    assert groups["CRCW06034K70FKEA"]==["R164","R508"]
    assert all(parts[r]["Footprint"]=="RevB:E920_TNPW_0603" for r in ("R811","R816"))
    assert groups["PLTU0805U1003LST5"]==["R812"] and parts["R812"]["Footprint"]=="RevB:E920_PLTU0805"
    assert groups["RN73H1JTTD3322A05"]==["R133","R814"]
    assert all(parts[x]["Footprint"]=="RevB:E920_RN73H_1J" and parts[x]["LCSC"]=="C4071841" for x in ("R133","R814"))
    assert groups["CPF0603B14R3E1"]==["R1404","R821"] and parts["R821"]["LCSC"]=="C1696796"
    assert groups["C0603X472F5GACAUTO"]==["C802","C805"] and parts["C802"]["LCSC"]=="C2404500"
    assert groups["TNPU06032K87AZEN00"]==["R134"] and parts["R134"]["LCSC"]=="C4264229"
    assert groups["TNPU120619K1BZEN00"]==["R125"] and parts["R125"]["LCSC"]=="C4167487"
    assert groups["RNCF0603TKW10K0"]==["R123","R132","R185","R813","R815","R817","R819","R820"]
    assert groups["AR05BTCW4003"]==["R174"] and parts["R174"]["LCSC"]=="C3013969"
    assert groups["RT0603BRD0727K4L"]==["R1213","R501"]
    assert groups["RT0603BRB07180KL"]==["R1405","R1406"]
    assert groups["RNCF0805TKY12K7"]==["R155","R157","R511","R521"]
    assert parts["U151"]["Footprint"]=="RevB:E920_RTE0016F"
    for ref,mpn,code in [
            ('U151', 'TPS57112CQRTERQ1', 'C1855839'),
            ('C153', 'GRM1885C1H103JA01D', 'C85973'),
            ('C154', 'GCM188R71H104KA57D', 'C85864'),
            ('C177', 'GCM1885C1H182FA16J', 'C17323569'),
            ('R159', 'CRCW06031K30FKEA', 'C844534'),
            ('R166', 'CRCW0603680RFKEA', 'C844802'),
            ('R133', 'RN73H1JTTD3322A05', 'C4071841'),
            ('R134', 'TNPU06032K87AZEN00', 'C4264229'),
            ('C134', 'GCM2195C1K512FA16J', 'C17345338'),
            ('C810', 'GCM1885C1H471FA16D', 'C3907937'),
            ('D122', 'BZT52H-A24-QX', 'C7507867'),
            ('L121', '7443551221', 'C1331247'),
            ('C132', 'C0603C152F5GACAUTO', 'C1845657'),
            ('R135', 'RTT032005FTP', 'C332692'),
            ('C135', 'GCM1885C1H151FA16D', 'C17493705'),
            ('R175', 'RT0805BRD07232KL', 'C865315'),
            ('R167', 'CRCW06032K70FKEA', 'C844770'),
            ('R164', 'CRCW06034K70FKEA', 'C844931'),
            ('R810', 'ERA-3VEB7501V', 'C4332029'),
            ('C141', 'GRM1885C1H222JA01D', 'C77033'),
            ('C178', 'C0603C750F1GACTU', 'C2347797'),
            ('C179', 'MCAST32MSB7226KPNA01', 'C5372271'),
            ('C170', 'C0603C221F5GACAUTO', 'C1864732'),
            ('R183', 'RT0603BRD0719K1L', 'C861184'),
            ]:
        assert (parts[ref]["MPN"],parts[ref]["LCSC"])==(mpn,code)
    for ref,same in {"R184":"R165","C179":"C155","C154":"C809","R157":"R521","R808":"R509","C1410":"C809","R1405":"R1406","U1402":"U202","R164":"R508","R818":"R509","R809":"R512","R132":"R123","R815":"R123","R817":"R813"}.items():
        assert parts[ref]["MPN"]==parts[same]["MPN"] and parts[ref]["LCSC"]==parts[same]["LCSC"]
    assert groups['CRCW06032K00FKEA']==['R126'] and groups['WSL1206R0390FEA']==['R128']
    assert parts['L121']['MPN']=='7443551221' and parts['D122']['MPN']=='BZT52H-A24-QX'
    assert parts['C134']['Footprint']=='RevB:E920_MURATA_GCM21'
    for ref in ('R110','R160','R503','R131','R136','R1205','L151','J1201','U1102','R165','C127','C128'):
        # Only the explicitly re-engineered pair changes its exact rating.
        if ref in ('R131','R136'):
            assert parts[ref]['LCSC']=='C4023968'
        else:
            assert ref in prior[parts[ref]['MPN']]['refs'].split()
    for ref in ('C127','C128'):
        assert (parts[ref]['MPN'],parts[ref]['LCSC'])==('CGA6M1X7S1A336M200AC','C3833292')
    assert {ref for ref,v in parts.items() if v['dnp']}=={'R306','C203','R1006','D1203','R1217'}
    assert groups["GCM1885C1H160FA16J"]==["C811"] and parts["C811"]["LCSC"]=="C20042082"
    assert all(parts[x]["Footprint"]=="RevB:E920_GCM18_C0G" for x in ("C810","C811"))
    assert groups['GRM1885C1H472JA01D']==sorted('C513 C523 C913 C923 C933'.split())
    assert groups['C0603C152F5GACAUTO']==['C132']
    assert groups['C0603C221F5GACAUTO']==['C170']
    assert groups['GRM1885C1H102JA01D']==sorted('C1201 C1202'.split())
    assert not {'LM5164DDAR','LM4030AMF-4.096/NOPB','FMR0H104ZF','RNCF0603TKY4K70','6TPE680MI','TPS22918DBVR'}&groups.keys()
    assert {r for r,v in parts.items() if v.get('Assembly','').startswith('FACTORY_')and not v.get('LCSC')}=={'R812'}
    leads=read(F/'public-leads-HOLD.csv')
    references={l['mpn']:l for l in leads}
    assert len(leads)==len(references)
    assert all(l["identity_refresh"] in ("exact and code visible","exact text only") and
               l["refresh_method"] in ("public search result","public listing") for l in leads)
    unknown={m for m,v in prior.items()if not v['historical_stock']}
    single={m for m,v in prior.items()if v['old_stock_minus_A_floor'].startswith('-')}
    pooled_short={m for m,v in prior.items()if v['old_stock_minus_pool_floor'].startswith('-')}
    assert (len(unknown),len(single),len(pooled_short))==(41,11,13)
    notes={
      'L121':'New 7443551221 22 uH. Confirm C1331247 and seek JLC Global approval for 732-2183-1-ND or -6-ND. Reject superseded 7443551181. Confirm transportation application terms before design-in, pulse, bias, hot DCR, temperature, reel and nozzle.',
      'D122':'BZT52H-A24-QX C7507867. Confirm QX suffix and GJ marking. Reject C-grade BT. Verify polarity, qualification and clamp knee. Global fallback 1727-BZT52H-A24-QXCT-ND or QXDKR-ND.',
      'U151':'TPS57112CQRTERQ1 only, C1855839. Confirm Q1, 7112Q marking, RTE0016F orientation and EP fill/cap. Verify reflow, conditioning and two thermal passes.',
      'R1007':'Four 56 ohm CRCW040256R0FKED C482209, 0402, 1% AEC-Q200. Confirm reel, printed stripe and placement, tombstone qualification, temperature and repetitive pulses. Exclude 47 ohm and 0603 options.',
      'R183':'19.1k 0.1% 25 ppm/K. Confirm C861184, compensation grade and installed drift.',
      'C177':'1.8 nF 50 V C0G 1%. Confirm compensation, Murata GCM automotive suffix and installed drift.',
      'R159':'1.30k C844534. Verify EN timing, Q153 and U154 recovery. Reject 1k.',
      'R166':'680 ohm C844802. Verify logic delay and EN leakage. Reject 2.2k and 620 ohm.',
      'R167':'2.70k C844770. Verify logic threshold and startup. Reject 4.7k.',
      'C178':'75 pF 100 V C0G 1%. Do not substitute 5%. Check leakage and assembled tolerance including board parasitics.',
      'C153':'10 nF C0G 5%, C85973. Verify effective SS capacitance, temperature, leakage and both timing sites.',
      'C154':'100 nF X7R 50 V bootstrap. Check DC bias and capacitance for all bypass uses including C1410.',
      'C134':'Murata GCM2195C1K512FA16J C17345338 5.1 nF 80 V C0G 1% 0805. Confirm release grade, terminations and reflow on dedicated GCM21 land. Reject 0603 and U2J.',
      'U1402':'TPS3808EG33DBVRQ1, C34172507 at U202 and U1402. Verify E and Q1 suffix, DBV orientation and CT open at U1402 only.',
      'R133':'Two 33.2k KOA RN73H1JTTD3322A05 on 1J lands, each in series with a separate 10k W. Confirm C4071841 and drift through thermal cycles.',
      'R1405':'180k 0.1% 10 ppm/K, C860161 at R1405 R1406. Verify both startup divider arms including drift and leakage.',
      'R165':'R165 and R184 parallel. Two CRM2512-FX-4R70ELF. Historical 23 orderable leaves 27 and 77 short. Confirm pulse duty/current share, preorder and Global for updated 50/100.',
      'R503':'36.5k thin-film grade. Yageo R503 only. Historical orderable 49 versus 41 per run and 82 pooled. Requote 16 losses per setup and YAG1644CT-ND via JLC.',
      'R816':'Vishay 40.2k TNPW, 0.1% 25 ppm/K. Keep separate from Yageo R503. Verify assembled drift under temperature and ageing.',
      'F101':'Historical orderable 32 versus 50 net. Quote two setups and inspect fuse fees. Keep separate from 1.25 A F1101.',
      'R160':'R160 only. Historical orderable 76 versus 50 net. Confirm 6.34k 0.1% 10ppm grade.',
      'R131':'47 mOhm WSLP pair at R131/R136. Reject 33 and 39 mOhm carryover. Verify tolerance, package, pulse rating and post-reflow resistance.',
      'R128':'39 mOhm WSL1206 isolation resistor. Reject 20 mOhm carryover. Require Kelvin drop, pulse and hot-path qualification.',
      'R176':'R176 and R177 33 mOhm. Reprice 50 net per setup and verify 100-piece stock plus setup and handling losses.',
      'R126':'2k 1% EN drive. Keep 2.2k reels separate. Check both signs and cold tail at the fitted site.',
      'U802':'TMUX1511PWR PW14. Verify channel isolation, supply steering, Ioff, direction and 20 MHz bus.',
      'U803':'74LVC1G175GV,125 SC-74 SOT457. Verify orientation and 0.95 mm pitch against the six-pad site. Do not fit GW.',
      'U804':'TLV9022QDRQ1 SOIC-8. Check Q1 suffix, comparator polarity, thresholds and cold warning.',
      'D802':'BAV170,215 dual SOT23. Verify common cathode pin 3, leakage and protected-rail current.',
      'U805':'SN74LVC2G17DBVR. Verify dual buffer, DBV6 body, powered-off I/O and pin 1.',
      'R414':'1M. New GNSS bleed shares four older sites. Qualify leakage and post-install drift through retention.',
      'R811':'TNPW06034K53BEEA C2075111. Verify SD veto current and R810 timing. Keep 4.53k, 0.1%, 25ppm separate from R164 and R508. Confirm lower 125mW basis and actual hot derating.',
      'R164':'Retain both 4.70k 1% sites R164 and R508. Reject as substitute for R811.',
      'R104':'Retain 14.7k at R104 only. Superseded R808 variant excluded.',
      'R810':'7.50k 0.1% 25 ppm/K ERA-3VEB7501V. Verify R810 only, Panasonic ERA dedicated reflow land, installed drift, leakage and release.',
      'R818':'22k 1% SD_CLK and SD_POWER_EN pulldowns R818 and R808. Confirm clock integrity, powered-off isolation and combined R509 demand.',
      'R135':'20M RTT032005FTP C332692, 75 V, 1%, 100 ppm/K. Confirm ±4% installed over life, leakage and hysteresis. Preserve original HVCB at R115 and R116 only.',
      'R174':'400k Viking AR05BTCW4003 C3013969, 0805 0.1% 25 ppm/K. Verify R174 only. Do not populate R175 with it.',
      'R175':'232k RT0805BRD07232KL C865315 at R175 only. 0805 0.1% 25 ppm/K. Confirm actual clock limits and drift.',
      'C175':'Nine 22 uF sites, including C179. Require effective capacitance and charging under operating bias for each use.',
      'C806':'New decoupling at C806 through C809. Include all shared loads and attrition in both quotes.',
      'R809':'1k W 2 ppm/K grade at R809. Keep 1% stock separate and qualify six sites.',
      'R812':'JLC Global exact Vishay. Seek Mouser 71-PLTU0805U1003LST5 cut tape or accepted source. Confirm 100k 0.01% 2 ppm/K lead-free e1, application approval and life. Reject SnPb, substitution or automatic 500 reel.',
      'R821':'14.3 ohm after R813. Include R1404. Confirm C1696796 and separate signal paths plus post-install drift.',
      'R156':'2k W, 0.01% 2 ppm/K. Verify exact suffix and post-install life error together with R155.',
      'R153':'100 mOhm 1% 400 mW WSLP. Verify width, 4-terminal process measurement and pulse behavior. Reject old 50 mOhm stock.',
      'R140':'680k EN bias. Confirm 1% and reverse-current behavior. Quote both setups.',
      'R155':'12.7k Y grade 0.01% 5 ppm/K. R155 and R157 in parallel plus R511 and R521. Qualify post-reflow drift, matching and thermal gradients.',
      'R123':'Confirm all eight R123 R132 R185 R813 R815 R817 R819 R820 10k W, 0.01%, 2 ppm/K. Qualify with R122, R138, C139, aging and Kelvin return.',
      'R122':'Confirm 2.49k W, 0.01%, 2 ppm/K. Require assembled divider drift evidence.',
      'R138':'15.8 ohm 0.1% 25 ppm/K 0603. Retire 15 ohm reels and quote exact new suffix.',
      'Q121':'Confirm BSS123Q-7 pinout and charge, threshold and tracking under collapse. SOT-23 exact suffix.',
      'C139':'TDK 39 pF 5% C0G. Do not fit 68 or 22 pF. Confirm exact suffix, production status and any J080AA equivalence in writing.',
      'C135':'150 pF 50 V C0G 1% GCM1885C1H151FA16D C17493705. Verify U123 release and hysteresis.',
      'C810':'470 pF 50 V C0G 1% GCM1885C1H471FA16D C3907937, distinct from C135. Verify SD_REF filtering, startup, exposure and parasitics.',
      'C170':'220 pF 1% C0G automotive grade at C170 only. Check sensitivity, parasitics, drift and logic feedback.',
      'C811':'16 pF 1% 50V C0G 0603 GCM1885C1H160FA16J C20042082. Confirm package, alternate Global intake and monitor loading. Keep separate from C810.',
      'C802':'C802 and C805 KEMET 4.7 nF 1% C0G, C2404500. Keep separate from five 5% Murata sites. Verify installed 9.212 to 9.588 nF and timing.',
      'U801':'Require TPS22917DBVR active-high DBV. Verify CT to VIN and reverse blocking before card test.',
      'C407':'Rear factory insertion after SMT. Confirm polarity, vent, packing, selective solder and restraint.',
      'U121':'Confirm Q1 RNP suffix, EP, filled capped vias, X-ray and loop/thermal limits.',
      'U405':'Verify DBV suffix and hot reverse current with staged enable and an empty GNSS store.',
      'D101':'Confirm top SMT processing, band, X-ray, hot drop, pulse duty and both lots.',
      'J401':'Confirm Hirose application terms, centered origin, signal orientation, latch and mating access for the intended environment.',
      'J1201':'Require GF-A with all 16 contacts on 12 physical SMT lands and four stakes factory soldered. Gauge and mate.',
      'R1205':'Refresh historical loss of 16 per setup and pack multiple. Preserve exact grade.',
      'C127':'Preserve C3833292 pair and preorder lead. Confirm bias, temperature, age and 17-piece historical MOQ.',
      'C162':'Verify actual hot ESR, leakage, inrush and rapid cycling before either lot.',
      'C131':'Confirm polymer grade, measured ESR at temperature and compensation stability.',
      'C140':'New parallel 5 V site. Confirm each 22 uF capacitor under bias and temperature.',
      'C132':'1.5 nF 50 V automotive C0G 1%, C1845657. Verify U121 EN slew and release. Reject 820 pF.',
      'C141':'2.2 nF C77033 5% C0G at the Q121 gate. Confirm pin capacitance.',
      'R134':'2.87k TNPU06032K87AZEN00 C4264229 0.05% 5 ppm/K. Qualify U123 falling and rising thresholds.',
      'R125':'19.1k gate pull-down, TNPU120619K1BZEN00 C4167487 0.1% 5 ppm/K. Confirm suffix, hot leakage and rating.'}
    # Require electrical and application confirmation first. Surface
    # each unmapped MPN next, ahead of the ordinary quantity refresh.
    first=['L121','D122','R812','R133','R123','R821','R816','C802']
    order=first+[r for r in notes if r not in first]
    priority={parts[r]['MPN']:(i,notes[r])for i,r in enumerate(order,1)}
    assert {parts[r]['MPN'] for r in first[2:3]}=={m for m,g in groups.items() if not parts[g[0]]['LCSC']}
    output=[]
    changes=[]
    triage=[]
    for m in sorted(set(prior)|set(groups)):
        hist=old.get(m,{})
        refs=groups.get(m,[])
        prev=sorted(prior.get(m,{}).get('refs','').split())
        origin=prior.get(m,{})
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
        orderable=hist.get('orderable','')
        reason=[]
        if not p['LCSC']:reason.append('no exact code')
        if not stock:reason.append('missing historical balance')
        elif int(stock)<lower:reason.append('historical stock below A')
        elif int(stock)<pooled:reason.append('historical stock below pool')
        if orderable:
            if int(orderable)<lower:reason.append("orderable below A")
            elif int(orderable)<pooled:reason.append("orderable below pool")
        if m=="RT0603BRD0714K7L":
            assert refs==prev==["R104"]
            reason.append("retired R808 substitution control")
        if refs!=prev:reason.append('new exact MPN' if not prev else 'usage change')
        if m in priority:rank,action=priority[m]
        elif not hist:rank,action=60,'New line. Confirm exact suffix, package, grade, lifecycle and JLC intake on both dates.'
        elif not stock or int(stock)<pooled:rank,action=70,'Refresh stock and secure both setups via exact JLC intake.'
        elif refs!=prev:rank,action=80,'Requote changed shared demand and both setup losses.'
        else:rank,action=90,'Refresh availability and quote both builds.'
        if reason:
            lead=references[m]
            assert lead['candidate_code']==p['LCSC'] and lead['source'].startswith('https://') and lead['status']=='HOLD'
            triage.append(dict(rank=rank,mpn=m,reason=' | '.join(reason),E919_refs=' '.join(prev),E920_refs=' '.join(refs),
                historical_stock=stock,historical_orderable=orderable,E919_A_floor=origin.get('A_floor',''),
                public_source=lead['source'],E920_A_floor=lower,E920_pool_floor=pooled,
                action=action,status='HOLD'))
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
    assert Counter(c["change"] for c in changes)=={"usage":22,"retired":13,"new":36}
    assert len(triage)==len(references)==99
    assert all(r["status"]=="HOLD" and r["review_date_UTC"]=="2026-12-21" for r in leads)
    assert references.keys()=={r['mpn']for r in triage if r['E920_refs']}
    assert (unknown|single|pooled_short)&groups.keys() <= {r['mpn']for r in triage}
    assert all(r['assembly'].startswith('FACTORY_')and r['owner_work']=='none'for r in output)
    assert all(r['status']=='HOLD' and not r['approved_intake']and not r['allocation_A']and not r['allocation_B']for r in output)
    for r in output:
        if not r['historical_stock']:
            assert not r['old_stock_minus_A_floor'] and not r['old_stock_minus_pool_floor']
    assert sum(not r['historical_stock'] for r in output)==68
    assert sum(r['per_start'] for r in output if not r['historical_stock'])==93
    assert sum(r['per_start'] for r in output if r['old_stock_minus_A_floor']!='' and r['old_stock_minus_A_floor']<0)==21
    assert [sum(r[k] for r in output) for k in ('A_floor','B_floor','pool_floor')]==[10361,10361,20578]
    assert pooled_short-single=={'0885001.DR','CRM2512-FX-4R70ELF'}
    evidence=read(F/'precision-HOLD.csv')
    by_part={r["mpn"]:r for r in evidence}
    required=[r for r in output if r["refs"].startswith("R") and "/0." in r["grade_as_drawn"]]
    assert len(evidence)==len(required)==len(by_part)==43
    assert sum(r["per_start"] for r in required)==80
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
    print("Matched 43 public precision grades against 80 placements. Installed drift unknown.")
    from offer_review import review
    from process import check
    check(E,parts,save)
    review(E,read,save,output,old)
    save('priority-HOLD.csv',sorted(triage,key=lambda x:(x['rank'],x['mpn'])))
    output.sort(key=lambda r:(r['rank'],r['mpn']))
    assert [r['refs'] for r in output[:4]]==['L121','D122','R812','R133 R814']
    save('lots-HOLD.csv',output)
    save('parts-delta-HOLD.csv',changes)
    assert sum(r['pool_net'] for r in output)==20450
    assert sum(r['A_delta'] for r in changes)==1050
    print('Exact lines',len(output),'changes',dict(Counter(x['change']for x in changes)),
      'no ID',sum(not r['catalog_lead'] for r in output),'stock unknown',sum(not r['historical_stock']for r in output))
    print('Historical floors A/B/pool',*[sum(r[k] for r in output)for k in ('A_floor','B_floor','pool_floor')],
      'dated stock below A/pool',*[sum(r[k]!='' and r[k]<0 for r in output)for k in ('old_stock_minus_A_floor','old_stock_minus_pool_floor')])
    print('399 SMT + 10 factory manual + PA1616D. Two builds on HOLD.')
    # Reject substitution, lost connector zero, assembly drift and DNP loading against the native witness.
    challenges=[('R810','MPN','CRCW06036K80FKEA'),('R810','Footprint','RevB:E912_CRCW_0603'),('R1007','MPN','CRCW040247R0FKED'),('R1008','LCSC','C844179'),
        ('R1009','Footprint','RevB:R_0603_1608Metric'),('R1010','Assembly','OWNER'),('R125', 'MPN', 'RT1206BRD0718KL'),
        ('R132', 'MPN', 'RT0603BRD0710KL'),
        ('R134', 'MPN', 'RT0603BRD0711KL'),
        ('R812', 'MPN', 'TNPW0603182KBEEA'),
        ('R813', 'MPN', 'RNCF0603TKY10K0'),('R813','MPN','RNCF0603TKY9K09'),
        ('R812','MPN','RNCF0805TKY100K'),('R814','MPN','RNCF0603TKY43K2'),('R133','MPN','RNCF0603TKY43K2'),
        ('R816','MPN','TNPW060336K5BEEA'),('R817','MPN','RNCF0603TKY9K09'),('R185','Assembly','OWNER'),
        ('R819','dnp',True),('R820','MPN','RNCF0603TKY10K0'),('R821','MPN','RNCF0603TKW1K00'),
        ('C802','MPN','GRM1885C1H472JA01D'),('C805','MPN','GRM1885C1H472JA01D'),
        ('R814', 'MPN', 'TNPW060336K5BEEA'),
        ('R815', 'MPN', 'RNCF0603TKW4K70'),
        ('R817', 'MPN', 'RNCF0603TKY4K99'),
        ('R1405','MPN','RT0603BRD07180KL'), ('R1406','LCSC','C855970'),
                    ('U1402','Assembly','OWNER'), ('C1410','dnp',True), ('R808','MPN','RT0603BRD0714K7L'),
                    ('U151','MPN','LM63625DQPWPRQ1'),('C153','MPN','GCM188R71H104KA57D'),
                    ('R159', 'MPN', 'CRCW06031K00FKEA'),
                    ('R166', 'MPN', 'CRCW06032K20FKEA'),
                    ('R167', 'MPN', 'CRCW06034K70FKEA'),
                    ('R164', 'MPN', 'CRCW06036K80FKEA'),
                    ('C134', 'MPN', 'GRM1885C1H332JA01D'),
                    ('C141', 'MPN', 'GRM1885C1H102JA01D'),
                    ('C177', 'MPN', 'C0603C222F5GACTU'),
                    ('R183','LCSC','C861257'),('R183','MPN','RT0603BRD0716K5L'),('R183','MPN','TNPU120619K1BZEN00'), ('C177','Assembly','OWNER'),
                    ('C178','dnp',True), ('C179','LCSC','C855970'), ('R157','MPN','RNCF0603TKW4K70'),
                    ('R174','LCSC','C860161'),('C170','MPN','C0603C331F5GACAUTO'),
                    ('C134','MPN','GRM1885C1H102JA01D'),('R125','MPN','ERA-8AEB1872V'),
                    ('R175','MPN','RT0603BRD0725K5L'), ('C154','dnp',True),
                    ('R155','MPN','RNCF0603TKY4K70'),('F1','MPN','430451202'),('C407','Assembly','OWNER'),
                    ('C203','dnp',False),('U121','LCSC','C477928'),('R123','SupplierMPN','RNCF0603TKW10K0 '),('U801','MPN','TPS22918DBVR'),('C170','Assembly','OWNER'),
                    ('C170','MPN','C0603C331J5GACTU'),('C802','MPN','C0603C102F5GACAUTO'),
                    ('R156','MPN','RNCF0603TKY2K00'),('R153','MPN','WSLP0603R0500FEA'),
                    ('R175','MPN','RT0603BRD0727K4L'),('R140','LCSC','C137691'),('R809','MPN','CRCW06031K00FKEA'),('R814','LCSC','C860161'),('R131','LCSC','C4096563'),('L121','MPN','7443551181'),('D122','MPN','BZT52H-C24-Q'),
                    ('R131','MPN','WSLP0603R0330FEA'),('R136','LCSC','C1517467'),('R128','MPN','WSL1206R0200FEA'),
                    ('R126','MPN','CRCW06032K20FKEA'),('U803','MPN','74LVC1G175GW,125'),
                    ('C139','MPN','GRM1885C1H680JA01D'),('R808','MPN','CRCW060310K0FKEA'),('R810','MPN','CRCW060310K0FKEA'),
                    ('R812','MPN','RT0603BRB07180KL'),('R818','MPN','CRCW0603100KFKEA'),('R301','dnp',True),('R813','MPN','RN73C2A6K34BTDF '),('D802','MPN','BAV199,215'),
                    ('U805','Assembly','OWNER'),('C141','MPN','GRM1885C1H472JA01D')]
    challenges.extend([('R133', 'MPN', 'RT0603BRB07178KL'),
                       ('R134', 'MPN', 'RN73C1J11KBTG'),
                       ('C134', 'MPN', 'C0603X472F5GACAUTO'),
                       ('R135', 'MPN', 'HVCB0603FDD20M0'),
                       ('C132', 'MPN', 'C0603X821F5GACAUTO'),
                       ('C134', 'MPN', 'GRM1885C1H562JA01D'),
                       ('C135', 'MPN', 'C0603C221F5GACAUTO'),
                       ('C810','MPN','GCM1885C1H151FA16D'),('D122','MPN','BZT52H-C24-QX'),
                       ('C134','MPN','C0603C512F5GACTU'),('C134','LCSC','C3875578'),
                       ('C134','Footprint','RevB:C_0603_1608Metric'),
                       ('L121','LCSC',''),('D122','LCSC',''),('C810','LCSC','C17493705'),
                       ('C810','MPN','C0603C221F5GACAUTO'),('R184','MPN','CRM2512-FX-2R20ELF'),
                       ('R135', 'MPN', 'CRCW06031M50FKEA'),
                       ('C135', 'MPN', 'GRM1885C1H220JA01D'),
                       ('R175', 'MPN', 'AR05BTCW4003'),
                       ("R166","MPN","CRCW0603620RFKEA"),("R133","MPN","RT0603BRB07180KL"),
                       ("C134","MPN","C1608C0G2A682J080AC")])
    # 10k W now belongs on R813 only with the new upper and return legs.
    assert parts["R813"]["MPN"]=="RNCF0603TKW10K0"
    challenges.extend([("R813","MPN","RNCF0603TKW10K0 "),
       ("R812","MPN","RN73H2ATTD1003A05"),("R812","MPN","PLTU0805U1003LBT5"),
       ("C811","MPN","CBR06C160F5GAC"),("C810","Footprint","RevB:C_0603_1608Metric")])
    challenges.extend([("R811","MPN","CRCW06034K70FKEA"),("R811","LCSC","C844931"),
                       ("R811","Footprint","RevB:R_0603_1608Metric"),("R816","Footprint","RevB:R_0603_1608Metric")])
    for ref,k,v in challenges:
        bad={**parts,ref:{**parts[ref],k:v}}
        try:validate(bad,xml)
        except AssertionError:continue
        raise AssertionError((ref,k,'unexpected acceptance'))
    duplicate=copy.deepcopy(xml)
    duplicate.find('components').append(copy.deepcopy(xml.find('components/comp')))
    try:validate(parts,duplicate)
    except AssertionError:pass
    else:raise AssertionError('duplicate reference')
    assert len(challenges)==119
    print(len(challenges)+1,'population mutations refused.')
if __name__=='__main__':
    if not __debug__ or sys.argv[1:] not in ([],['--write']):raise SystemExit('Run unoptimized with optional --write')
    refresh()

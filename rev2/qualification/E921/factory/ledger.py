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
def check_url(ref,p):
    """Do not let copied catalog links direct an operator to a different part."""
    route,url,code=p['ProcurementRoute'],p['ProcurementURL'],p['LCSC']
    by_site={
        'D122':('C7507867','JLC_LIBRARY_RECHECK','8598932'),
        'C407':('C2620686','JLC_INTAKE_UNCONFIRMED','2712583'),
        'L121':('C1331247','JLC_GLOBAL_RECHECK','1421526')}
    if ref in by_site:
        wanted,channel,page=by_site[ref]
        assert (code,route,url)==(wanted,channel,'https://item.szlcsc.com/'+page+'.html'),ref
    elif route=='JLC_GLOBAL':
        assert url=='https://jlcpcb.com/user-center/smtPrivateLibrary/orderParts/?global=1',ref
    else:
        assert route in ('JLC_LIBRARY','JLC_LIBRARY_RECHECK','JLC_PREORDER') and code,ref
        assert re.fullmatch(r'https://jlcpcb\.com/partdetail/(?:[A-Za-z0-9_+-]+/)?'+re.escape(code),url),ref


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
        assert len(fields)==len(c.findall('fields/field')), (ref,'duplicate field')
        assert c.findtext('footprint')==p['Footprint'] and c.findtext('value')==p['Value']
        assert all(fields.get(k,'')==p.get(k,'') for k in ['Assembly','SupplierMPN','MPN','Manufacturer','LCSC','ProcurementURL','ProcurementRoute'])
        assert p['Reference']==ref and p['dnp']==('dnp'in tags)
        a=p.get('Assembly')
        if p['dnp'] or 'exclude_from_bom' in tags:
            assert a not in ['FACTORY_SMT','FACTORY_THT','OWNER']
            continue
        counts[a]+=1
        if a=='OWNER':
            assert p['ProcurementRoute']=='LOCAL_INSTALL' and p['ProcurementURL']=='https://www.gtop-tech.com/'
            assert (ref,p['MPN'])==('U401','PA1616D')
            continue
        assert a in ('FACTORY_SMT','FACTORY_THT')
        check_url(ref,p)
        m=p['MPN']
        assert m==p['SupplierMPN'] and m==m.strip() and m and p['Manufacturer'].strip(),ref
        normalized=''.join(unicodedata.normalize('NFKC',m).split()).upper()
        assert canonical.setdefault(normalized,m)==m and normalized==m.upper(),ref
        key=(p['Manufacturer'],p['LCSC'],a)
        assert not key[1] or re.fullmatch('C[1-9][0-9]*',key[1]),ref
        assert identity.setdefault(m,key)==key,m
        if key[1]:assert codes.setdefault(key[1],m)==m,key
        groups[m].append(ref)
    assert counts==dict(FACTORY_SMT=440,FACTORY_THT=10,OWNER=1),counts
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
    assert len(prior)==len(priorrows)==163 and len(groups)==217
    assert groups["CRCW040256R0FKED"]==["R1007","R1008","R1009","R1010"]
    assert all(parts[r]["LCSC"]=="C482209" and parts[r]["Footprint"]=="RevB:E920_CRCW0402"
               for r in groups["CRCW040256R0FKED"])
    assert set(groups)-set(prior)=={
        'RU73X2A20KLTDF','RNCF0603TKW499R','RNCF0805TKW16K0',
        'TNPW060333K2BEEA', 'CRCW08053R30FKEAHP', '74AUP1G97GW,125',
        '7443551221', '74AUP1G06GW,125', '74AUP1G14GW,125', '74AUP1G175GW,125',
        '74AUP1G17GW,125', '74AUP2G17GW,125', '74LVC1G175GV,125', 'AR05BTCW4003',
        'BAV170,215', 'BZT52H-A24-QX', 'C0603C221F5GACAUTO', 'C0603C750F1GACTU',
        'C0603X472F5GACAUTO', 'C1210C224J3GACAUTO', 'CGA3E2C0G1H390JT0Y0N', 'CRCW040256R0FKED',
        'CRCW0603150RFKEAHP', 'CRCW0603220RFKEAHP', 'CRCW06032K00FKEA', 'TNPW06032K32BEEA',
        'CRCW060347R0FKEA', 'TNPW0603619RBEEA', 'CRCW120620R0FKEAHP', 'TNPW06037K68BEEA',
        'TNPW0603110KBEEA', 'TNPW060368K1BEEA', 'RT0603BRD07470KL', 'TLV4041R5DBVR', 'TNPW060319K6BEEA',
        'GCM1885C2A151FA16D', 'GCM1885C2A160FA16D', 'GCM1885C1H182FA16D','SDT15150VP5-7', 'GCM1885C2A270FA16D',
        'GCM1885C2A471FA16D', 'GCM1885C2A330FA16J', 'GCM2195C1K512FA16J', 'GCM31C5C1H823FA16L',
        'RNCF0603TKW4K99', 'GRM1885C1H222JA01D', 'PLTU0805U1003LST5', 'RN73H1JTTD3322A05', 'RT0603WRB0714R3L', 'RT0603BRD0719K1L',
        'RT0603BRD0747KL', 'RT0805BRD07232KL', 'RTT032005FTP', 'TLV9022QDRQ1',
        'TMUX1511PWR', 'TNPU06032K87AZEN00', 'TNPU120619K1BZEN00', 'TNPW0603180KBEEA',
        'TNPW06031K05BEEA', 'TNPW06031K13BEEA', 'TNPW060322K6BEEA', 'RN73H1JTTD4072A05',
        'TNPW06034K42BEEA', 'TNPW06034K53BEEA', 'TNPW060353K6BEEA', 'TNPW060390K9BEEA',
        'TPS389025QDSERQ1', 'TPS57112CQRTERQ1', 'TS3USB221AQRSERQ1', 'WSL1206R0390FEA',
        'WSLP0603R0470FEA','GCM188R71E474KA64D'}
    assert set(prior)-set(groups)=={'SDT15150VP5-13D',
        'RNCF0805TKW10K0',
        '7443551181', 'BZT52H-C24-QX', 'C0603C331F5GACAUTO', 'CRCW06031M50FKEA',
        'CRCW060322K0FKEA', 'CRCW06036K80FKEA', 'GRM1885C1H220JA01D', 'GRM1885C1H680JA01D',
        'LM63625DQPWPRQ1', 'RNCF0603TKW4K70', 'RT0603BRB07180KL', 'RT0603BRD0710KL',
        'GRM32ER71A476KE15L', 'RT0603BRD0711KL', 'RT1206BRD0718KL', 'WSL1206R0200FEA'}
    assert parts['R810']['Footprint']=='RevB:E920_TNPW_0603'
    assert groups['CGA3E2C0G1H390JT0Y0N']==['C139'] and parts['C139']['LCSC']=='C445758'
    assert groups['WSLP0603R0470FEA']==['R131','R136'] and groups['WSLP0603R0330FEA']==['R176','R177']
    assert groups['RN73C2A6K34BTDF']==['R160'] and groups['RT0603BRD0736K5L']==['R503']
    assert groups['RN73H1JTTD4072A05']==['R816'] and parts['R816']['LCSC']=='C4088877'
    assert parts['R816']['Footprint']=='RevB:E920_RN73H_1J' and parts['R816']['Value']=='40.7k /0.05% 5ppm'
    assert groups["TNPW06034K53BEEA"]==["R811"] and parts["R811"]["LCSC"]=="C2075111"
    assert groups["CRCW06034K70FKEA"]==["R508"]
    assert all(parts[r]["Footprint"]=="RevB:E920_TNPW_0603" for r in ("R829","R830","R809","R811","R826","R827","R159","R166","R167","R164","R808","R204","R1405","R1406","R1104","R201","R416"))
    assert groups['TNPW06031K05BEEA']==['R809'] and parts['R809']['LCSC']=='C1870311'
    assert groups['RNCF0603TKW1K00']==['R1403']
    assert groups['PTFR0603Q1K00N9']==['R163','R203']
    assert groups['SDT15150VP5-7']==['D101'] and parts['D101']['LCSC']=='C7357199'
    assert 'R1407' in groups['CRCW06031K00FKEA'] and len(groups['CRCW06031K00FKEA'])==18
    assert parts['R203']['Footprint']=='RevB:E921_PTFR_0603' and parts['R203']['LCSC']=='C23067434'
    assert parts['R1407']['Footprint']=='RevB:E921_CRCW_0603' and parts['R1407']['LCSC']=='C844920'
    for mpn,code,foot,sites in (
        ("RU73X2A20KLTDF","C4047073","E920_RU73X_2A",["R511","R521"]),
        ("RNCF0603TKW499R","C2601957","R_0603_1608Metric",["R512","R514","R522","R524"]),
        ("RNCF0805TKW16K0","C7293491","R_0805_2012Metric",["R513","R523"]),
        ("RT0603WRB0714R3L","C3946734","R_0603_1608Metric",["R1404"])):
        assert groups[mpn]==sites
        for site in sites:
            q=parts[site]
            assert q["LCSC"]==code and q["Footprint"]=="RevB:"+foot
            assert q["ProcurementRoute"]=="JLC_LIBRARY_RECHECK"
            assert q["ProcurementURL"]=="https://jlcpcb.com/partdetail/"+code
    assert parts['R822']['Footprint']=='RevB:E920_CRCW0603HP'
    assert groups['CRCW0603150RFKEAHP']==['R822'] and parts['R822']['LCSC']=='C843917'
    assert groups['CRCW060310R0FKEA']==['R106','R1125'] and parts['R807']['LCSC']=='C511383'
    assert groups['CRCW060322R0FKEA']==['R1203','R1204']
    assert groups['CRCW060347R0FKEA']==['R807'] and parts['R807']['Footprint']=='RevB:E912_CRCW_0603'
    assert groups['TS3USB221AQRSERQ1']==['U806'] and parts['U806']['LCSC']=='C181564'
    assert parts['U806']['Footprint']=='RevB:E920_RSE0010A' and parts['C812']['Footprint']=='RevB:E920_MURATA_1608'
    assert groups["PLTU0805U1003LST5"]==["R812"] and parts["R812"]["Footprint"]=="RevB:E920_PLTU0805"
    assert groups["RN73H1JTTD3322A05"]==["R133","R814"]
    assert all(parts[x]["Footprint"]=="RevB:E920_RN73H_1J" and parts[x]["LCSC"]=="C4071841" for x in ("R133","R814"))
    assert groups["RT0603WRB0714R3L"]==["R1404"]
    assert groups["RNCF0603TKW4K99"]==["R1401"] and parts["R1401"]["Footprint"]=="RevB:E95_R1401"
    assert groups["RNCF0603TKY4K99"]==["R162"] and parts["R162"]["LCSC"]=="C3942722"
    for r in ("R1401",):
        assert parts[r]["ProcurementRoute"]=="JLC_GLOBAL" and parts[r]["LCSC"]==""
        assert parts[r]["ProcurementURL"]=="https://jlcpcb.com/user-center/smtPrivateLibrary/orderParts/?global=1"
    assert parts["R1404"]["Footprint"]=="RevB:R_0603_1608Metric"
    assert groups["CPF0603B14R3E1"]==["R821"] and parts["R821"]["LCSC"]=="C1696796"
    assert groups["C0603X472F5GACAUTO"]==["C802","C805"] and parts["C802"]["LCSC"]=="C2404500"
    assert groups["TNPU06032K87AZEN00"]==["R134"] and parts["R134"]["LCSC"]=="C4264229"
    assert groups["TNPU120619K1BZEN00"]==["R125"] and parts["R125"]["LCSC"]=="C4167487"
    assert groups["RNCF0603TKW10K0"]==["R123","R132","R185","R813","R815","R817","R819","R820"]
    assert groups["AR05BTCW4003"]==["R174"] and parts["R174"]["LCSC"]=="C3013969"
    assert groups["RT0603BRD0727K4L"]==["R1213","R501","R531"]
    assert 'RT0603BRB07180KL' not in groups
    assert groups["RNCF0805TKY12K7"]==["R155","R157"]
    assert parts["U151"]["Footprint"]=="RevB:E920_RTE0016F"
    for ref,mpn,code in [
            ('U202', 'TPS389025QDSERQ1', 'C2066931'),
            ('U1402', 'TPS3808EG33DBVRQ1', 'C34172507'),
            ('C210', 'GCM31C5C1H823FA16L', 'C17220368'),
            ('C1409', 'C1210C224J3GACAUTO', ''),
            ('C1412', 'GCM1885C2A330FA16J', 'C1864649'),
            ('C816', 'GCM1885C2A270FA16D', 'C2176861'),
            ('C1415','GCM1885C2A270FA16D','C2176861'),
            ('Q1402', 'DMG2302UKQ-7', 'C5224573'),
            ('R1405', 'TNPW0603180KBEEA', 'C2075825'),
            ('R1406', 'TNPW060390K9BEEA', 'C4100135'),
            ('R1408', 'RT0603BRD0747KL', 'C326725'),
            ('R1409', 'CRCW120620R0FKEAHP', 'C844424'),
            ('R826', 'TNPW060333K2BEEA', 'C2075328'),('R830','TNPW060319K6BEEA',''),
            ('R204', 'TNPW060312K0BEEA', 'C844057'),
            ('R808', 'TNPW060353K6BEEA', 'C1854563'),
            ('R828', 'CRCW0603220RFKEAHP', 'C313707'),
            ('R508', 'CRCW06034K70FKEA', 'C844931'),
            ('U151', 'TPS57112CQRTERQ1', 'C1855839'),
            ('C153', 'GRM1885C1H103JA01D', 'C85973'),
            ('C154', 'GCM188R71H104KA57D', 'C85864'),
            ('C177', 'GCM1885C1H182FA16D', 'C17318160'),
            ('R159', 'TNPW06031K13BEEA', ''),
            ('R166', 'TNPW0603619RBEEA', ''),
            ('R133', 'RN73H1JTTD3322A05', 'C4071841'),
            ('R134', 'TNPU06032K87AZEN00', 'C4264229'),
            ('C134', 'GCM2195C1K512FA16J', 'C17345338'),
            ('C810', 'GCM1885C2A471FA16D', 'C882573'),
            ('D122', 'BZT52H-A24-QX', 'C7507867'),
            ('L121', '7443551221', 'C1331247'),
            ('C132', 'C0603C152F5GACAUTO', 'C1845657'),
            ('R135', 'RTT032005FTP', 'C332692'),
            ('C135', 'GCM1885C2A151FA16D', 'C2176758'),
            ('R175', 'RT0805BRD07232KL', 'C865315'),
            ('R167', 'TNPW06032K32BEEA', ''),
            ('R164', 'TNPW06034K42BEEA', 'C2075687'),
            ('R810', 'TNPW06037K68BEEA', 'C2075625'),
            ('R416','TNPW0603110KBEEA','C2075212'),
            ('U1404','TLV4041R5DBVR','C2873273'),
            ('R829','TNPW060368K1BEEA',''), ('R831','RT0603BRD07470KL','C705778'),
            ('C141', 'GRM1885C1H222JA01D', 'C77033'),
            ('C178', 'C0603C750F1GACTU', 'C2347797'),
            ('C179', 'MCAST32MSB7226KPNA01', 'C5372271'),
            ('C170', 'C0603C221F5GACAUTO', 'C1864732'),
            ('R183', 'RT0603BRD0719K1L', 'C861184'),
            ]:
        assert (parts[ref]["MPN"],parts[ref]["LCSC"])==(mpn,code)
    assert parts["R415"]["Footprint"]=="RevB:E920_CRCW0805HP"
    assert groups["CRCW08053R30FKEAHP"]==["R415"] and parts["R415"]["LCSC"]=="C313912"
    assert len(groups["MCAST32MSB7226KPNA01"])==11
    assert groups["TNPW0603100KBEEA"]==["R1206","R1212","R1215"]
    assert groups["TNPW0603110KBEEA"]==["R416"] and groups["TNPW060368K1BEEA"]==["R829"]
    assert groups["TNPW060333K2BEEA"]==["R826"] and groups["TNPW060319K6BEEA"]==["R830"]
    assert groups["TLV4041R5DBVR"]==["U1404"] and parts["U1404"]["Footprint"]=="RevB:E912_TI_DBV0005A"
    assert parts["R831"]["Footprint"]=="RevB:R_0603_1608Metric"
    for i,m,code,land in [('U406','74AUP1G97GW,125','','SOT363_2'),('U805','74AUP2G17GW,125','C546099','SOT363_2'),('U1403','74AUP1G17GW,125','C545626','SOT353_1'),('U809','74AUP1G06GW,125','C554919','SOT353_1'),('U807','74AUP1G175GW,125','C545618','SOT363_2'),('U808','74AUP1G14GW,125','C545594','SOT353_1')]:
        assert groups[m]==[i] and parts[i]['LCSC']==code and parts[i]['Footprint']=='RevB:E920_'+land
    assert groups["TNPW060322K6BEEA"]==["R509","R532","R818"]
    assert "C505" not in parts and "C506" not in parts
    assert groups["GCM188R71E474KA64D"]==["C502"]
    assert (parts["C502"]["Footprint"],parts["C502"]["LCSC"])==("RevB:E920_MURATA_1608","C161219")
    for ref,same in {"C501":"C801","C533":"C503","R531":"R501","R532":"R509",
                     "C534":"C902","C535":"C902","C536":"C902","C537":"C902"}.items():
        assert all(parts[ref][k]==parts[same][k] for k in ("Footprint","LCSC","MPN"))
    for ref,same in {"C408":"C151","C410":"C1413","C1414":"C1413","C411":"C151","C813":"C812","C814":"C812","C815":"C812","R184":"R165","C179":"C155","C154":"C809","R157":"R155","C1413":"C809","C1410":"C809","C211":"C210","C212":"C210","R827":"R914","R201":"R204","C1411":"C132","R1407":"R154","R203":"R163","Q1401":"Q121","R204":"R1104","R818":"R509","C812":"C809","R132":"R123","R815":"R123","R817":"R813"}.items():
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
    assert groups["GCM1885C2A160FA16D"]==["C811"] and parts["C811"]["LCSC"]=="C17345794"
    assert all(parts[x]["Footprint"]=="RevB:E920_GCM18_C0G" for x in ("C810","C811","C1412","C816","C1415"))
    assert groups['GRM1885C1H472JA01D']==sorted('C513 C523 C913 C923 C933'.split())
    assert groups['C0603C152F5GACAUTO']==['C132','C1411']
    assert groups['C0603C221F5GACAUTO']==['C170']
    assert groups['GRM1885C1H102JA01D']==sorted('C1201 C1202'.split())
    assert not {'LM5164DDAR','LM4030AMF-4.096/NOPB','FMR0H104ZF','RNCF0603TKY4K70','6TPE680MI','TPS22918DBVR'}&groups.keys()
    assert {r for r,v in parts.items() if v.get('Assembly','').startswith('FACTORY_')and not v.get('LCSC')}=={'R812','C1409','U406','R159','R166','R167','R829','R830','R1401'}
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
      'C501':'C599861 KEMET C0805C106J8RACAUTO. Confirm shared C1408 C501 C801, dVdT charge and discharge limits. Do not fit 47 uF.',
      'C533':'C513766 Samwha CS2012X7R475K250NRE. Confirm 4.7 uF X7R 25 V effective alongside C501, temperature and age.',
      'C534':'C161212 GCM188R71C105KA64D. Four added rear parts C534 through C537 at headers. Confirm step envelope, 0.35-1.47 uF effective at each, support and retained joints.',
      'C502':'C161219 GCM188R71E474KA64D. 470 nF 25 V X7R 0603. Reject old 100 nF assignment. Confirm inrush, optional Global intake and exact suffix.',
      'C504':'C138687 Samsung CL32B106KBJNNNE remaining three sites. Confirm pooled replenishment or exact Global. C505 C506 absent.',
      'R531':'27.4k RT0603BRD0727K4L. Confirm added OIL_ON top, service threshold at private RTN and tolerance under heat.',

      'U1403':'Nexperia 74AUP1G17GW,125 C545626. Verify pJ mark and SOT353-1 orientation. Confirm sensor dump drive and propagation.',
      'Q1402':'DMG2302UKQ-7 C5224573. Verify Q suffix, gate limits, SOA, dump pulses, hot turn-off and residual voltage. Exclude non-Q substitute.',
      'C816':'27 pF 100 V C0G 1% GCM1885C2A270FA16D C2176861. Verify SD_PERMISSION at C816 and RUN_DIV at C1415 separately, including part, placement and measurement. Confirm active D suffix, 4000 reel split and lifecycle. No J substitution.',
      'C1412':'33 pF 100 V C0G 1% GCM1885C2A330FA16J C1864649. Verify node load, enable delay and fixture burden.',
      'C1409':'JLC Global C1210C224J3GACAUTO. Seek 399-20348-1-ND. Verify automotive suffix, 220 nF C0G 25 V 5%, orientation to flex, terminal fit and residual charge.',
      'C210':'Three 82 nF C0G 1% 50 V GCM31C5C1H823FA16L C17220368 at C210 to C212. Confirm 75 net per setup and 150 pooled before loss. Check 246 nF effective within 2% and CT leakage. Reject suffix changes.',
      'U202':'TPS389025QDSERQ1 C2066931. Confirm Q1, DSE0006A pin 1 and split mask geometry. Verify CT leakage, MR timing and 2.40 V backup threshold.',
      'R204':'Three 12k TNPW C844057 at R201, R204 and R1104. Confirm reset pull-up current, release, installed drift and both setups.',
      'R1409':'20 ohm CRCW120620R0FKEAHP C844424. Confirm exact pulse rating, HP suffix, warm discharge and repeated pulses.',
      'R1408':'47k 0.1% 25ppm RT0603BRD0747KL C326725. Confirm dump slew and timing over temperature.',
      'R1406':'90.9k 0.1% 25ppm TNPW C4100135. Verify sensor enable thresholds, leakage, qualification and timing.',
      'R828':'220 ohm CRCW0603220RFKEAHP C313707. Confirm HP suffix and SD permission damping.',
      'R808':'53.6k 0.1% TNPW C1854563. Verify effective SD request pulldown, aggregate leakage and bias under supervisor reset.',
      'R508':'Keep 4.7k 1% C844931 here only. Do not place at R164.',
      'L121':'New 7443551221 22 uH. Confirm C1331247 and seek JLC Global approval for 732-2183-1-ND or -6-ND. Reject superseded 7443551181. Confirm transportation application terms before design-in, pulse, bias, hot DCR, temperature, reel and nozzle.',
      'D122':'BZT52H-A24-QX C7507867. Confirm QX suffix and GJ marking. Reject C-grade BT. Verify polarity, qualification and clamp knee. Global fallback 1727-BZT52H-A24-QXCT-ND or QXDKR-ND.',
      'U151':'TPS57112CQRTERQ1 only, C1855839. Confirm Q1, 7112Q marking, RTE0016F orientation and EP fill/cap. Verify reflow, conditioning and two thermal passes.',
      'R1007':'Four 56 ohm CRCW040256R0FKED C482209, 0402, 1% AEC-Q200. Confirm reel, printed stripe and placement, tombstone qualification, temperature and repetitive pulses. Exclude 47 ohm and 0603 options.',
      'R183':'19.1k 0.1% 25 ppm/K. Confirm C861184, compensation grade and installed drift.',
      'C177':'1.8 nF 50 V C0G 1%. Confirm compensation, Murata GCM automotive suffix and installed drift.',
      'R159':'1.13k TNPW 0.1% 25ppm. Seek DigiKey 541-3604-1-ND via JLC Global. Verify EN timing, Q153 and U154 recovery. Reject 1k or 1% CRCW.',
      'R166':'619 ohm, JLC Global via 541-TNPW0603619RBEEACT-ND. Verify logic delay and EN leakage. Reject 2.2k and 620 ohm.',
      'R167':'2.32k, JLC Global via TNP2.32KAACT-ND. Verify logic threshold and startup. Reject 4.7k.',
      'C178':'75 pF 100 V C0G 1%. Do not substitute 5%. Check leakage and assembled tolerance including board parasitics.',
      'C153':'10 nF C0G 5%, C85973. Verify effective SS capacitance, temperature, leakage and both timing sites.',
      'C154':'100 nF X7R 50 V bootstrap. Check DC bias and capacitance for all bypass uses including C1410 and C1413.',
      'C134':'Murata GCM2195C1K512FA16J C17345338 5.1 nF 80 V C0G 1% 0805. Confirm release grade, terminations and reflow on dedicated GCM21 land. Reject 0603 and U2J.',
      'U1402':'TPS3808EG33DBVRQ1 C34172507 at U1402 only. Confirm E and Q1 suffixes, DBV orientation, open CT, MR response and SENSE trip at 3.07 V.',
      'R133':'Two 33.2k KOA RN73H1JTTD3322A05 on 1J lands, each in series with a separate 10k W. Confirm C4071841, TCR over cold start to the hot limit, installed drift through thermal cycles and reel trace. Separate 33.2k from unmarked R816 40.7k.',
      'R1405':'180k 0.1% 25ppm TNPW C2075825. Verify both startup divider arms including drift and leakage. Exclude Yageo.',
      'R165':'R165 and R184 parallel. Two CRM2512-FX-4R70ELF. Historical 23 orderable leaves 27 and 77 short. Confirm pulse duty/current share, preorder and Global for updated 50/100.',
      'R503':'36.5k thin-film grade. Yageo R503 only. Historical orderable 49 versus 41 per run and 82 pooled. Requote 16 losses per setup and YAG1644CT-ND via JLC.',
      'R826':'TNPW060333K2BEEA 33.2k 0.1% C2075328 at R826. Verify SD_PERMISSION with C816 and board capacitance, isolation under brownout and leakage. Reject 40.2k, 24.9k and 25.5k.',
      'R816':'KOA 40.7k RN73H1JTTD4072A05 C4088877 R816, 0.05% 5 ppm/K. Confirm TCR across cold and hot service, joint and life drift, automated 1J placement and trace. Reject the 33.2k R133/R814 reel, A10 and retired Vishay 40.2k.',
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
      'U805':'Nexperia 74AUP2G17GW,125 C546099. Confirm pV mark, SOT363-2 orientation, both Schmitt thresholds, propagation and edge slew. Reject DBV replacement.',
      'R414':'1M. New GNSS bleed shares four older sites. Qualify leakage and post-install drift through retention.',
      'R827':'1k TNPW06031K00BEEA C844891, shared with R914 R924 R934. Verify RUN to MR delay and installed life stability.',
      'R811':'TNPW06034K53BEEA C2075111 at R811 only. Verify SD veto current and R810 timing. Keep 4.53k, 0.1%, 25ppm separate from R164 and R508. Confirm lower 125mW basis and actual hot derating.',
      'R164':'4.42k TNPW C2075687 0.1% 25ppm. Reject superseded 4.7k at R164. Verify EN margin and reset hysteresis.',
      'R104':'Retain 14.7k at R104 only. Superseded R808 variant excluded.',
      'R810':'7.68k 0.1% 25 ppm/K TNPW06037K68BEEA C2075625. Verify larger TNPW reflow land, both tolerances, leakage and release. Do not reuse 7.50k Panasonic ERA.',
      'U1404':'TLV4041R5DBVR C2873273. Check push-pull, non-inverting, mark 23XT, NC at 3 and DBV0005A. Reject inverting, open-drain and threshold substitutions. Confirm application at extremes, RUN orphan isolation and POR.',
      'R829':'68.1k TNPW060368K1BEEA. Request JLC Global via 541-3702-1-ND. Reject the R416 reel and check hysteresis with C1415.',
      'R830':'19.6k TNPW060319K6BEEA. Request JLC Global via 541-3601-1-ND. Verify the RUN_DIV return and reject the 31.6k reel.',
      'R831':'470k RT0603BRD07470KL C705778. Separate from R1408 RT0603BRD0747KL. Include contamination and bias drift at RUN_DIV. Seek Global split tape if preorder unavailable.',
      'R818':'22.6k TNPW 0.1% 25ppm R509, R532 and R818. Confirm OIL_ON floor, combined demand, clock integrity and powered-off isolation. Exclude R808.',
      'R135':'20M RTT032005FTP C332692, 75 V, 1%, 100 ppm/K. Confirm ±4% installed over life, leakage and hysteresis. Preserve original HVCB at R115 and R116 only.',
      'R174':'400k Viking AR05BTCW4003 C3013969, 0805 0.1% 25 ppm/K. Verify R174 only. Do not populate R175 with it.',
      'R175':'232k RT0805BRD07232KL C865315 at R175 only. 0805 0.1% 25 ppm/K. Confirm actual clock limits and drift.',
      'C175':'Eleven 22 uF sites, including C179, C408 and C411. Require effective capacitance and charging under operating bias for each use.',
      'C806':'New decoupling at C806 through C809 and C812 to C815. Check SD rail turn-off with the additional load. Include all shared loads and attrition in both quotes.',
      'R511':'20k RU73X2A20KLTDF at R511 and R521. Require the TE land and 0.01% 2 ppm/K. Check loading, port decay and input clamps.',
      'R513':'16k W 0.01% 2 ppm/K feedback, R513 and R523. Verify op-amp settling and signed gain after mounting.',
      'R1403':'1k W 2 ppm/K only at R1403. Verify feedback and drift. No mixing with R203, R1407 or R809.',
      'R203':'1k PTFR 0.02% 10 ppm/K. Verify wrap, placement and installed reset limits. Same part at R163 on its original lands.',
      'R1407':'CRCW06031K00FKEA. Verify Q1401 timing, drive and installed limits. Exact grade, same reel as R154.',
      'R512':'499 ohm W 2 ppm/K at R512 R514 R522 R524. Keep all four distinct from the remaining 1k W sites. Confirm contacts and matched thermal drift.',
      'R809':'1.05k TNPW06031K05BEEA C1870311. Confirm 125mW basis, 25 ppm/K, 0.1% and installed drift. Reject 1k and 1.02k substitutions. Verify loaded discharge with U806.',
      'U807':'Nexperia 74AUP1G175GW,125 C545618. Require aT mark and SOT363-2 orientation, exact family, pulse-width and recovery proof over local rails and temperature.',
      'U809':'Nexperia 74AUP1G06GW,125 C554919. Require pR mark, SOT353-1 orientation and open-drain output. Check dynamic current, leakage and PG under power sequencing.',
      'U808':'Nexperia 74AUP1G14GW,125 C545594. Verify pF mark and SOT353-1 orientation, exact Schmitt thresholds over local rails, worst transfer delays and clock veto pulse coverage.',
      'U806':'TI TS3USB221AQRSERQ1 C181564. Confirm Q1 automotive suffix, orientation, shelf life, RSE0010A aperture capability, inspection, partial VCC and switch overlap, leakage and clock integrity.',
      'R822':'150 ohm high-power C843917. Reject non-HP C844741 and SnPb. Verify release clamp and overlap current, package and repetitive pulses.',
      'R807':'47 ohm C511383 on E912 reflow geometry. Reject 22 ohm C71618 used at R1203 and R1204. Confirm clock edges and both setups. Reject 10 ohm C844919 and any 4.7 ohm substitution.',
      'R812':'JLC Global exact Vishay. Seek Mouser 71-PLTU0805U1003LST5 cut tape or accepted source. Confirm 100k 0.01% 2 ppm/K lead-free e1, application approval and life. Reject SnPb, substitution or automatic 500 reel.',
      'R821':'14.3 ohm return trim after R813 only. Confirm C1696796, independent intake for both sites in time, post-install drift and Kelvin verification.',
      'R1401':'4.99k feedback high leg. Request JLC Global via 738-RNCF0603TKW4K99CT-ND. Require W 2 ppm/K and 0.01%. Segregate from R162 Y 5 ppm/K. Check both legs after reflow and at operating limits.',
      'R162':'Retain 4.99k RNCF0603TKY4K99 C3942722 Y grade exclusively at R162. Confirm feeder and segregate from R1401 W.',
      'R1404':'14.3 ohm WRB trim C3946734. Require 0.05% and 10 ppm/K. Reject 13.3, 14, weaker 14.3 grades and the R821 reel. Confirm installed history and contact resistance.',
      'R156':'2k W, 0.01% 2 ppm/K. Verify exact suffix and post-install life error together with R155.',
      'R153':'100 mOhm 1% 400 mW WSLP. Verify width, 4-terminal process measurement and pulse behavior. Reject old 50 mOhm stock.',
      'R140':'680k EN bias. Confirm 1% and reverse-current behavior. Quote both setups.',
      'R155':'12.7k Y grade 0.01% 5 ppm/K at R155 and R157 only. Qualify the parallel pair for post-reflow drift, matching and divider behavior.',
      'R123':'Confirm all eight R123 R132 R185 R813 R815 R817 R819 R820 10k W, 0.01%, 2 ppm/K. Qualify with R122, R138, C139, aging and Kelvin return.',
      'R122':'Confirm 2.49k W, 0.01%, 2 ppm/K. Require assembled divider drift evidence.',
      'R138':'15.8 ohm 0.1% 25 ppm/K 0603. Retire 15 ohm reels and quote exact new suffix.',
      'Q121':'BSS123Q-7 with Q1401. Confirm both pinouts, gate charge, threshold, tracking and drain stress under collapse and warm restart.',
      'C139':'TDK 39 pF 5% C0G. Do not fit 68 or 22 pF. Confirm exact suffix, production status and any J080AA equivalence in writing.',
      'C135':'150 pF 100 V C0G 1% GCM1885C2A151FA16D C2176758. Verify U123 release and hysteresis.',
      'C810':'470 pF 100 V C0G 1% GCM1885C2A471FA16D C882573, distinct from C135. Verify SD_REF filtering, startup, exposure and parasitics.',
      'C170':'220 pF 1% C0G automotive grade at C170 only. Check sensitivity, parasitics, drift and logic feedback.',
      'C811':'16 pF 1% 100V C0G 0603 GCM1885C2A160FA16D C17345794. Confirm package, alternate Global intake and monitor loading. Keep separate from C810.',
      'C802':'C802 and C805 KEMET 4.7 nF 1% C0G, C2404500. Keep separate from five 5% Murata sites. Verify installed 9.212 to 9.588 nF and timing.',
      'U801':'Require TPS22917DBVR active-high DBV. Verify CT to VIN and reverse blocking before card test.',
      'C407':'Rear factory insertion after SMT. Confirm polarity, vent, packing, selective solder and restraint.',
      'U121':'Confirm Q1 RNP suffix, EP, filled capped vias, X-ray and loop/thermal limits.',
      'R416':'Confirm TNPW0603110KBEEA C2075212 at R416 only. Keep 100k TNPW C844888 at R1206 R1212 R1215. Confirm 110k installed leakage and partial-power inhibit.',
      'U406':'Nexperia 74AUP1G97GW,125 SOT363-2. JLC Global only unless authenticated exact mapping. Seek 1727-6844-1-ND. Confirm marking, automotive use, pin 1 grounded and AND truth table. No GX or GXZ.',
      'R415':'CRCW08053R30FKEAHP 3.3 ohm HP C313912. Verify dedicated 0805 lands, 3.00 to 3.70 ohm path, pulse duty, voltage, peak and temperature. Reject standard CRCW.',
      'U405':'Verify DBV suffix and hot reverse current with staged enable and an empty GNSS store.',
      'D101':'Confirm top SMT processing, band, X-ray, hot drop, pulse duty and both lots.',
      'J401':'Confirm Hirose application terms, centered origin, signal orientation, latch and mating access for the intended environment.',
      'J1201':'Require GF-A with all 16 contacts on 12 physical SMT lands and four stakes factory soldered. Gauge and mate.',
      'R1205':'Refresh historical loss of 16 per setup and pack multiple. Preserve exact grade.',
      'C127':'Preserve C3833292 pair and preorder lead. Confirm bias, temperature, age and 17-piece historical MOQ.',
      'C162':'Verify actual hot ESR, leakage, inrush and rapid cycling before either lot.',
      'C131':'Confirm polymer grade, measured ESR at temperature and compensation stability.',
      'C140':'New parallel 5 V site. Confirm each 22 uF capacitor under bias and temperature.',
      'C132':'1.5 nF 50 V automotive C0G 1% C1845657 at C132 and C1411. Verify U121 EN slew and sensor dump transients. Reject 820 pF.',
      'C141':'2.2 nF C77033 5% C0G at the Q121 gate. Confirm pin capacitance.',
      'R134':'2.87k TNPU06032K87AZEN00 C4264229 0.05% 5 ppm/K. Qualify U123 falling and rising thresholds.',
      'R125':'19.1k gate pull-down, TNPU120619K1BZEN00 C4167487 0.1% 5 ppm/K. Confirm suffix, hot leakage and rating.'}
    # Require electrical and application confirmation first. Surface
    # each unmapped MPN next, ahead of the ordinary quantity refresh.
    first=['L121','D122','R812','C1409','U406','R159','R166','R167','R829','R830','R1401','R1404','C210','U202','R133','R123','R821','R816','C802','U806','U807','U808','U809','R809','R822','R807']
    order=first+[r for r in notes if r not in first]
    priority={parts[r]['MPN']:(i,notes[r])for i,r in enumerate(order,1)}
    assert {parts[r]['MPN'] for r in first[2:11]}=={m for m,g in groups.items() if not parts[g[0]]['LCSC']}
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
            triage.append(dict(rank=rank,mpn=m,reason=' | '.join(reason),E919_refs=' '.join(prev),E921_refs=' '.join(refs),
                historical_stock=stock,historical_orderable=orderable,E919_A_floor=origin.get('A_floor',''),
                public_source=lead['source'],E921_A_floor=lower,E921_pool_floor=pooled,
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
    assert Counter(c["change"] for c in changes)=={"usage":32,"retired":18,"new":72}
    assert len(triage)==len(references)==141
    assert all(r["status"]=="HOLD" and r["review_date_UTC"]==("2026-12-26" if r["mpn"] in {"PTFR0603Q1K00N9","GCM1885C1H182FA16D","SDT15150VP5-7","RU73X2A20KLTDF","RNCF0603TKW499R","RNCF0805TKW16K0","RN73H1JTTD4072A05","RT0603WRB0714R3L","RNCF0603TKW4K99","RNCF0603TKY4K99","C0805C106J8RACAUTO","CL32B106KBJNNNE","CS2012X7R475K250NRE","GCM188R71E474KA64D","RT0603BRD0727K4L"} else "2026-12-25" if r["mpn"] in {"TNPW060368K1BEEA","TNPW060319K6BEEA","RT0603BRD07470KL"} else "2026-12-21") for r in leads)
    assert references.keys()=={r['mpn']for r in triage if r['E921_refs']}
    assert (unknown|single|pooled_short)&groups.keys() <= {r['mpn']for r in triage}
    assert all(r['assembly'].startswith('FACTORY_')and r['owner_work']=='none'for r in output)
    assert all(r['status']=='HOLD' and not r['approved_intake']and not r['allocation_A']and not r['allocation_B']for r in output)
    for r in output:
        if not r['historical_stock']:
            assert not r['old_stock_minus_A_floor'] and not r['old_stock_minus_pool_floor']
    assert sum(not r['historical_stock'] for r in output)==102
    assert sum(r['per_start'] for r in output if not r['historical_stock'])==133
    assert sum(r['per_start'] for r in output if r['old_stock_minus_A_floor']!='' and r['old_stock_minus_A_floor']<0)==18
    assert [sum(r[k] for r in output) for k in ('A_floor','B_floor','pool_floor')]==[11411,11411,22651]
    assert pooled_short-single=={'0885001.DR','CRM2512-FX-4R70ELF'}
    evidence=read(F/'precision-HOLD.csv')
    by_part={r["mpn"]:r for r in evidence}
    required=[r for r in output if r["refs"].startswith("R") and "/0." in r["grade_as_drawn"]]
    assert len(evidence)==len(required)==len(by_part)==61
    assert sum(r["per_start"] for r in required)==99
    for part in required:
        row=by_part[part["mpn"]]
        assert all(row[k]==part[k] for k in ("refs","grade_as_drawn","catalog_lead"))
        assert row["status"]=="HOLD" and row["source_url"].startswith("https://")
        assert not row["lifecycle_confirmed"] and not row["post_install_drift_confirmed"]
        grade=row["grade_as_drawn"]
        assert all("/"+row["tolerance_pct"]+"%" in text for text in grade.split(" | "))
        assert all(int(v)==int(row["TCR_ppm_K"]) for v in re.findall(r"(\d+)ppm",grade))
        if (row["mpn"].startswith("RNCF") and "TKW" in row["mpn"]) or row["mpn"]=="RU73X2A20KLTDF":
            assert (row["TCR_ppm_K"],row["tolerance_pct"])==("2","0.01")
    assert (by_part["RT0603WRB0714R3L"]["TCR_ppm_K"],by_part["RT0603WRB0714R3L"]["tolerance_pct"])==("10","0.05")
    print("Matched 61 public precision grades against 99 placements. Installed drift unknown.")
    from offer_review import review
    from process import check
    check(E,parts,save)
    review(E,read,save,output,old)
    save('priority-HOLD.csv',sorted(triage,key=lambda x:(x['rank'],x['mpn'])))
    output.sort(key=lambda r:(r['rank'],r['mpn']))
    assert [r['refs'] for r in output[:12]]==['L121','D122','R812','C1409','U406','R159','R166','R167','R829','R830','R1401','R1404']
    save('lots-HOLD.csv',output)
    save('parts-delta-HOLD.csv',changes)
    assert sum(r['pool_net'] for r in output)==22500
    assert sum(r['A_delta'] for r in changes)==2075
    print('Exact lines',len(output),'changes',dict(Counter(x['change']for x in changes)),
      'no ID',sum(not r['catalog_lead'] for r in output),'stock unknown',sum(not r['historical_stock']for r in output))
    print('Historical floors A/B/pool',*[sum(r[k] for r in output)for k in ('A_floor','B_floor','pool_floor')],
      'dated stock below A/pool',*[sum(r[k]!='' and r[k]<0 for r in output)for k in ('old_stock_minus_A_floor','old_stock_minus_pool_floor')])
    print('440 SMT + 10 factory manual + PA1616D. Two builds on HOLD.')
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
    challenges.extend([("U806","MPN","TS3USB221ARSER"),("U806","LCSC","C18156"),("U806","dnp",True),
                       ("R809","MPN","RNCF0603TKW1K00"),("R809","MPN","TNPU06031K02AZEN00"),
                       ("R809","Footprint","RevB:R_0603_1608Metric"),("R807","MPN","CRCW060310R0FKEA"),("R807","MPN","CRCW060322R0FKEA"),
                       ("R807","LCSC","C71618"),("R807","Footprint","RevB:R_0603_1608Metric"),("R807","MPN","CRCW06034R70FKEA"),
                       ("R822","Assembly","OWNER"),("C812","dnp",True),("C812","LCSC","C158")])
    challenges.extend([("R822","MPN","CRCW0603150RFKEA"),("R822","LCSC","C844741")])
    challenges.append(("R822","Footprint","RevB:R_0603_1608Metric"))
    challenges.extend([('U807','MPN','74LVC1G175GV,125'),('U808','MPN','74AUP1T14GW,125'),('U807','dnp',True),('U808','LCSC','C545618'),
                       ('C813','LCSC','C158'),('C814','Assembly','OWNER'),('U809','MPN','74AUP1G04GW,125'),('U809','LCSC','C545594'),('C815','dnp',True)])
    challenges.extend([('U202','MPN','TPS3808EG33DBVRQ1'),('U805','MPN','SN74LVC2G17DBVR'),
        ('U1403','MPN','74AUP1G14GW,125'),('R808','MPN','TNPW060322K6BEEA'),('R159','MPN','CRCW06031K30FKEA'),
        ('R164','MPN','CRCW06034K70FKEA'),('R1406','MPN','RT0603BRB07180KL'),('R1409','MPN','CRCW120620R0FKEA'),
        ('Q1402','MPN','DMG2302UK-7'),('C211','dnp',True),('C212','Assembly','OWNER'),
        ('C1409','MPN','C1210C224J3GACTU'),('C1409','LCSC','C7507867'),('R204','LCSC','C2075825'),
        ('R812','ProcurementURL',parts['D122']['ProcurementURL']),('C1409','ProcurementURL',parts['D122']['ProcurementURL']),
        ('Q1402','ProcurementRoute','LOCAL_INSTALL'),('U1403','ProcurementURL',parts['U805']['ProcurementURL'])])
    challenges.extend([('R201','MPN','CRCW060310K0FKEA'),('R203','MPN','CRCW06031K00FKEA'),('R203','MPN','RNCF0603TKW1K00'),('R1407','MPN','RNCF0603TKW1K00'),('D101','MPN','SDT15150VP5-13D'),('C177','MPN','GCM1885C1H182FA16J')])
    challenges.extend([("R201","MPN","RNCF0603TKW10K0"),("R826","MPN","TNPW060340K2BEEA"),
                       ("R826","MPN","TNPW060325K5BEEA"),("R201","LCSC","C2482678")])
    challenges.extend([("R826","LCSC","C3009044"),("R826","MPN","TNPW060324K9BEEA"),
                       ("C816","LCSC","C3858050"),("C816","MPN","GCM1885C1H220FA16J"),
                       ("C408","MPN","GCM188R71C105KA64D"),("R415","MPN","CRCW08053R30FKEA"),
                       ("R415","Footprint","RevB:R_0805_2012Metric"),("R416","LCSC","C2482678"),
                       ("U406","MPN","74AUP1G97GXZ"),("U406","LCSC","C545926"),("C410","Assembly","OWNER")])
    challenges.extend([('C135', 'MPN', 'GCM1885C1H151FA16D'), ('C135', 'LCSC', 'C17493705'), ('C810', 'MPN', 'GCM1885C1H471FA16D'), ('C810', 'LCSC', 'C3907937'), ('C811', 'MPN', 'GCM1885C1H160FA16J'), ('C811', 'LCSC', 'C20042082'), ('C816', 'MPN', 'GCM1885C1H270FA16D'), ('C816', 'LCSC', 'C126557'), ('R1404', 'MPN', 'CPF0603B14R3E1'), ('R1404', 'LCSC', 'C1696796'), ('R1404', 'Footprint', 'RevB:E912_CPF_0603')])
    challenges.extend([('R159', 'MPN', 'TNPW06031K30BEEA'), ('R159', 'LCSC', 'C3953518'), ('R166', 'MPN', 'CRCW0603680RFKEA'), ('R166', 'LCSC', 'C844802'), ('R167', 'MPN', 'CRCW06032K70FKEA'), ('R167', 'LCSC', 'C844770'), ('R827', 'MPN', 'TNPW06034K53BEEA'), ('R827', 'LCSC', 'C2075111'), ('R166', 'Footprint', 'RevB:E912_CRCW_0603'), ('R167', 'Footprint', 'RevB:E912_CRCW_0603')])
    challenges.append(("C411","MPN","GCM188R71C105KA64D"))
    challenges.extend([('R810','MPN','ERA-3VEB7501V'),('R810','LCSC','C4332029'),
                       ('R810','Footprint','RevB:E920_ERA3V_0603'),('R416','MPN','TNPW0603100KBEEA'),
                       ('R416','LCSC','C844888'),('U1404','MPN','TLV4051R5DBVR'),
                       ('U1404','MPN','TLV4021R5DBVR'),('U1404','LCSC','C2873274'),
                       ('U1404','Footprint','RevB:E920_SOT353_1'),('U1404','dnp',True),
                       ('R829','MPN','TNPW0603100KBEEA'),('R830','MPN','TNPW060333K0BEEA'),('R830','MPN','TNPW060333K2BEEA'),('R830','LCSC','C2075328'),
                       ('R831','MPN','RT0603BRD0775KL'),('C1414','MPN','GCM188R71C105KA64D'),
                       ('C1415','MPN','GCM1885C1H270FA16D'),('C1415','LCSC','C126557')])
    challenges.extend([("C501","MPN","GRM32ER71A476KE15L"),("C501","LCSC","C84494"),
                       ("C502","MPN","GCM188R71H104KA57D"),("C502","LCSC","C85864"),
                       ("C533","MPN","C0805C106J8RACAUTO"),("R531","MPN","TNPW060322K6BEEA"),
                       ("R532","MPN","RT0603BRD0727K4L")])
    for suffix in "4567":
        challenges.extend([("C53"+suffix,"dnp",True),("C53"+suffix,"LCSC","C161219")])
    challenges.extend([('R829', 'MPN', 'TNPW0603110KBEEA'), ('R829', 'LCSC', 'C2075212'), ('R830', 'MPN', 'TNPW060331K6BEEA'), ('R830', 'LCSC', 'C843870'), ('R831', 'MPN', 'RT0603BRD07750KL'), ('R831', 'LCSC', 'C861550')])
    challenges.extend([("R1401","MPN","RNCF0603TKY4K99"),("R1401","LCSC","C3942722"),
                       ("R1404","MPN","RT0603BRD0713R3L"),("R1404","LCSC","C861122")])
    challenges.extend([("R816","MPN","TNPW060340K2BEEA"),("R816","LCSC","C2088702"),
                       ("R816","Footprint","RevB:E920_TNPW_0603"),("R816","MPN","RN73H1JTTD4072A10"),
                       ("R816","LCSC","C4328187"),("R816","MPN","RN73H1JTTD3322A05"),
                       ("R816","LCSC","C4071841"),("R814","MPN","RN73H1JTTD4072A05"),
                       ("R133","MPN","RN73H1JTTD4072A05")])
    assert len(challenges)==258
    for sites,mpn,code in [
        (("R511","R521"),"RNCF0805TKY12K7","C4231814"),
        (("R512","R514","R522","R524"),"RNCF0603TKW1K00","C2601959"),
        (("R513","R523"),"RNCF0805TKW10K0","C4161841"),
        (("R1404",),"RT0603BRD0714RL","")]:
        for site in sites:
            challenges.extend(((site,"MPN",mpn),(site,"LCSC",code)))
    challenges.extend([("R511","Footprint","RevB:R_0805_2012Metric"),
                       ("R521","Footprint","RevB:R_0805_2012Metric"),
                       ("R1404","MPN","RT0603BRD0714R3L"),("R1404","LCSC","C861134"),
                       ("R1404","MPN","CPF0603B14R3E1"),("R1404","LCSC","C1696796")])
    assert len(challenges)==282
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
    for ref,source in [('U406','U807'),('R416','R826'),('R812','D122'),('C1409','D122'),('U805','U1403'),('Q1402','Q1401'),('R816','R814'),('R133','R816')]:
        # Matching bad links in both BOM source and native XML must still fail.
        item={**parts[ref],'ProcurementURL':parts[source]['ProcurementURL']}
        swapped=copy.deepcopy(xml)
        fields=swapped.find(f"components/comp[@ref='{ref}']/fields")
        link=fields.find("field[@name='ProcurementURL']")
        link.text=item['ProcurementURL']
        try:validate({**parts,ref:item},swapped)
        except AssertionError:pass
        else:raise AssertionError((ref,'consistently wrong target'))
        fields.append(copy.deepcopy(link))
        fields[-1].text=parts[ref]['ProcurementURL']
        try:validate(parts,swapped)
        except AssertionError:pass
        else:raise AssertionError((ref,'duplicate target'))
    print(len(challenges)+17,'population mutations refused.')
if __name__=='__main__':
    if not __debug__ or sys.argv[1:] not in ([],['--write']):raise SystemExit('Run unoptimized with optional --write')
    refresh()

"""Regenerate or verify the unfitted sensor launch trials, without CAD edits."""
import csv,sys,math,hashlib,os,subprocess
from pathlib import Path

HERE=Path(__file__).resolve().parent
BASE=HERE.parent


def require(ok,message):
    if not ok:
        raise ValueError(message)


def fmt(x):
    if isinstance(x,(str,bool,int)):return str(x)
    if x is None:return ''
    require(math.isfinite(float(x)),f'nonfinite field {x}')
    return format(x,'.10g')


def trial(name):
    if name=='domains':
        import domains
        return list(domains.rows())
    if name=='coupled':
        import kelvin
        return list(kelvin.coupled())
    if name=='charge':
        import gates
        return list(gates.charge_budget())
    if name in ('source','extra','local'):
        import gates
        return list(gates.source_margin(extra=name=='extra',local=name=='local'))
    if name in ('diode','current80','current90'):
        import current
        return list(current.points()if name=='diode'else current.shunt(name[-2:]))
    if name=='electrode_ac':
        import electrode_ac
        return list(electrode_ac.rows())
    if name=='lighter':
        import lighter
        return list(lighter.rows())
    if name=='trim_wear':
        import trim_wear
        return list(trim_wear.rows())
    if name=='thin_steps':
        import edge_steps
        return list(edge_steps.rows())
    if name=='trim_steps':
        import tracking
        return list(tracking.trim_steps())
    if name=='tracking':
        import tracking
        return list(tracking.rows())
    if name in ('copper','estimates'):
        import sense
        return list(sense.sweep() if name=='copper' else sense.estimates())
    if name=='kelvin33':
        import kelvin
        return list(kelvin.rows(20.,3300.))
    if name=='collapse33':
        import gates
        return list(gates.collapse(20.,3300.))
    if name=='kelvin20':
        import kelvin
        return list(kelvin.rows(20.))
    if name=='collapse20':
        import gates
        return list(gates.collapse(20.))
    if name=="kelvin":
        import kelvin
        return list(kelvin.rows())
    if name in ("ground","hot_edges"):
        import terminals
        return list(getattr(terminals,name)())
    if name in ("harmonics","reference"):
        import harmonics
        return list((harmonics.rows if name=="harmonics" else harmonics.reference)())
    if name=='upstream':
        import upstream
        return list(upstream.solve('80'))+list(upstream.solve(''))
    if name=='terminals':
        import terminals
        return list(terminals.runs())
    if name=='loop':
        import terminals
        return list(terminals.frequency())
    if name in ('timing20','negative20'):
        import gates
        return list(gates.matrix(20.)if name=='timing20' else gates.rebound(.075,20.))
    if name=='negative':
        import gates
        return list(gates.rebound(.075))
    if name in ('gate','timing','collapse','recovery','rebound'):
        import gates
        return list({'gate':gates.gate_points,'timing':gates.matrix,'collapse':gates.collapse,'recovery':gates.recovery,'rebound':gates.rebound}[name]())
    import explore
    return list(getattr(explore,name)())


def load(name):
    with (HERE/f'{name}-HOLD.csv').open()as f:
        return list(csv.DictReader(f))


def replay(name,write):
    new=[{k:fmt(v)for k,v in t.items()}for t in trial(name)]
    require(len(new)>0,'empty '+name)
    if write:
        with (HERE/f'{name}-HOLD.csv').open('w',newline='')as f:
            w=csv.DictWriter(f,list(new[0]),lineterminator='\n')
            w.writeheader()
            w.writerows(new)
    rows=load(name)
    for i,(a,b)in enumerate(zip(rows,new,strict=True)):
        require(list(a)==list(b),name+' schema')
        for k in a:
            if a[k]!=b[k]:
                require(math.isclose(float(a[k]),float(b[k]),rel_tol=2.e-8,abs_tol=1.e-9),
                        (name,i,k,a[k],b[k]))
    print('Unfitted',name,'replayed',len(new),flush=True)


# Each count fixes a population and captures failures as permanent controls.
COUNTS = {
    'domains':9, 'electrode_ac':48, 'diode':48,'current80':48,'current90':48, 'lighter':256, 'coupled':192, 'upstream':32, 'local':1008, 'source':1260, 'extra':2016, 'charge':864, 'trim_steps':768, 'trim_wear':164, 'thin_steps':192, 'tracking':264, 'copper':913, 'estimates':1152, 'terminals':90, 'hot_edges':20, 'ground':18,
    'timing':90, 'rebound':90, 'negative':90, 'timing20':90, 'negative20':90, 'loop':192, 'kelvin':40, 'kelvin20':40, 'kelvin33':40, 'collapse33':496, 'collapse20':496,
    'spice':128, 'harmonics':900, 'reference':576, 'stage':180,
    'adverse':1152, 'allocation':1152, 'bleed':1920, 'bounds':144, 'branches':231,
    'collapse':496, 'fixed':18, 'gate':144, 'interrupted':336, 'life':8,
    'overlap':256, 'pulses':160, 'ready':420, 'recovery':864,
}
REQUIRED = {
    '../../../reviews/ASC-R2D-B3-E6-engineering/tools/extract.py',
    '../design/controls/254.json.xz','../design/controls/255.json.xz','../design/foil.py','../design/foil.cpp','../thermal/artwork.py',
    '../cad/GR86_Rev1.kicad_pcb', '../checks/native.xml', '../parts.json',
    '../thermal/geometry-HOLD.csv', '../hf_study/inputs-outputs.sha256',
    '../hf_study/solve.py', '../hf_study/transfer.py', '../hf_study/gain-HOLD.csv',
    '../auxiliary/oil_launch.py', '../oil_study/bleed.py', '../oil_study/square.py',
    '../buck/input_response.hpp','../buck/switched.cpp',
}
REQUIRED.update('../buck/'+x+'-HOLD.csv' for x in (
    'watch-oil-foil', 'sensor-term-matrix', 'sensor-term-steps', 'sensor-cold-matrix',
    'watch-shunt', 'watch-shelf', 'watch-shelf-wave', 'sensor-line-matrix',
    'bindings', 'pwm-native','pwm80-native','pwm-terminals','pwm80-terminals',
    'pwm-returns','pwm80-returns',
))
REQUIRED.update('../buck/'+p.name for p in (BASE/'buck').glob('*.py'))
REQUIRED.update(p.name for p in HERE.glob('*.py'))
REQUIRED.update(k+'-HOLD.csv' for k in COUNTS)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def seal():
    lines=(HERE/'inputs-outputs.sha256').read_text().splitlines()
    require(len(lines)==len(REQUIRED),'manifest length')
    for line,name in zip(lines,sorted(REQUIRED),strict=True):
        require(line==digest(HERE/name)+'  '+name,'fingerprint mismatch '+name)
    with (BASE/'thermal/geometry-HOLD.csv').open()as f:
        geom,=csv.DictReader(f)
    require(geom['pcb_sha256']==digest(BASE/'cad/GR86_Rev1.kicad_pcb'),'board binding')
    for width in ('','80'):
        with (BASE/'buck'/('pwm'+width+'-native-HOLD.csv')).open()as f:
            matrix,=csv.DictReader(f)
        require(matrix['geometry']==geom['filled_K9_copper_sha256'],'native equivalent copper')
    require({p.name for p in HERE.glob('*.csv')}=={n+'-HOLD.csv'for n in COUNTS},
            'untracked records')


def near(x,y):
    return abs(float(x)-float(y))<=2e-6*(1.+abs(float(y)))


def dispositions(d):
    require(set(d)==set(COUNTS),'campaign coverage')
    for name,size in COUNTS.items():
        require(len(d[name])==size,'row count '+name)
    domains=d['domains']
    for row in domains:
        same=all(row[col+'254']==row[col+'255']for col in ('vertices','edges','digest'))
        actual=all(row[col+'255']==row[col+'256']for col in ('vertices','edges','digest'))
        require(str(same)==row['identical'] and same==(row['domain']=='local') and
                str(actual)==row['match_256'] and
                all(len(row['digest'+n])==64 for n in ('254','255','256')),
                'domain equivalence')
    require({(r['domain'],r['profile']) for r in domains}==
            {('local',s)for s in ('thin','fine','ordinary','cold')}|
            {('outlets',s)for s in ('nominal','thin','fine','wide','grid')},'domain coverage')
    item,*positive=d['copper']
    require(item['case']=='open' and item['drive']==item['read']=='R1401.1' and
            item['transfer_mOhm']=='open' and item['residual_A']=='NA',
            'deleting the two sense traces did not reproduce the open')
    matrix={(r['case'],r['drive'],r['read']):float(r['transfer_mOhm'])for r in positive}
    require(len(matrix)==912 and {a for a,b,c in matrix}=={'thin','fine','ordinary','cold'} and
            min(matrix.values())>0. and max(float(r['residual_A'])for r in positive)<1.1e-9,
            'active transfer matrix')
    for (a,b,c),v in matrix.items():
        if (a,c,b)in matrix:
            require(abs(v-matrix[a,c,b])<2.e-6,'nonreciprocal transfer')
    require(15.<matrix['fine','R1401.1','R1401.1']<16.,'active sense connection')
    for r in d['lighter']+d['tracking']+d['trim_steps']+d['thin_steps']+d['trim_wear']:
        margin=min(5.1-float(r['high']),float(r['low'])-4.9)*1000.-5.
        require(near(margin,r['margin_mV']) and str(margin>=0. and
                float(r['max_U501_A'])<=.080 and float(r['implied_peak_A'])<=.480 and
                float(r['applied_max_A'])<=.480)==r['passed'],'step disposition')
        require(float(r['kcl_uV'])<1.1 and float(r['kcl_uV'])>=0.,'pre-step KCL')
    require(len([r for r in d['tracking'] if r['case']=='pulse'])==48,'pulse pressure')
    for key in ('control','local','conversion','x140','x480','foot','offset_negative','host_low','host_high'):
        require(len({(r['profile'],r['sign'],r['port'])for r in d['tracking']
                if r['case']==key})==24,'tracking population '+key)
    for i,q in enumerate(d['diode']):
        n=i//24
        require(float(q['bottom_ohm']) in (1011.931975,1011.810475) and
            int(q['tests'])==n+2 and int(q['index'])==i%24 and
            float(q['bottom_ohm'])==(1011.810475 if n else 1011.931975) and
            float(q['legacy_ohm'])==1011.60225 and
            abs(float(q['legacy_A'])-float(q['early_sliding_A']))<.001 and
            str(float(q['early_sliding_A'])<=.480)==q['early_pass'],
            'fitted diode terms')
    for width in ('80','90'):
        bank=d['current'+width]
        for i,q in enumerate(bank):
            prior=d['diode'][i]
            require(int(q['history'])==2+i//24 and int(q['index'])==i%24 and
                    q['width']==width and q['bottom_ohm']==prior['bottom_ohm'] and
                    q['early_pass']==prior['early_pass'] and
                    near(q['early_sliding_A'],prior['early_sliding_A']) and
                    near(float(q['shunt_spare_mA']),1000.*(.93-float(q['inclusive128_A'])))and
                    float(q['cap3_high_uF'])==235. and float(q['additional_3V3_mA'])==1.3,
                    'fitted shunt crossing')
        for panel in (bank[:24],bank[24:]):
            require(sum(r['early_pass']=='False'for r in panel)==18 and
                any(float(r['inclusive128_A'])>.930 for r in panel)and
                any(float(r['inclusive128_A'])<=.930 for r in panel),'shunt pressures')
    ac=d['electrode_ac']
    require(len({tuple(q[k]for k in ('history','top_ohm','bottom_ohm','electrode','ff_uF'))
                  for q in ac})==48 and {q['electrode']for q in ac}=={'open','low','high'}
                  and all(0<int(q['nonpositive'])<=int(q['miss'])<int(q['rows'])==384 for q in ac),
                  'electrode AC treatments')
    for q in ac:
        n=int(q['history'])
        delta=.85+14.3*.00175+n*(14.3*.005+.05)+.05
        require(n in (2,3) and min(abs(float(q['bottom_ohm'])-v)for v in
                  (1014.3-delta,1014.35+delta))<1.e-8,'AC lower trim')
    tests=d['lighter']
    require(len({tuple(r[k] for k in ('mode','port','Cff_nF','profile','esr1404'))
                 for r in tests})==256 and {r['mode']for r in tests}
            =={'open','300uA','321uA','spread_low','spread_high','legs2','legs3','legs6'},'load sweep')
    for r in tests:
        actual=float(r['quiescent_at_start_A'])
        mode=r['mode']
        if mode.startswith('legs'):
            n=int(mode[-1])
            sign=int(r['sign'])
            spread=.85+.05+14.3*.00175+n*(14.3*.005+.05)
            require(n==int(r['history']) and
                    abs(float(r['lower_ohm'])-(1014.3-spread if sign>0 else 1014.35+spread))<1.e-7
                    and abs(float(r['top_before_IR_ohm'])-(5350.+sign*5.4215))<1.e-7,
                    'dynamic trim extremes')
            mode='321uA'
        require((actual=={'open':0.,'300uA':.0003,'321uA':.000321}[mode] if mode in ('open','300uA','321uA')
              else .000275<actual-float(r['extra_A'])<.00033),'electrode output')
    test=d['trim_steps']
    require({(r['upper_ppm'],r['R1404'])for r in test}=={
            ('2','14'),('2','14.1'),('2','14.2'),('2','14.3'),('5','14.3')},'trim coverage')
    require(len({tuple(q[k]for k in ('mode','profile','port','upper_ppm','R1404','fitted',
         'sign','Cff_nF','esr507','esr1404')) for q in test})==768,'trim polarity')
    require(any(q['passed']=='False' for q in test),'trim outliers absent')
    thin=d['thin_steps']
    options={(q['upper_ppm'],q['R1404'])for q in test}
    require(len({tuple(q[k]for k in ('mode','port','upper_ppm','R1404','fitted','Cff_nF'))
            for q in thin})==192 and {(q['upper_ppm'],q['R1404'])for q in thin}==options and
            {q['mode']for q in thin}=={'control','host','joint','offset'},'hot trim coverage')
    with (BASE/'buck/sensor-term-steps-HOLD.csv').open()as f:
        original={q['port']:q for q in csv.DictReader(f)if q['geometry']=='thin'
                  and float(q['edge_us'])==.1 and int(q['sign'])==-1}
    baseline=[q for q in thin if q['mode']=='control' and q['fitted']=='True'
              and q['Cff_nF']=='206.8']
    require(len(original)==len(baseline)==4 and
            all(abs(float(q['margin_mV'])-float(original[q['port']]['raw_guard_mV'])+5.)<=.0011
            for q in baseline),'baseline terminal cross-check')
    bykey=lambda q:tuple(q[k]for k in ('mode','port','upper_ppm','R1404','fitted'))
    ref={bykey(q):q for q in thin+test if q.get('profile','grid')=='grid'
        and q['port'] in ('J701','J704') and q['Cff_nF']=='206.8'
        and (q['port']=='J701')==('profile'in q)}
    wear=d['trim_wear']
    for panel,n in ((wear,28),(thin,32),(test,128)):
        fitted=[q for q in panel if q['fitted']=='True']
        require(len(fitted)==n and all(q['R1404']=='14.3' and q['upper_ppm']=='2'
                for q in fitted),'RT W/10 coverage')
        require(all(q['passed']=='True' for q in fitted if int(q.get('history','2'))<=2),
                'mounted trim voltage/current')
        require(any(q['R1404']=='14' and q['fitted']=='False' for q in panel),
                'legacy RT pressure')
    require(any(q['fitted']=='True' and q['history']=='6' and
                q['passed']=='False'for q in wear),'six term life stress')
    require(len({(bykey(q),q['refinement'],q['dK'],q['history'])for q in wear})==164
            and {q['history']for q in wear}=={'2','3','6'} and
            {q['dK']for q in wear}=={'65','125'},'RT histories')
    check=[q for q in wear if q['history']=='2' and q['dK']=='125' and q['refinement']=='1']
    require(len(check)==36 and all(near(q['margin_mV'],ref[bykey(q)]['margin_mV'])
            for q in check),'RT history reference')
    directed=[q for q in wear if q['refinement']!='1']
    require(len(directed)==20 and all(q['mode']=='host' and q['refinement']in('2','4')
             and q['dK']=='125' and q['history']=='2' and q['upper_ppm']=='2'
             for q in directed),'refined motion')
    require(any(q['passed']=='False' for q in wear if q['history']=='6') and
            any(q['passed']=='False' for q in thin if q['upper_ppm']=='5'),
            'pressure cases missing')
    require(all(q['combined']=='False' for q in d['branches']),'series/split outcomes')
    test=[q for q in d['stage'] if q['candidate']=='pair' and
          float(q['begin_FB'])<=.09 and q['extra85']=='False']
    require(len(test)==12 and all(float(q['upper_A'])<=.480 for q in test),
            'conditional launch')
    for r in d['stage']:
        require(near(r['upper_A'],max(float(r['CCM_A']),float(r['DCM_A']))) and
                near(r['spare_mA'],480.-1000.*float(r['upper_A'])),'source upper')
    require(any(float(r['upper_A'])>.480 for r in d['stage'] if r['candidate']=='253'),
            'fitted pressure missing')
    require(any(float(r['upper_A'])>.480 for r in d['stage'] if
            r['candidate']=='pair' and r['extra85']=='True'),'early port missing')
    require(all(str(float(q['upper_A'])<=.48)==q['pass_480'] for q in d['adverse']) and
            {q['pass_480']for q in d['adverse']}=={'True','False'},'aperture decisions')
    for r in d['upstream']:
        peak=float(r['inclusive128_A'])
        require(near(930.-1000.*peak,r['shunt_spare_mA']) and
                str(peak<=.930)==r['electrical_screen'],'physical shunt')
    require(any(float(q['inclusive128_A'])>.930 for q in d['upstream']
                if q['ff_nF']=='206.8'),'renewed pulse missing')
    require(all(float(q['inclusive128_A'])<=.930 for q in d['upstream']
                if q['ff_nF'] in ('392','408')),'combined input pulse')
    for key in ('timing','rebound','negative','timing20','negative20'):
        part=d[key]
        require({q['within'] for q in part}=={'True'} and min(float(q['margin'])for q in part)>0.,
                'gate timing '+key)
        require(sum(int(r['cases'])for r in part if
                r['location']=='turn' and r['test'].startswith('guard-'))==65536,'handoff population')
    require(all(min(float(r['FB_min'])+.25,.35-float(r['Vreg']),.09-float(r['FB_end']))>0.
                for r in d['bleed']),'complete discharge')
    require(any(float(r['spare_mV'])<0. for r in d['interrupted'])and
            any(float(r['spare_mV'])<0. for r in d['overlap']),'loss controls missing')
    require(max(float(q['max_error_uV'])for q in d['spice'])<12.,'exact vs spice')
    for n in ('','20','33'):
        require(all(near(q['discrepancy_us'],float(q['strong_us'])-float(q['remote_us']))
                    and float(q['discrepancy_us'])>30. for q in d['kelvin'+n]),
                'local source errors')
        require(min(float(q['held_gs'])for q in d['kelvin'+n])>2.5 and
                min(float(q['Smin'])for q in d['kelvin'+n])<-.050,
                'differential gate extrema')
        require(min(float(q['full_drive_headroom_V'])for q in d['collapse'+n])<0.,
                'unpowered gate pressures')
    for q in d['coupled']:
        n=lambda k:float(q[k])
        require(near(n('lead_ns'),1.e3*(n('VGS_cross_us')-n('gate_cross_us'))) and
                n('lead_ns')>0. and n('path_start_V')>5.09 and
                n('pre_source_V')>0. and n('off_source_V')<0. and
                n('Smin')<=n('off_source_V') and
                0.<n('peak_drain_A')<=5.10/(n('Rdrain')+n('branch')) and
                n('Rlead')==.15 and n('start_gate')==0. and abs(n('offset'))==.001,
                'pre-biased drive')
    require(len({tuple(q[k]for k in ('Rpull_k','Cgate_pF','branch','offset',
              'Cgs_Cgd_pF','knee','fast_slow','C_uF')) for q in d['coupled']})==192,
              'signed pre-bias coverage')
    for q in d['charge']:
        f=lambda k:float(q[k])
        elapsed=f('from_zero_us')
        require(near(f('initial_uA'),1000.*f('X')/(.965*f('R1408_k'))+f('loss_uA')) and
                near(f('shunt_spare_uA'),310.-f('initial_uA')) and
                str(0<=elapsed<=300.)==q['local_300us'] and
                str(f('strong_dwell_us')>=11000.)==q['prior_11ms'],'gate charge accounting')
    conventional=[q for q in d['charge']if (q['R1408_k'],q['C1411_pF'],q['Rdrain'],
              q['loss_uA'],q['offset_V'])==('20','3300','14.77','40','0.03')
              and float(q['delay_us'])<=500.]
    require(len(conventional)==12 and all(q['local_300us']=='True' and
            q['prior_11ms']=='True'and float(q['shunt_spare_uA'])>0.
            for q in conventional),'coupled gate budget')
    source={}
    for r in d['source']+d['extra']+d['local']:
        key=(r['R1408_k'],r['C1411_pF'],r['Vsource_min'],r['C1411_tol'])
        source.setdefault(key,[]).append(r)
        require(str(float(r['margin'])>0.)==r['within'],'source timing label')
        require(near(r['margin'],r['raw_margin']) and
                str(float(r['raw_margin'])>=1.e-9)==r['within'],'resolution veto')
    require(len(source)==17,'differential cases')
    for key,rows in source.items():
        require(len(rows)==252 and sum(int(r['cases'])for r in rows if r['location']=='turn'
           and r['test'].startswith('guard-'))==65536,'offset matrix')
        active=min(float(r['margin'])for r in rows if r['design']=='True')
        if key in (('20','2700','-0.03','0.06'),('21','2700','-0.03','0.06')):
            require(active<0.,'low VGS pressure')
        if key==('20','3300','-0.03','0.06'):require(active==0.,'tie resolution')
        if key==('20','3300','-0.03','0.02'):require(active>0.,'narrow tolerance')
        require(any(r['within']=='False' for r in rows if r['test'].startswith('weak-')),
                'weak BSS load pressure')
    require(min(float(q['spare_us'])for q in d['recovery'] if q['required']=='True')>0.,
            'minimum release dwell')
    require(any(float(q['guard_mV'])<0. for q in d['hot_edges'])and
            any(float(q['guard_mV'])>0. for q in d['hot_edges']),'terminal controls')
    for q in d['ground']:
        require(near(float(q['ground_mV'])*-5.30,q['command_delta_mV']),'source displacement')
    require(any(float(q['guard_mV'])<0. and float(q['ground_mV'])>0. for q in d['ground']),
            'raised ground control')
    require(sum(int(r['trials'])for r in d['loop'])==52224 and
            sum(int(r['nonpositive'])for r in d['loop'])>0,'AC misses hidden')
    require(any(float(q['low_V'])<4.68 for q in d['harmonics']
        if q['ff_uF']=='0.392' and q['shoulder_ns']=='10'),'HF event missing')
    require(any(float(r['spare_10ms_us'])<0. for r in d['ready'] if r['tag']=='hot250'),
            'hot turn on control')


def fitted(circuit):
    # The experimental R/C network must never be mistaken for the installed
    # configuration due to an accidental BOM, pad or net mismatch.
    required={'C1409':'C1210C224J3GACAUTO','R1401':'RNCF0603TKW4K99',
              'R1402':'PTFR0603B360RN9','R1403':'RNCF0603TKW1K00',
              'R1404':'RT0603WRB0714R3L','U1401':'TPS63070RNMR',
              'C521':'GCM188R71C105KA64D','R521':'RU73X2A20KLTDF',
              'R522':'RNCF0603TKW499R','R1218':'CRCW0603100KFKEA',
              'Q1401':'BSS123Q-7','Q1402':'DMG2302UKQ-7',
              'C1411':'C0603C152F5GACAUTO','R1408':'RT0603BRD0747KL',
              'R1409':'CRCW120620R0FKEAHP'}
    parts={p.get('ref'):p.findtext("./fields/field[@name='MPN']")
           for p in circuit.iter('comp') if p.get('ref')in required}
    require(parts==required,'changed excitation population')
    endpoints={
        'SENSOR_REG':'C1409.1 R1401.1 R1409.1 U1401.7 U1401.8 U501.1',
        'EXC_DIV_TOP':'R1401.2 R1402.1',
        'EXC_DIV_BOT':'R1403.2 R1404.1',
        'EXC_FB':'C1409.2 R1402.2 R1403.1 U1401.5',
        'OIL_5V':'R521.1 R1218.1',
        'OIL_EXC_FILTERED':'R521.2 R522.1 C521.1 U502.5',
        'GND':'C521.2 R522.2 R1218.2 C1402.2 C1408.2 C1411.2 Q1402.2 R1404.2 U1401.1 U1401.4 U1401.10 U1401.15',
        '+5V':'C1402.1 C1408.1 R1408.1 U1401.12 U1401.13',
        '/Sensor_Supply/Sensor_Recovery/SENSOR_BLEED':'Q1402.3 R1409.2',
        '/Sensor_Supply/Sensor_Recovery/SENSOR_DUMP':'Q1401.3 Q1402.1 R1408.2 C1411.1'}
    nets={}
    for q in circuit.iter('net'):
        for pin in q.findall('node'):
            label=pin.get('ref')+'.'+pin.get('pin')
            require(label not in nets,'repeated pin '+label)
            nets[label]=q.get('name')
    for net,pins in endpoints.items():
        require(all(nets.get(pin)==net for pin in pins.split()),'pickup topology '+net)


def build_check():
    from xml.etree import ElementTree as ET
    xml=ET.parse(BASE/'checks/native.xml')
    fitted(xml)
    part=xml.find(".//comp[@ref='R1408']/fields/field[@name='MPN']")
    pin=xml.find(".//net[@name='GND']/node[@ref='R1404']")
    oldtrim=xml.find(".//comp[@ref='R1404']/fields/field[@name='MPN']")
    oldleg=xml.find(".//comp[@ref='R521']/fields/field[@name='MPN']")
    for elt,attr,new in ((part,None,'RT0603BRD0720KL'),(pin,'pin','3'),
            (oldtrim,None,'RT0603BRD0714RL'),(oldleg,None,'RNCF0805TKW12K7')):
        old=elt.text if attr is None else elt.get(attr)
        if attr is None:elt.text=new
        else:elt.set(attr,new)
        try:
            fitted(xml)
        except ValueError:
            pass
        else:raise ValueError('trial incorrectly installed')
        if attr is None:elt.text=old
        else:elt.set(attr,old)
    fitted(xml)


def quick():
    seal()
    build_check()
    tables={n:load(n)for n in COUNTS}
    dispositions(tables)
    rejected=set()
    for trial_id,col,value in (
        ('domains','identical','False'),('domains','digest254','different'),
        ('domains','match_256','missing'),('current80','shunt_spare_mA','90'),('electrode_ac','bottom_ohm','1000'),('diode','bottom_ohm','1011.60225'),('lighter','quiescent_at_start_A','.003'),('trim_steps','fitted','True'),
        ('thin_steps','R1404','14.2'),('trim_wear','history','6'),
        ('tracking','kcl_uV','2'),('coupled','pre_source_V','-.01'),('coupled','lead_ns','1'),
        ('trim_steps','low','4.88'),('timing20','margin','-1'),
        ('charge','initial_uA','600'),('source','margin','-1'),
        ('copper','transfer_mOhm','0'),('tracking','margin_mV','-300'),
        ('stage','upper_A','0'),('bleed','Vreg','.351'),('bleed','FB_min','-.260'),
        ('upstream','inclusive128_A','.01'),('ground','command_delta_mV','50'),
        ('kelvin','discrepancy_us','0'),('spice','max_error_uV','15'),
        ('adverse','upper_A','0'),('negative','margin','-1'),
    ):
        prior=tables[trial_id][0][col]
        require(prior!=value and (trial_id,col) not in rejected,'invalid mutation')
        tables[trial_id][0][col]=value
        try:
            dispositions(tables)
        except ValueError:
            rejected.add((trial_id,col))
            continue
        else:
            raise ValueError('escaped mutation '+trial_id+':'+col)
        finally:
            tables[trial_id][0][col]=prior
    require(len(rejected)==28,'mutation coverage')
    print('Launch screens',sum(COUNTS.values()),'records,',len(rejected),'rejected mutations. Experiment only. HOLD.')


def full():
    from tempfile import TemporaryDirectory
    from concurrent.futures import ThreadPoolExecutor,as_completed
    def check(name):
        with TemporaryDirectory(prefix='gr86-launch-')as tmp:
            env=dict(os.environ,TZ='UTC',LC_ALL='C',LANG='C',PYTHONDONTWRITEBYTECODE='1',
                     PYTHONHASHSEED='0',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',
                     MKL_NUM_THREADS='1',SD_JOBS='1',TMPDIR=tmp,TMP=tmp,TEMP=tmp)
            return subprocess.run([env['CAM'],'-B',str(HERE/'verify.py'),'--table',name],
                                   cwd=tmp,env=env).returncode
    workers=min(6,max(1,int(os.environ.get('SD_JOBS','1'))))
    failed=[]
    # Start the longest independent tables first on a shared host.
    # The serial run preserves the original table order.
    first=('trim_steps','copper','tracking','domains','lighter','trim_wear') if workers>1 else ()
    queued=first+tuple(k for k in COUNTS if k not in first)
    require(len(queued)==len(COUNTS) and set(queued)==set(COUNTS),'complete replay queue')
    with ThreadPoolExecutor(max_workers=workers)as pool:
        tasks={pool.submit(check,key):key for key in queued}
        for job in as_completed(tasks):
            if job.result():
                failed.append(tasks[job])
    require(not failed,'table failures '+str(failed))
    seal()
    print('Launch tables independently recomputed.')


if __name__=='__main__':
    if sys.argv[1:2]==['--write']:
        for name in sys.argv[2:]:replay(name,True)
    elif sys.argv[1:]in ([],['--deep']):
        quick()
        if len(sys.argv)==2:full()
    elif sys.argv[1:2]==['--table'] and len(sys.argv)==3 and sys.argv[2]in COUNTS:
        replay(sys.argv[2],False)
    else:
        raise SystemExit('usage: python3 -B launch_study/verify.py [--deep]')

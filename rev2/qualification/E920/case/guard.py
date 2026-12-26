"""Independent review of units, limits, challenge coverage and signed failures."""
from collections import Counter, defaultdict
from itertools import product
from math import floor, isclose, isfinite, log10
from pathlib import Path
import xml.etree.ElementTree as ET

from stand import require,name,read,digest,HERE,E


def same(a,b):
    return isclose(float(a),float(b),rel_tol=1.e-7,abs_tol=2.e-8)


def check_artwork(d):
    records=d['bores']
    counts=defaultdict(dict)
    for r in records:
        key=r['x'],r['y']
        face=r['side']
        require(face in ('F','B')and face not in counts[key],'via sides')
        counts[key][face]=r
        gap=float(r['mask_center_mm'])
        require(same(float(r['land_clear_mm'])+.5*float(r['land']),gap)and
                same(float(r['bore_clear_mm'])+.5*float(r['diameter']),gap),'film geometry')
    require(len(counts)==903 and len(records)==1806,'physical barrel coverage')
    margins=[]
    inventory={(float(r['x_mm']),float(r['y_mm'])):r for r in read(E/'factory/via-drills-HOLD.csv')}
    prior=read(E/'checks/via-requests-HOLD.csv')
    require(len(inventory)==68 and len(prior)==69,'nominal list')
    for key,q in counts.items():
        t,b=q['F'],q['B']
        x,y=map(float,key)
        status=inventory.get((x,y),{}).get('recommended_process','outside previous subset')
        require(t['net']==b['net']and t['stage']==b['stage']==status,'paired process')
        if status!='fill and cap':
            margins.append(min(float(t['land_clear_mm']),float(b['land_clear_mm'])))
    require(len(margins)==847 and same(min(margins),.095),'remaining lands')
    thresholds={0:0,5:0,10:1,31:17,40:26,75:53,90:69,125:116,150:161}
    require({int(r['loss_um']):int(r['extra_drills'])for r in d['losses']}==thresholds,'guard crossings')
    for r in d['losses']:
        cut=.09+.001*int(r['loss_um'])
        need=sum(x+1.e-10<cut for x in margins)
        require(need==int(r['extra_drills'])and need+56==int(r['combined_caps']),'no double-count')
    require(len(d['films'])==2 and all(float(r['overlap_silk_mm2'])<1.e-6 for r in d['films']),'ink')


def check_room(d):
    pockets=[r for r in d['sheet'] if r['principle']=='True']
    require(len(pockets)==8 and all(float(p['volume_spare_pct'])>5. and
        float(p['contact_W_m2K'])>2500. and float(p['edge_lower_mm'])>0. for p in pockets),'pockets')
    require(sum(r['separate']=='False'for r in d['crowded-separation'])==2,'prior collisions')
    require(len(d['separation'])==81 and all(float(r['least_mm'])>.075 and r['separate']=='True'
        for r in d['separation']),'separation')
    require(len([r for r in d['sizing']if r['chosen']==r['highest']=='True'])==2,'pocket choice')
    support=[r for r in d['mounting']if r['center_radial_mm']=='0.1'and r['diameter']=='5.1']
    require(len(support)==12 and all(float(r['seat_width_mm'])>.07499 and r['clear']=='True'
        for r in support),'bearing width')
    require(any(r['clear']=='False'for r in d['mounting']),'mount adversaries')
    selected=[r for r in d['bodies']if r['selected']=='True']
    require(len(selected)==2 and all(r['possible']=='True' and float(r['least_mm'])>.070
        and float(r['volume_spare_pct'])>5. for r in selected),'cover clearance')
    require(any(r['site']=='U201'and r['possible']=='False'and r['geometry']=='pocket'
        for r in d['bodies']),'shield control')
    require(len(d['exclusions'])==12 and all(float(r['wireless_reserve_mm'])>.079
        and float(r['keepout_clearance_mm'])>0 and float(r['mount_radial_mm'])>0
        for r in d['exclusions']),'RF and mounting')
    require(len(d['rooms'])>210 and all(r['clear']=='True' for r in d['rooms']),'mating clearance')
    require(len(d['frame-field'])>500 and all(same(r['pF_at10mm'],float(r['area_mm2'])*.00088541878128)
        for r in d['frame-field']),'capacitance units')


def check_plate(d):
    trials=d['analytical']
    require(len(trials)==6 and {r['check']for r in trials}=={'tip','square'},'reference coverage')
    for kind in ('tip','square'):
        error=[abs(float(r['rel_error']))for r in trials if r['check']==kind]
        require(error[0]>error[1]*3. and error[1]>error[2]*3. and error[2]<.00018,'analytic refinement')
    require(len(d['boundary'])==9 and all(t['equilibrium']=='True'and
        float(t['least_compliance_um_N'])>0. for t in d['boundary']),'equilibrium')
    h={(q['setting'],q['pitch_mm'],q['site'],q['force_site']):float(q['normal_um_N'])
       for q in d['compliance']}
    require(len(h)==900 and all(same(v,h[s,p,b,a]) for (s,p,a,b),v in h.items()),'reciprocity')
    for tag,n in [('tracking',900),('shift',100)]:
        rows=d[tag]
        require(len(rows)==n and all(float(r['limiting_kPa'])>35. for r in rows),'pressure')
        require(all(same(.01032*(1.-float(r['pressure_kPa'])/float(r['limiting_kPa'])),
            r['local_spare_mm'])for r in rows),'pressure reserve')
        require(any(float(r['local_spare_mm'])<0. for r in rows),'mechanical negatives')
    require(len(d['fixture'])==520 and len(d['bend'])==90,'force accounting')


def check_thermal(d):
    require(len(d['direct'])==6 and all(abs(float(r['direct_error_K']))<1.e-6
        for r in d['direct']),'wall perturbation')
    require(len(d['contact-replay'])==30 and all(r['matches_previous']=='True'
        for r in d['contact-replay']),'prior coupling')
    # Pin the regenerated 256 predictions and require the original gates.
    # The 0.5 K/W wall also fails at the largest contact loss. A result
    # merely having the same sign as the 190 control is insufficient.
    coupled=d['coupling']
    key=lambda q:tuple(q[k] for k in ('mode','contacts','film_W_m2K','specific_K_mm2_W',
                                     'plate_K_W','U_K_W','D_K_W'))
    rows={key(q):q for q in coupled}
    require(len(rows)==len(coupled)==540,'thermal matrix')
    for q in coupled:
        ok=all(float(q[k])>=0. for k in ('least_spare_K','U121_spare_K_W','D1111_junction_spare_K'))
        require(same((float(q['case_C'])-60.)/float(q['plate_K_W']),q['case_W'])
            and q['runs']=='14' and 0<=int(q['within'])<=14
            and (q['compatible']=='True')==(q['within']=='14')==(ok and q['transfer_le_source']=='True'),
            'contact gate or power balance')
    for mode,plate,spares in [
            ('centered','1',(.2636618946,.08029553542,-.1738141907)),
            ('guaranteed','1',(-.131338664,-.333833517,-.955433122)),
            ('guaranteed','0.5',(1.256620519,.6842928586,-.1531206694))]:
        for contact,spare in zip(('290.3094','340.3094','415.3094'),spares,strict=True):
            q=rows.get((mode,'all','10',contact,plate,'35','50'))
            require(q is not None and same(q['least_spare_K'],spare) and
                    int(q['within'])==(14 if spare>=0. else 7),'ideal contact')
    q=rows.get(('guaranteed','rear','10','290.3094','1','35','50'))
    require(q is not None and q['hot']=='C407' and q['within']=='0' and
            same(q['least_spare_K'],-2.10604196),'rear only')

    require(len(d['plate-check'])==18 and all(float(q['max_residual_W'])<1.e-8 and
        float(q['balance_W'])<1.e-6 and float(q['reciprocity_K_W'])<1.e-6 for q in d['plate-check']),
        'thermal conservation')
    require(len(d['spread'])==1440 and len(d['plate-paths'])==2016,'heat paths')
    index={(r['model'],r['wall_K_W'],r['U_K_W'],r['D_K_W']):r for r in d['spread']}
    require(len(index)==1440,'wall duplicates')
    for key,sign in [(('local_duct','0.5','35','65'),1),(('local_duct','0.5','35','75'),-1),
                     (('first','1','35','50'),-1),(('local','1','35','50'),-1)]:
        r=index[key]
        require(float(r['spare_K'])*sign>0. and (int(r['compatible'])==14)==(sign>0),'sink sensitivity')
    for t in d['plate-paths']:
        require(same(t['case_W'],(float(t['wall_C'])-60.)/float(t['wall_K_W']))and
            float(t['top_C'])>=float(t['wall_C']),'wall balance')
    rows=d['exchange']
    full=[t for t in rows if t['D_K_W']=='65']
    require(len(rows)==26 and len(full)==14 and all(t['within']=='True'and
        float(t['spare_K'])>0. for t in full)and any(t['within']=='False'for t in rows),
        'independent links')
    # The direct generator subtracts the serialized 35/50 plate result
    # before rounding the direct result or the difference. Check that
    # three independently stored values still describe the same run.
    def key(r):
        return tuple(r[k] for k in ('model','wall_K_W','fraction','profile'))

    def rounding(value):
        return 0. if value==0 else .5*10.**(floor(log10(abs(value)))-9)

    plate={key(r):r for r in d['plate-paths'] if (r['U_K_W'],r['D_K_W'])==('35','50')}
    direct=[r for r in rows if r['D_K_W']=='50']
    errors=d['exchange-error']
    require(len(direct)==len(errors)==len(set(map(key,direct)))==12,'distributed comparison coverage')
    for a,c in zip(direct,errors,strict=True):
        require(key(a)==key(c) and key(a) in plate and a['U_K_W']=='35','distributed comparison key')
        b=plate[key(a)]
        for field in ('spare_K','D1111_lead_C','U201_land_C','wall_C','U121_spare_K_W'):
            x,y,diff=float(a[field]),float(b[field]),float(c['delta_'+field])
            require(all(map(isfinite,(x,y,diff))) and
                    abs((x-y)-diff)<=rounding(x)+rounding(diff)+1.e-12,'distributed '+field)


def check_bond(d):
    models={'pads','pads_hi','pads_bond','pads_duct','pads_force'}
    checks=d['bond-check']
    require(len(checks)==5 and {q['case']for q in checks}==models and
            all(float(q['max_residual_W'])<1.e-8 and float(q['balance_W'])<1.e-6
                and float(q['reciprocity_K_W'])<1.e-6 and
                float(q['tab_F_mm2'])==1078 and float(q['tab_B_mm2'])==1024
                for q in checks),'bond conservation or external area')
    paths=d['bond-paths']
    keys=set(product(models,('fitted','screen'),(0.,.25,.30,.50,.70,.75,1.)))
    index={(r['model'],r['profile'],float(r['fraction'])):r for r in paths}
    require(len(paths)==70 and set(index)==keys and len(d['bond'])==400,'bond coverage')
    for q in paths:
        require(same(q['case_W'],2*(float(q['wall_C'])-60.)) and
                float(q['top_C'])>=float(q['wall_C']) and
                all(float(q[k])>0. for k in ('U_W','D_W','available_U_K_W','available_D_K_W')),
                'bond heat balance')
    for model in models:
        cohort=[r for r in paths if r['model']==model]
        row,=[r for r in d['bond']if r['model']==model and r['wall_K_W']=='0.5'
                and r['U_K_W']=='35'and r['D_K_W']=='65']
        require(same(row['spare_K'],min(float(r['spare_K'])for r in cohort)) and
                int(row['compatible'])==sum(q['within']=='True' for q in cohort) and
                (int(row['compatible'])==14)==(model in ('pads_duct','pads_force')),
                'bond reserve')
    direct=d['bond-direct']
    require(len(direct)==14 and len({(r['profile'],r['fraction'])for r in direct})==14,
            'bond direct coverage')
    for q in direct:
        orig=index['pads_duct',q['profile'],float(q['fraction'])]
        require(q['model']=='pads_duct' and q['within']=='True' and float(q['spare_K'])>0.
            and float(q['U121_spare_K_W'])>0. and abs(float(q['delta_spare_K']))<.5 and
            all(abs(float(q[k])-float(orig[k])-float(q['delta_'+k]))<2.e-6 for k in
                ('spare_K','D1111_lead_C','U201_land_C','wall_C','U121_spare_K_W')),
            'direct bond solve')


def check_lines(d):
    require(len(d['feed'])==195 and len(d['repeat'])==60,'inlet cases')
    for raw,audit in [('feed','source-check'),('repeat','cycles')]:
        for q,r in zip(d[raw],d[audit],strict=True):
            for n,k,v in (('peak_F101','main_peak_A',.790),('F1101','remote_peak_A',.890),
                        ('peak_both','F1_peak_A',1.790),('D101_V','D101_V',.700),
                        ('slew_up','rise_V_us',.020),('slew_down','fall_V_us',.250)):
                require(same(v,float(q[n])+float(r[k])),'reserved limit '+k)
            require(same(max(float(q['F101_cycle_A']),float(q['F101_RMS']))+float(r['main_RMS_A']),.590)
                and same(max(float(q['F1101_cycle_A']),float(q['rms_1101']))+float(r['remote_RMS_A']),.740),
                'RMS')
    require(any(r['source_inside']==r['slew_clear']=='True' and r['peak_clear']=='False'
        for r in d['source-check']),'slew-only miss')
    require(len(d['common-feed'])==65 and len(d['repeat-summary'])==20 and len(d['source-step'])==15,
        'source ensembles')
    fixed=[q for q in d['repeat-summary']if q['shape']=='fixed' and q['box_uF']=='120']
    require([q['joint']for q in fixed]==['3','3','0'],'periodic current')
    require(len(d['duty'])==42 and all(0.<float(q['boundary_share'])<1. for q in d['duty']),'RMS rates')


def guard(d):
    for fn in (check_artwork,check_room,check_plate,check_thermal,check_bond,check_lines):fn(d)
    plans=[
        (check_artwork,'bores','bore_clear_mm','999'),
        (check_artwork,'losses','extra_drills','200'),
        (check_artwork,'bores','stage','other'),
        (check_room,'sheet','contact_W_m2K','1000'),
        (check_room,'separation','least_mm','0'),
        (check_room,'exclusions','wireless_reserve_mm','0'),
        (check_room,'rooms','clear','False'),
        (check_room,'frame-field','pF_at10mm','1e6'),
        (check_plate,'analytical','rel_error','0'),
        (check_plate,'boundary','equilibrium','False'),
        (check_plate,'compliance','normal_um_N','-10000'),
        (check_plate,'tracking','local_spare_mm','100'),
        (check_plate,'shift','limiting_kPa','1'),
        (check_thermal,'coupling','least_spare_K','-1'),
        (check_thermal,'coupling','case_W','0.001'),
        (check_thermal,'coupling','within','7'),
        (check_thermal,'plate-check','balance_W','0.1'),
        (check_thermal,'plate-paths','case_W','0'),
        (check_thermal,'exchange-error','delta_spare_K','0.05073242367'),
        (check_thermal,'exchange-error','wall_K_W','1'),
        (check_thermal,'exchange-error','delta_wall_C','nan'),
        (check_bond,'bond-check','tab_F_mm2','1077'),
        (check_bond,'bond-paths','case_W','1'),
        (check_bond,'bond-direct','delta_spare_K','1'),
        (check_thermal,'direct','direct_error_K','1'),
        (check_lines,'feed','peak_F101','0'),
        (check_lines,'repeat','F1101_cycle_A','2'),
        (check_lines,'source-check','D101_V','0.7'),
        (check_lines,'cycles','rise_V_us','0.04'),
    ]
    for fn,tag,key,value in plans:
        i=1 if tag=='compliance'else 0
        rows=d[tag][:]
        rows[i]=dict(rows[i],**{key:value})
        try:fn(dict(d,**{tag:rows}))
        except ValueError:continue
        raise ValueError('missed control '+tag+' '+key)
    return len(plans)

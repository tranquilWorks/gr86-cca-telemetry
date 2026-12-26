"""Recheck the issue 256 L121 evidence offline. No approval or reservation path."""
import argparse
import csv
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
import io
from itertools import product
import json
from math import pi, sqrt
from pathlib import Path
import re
import sys
from alternatives import checks

HERE = Path(__file__).resolve().parent
PCB = '6336da91507fb06dad61b83387dd0f436b414441b2adaa2e6e4bb6bb765d7328'
FIT = '7443551221'
LAND = 'RevB:E917_WE_HCI1365'
# Parameter transcriptions and scope of use in README.md. Do not redistribute vendor models.
# nominal uH, mOhm@20C, Isat10 / Isat30 typical A, parallel ohm, parallel pF, typical MHz
PARTS = {'7443551181': (18, 22.0, 3.5, 7.5, 5179, 5.65, 16),
         FIT:          (22, 24.7, 3.0, 6.5, 4310, 6.20, 14),
         '7443551331': (33, 30.5, 2.5, 5.5, 5276, 7.71, 11)}
D = Decimal


def require(ok, why):
    if not ok:
        raise ValueError(why)


def read(root, f):
    with (root/f).open(encoding='utf8', newline='') as fp:
        return list(csv.DictReader(fp))


def one(root, f, **filters):
    q, = [q for q in read(root, f) if all(q[k] == v for k, v in filters.items())]
    return q


def screen(root):
    require(sha256((root/'cad/GR86_Rev1.kicad_pcb').read_bytes()).hexdigest()==PCB, 'wrong PCB')
    q = json.loads((root/'parts.json').read_text())['L121']
    require(q['MPN']==q['SupplierMPN']==FIT and q['Footprint']==LAND and q['LCSC']=='C1331247'
            and q['Assembly']=='FACTORY_SMT' and not q['dnp']
            and q['ProcurementRoute']=='JLC_GLOBAL_RECHECK', 'wrong L121 identity or route')
    p = one(root,'factory/public-20261226-HOLD.csv', code='C1331247', listed_mpn=FIT,
            observed_UTC='2026-12-26', isBuyComponent='0', canPresaleNumber='162',
            noBuyReason='This product is no longer manufactured.', reel='400', status='HOLD')
    require(p['page_sha256']=='daa9a5c8fa1c86f1ed74fdd22036e4e380163eac6548a3035d6406ed04bfaf52',
            'public observation changed')
    one(root,'factory/lots-HOLD.csv', refs='L121', mpn=FIT, owner_work='none',
        A_net='25', B_net='25', pool_net='50', assembly_approved='', status='HOLD')
    one(root,'factory/intake-20261226-HOLD.csv', refs='L121', mpn=FIT, confirmed_intake='',
        reserved='', status='HOLD', public_lookup=p['code'], net_each='25', net_annual='50',
        USD_at_net='78.0175', USD_at_annual_net='140.350')
    one(root,'factory/response-20261226-HOLD.csv', mpn=FIT, candidate_code=p['code'],
        buy_status_resolved='', OEM_trace='', automated_SMT='', sku='', assembly_approval='')
    # Recheck demand and selection against the live converted source, not just the legend.
    service = [float(q['L_uH']) for q in read(root,'buck/stimuli.csv') if q['study']=='service_study']
    require(len(service)==32 and set(service)=={14.08,22.,26.4}, 'changed switched L sweep')
    return p


def supply(p):
    jlc = [(int(level.split(':')[0]), level.split(':')[-1]) for level in p['price_USD'].split('|')]
    # Relevant unit tiers only. No order, MOQ waiver, offer, carrier or uptake is implied.
    routes = [('blocked JLC','C1331247','USD',jlc,0,1),
              ('cut','732-2183-1-ND','USD',[(1,'3.48'),(10,'3.41'),(50,'3.15')],0,1),
              ('Digi-Reel','732-2183-6-ND','USD',[(1,'3.48'),(10,'3.41'),(50,'3.15')],7,1),
              ('factory reel','732-2183-2-ND','USD',[(400,'2.375')],0,400),
              ('cut','710-7443551221','EUR',[(1,'3.09'),(10,'3.03'),(50,'2.80')],0,1),
              ('MouseReel','710-7443551221','EUR',[(1,'3.09'),(10,'3.03'),(50,'2.80')],5,1),
              ('factory reel','710-7443551221','EUR',[(400,'2.11')],0,400),
              ('cut','88T7043','USD',[(1,'3.33'),(25,'3.27')],0,1)]
    results = []
    for carrier, sku, currency, tiers, fee, multiple in routes:
        def plan(need):
            count = (need+multiple-1)//multiple*multiple
            unit = D(max(t for t in tiers if t[0]<=count)[1])
            return count, unit*count+fee
        for extra in (0,1,5):
            demand = 25+extra
            na, a = plan(demand)
            n2, together = plan(2*demand)
            if sku=='C1331247' and extra==0:
                require((a,together)==(D('78.0175'),D('140.350')), 'issued price mismatch')
            if sku=='732-2183-6-ND' and extra==0:
                require((a,together,2*a-together)==(D('92.25'),D('164.50'),D('20')), 'reel arithmetic')
            if carrier=='MouseReel' and extra==0:
                require((a,together)==(D('80.75'),D('145')), 'MR arithmetic')
            money = lambda v: v.quantize(D('.01'), rounding=ROUND_HALF_UP)
            results.append(dict(mpn=FIT, sku=sku, packaging=carrier, currency=currency,
                    extra_each=extra, pieces_each=na, one_date=money(a), two_dates=money(2*a),
                    pieces_if_shared=n2, shared_amount=money(together),
                    max_extra_before_shared_advantage_lost=money(2*a-together),
                    shared_unassigned=n2-2*demand, reserved=0, status='HOLD'))
    require(len(results)==24 and all(r['reserved']==0 for r in results), 'public stock credit')
    return results


def dcr(rs, t, error=1):
    return rs*(1+error*.1)*(1+.00393*(t-20))


def power(vin, out, current, f, inductance, resistance, hs=.150, ls=.085):
    """Averaged loss and balanced triangular ripple under the issued approximation."""
    on_drop = vin-current*hs-out
    off_drop = out+current*ls
    rise = on_drop - current*resistance/1000
    fall = off_drop + current*resistance/1000
    duty = fall/(rise+fall)
    require(0 < duty < 1, 'duty')
    ripple = 1000*duty*rise/(inductance*f)
    require(abs(ripple-1000*(1-duty)*fall/(inductance*f)) < 1e-12, 'volt seconds')
    mean_sq = current**2+ripple**2/12
    peak = current + .5*ripple
    v2 = duty*on_drop**2+(1-duty)*off_drop**2
    return ripple, peak, mean_sq, v2


def replay(root):
    """Cross-check every relevant row including the saturation and thermal controls."""
    seen = set()
    addressed, stress = [], []
    for q in read(root, 'thermal/winding-HOLD.csv'):
        if q['ref']!='L121':
            continue
        t, v, u, i, f, L = (float(q[k]) for k in ['coil_C','line_V','out_V','DC_A','kHz','uh'])
        seen.add((t,v,u,i,f,L))
        r = dcr(24.7,t)
        di, peak, i2, _ = power(v,u,i,f,L,r)
        good = t<=125 and L>=14.08
        require(q['addressed']==str(good) and abs(r-float(q['hot_DCR_mOhm']))<1e-7
                and abs(di-float(q['ripple_A']))<1e-8 and abs(peak-float(q['peak_A']))<1e-8
                and abs(i2*r-float(q['power_link_mW']))<2e-7, 'changed winding result')
        (addressed if good else stress).append(peak)
    grid = product((-40,25,125,155), (8,10,12,16), (4.9005,5.0995), (.869510775,.93),
                   (440,500,560), (12.32,14.08,17.6,22,26.4))
    require(seen==set(grid) and (len(addressed),len(stress))==(576,384)
            and max(addressed)<1.25<max(stress), 'winding coverage or stress lost')
    faults = []
    for q in read(root,'thermal/fault-HOLD.csv'):
        if q['ref']!='L121':
            continue
        vin, keep, delay = [float(q[k]) for k in ('vin_V','retain_fraction','extra_delay_ns')]
        value = 5.3+vin*delay/(1000*22*.8*keep)
        require(abs(value-float(q['post_trip_peak_A']))<2e-8 and q['qualified']=='False'
                and value>3., 'fault bound or adverse status')
        faults.append((vin,keep,delay))
    require(len(faults)==120 and set(faults)==set(product((8,12,16,24,40,60),(.8,.7,.5,.2),
            (0,150,300,600,1200))), 'fault coverage')
    src = one(root,'thermal/source-HOLD.csv',profile='screen',ref='L121')
    heat = (.93**2+.57**2/12)*42+25
    require(abs(heat-float(src['heat_W'])*1000)<1e-9, 'heat allowance')
    return heat


def compare(heat):
    out = []
    for mpn,(L,rs,s10,s30,rp,cp,srf) in PARTS.items():
        low, high = L*.64, L*1.2
        cold, hot, maxr = dcr(rs,-40,-1), dcr(rs,125), dcr(rs,155)
        # Retain the project's 0.8 post-tolerance incremental-L fraction as an assumption.
        cases = [(v,u,i,f,l,dcr(rs,t,k),a,b) for v,u,i,f,l,t,k,(a,b) in product(
            (8,10,12,16), (4.9005,5.0995), (.869510775,.93), (440,500,560),
            (low,L,high), (-40,25,125),(-1,1),((.150,.085),(.095,.045)))]
        calc = [power(*c) for c in cases]
        ripple, peak, v2 = (max(q[k] for q in calc) for k in (0,1,3))
        loss = max(i2*c[5] + 1000*x/rp for (_,_,i2,x),c in zip(calc,cases,strict=True))
        # Cp stores and returns energy. C(dV/dt) concerns terminal spikes, not winding current.
        cap10 = cp*16/10
        freq = 1/(2*pi*sqrt(L*1e-6*cp*1e-12))/1e6
        # Published typical SRF and the equivalent network can legitimately differ.
        require(round(freq,3)=={'7443551181':15.782,FIT:13.627,'7443551331':9.978}[mpn],
                'unexpected LC model')
        post = lambda ns: 5.3+16*ns/(1000*low)
        faults = [why for why,yes in (('low_L',low<14.08), ('high_L',high>26.4),
                    ('peak',peak>1.25), ('hot_DCR',hot>42), ('typ30_at_600ns',post(600)>s30)) if yes]
        expected = {'7443551181':['low_L','peak'], FIT:[],
                    '7443551331':['high_L','hot_DCR','typ30_at_600ns']}
        require(faults==expected[mpn] and post(0)>s10, 'rejects changed')
        out.append(dict(mpn=mpn,Lmin_trial_uH=low,Lmax_trial_uH=high,DCRlow_m40_mOhm=cold,
            DCRhigh_125_mOhm=hot,DCRhigh_155_mOhm=maxr,margin42_at125_mOhm=42-hot,
            ripple_A=ripple,peak_A=peak,spare_to_1p25_A=1.25-peak,
            linear_f0_MHz=freq,listed_f0_MHz=srf,LC_delta_pct=100*(freq/srf-1),cap_edge_10ns_mA=cap10,
            loss_Rp_max_mW=1000*v2/rp,trial_Rp_spare_mW=25-1000*v2/rp,
            combined_linear_max_mW=loss,trial_heat_spare_mW=heat-loss,
            post600ns_A=post(600),post1200ns_A=post(1200),to_typ30_ns=(s30-5.3)*1000*low/16,
            screen_reasons=' '.join(faults),status='REJECT' if faults else 'HOLD'))
    return out


def mounted(root):
    """Independent normal clearance along the local C127 / L121 separation direction."""
    from math import cos, sin, radians
    one(root,'factory/process-HOLD.csv',ref='L121',mpn=FIT,stage='2',smd='2',
        role='FACTORY_SMT',face='F',oven_passes='1',status='HOLD')
    one(root,'factory/positions-HOLD.csv',ref='L121',mpn=FIT,native_footprint=LAND,
        native_rotation_deg='90.000000',side='top',jlc_rotation_deg='',status='HOLD')
    coil = one(root,'factory/landmarks-HOLD.csv', ref='L121', angle_deg='90.0',
               pad_net='5V_SW',reference_pad='1',body_neighbor='C127',swept_neighbor='C127')
    mlcc = one(root,'factory/landmarks-HOLD.csv', ref='C127',angle_deg='0.0')
    require(abs(float(coil['origin_x_mm']) - float(coil['pad_x_mm']) - 5.25)<1e-8,'axis')
    footprint = (root/'cad/libraries/RevB.pretty/E917_WE_HCI1365.kicad_mod').read_text()
    for n,y in [('1','-5.25'),('2','5.25')]:
        require(f'(pad "{n}" smd roundrect (at 0 {y}) (size 5 4.5) (layers "F.Cu" "F.Mask" "F.Paste")' in
                ' '.join(footprint.split()),'terminal '+n)
    require(footprint.count('(roundrect_rratio 0.05555555556)')==2,'rounding')
    stencil = one(root,'factory/stencil-HOLD.csv', ref='L121', finished='2', excluded='0')
    paste = float(stencil['paste_mm2'])
    ideal = 2*(5*4.5 - (4-pi)*.25**2)
    require(abs(paste-ideal)<.0001 and float(stencil['min_area_ratio_100um'])>12 and
            float(stencil['nominal_exposed_fraction'])>=.999,'apertures')
    def extents(q):
        data = (root/'cad/models'/q['review_models']).read_bytes()
        require(sha256(data).hexdigest()==q['model_sha256'], 'STEP identity')
        points = [tuple(map(float,k.split(','))) for k in
                  re.findall(r"CARTESIAN_POINT\('',\(([^)]+)\)\)", data.decode())]
        return tuple(max(c)-min(c) for c in zip(*points,strict=True))
    a,b = extents(coil),extents(mlcc)
    require(a==(13.3,14.,6.5) and b==(3.6,2.8,2.2),'body bounds')
    y = abs(float(coil['origin_y_mm'])-float(mlcc['origin_y_mm']))
    def gap(pos,deg):
        # Support on board Y. Both rectangles enlarge their Y projections on [0,4°].
        return y-2*pos-((a[0]+b[1])*cos(radians(deg))+(a[1]+b[0])*sin(radians(deg)))/2
    # body_screen.swept adds a half-degree chord guard to each body.
    sagitta = sum(sqrt(u*u+v*v)*.5*(1-cos(radians(.25))) for u,v,_ in (a,b))
    require(abs(gap(0,0)-float(coil['body_mm']))<1e-8 and
            abs(gap(.1,2)-sagitta-float(coil['swept_gap_mm']))<1e-6 and
            float(coil['gap_at_100um_2deg_mm'])<0, 'clearance or radial pressure lost')
    room = float(one(root,'case/rooms-HOLD.csv',ref='L121',side='F',status='HOLD')['useful_Z_mm'])
    free = room-a[2]
    require(free==1 and gap(.1,2)>0>gap(.175,2) and gap(.1,3)>0>gap(.1,3.01),'mechanical controls')
    return dict(gap_nominal_mm=gap(0,0),gap_50um_1deg_mm=gap(.05,1),gap_100um_2deg_mm=gap(.1,2),
                gap_175um_2deg_mm=gap(.175,2),gap_100um_3deg_mm=gap(.1,3),gap_100um_3p01deg_mm=gap(.1,3.01),
                swept_mm=gap(.1,2)-sagitta,
                per_part_Y_to_zero_2deg_mm=gap(0,2)/2, room_before_joint_mm=free,
                stencil_cavity_low_mm3=paste*.09,stencil_cavity_high_mm3=paste*.10)


def thermal(root):
    rows = [q for q in read(root,'thermal/spread-HOLD.csv') if q['ref']=='L121']
    require(len(rows)==70, 'spread coverage')
    out = []
    for h in [5,10,20,35,60]:
        subset = [q for q in rows if int(q['h_W_m2K'])==h]
        peak = max(subset,key=lambda q:float(q['peak_pad_at_60_C']))
        pad = float(peak['peak_pad_at_60_C'])
        require(abs(60+float(peak['pad_max_rise_K'])-pad)<1e-6, 'pad nodal rise')
        out.append(dict(h_W_m2K=h, rows=len(subset), profile=peak['profile'], stack=peak['stack'],
                        model=peak['model'], grid_mm=peak['grid_mm'], peak_pad_C=pad,
                        pad_to_125_K=125-pad,pad_to_155_K=155-pad,
                        same_rise_at105_C=pad+45,status='HOLD'))
    require(out[0]['pad_to_155_K']<0<out[1]['pad_to_125_K'] and
            out[2]['pad_to_125_K']>30,'exposure controls')
    return out


def process_controls():
    """Deliberate boundary cases. Use exact calendars in the hypothetical pool example."""
    shipped = date(2026,1,15)
    first = date(2026,7,15)
    anniversary = shipped.replace(year=shipped.year+1)
    second = date(2027,1,15)
    require(first<second==anniversary and second+timedelta(days=1)>anniversary, 'calendar control')
    # Ages exactly at the boundary have no scheduling guard. Unknown dates stay unqualified.
    def room(last_use):
        return (anniversary-last_use).days if last_use is not None else None
    require([room(v) for v in (first,second,second+timedelta(days=1),None)] == [184,0,-1,None],
            'storage pressure')
    require(350<12*12.3*5.9<14*13.3*6.5<2000 and 5.9>2.5,'classification size')
    def margin(oven, error):
        return 245-(oven+5+error)
    require((margin(240,0),margin(240,1),margin(255,0))==(0,-1,-15),'body excursion')
    return dict(days_A=room(first),days_B=room(second),days_B_plus1=room(second+timedelta(days=1)),
                standard_nominal_upper_K=margin(240,0), standard_upper_plus1_K=margin(240,1),
                economic_upper_K=margin(255,0))


def evidence(root):
    all_rows = read(HERE,'launch-HOLD.csv')
    keys = (8,15,229,269,271)
    require(len(all_rows)==12 and set(int(r['launch']) for r in all_rows)==set(keys),'contrasts')
    for idx in keys:
        items = [r for r in all_rows if int(r['launch'])==idx]
        q = {r['trial']:r for r in items}
        label = 'cold' if idx<100 else 'hot'
        fields = {'issued':(42,150,85),'DCRmin':(dcr(24.7,-40,-1),150,85)}
        if idx==8:
            fields.update(DCR20=(24.7,150,85),DCRmin_FETtyp=(dcr(24.7,-40,-1),95,45))
        require(len(items)==len(fields) and set(q)==set(fields),'contrast cases')
        if label=='cold':
            target=one(root,'buck/pwm80-launch-HOLD.csv',matrix=label,index=str(idx))
        else:
            target=read(root,'buck/pwm80-tps-HOLD.csv')[idx]
        for name, row in q.items():
            for field in ('IL_high_A','winding_spare_mA','shunt_spare_mA','minimum_guard_mV',
                          'X_spare_mV','Y_spare_mV','sd_X','sd_Y','KCL_nA'):
                x = float(row[field])
                require(name!='issued' or abs(float(target[field])-x)<2e-6, field)
            require(all(abs(float(row[k])-v)<1e-8 for k,v in zip(
                ('DCR_mOhm','HS_mOhm','LS_mOhm'),fields[name],strict=True)), 'resistance coefficients')
            require(row['matrix']==target['matrix']==label and row['status']=='HOLD'
                    and row['profile']==target['profile'] and target['card_uF']=='34.788' and
                    row['profile_ok']==str(idx in (8,229)) and
                    row['electrical_ok']==target['conditional_screen']==str(idx!=271) and
                    (float(row['shunt_spare_mA'])<0)==(idx==271) and
                    float(row['KCL_nA'])<10 and float(row['IL_high_A'])<=1.25,'launch verdict')
        if idx==8:
            require(11<float(q['DCRmin']['shunt_spare_mA'])<float(q['issued']['shunt_spare_mA']),
                    'cold contrast')
    return sha256((HERE/'launch-HOLD.csv').read_bytes()).hexdigest()


def as_csv(rows):
    fp = io.StringIO()
    writer = csv.DictWriter(fp,fieldnames=list(rows[0]),lineterminator='\n')
    writer.writeheader()
    for row in rows:
        writer.writerow({k:(f'{v:.8f}' if isinstance(v,float) else v) for k,v in row.items()})
    return fp.getvalue()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--product', type=Path, default=HERE.parents[1])
    ap.add_argument('--print', dest='report',choices=['supply','limits','thermal','process','options','sxn'])
    args = ap.parse_args()
    root = args.product.resolve()
    pub = screen(root)
    heat = replay(root)
    options, sxn = checks(HERE,read,require,pub,heat,power)
    reports = dict(options=options,sxn=sxn,limits=compare(heat), supply=supply(pub), thermal=thermal(root),
                   process=[dict(pcb_sha256=PCB, launch_sha256=evidence(root),
                                 heat_mW=heat, **mounted(root), **process_controls(), status='HOLD')])
    if args.report:
        sys.stdout.write(as_csv(reports[args.report]))
        return
    for name, rows in reports.items():
        require((HERE/(name+'-HOLD.csv')).read_bytes()==as_csv(rows).encode(), name+' stale')
    print('L121 256 HOLD. 960 winding + 120 fault + 70 thermal checks. '
          'SXN sensitivities + four rejects. 24 cost cases, no allocation. Twelve launch receipts checked.')


if __name__=='__main__':
    main()

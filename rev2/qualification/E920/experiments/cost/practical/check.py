"""Offline price and D101 checks. The observation files grant no procurement authority."""
import argparse
from decimal import Decimal as D
from hashlib import sha256
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as xml

P = Path(__file__).resolve().parent
E = P.parents[2]
F = E / 'factory'
EARLIER = E.parent / 'E912/checks/protection'
sys.path.insert(0, str(F))
import catalogue as cat

if not __debug__:
    raise SystemExit('Run without -O')


def pinned(path, digest):
    data = path.read_bytes()
    assert sha256(data).hexdigest() == digest, path
    return data


def public(pages):
    f = P / 'public-HOLD.csv'
    pinned(f, 'c19ad3f3662a4dd672565a647e8728cfa84e795a5898baddd845467aa15200f5')
    sample = cat.read(f)
    if pages:
        assert cat.serialize(
            [cat.extract(pages / ('short-' + r['code'] + '.html'), r['code'])
             for r in sample]) == f.read_bytes()
    master = F / 'public-20261226-HOLD.csv'
    plan = F / 'intake-20261226-HOLD.csv'
    pinned(master, 'bcc7095f35c10f040209c43af2fab69f147742a5a2b9ce190337af3b069b9eec')
    pinned(plan, '75630f3c35b4383080344e6b31f7b92557b75af640ee9b144aa0dd8e2ffc5106')
    old = {r['code']: r for r in cat.read(master)}
    new = {r['code']: r for r in sample}
    assert len(new) == len(sample) == 36 and len(old) == 217
    assert set(new) - set(old) == {'C6216233','C6473187','C7357199'}
    assert set(cat.EXTRA.values()) <= set(new)
    changes = {(key,k): (old[key][k], new[key][k]) for key in old.keys() & new
               for k in old[key] if k != 'page_sha256' and old[key][k] != new[key][k]}
    assert changes == {('C1694494','canPresaleNumber'): ('9876','9883'),
                       ('C2879865','canPresaleNumber'): ('28','25'),
                       ('C599861','canPresaleNumber'): ('1424','1422'),
                       ('C2913204','canPresaleNumber'): ('12448','12435')}, changes
    assert new['C1331247']['isBuyComponent'] == '0' and new['C308912']['brand'] == '--'
    assert all(new[k]['process'] == 'manualWeld' for k in ('C17323569','C3163938','C7310058'))
    rows = cat.read(plan)
    assert len(rows) == len({r['public_lookup'] for r in rows} & old.keys()) == 217
    assert all(not (r['confirmed_intake'] or r['reserved']) and r['status']=='HOLD' for r in rows)
    return rows, old, new


def lowest(row, n):
    # Positive piece prices make the first feasible point of each tier optimal within that tier.
    price = cat.tiers(row)
    starts = [int(entry.split(':')[0]) for entry in row['price_USD'].split('|')]
    best = min((q*price(q), q) for q in [n]+[x for x in starts if x > n])
    # Independent boundary comparison. Include both sides even at a discontinuity.
    assert all(x*price(x) >= best[0] for t in starts for x in (t-1,t,t+1) if x>=n)
    return best


def economics(rows, old, new):
    trials = [('net_each','USD_at_net',25,1,'5622.7750','5589.1250',0,'0'),
              ('net_annual','USD_at_annual_net',50,15,'10417.5000','9912.9350',1,'.3300'),
              ('per_setup_trial','USD_at_trial',25,33,'6416.6789','6343.3253',17,'9.8871'),
              ('pool_trial','USD_at_pool',50,39,'11039.4516','10498.3711',12,'5.5140')]
    pooled = []
    for basis,amount,count,ng,original,best,reachable,subset in trials:
        gross = after = credit = 0
        changed = under_hint = extra = constrained = 0
        for row in rows:
            key = row['public_lookup']
            item = new.get(key,old[key])
            n = int(row[basis])
            q = cat.tiers(item)
            assert q(n)*n == D(row[amount]),key
            cost,qty = lowest(item,n)
            gross += n*q(n)
            after += cost
            cap = int(item['canPresaleNumber'])
            if cap >= n:
                # Also try intermediate breaks below the counter, independently of the absolute winner.
                starts = [int(t.split(':')[0]) for t in item['price_USD'].split('|')]
                realizable = min((x*q(x),x) for x in [n]+[b for b in starts if n<b<=cap])
                constrained += n*q(n)-realizable[0]
                extra += realizable[1]-n
            if n < qty:
                changed += 1
                saving = n*q(n)-cost
                assert saving > 0
                hint = int(item['canPresaleNumber'])
                if hint >= qty:
                    credit += saving
                    under_hint += 1
                if basis == 'pool_trial':
                    pooled.append(dict(refs=row['refs'],mpn=row['mpn'],code=key,trial=n,break_qty=qty,
                                       excess=qty-n,trial_USD=q(n)*n,break_USD=cost,saving_USD=saving,
                                       counter=hint,delta_to_break=hint-qty,status='HOLD'))
        assert (gross,after,changed,under_hint,credit)==(D(original),D(best),ng,reachable,D(subset))
        assert after>150*count and constrained==credit
        if basis=='pool_trial':
            assert extra == 2401 and sum(r['excess'] for r in pooled)==4705
        print(f'{basis}: {gross:.4f} -> {after:.4f} USD for {count}, {ng} lower totals, '
              f'{under_hint} within public fields worth {credit:.4f}')
    fantasy = sum(int(r['net_each'])*min(D(t.split(':')[2]) for t in
                  old[r['public_lookup']]['price_USD'].split('|')) for r in rows)
    assert fantasy / 25 == D('147.7394')
    return sorted(pooled,key=lambda z:(-z['saving_USD'],z['code']))


def reel_profiles(new):
    for suffix,key,reel,width,diam in [('13D','C7310058',5000,12,13),('7D','C6216233',1500,12,7),
                                       ('13','C6473187',5000,16,13),('7','C7357199',1500,16,7)]:
        r = new[key]
        assert r['listed_mpn'] == 'SDT15150VP5-'+suffix and r['package']=='PowerDI5'
        assert r['brand']=='Diodes Incorporated' and int(r['reel'])==reel
        assert r['canPresaleNumber']=='0' and r['status']=='HOLD'
        assert (r['process'],r['MSL'],r['lossNumber']) == (
            ('smtWeld','MSL 1','0') if suffix=='7' else ('manualWeld','MSL 3','5'))
        assert (diam,reel) in [(7,1500),(13,5000)] and (width==12)==suffix.endswith('D')
        q = cat.tiers(r)
        assert [qty*q(qty) for qty in (25,30,50,60)] == list(map(D,
            ('43.0125','51.174','85.29','102.348') if suffix=='7' else
            ('14.5825','17.499','29.165','34.998')))
    # Diodes PowerDI-5 (Feb 2026) pp. 1-3. Work in um. A0/B0/K0 minus package maxima.
    assert (4225-106-4050,6845-115-6600,1290-120-1150)==(69,130,20)
    # Common E, F and B0 place the far pocket edge outside even the widest 12 mm carrier.
    assert 1650+7400+(6845-115)//2-12300 == 115
    assert 15700-(1850+7600+(6845+115)//2) == 2770
    # Feed along +X and sprockets at the top. In board coordinates +Y is down.
    def cw(x,y):
        return -y,x
    expected = [(1,0),(-1,-1),(-1,1)]
    tape = [(0,-1),(-1,1),(1,1)]
    for steps in range(4):
        assert (tape==expected) == (steps==1)
        tape = [cw(x,y) for x,y in tape]
    # Supplier index reference only, one fee per re-reel, overage applied per intake.
    def dkr(q):
        assert 25<=q<100
        return 7+q*D('.6456' if q<50 else '.568')
    assert (dkr(25)*2,dkr(50),dkr(32)*2,dkr(62)) == tuple(map(D,['46.28','35.40','55.3184','42.216']))


def copper():
    board = pinned(E/'cad/GR86_Rev1.kicad_pcb',
                   '6336da91507fb06dad61b83387dd0f436b414441b2adaa2e6e4bb6bb765d7328').decode()
    mark = '(footprint "RevB:E912_DIODES_POWERDI5_K1"'
    assert board.count(mark)==1
    part = board.split(mark)[1].split('\n\t)')[0]
    assert '(property "Reference" "D101"' in part and '(at 23.4 32.5 180)' in part
    assert '(layer "F.Cu")' in part and 'SDT15150VP5-13D' in part
    records = []
    for pad in part.split('\n\t\t(pad ')[1:]:
        s = pad.split('\n\t\t)')[0]
        pin, = re.findall(r'^"([12]?)" smd rect',s)
        x,y = re.findall(r'\(at ([.0-9-]+) ([.0-9-]+) 180\)',s)[0]
        w,h = re.findall(r'\(size ([.0-9]+) ([.0-9]+)\)',s)[0]
        net = re.findall(r'\(net \d+ "([^"]+)"\)',s)
        assert net == {'1':['REV_BLOCKED_12V'],'2':['FUSED_12V'],'':[]}[pin]
        assert ('"F.Paste"' in s) == (pin!='1') and ('"F.Cu"' in s)==bool(pin)
        records.append((pin,23400-D(x)*1000,32500-D(y)*1000,D(w)*1000,D(h)*1000))
    pads = [('1',24520,32500,4860,3360)]+[('2',20578,y,1480,1430) for y in (31580,33420)]
    cuts = [('',x,y,1340,1380) for x in (22880,24520,26160) for y in (31660,33340)]
    assert sorted(records) == sorted(pads+cuts)
    # Device drawing has both anodes joined on the PCB. Confirm the actual common net.
    nets = [(n.get('name'),p.get('pin'),p.get('pinfunction'))
            for n in xml.parse(E/'checks/native.xml').findall('nets/net')
            for p in n.findall('node') if p.get('ref')=='D101']
    assert sorted(nets)==[('FUSED_12V','2','A'),('REV_BLOCKED_12V','1','K')]
    # Manufacturer guide: X1 4860, X2 1310, G 852, X 1400, Y 1390, C 1840.
    assert (24520-2430)-(20578+740)==852-80 and 1430==1390+2*20
    assert 23400-(24520-2430)==1310 and 33420-31580==1840
    assert (24520-2430)-(20578-740)==852+1400
    assert (26160+670)-(22880-670)==4620 and 1640-1340==1680-1380==300
    def diode(table):
        row, = [r for r in cat.read(F/(table+'-HOLD.csv')) if r['ref']=='D101']
        assert row['role']=='FACTORY_SMT' and row['status']=='HOLD'
        return row
    pos,land,stencil,process = map(diode,('positions','landmarks','stencil','process'))
    assert (pos['mpn'],pos['side'],D(pos['native_rotation_deg']),pos['jlc_rotation_deg'])==(
        'SDT15150VP5-13D','top',180,'')
    assert (land['pad_net'],D(land['pad_x_mm']),D(land['pad_y_mm']))==('REV_BLOCKED_12V',D('24.52'),D('-32.5'))
    assert D(land['screen_height_mm'])==D('1.15') and D(land['swept_gap_mm'])>D('1.696')
    assert (process['stage'], process['oven_passes'],process['joints_after_smt'])==('2','1','0')
    assert stencil['finished']=='8' and D(stencil['web_mm'])==D('.300')
    assert 6*1340*1380+2*1480*1430 == D(stencil['paste_mm2'])*10**6 == 15328000
    assert D(stencil['min_area_ratio_120um'])>D('2.8327')
    assert D('.67945') < D(6*1340*1380)/(4860*3360) < D('.67946')
    fits = cat.read(EARLIER/'PowerDI5-contacts.csv')
    assert sum(int(r['poses']) for r in fits)==1280
    for r in fits:
        if r['case']=='build':
            assert D(r['min_contact_fraction'])>D('.99999') and D(r['min_toe_mm'])>D('.116')
            assert D(r['signed_side_mm'])>D('.036')
        elif r['terminal']!='K':
            assert D(r['min_contact_fraction'])<D('.844') and D(r['signed_side_mm'])<0


def electrical():
    drops = cat.read(EARLIER/'D101-forward.csv')
    for r in drops:
        ok = (D(0)<D(r['drop_V'])<=D('.700') and 0<=D(r['error_V'])<=D('.020')
              and D(r['upper_V'])<=D('.720'))
        if D(r['current_A'])==D('.8'):
            assert abs(D(r['drop_V'])+D(r['error_V'])-D(r['upper_V'])) < D('1e-14')
            assert ok == (r['model'] not in ('reject','legacy cold','legacy warm'))
    assert len([r for r in drops if D(r['current_A'])==D('.8')])==8
    # Average rectified current is bounded by RMS. Instantaneous peaks checked separately.
    assert D('.720')*D('.600')==D('.432') and 60+D('.432')*88==D('98.016')
    assert 60+D('.720')*D('.8')*88==D('110.688')
    assert 85+D('.432')*150==D('149.8')>125
    # Adverse high-voltage steady leakage and separate electrothermal feedback.
    assert 60+150*D('.020')*88==324 and 150*88*D('.001')>1
    heat = cat.read(EARLIER/'D101-heat.csv')
    assert {r['case'] for r in heat if r['screen']=='False' and r['case'].startswith('D101')}=={
        'D101 legacy drop','D101 stagnant'}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--pages', type=Path, help='Optional directory of original public page snapshots')
    ap.add_argument('--diodes', type=Path, help='Optional directory of original manufacturer PDFs')
    args = ap.parse_args()
    if args.diodes:
        for name, digest in (
            ('PowerDI-5', '83d5909288ac7d9aeb417149a7f3725386ef69e1adecb30e42dde7743e4fbb45'),
            ('SDT15150VP5','fa9fe22f8d0aee2e7453a2d585c79d8387236325f1b2e3a00cad2b7660097c37'),
            ('Master_CofC','6198a7dc1aea2903e04f4f676b3fd7deb0453a3762b9ebe1d461dd09773e518e')):
            pinned(args.diodes/(name+'.pdf'),digest)
    plan, old, new = public(args.pages)
    out = economics(plan,old,new)
    assert cat.serialize(out)==(P/'breaks-HOLD.csv').read_bytes()
    reel_profiles(new)
    copper()
    electrical()
    print('36 page rows, all 217 issued lines, 4 D101 carriers and inherited controls checked. HOLD.')


if __name__=='__main__':
    main()

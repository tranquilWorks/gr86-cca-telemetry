"""Issue-specific readback of the actual archived masks, ink and metal on both sides."""
from pathlib import Path
import argparse,sys,tempfile,json

P=Path(__file__).resolve().parent
E=P.parent
B=E.with_name('E920')
sys.path.insert(0,str(B/'case'))
import stand,film,press,guard

def identity():
    # Verify the inherited parser and historical board first. Then verify
    # the independently exported candidate and normalized foil signature.
    stand.inputs()
    assert stand.digest(E/'cad/GR86_Rev1.kicad_pcb')=='f79bf9eea6fd3c5834a2e32e804448757c8d59034c189308514750a7bc5fd741'
    old=json.loads((B/'parts.json').read_bytes())
    new=json.loads((E/'parts.json').read_bytes())
    for ref in ('D1111','U201','Q101','Q1103'):
        assert old[ref]['MPN']==new[ref]['MPN']
    assert new['C1105']['Value']=='100n /50V X7R' and new['C1105']['MPN']==old['C1105']['MPN']
    # The signature includes footprint value text, even when no metal moves.
    return {'filled_K9_copper_sha256':'62adc5270186d48c978a7c6d495af8221be9d2023026bf28c4a179ac5f5434b8'}

def run(board,plots,write):
    film.inputs=identity
    film.E=guard.E=E
    with tempfile.TemporaryDirectory() as temp:
        target=Path(temp)
        film.inspect(board,plots,target)
        read=lambda n:stand.read(target/stand.name(n).name)
        stand.write(target,'losses',press.aperture(read('bores')))
        stand.write(target,'exceptions',press.first_losses(read('bores')))
        # Require the original regression on the original films. For the
        # reroute require an independent two-face result no worse at any
        # tested loss. A count is a consequence of the rule, not its limit.
        guard.E=B
        guard.check_artwork({k:stand.read(B/'case'/stand.name(k).name)
                             for k in ('bores','losses','films')})
        original={int(r['loss_um']):int(r['extra_drills'])
                  for r in stand.read(B/'case/losses-HOLD.csv')}
        old={(r['x'],r['y'],r['side']):r for r in stand.read(B/'case/bores-HOLD.csv')}
        now={(r['x'],r['y'],r['side']):r for r in read('bores')}
        assert len(now)==1806 and old.keys()==now.keys()
        spare={}
        changed=[]
        for key,s in now.items():
            r=old[key]
            assert all(r[k]==s[k] for k in ('net','stage','land','diameter','legacy','nominal_prior'))
            gap=float(s['land_clear_mm'])
            assert abs(gap+float(s['land'])/2-float(s['mask_center_mm']))<2e-8
            assert abs(float(s['bore_clear_mm'])+float(s['diameter'])/2-float(s['mask_center_mm']))<2e-8
            if gap!=float(r['land_clear_mm']):
                assert key[2]=='B' and 71<=float(key[0])<=74 and 7<=float(key[1])<=11
                changed.append(dict(x_mm=key[0],y_mm=key[1],face=key[2],net=s['net'],
                    old_land_mm=r['land_clear_mm'],new_land_mm=s['land_clear_mm']))
            if s['stage']!='fill and cap':
                spare[key[:2]]=min(spare.get(key[:2],1e8),round(gap*1e6)-90000)
        assert len(changed)==5 and len(spare)==847 and min(spare.values())==5000
        stand.write(target,'changed',changed)
        assert len(read('films'))==2 and all(float(x['overlap_silk_mm2'])<1.e-6 for x in read('films'))
        assert len(read('losses'))==len(original)
        for row in read('losses'):
            d=int(row['loss_um'])
            count=sum(v<d*1000 for v in spare.values())
            assert count==int(row['extra_drills'])<=original[d] and count+56==int(row['combined_caps'])
        assert len(read('exceptions'))==sum(v<=150000 for v in spare.values())
        for path in sorted(target.glob('*.csv')):
            if write:(P/path.name).write_bytes(path.read_bytes())
            assert path.read_bytes()==(P/path.name).read_bytes(),path.name
        print('All 1806 faces accounted for. 56 initial caps. 5 um limiting spare, HOLD.')

if __name__=='__main__':
    opt=argparse.ArgumentParser()
    opt.add_argument('geometry',type=Path)
    opt.add_argument('films',type=Path)
    opt.add_argument('--write',action='store_true')
    args=opt.parse_args()
    run(args.geometry,args.films,args.write)

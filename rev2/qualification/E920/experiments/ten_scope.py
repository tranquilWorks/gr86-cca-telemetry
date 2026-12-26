"""Guard mixed-bank geometry, assembly scope and position-specific substitutions."""
from copy import deepcopy
import csv
import json
from ten_stage import E,HERE,PARENT,GEO,trial as N
from hashlib import sha256


def check(doc,codes):
    assert doc['parent']==PARENT and doc['geometry']==GEO
    assert doc['status']=='UNFITTED / HOLD'
    assert doc['codes']=={'part':'MCAST32MSB7106KPNA01','fitted_in_trial':15,'approved':False}
    assert doc['tools']==['9.0.9','10.0.6']
    assert all(doc[k]==0 for k in ('ERC','DRC','parity','opens')) and doc['nets']==324
    assert doc['etches']==['as_drawn','foil80','extra75']
    assert doc['probe']['moved']==[1.789253,'TP305','C183']
    assert doc['probe']['opposite_pin']==[1.622878,'F1','10']
    assert doc['probe']['contact_count']==40 and doc['probe']['closest_probe'][0]>=1.254999
    film=doc['film']
    assert film['via_faces']==69 and film['physical']==68
    assert len(film['added'])==len(film['removed'])==2
    for name,sites,placements,apertures in [('Top',9,192,601),('Bottom',6,267,732)]:
        r=film[name]
        assert [r[k] for k in ('new_code','positions','apertures')]==[sites,placements,apertures]
        assert r['mask_web_mm']>=.15 and r['ratio_120']>.66 and r['axial_margin_175_mm']>0.
    exact=set('C155 C156 C179 C180 C181 C182 C183 C201 C204 C213 C214 C215 C216 C803 C817'.split())
    assert {k for k,v in codes.items() if v==N.PART}==exact
    assert {k for k,v in codes.items() if v=='MCAST32MSB7226KPNA01'}==set('C157 C151 C175 C408 C411'.split())
    assert len(codes)==507 and codes['C801']=='C0805C106J8RACAUTO'


def main():
    if not __debug__:
        raise SystemExit('Use Python with assertions')
    assert sha256((E/'cad/GR86_Rev1.kicad_pcb').read_bytes()).hexdigest()==PARENT
    doc=json.loads((HERE/'ten-layout-HOLD.json').read_bytes())
    parts=json.loads((E/'parts.json').read_bytes())
    assert len(parts)==498
    codes={r:p.get('MPN','') for r,p in parts.items()}
    assert not any(c==N.PART for c in codes.values()) and set(N.EXTRA).isdisjoint(codes)
    codes.update(dict.fromkeys(N.BASE+N.EXTRA,N.PART))
    check(doc,codes)
    def reject(data,entries):
        try:
            check(data,entries)
        except AssertionError:
            return
        raise AssertionError('unexpected acceptance')
    for k in N.EXTRA:
        reject(doc,{r:v for r,v in codes.items() if r!=k})
    for k in N.BASE+N.EXTRA:
        reject(doc,dict(codes,**{k:codes['C157'],'C157':codes[k]}))
    for k in ('ERC','DRC','parity','opens'):
        reject(dict(doc,**{k:1}),codes)
    for side in ['Top','Bottom']:
        bad=deepcopy(doc)
        bad['film'][side]['apertures']+=1
        reject(bad,codes)
    with (HERE/'ten-floor-HOLD.csv').open() as f:
        rows=[r for r in csv.DictReader(f) if r['age']=='0.85']
    swapped=[8.*.90*.85*float(r['ten_uF'])+.1*.8*.85*.6*.85-53. for r in rows]
    assert len(rows)==42 and sum(v<0 for v in swapped)==15 and -2.606<min(swapped)<-2.605
    print('Unfitted 459 placements, 40 test contacts, 30 refusals, 15/42 cold swap failures. HOLD')


if __name__=='__main__':
    main()

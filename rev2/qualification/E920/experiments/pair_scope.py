"""Trial controls against the exact 256 fitted population and the independent films."""
from copy import deepcopy
from hashlib import sha256
import json
from ten_stage import E,HERE,GEO,PARENT
import ten_native as T
import precision_native as Q
import pair_native as P


def check(doc,codes,precision):
    assert doc['parent']==(PARENT if precision else GEO)
    assert doc['geometry']==(Q.IDENTITY if precision else P.IDENTITY)
    assert doc['tools']==['9.0.9','10.0.6'] and doc['status']=='UNFITTED / HOLD'
    assert all(doc[k]==0 for k in ('ERC','DRC','parity','opens')) and doc['nets']==324
    assert doc['etches']==['as_drawn','foil80','extra75']
    assert doc['probe']['contact_count']==40 and doc['probe']['closest_probe'][0]>=1.254999
    film=doc['film']
    assert film['physical']==68
    if precision:
        assert doc['codes']=={'R415':'TNPW08053R30DEEA','LCSC':'C3956729','approved':False}
        assert len(codes)==498 and codes['R415']==Q.PART and codes['C409']=='CS2012X7R475K250NRE'
        assert all(codes[r]=='TNPW08051M00BEEA' for r in Q.FAMILY)
        assert not set(T.EXTRA+P.EXTRA).intersection(codes)
        assert film['via_faces']==69 and not film['added'] and not film['removed']
        assert set(film['lands'])==set(Q.ALL) and doc['probe']['moved'] is None
        for k,d in film['lands'].items():
            assert (d['gap'],d['length'],d['width'])==(1.,.90,1.45)
            assert d['corner_span_mm']>.075 and d['margin_175_mm']>.196 and d['ratio_120']>.66
        sides=[('Top',187,591),('Bottom',263,724)]
    else:
        assert doc['issued']==PARENT
        assert doc['codes']=={'part':'MCAST32MSB7106KPNA01','C409':'CGA4J1X7R1E335K125AC',
                              'fitted_in_trial':19,'approved':False}
        assert len(codes)==509 and codes['C409']==P.PART and codes['R415']=='CRCW08053R30FKEAHP'
        assert {r for r,v in codes.items() if v==T.PART}==set(T.BASE+T.EXTRA+P.BASE+P.EXTRA)
        assert {r for r,v in codes.items() if v=='MCAST32MSB7226KPNA01'}=={'C157','C175','C411'}
        assert doc['probe']['moved']==[1.789253,'TP305','C183']
        assert film['via_faces']==70 and len(film['added'])==3 and len(film['removed'])==2
        assert ['Top','GND',34.68,12.08,'fill and cap'] in film['added']
        assert [film[s]['new_code'] for s in ('Top','Bottom')]==[11,8]
        c=film['C409']
        assert (c['gap'],c['length'],c['width'])==(1.,.85,1.15)
        assert c['axial_margin_175_mm']>.146 and c['ratio_120']>.66
        sides=[('Top',194,605),('Bottom',267,732)]
    for side,pos,n in sides:
        assert film[side]['positions']==pos and film[side]['apertures']==n
        assert film[side]['mask_web_mm']>=.15


def main():
    assert sha256((E/'cad/GR86_Rev1.kicad_pcb').read_bytes()).hexdigest()==PARENT
    fitted=json.loads((E/'parts.json').read_bytes())
    current={r:p.get('MPN','') for r,p in fitted.items()}
    assert current['C409']=='CS2012X7R475K250NRE' and current['R415']=='CRCW08053R30FKEAHP'
    negatives=0
    for name,precision in [('precision',True),('pair',False)]:
        doc=json.loads((HERE/(name+'-layout-HOLD.json')).read_bytes())
        values={'R415':Q.PART} if precision else dict(
            dict.fromkeys(T.BASE+T.EXTRA+P.BASE+P.EXTRA,T.PART),C409=P.PART)
        codes={**current,**values}
        check(doc,codes,precision)
        def reject(d,c=codes):
            nonlocal negatives
            try:
                check(d,c,precision)
            except (AssertionError,KeyError):
                negatives+=1
            else:
                raise AssertionError('Accepted corrupted trial')
        for k in (Q.ALL if precision else values):
            reject(doc,dict(codes,**{k:'unapproved'}))
        for k in ('ERC','DRC','opens','parity'):
            reject(dict(doc,**{k:1}))
        for side in ('Top','Bottom'):
            bad=deepcopy(doc)
            bad['film'][side]['apertures']-=1
            reject(bad)
        bad=deepcopy(doc)
        bad['codes']['approved']=True
        reject(bad)
        bad=deepcopy(doc)
        if precision:
            bad['film']['lands']['R415']['length']=.95
        else:
            bad['film']['added'][-1][-1]='tent'
        reject(bad)
    assert negatives==41
    print('Paired and thin-film trials',negatives,'refusals. Neither is fitted.')


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Use assertions')
    main()

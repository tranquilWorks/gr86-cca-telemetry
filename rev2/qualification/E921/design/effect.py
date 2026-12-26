"""Independent 257 -> 258 mutation boundary. Compare native extractions, not drawings."""
from collections import Counter
from hashlib import sha256
import json
from math import dist,isclose
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
import shapely as sh

E=Path(__file__).resolve().parents[1]
B=E.with_name('E920')
def by_pin(folder):
    tree=ET.parse(folder/'checks/native.xml')
    pins=[((p.get('ref'),p.get('pin')),n.get('name')) for n in tree.findall('.//nets/net') for p in n]
    assert len(pins)==len(dict(pins))==1390
    return dict(pins)
def diff(a,b):
    return {k for k in set(a)|set(b) if a.get(k)!=b.get(k)}
def review(before,after):
    assert by_pin(E)==by_pin(B)
    parts,now=[json.loads((d/'parts.json').read_bytes()) for d in (B,E)]
    assert set(parts)==set(now) and len(parts)==498
    chosen={'C177':('GCM1885C1H182FA16D','C17318160'),'D101':('SDT15150VP5-7','C7357199'),
            'R203':('PTFR0603Q1K00N9','C23067434'),'R1407':('CRCW06031K00FKEA','C844920')}
    assert {k for k in now if diff(parts[k],now[k])-{'Qualification'}}==set(chosen)|{'C1105'}
    for k,p in now.items():
        if k=='C1105':
            assert diff(parts[k],p)-{'Qualification'}=={'Value','Drawing','Description'}
            assert p['MPN']=='GCM188R71H104KA57D' and p['LCSC']=='C85864'
            for key in ('Value','Drawing','Description'):
                assert '16V' in parts[k][key] and p[key]==parts[k][key].replace('16V','50V')
            continue
        assert not diff(parts[k],p)&{'Assembly','id','Reference','dnp','Height','Drawing','Description'}
        if k in chosen:
            assert (p['MPN'],p['LCSC'])==chosen[k] and p['MPN']==p['SupplierMPN']
    raw=before.read_bytes()
    assert sha256(raw).hexdigest()=='c92065075a192eb98ee6e96c7f24223b324fa8ebb20fd99f35a197ffd1dedffd'
    a=json.loads(raw)
    b=json.loads(after.read_bytes())
    assert a.keys()==b.keys()
    assert diff(a['fp'],b['fp'])=={'R1407','R203','C1105'}
    assert b['fp']['C1105']==dict(a['fp']['C1105'],value='100n /50V X7R')
    assert b['fp']['R203']['xy']==[72.625,9.3] and b['fp']['R203']['l']==5
    assert b['fp']['R1407']['xy']==a['fp']['R1407']['xy']==[45.875,59.43]
    assert a['v']==b['v'] and len(a['v'])==903
    assert json.dumps(a['texts']).replace('R2D E9.20','R2D E9.21')==json.dumps(b['texts'])
    assert len(a['p'])==len(b['p'])==1562
    assert sorted((i['ref'],i['num']) for i,j in zip(a['p'],b['p'],strict=True) if i!=j)==[
        ('R1407','1'),('R1407','2'),('R203','1'),('R203','2')]
    for p,q in zip(a['p'],b['p'],strict=True):
        assert diff(p,q)<={'xy','size','poly'}
        if p!=q:
            assert (p['ref'],q['size']) in [('R203',[1.,1.06]),('R1407',[.75,1.])]
            assert q['shape']==4
    old,new=(Counter(json.dumps(t,sort_keys=True) for t in i['t']) for i in (a,b))
    for delta,n in [(old-new,6),(new-old,3)]:
        tracks=[json.loads(s) for s in delta.elements()]
        assert Counter(t['n'] for t in tracks)==dict(ESP_EN=n,SUP_RESET_RAW=2)
        for t in tracks:
            assert t['l']==5 and t['w']>=.175
            x,y=map(lambda i:abs(t['a'][i]-t['b'][i]),range(2))
            assert not x*y or isclose(x,y)
            assert all(69<=u<=74 and 7<=v<=10.7 for u,v in (t['a'],t['b']))
        print('Changed lengths mm', {net:round(sum(dist(t['a'],t['b'])for t in tracks if t['n']==net),6)
                                    for net in ('ESP_EN','SUP_RESET_RAW')})
    # KiCad can order contour points differently. Bound actual symmetric
    # area change in square mm rather than hashing vertex order alone.
    boxes={0:sh.box(43,57,48,61),5:sh.box(68.7,6.5,75,10.8)}
    local=Counter()
    elsewhere=0.
    for p,q in zip(a['z'],b['z'],strict=True):
        assert diff(p,q)<={'fill'}
        if p==q:continue
        def region(z):return sh.union_all([sh.Polygon(r).buffer(0) for r in z['fill'] if len(r)>2])
        delta=region(p).symmetric_difference(region(q))
        if q['n']=='GND' and q['l'] in boxes:
            box=boxes[q['l']]
            local[q['l']]+=delta.intersection(box).area
            delta=delta.difference(box)
        elsewhere+=delta.area
    assert elsewhere<.00001 and .03<local[0]<.04 and 2.46<local[5]<2.47
    print('GND symmetric area change mm²',dict(local),'outside designated areas',elsewhere)
    for path in ['GR86_Rev1.kicad_dru','GR86_Rev1.kicad_pro','fp-lib-table','sym-lib-table']:
        assert (E/'cad'/path).read_bytes()==(B/'cad'/path).read_bytes()
    print('All 1,390 pin nets, 903 vias, rules, connector geometry and soldering assignments retained.')
if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:raise SystemExit('effect.py BASELINE_JSON CANDIDATE_JSON')
    review(*map(Path,sys.argv[1:]))

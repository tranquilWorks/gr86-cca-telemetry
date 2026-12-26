"""Validate the unissued paired input and lower-charge trial against both parents."""
from pathlib import Path
import json
from hashlib import sha256
import sys
import shapely as sh
from shapely import affinity as aff
from ten_stage import PARENT,GEO,HERE,trial as T,scratch
import ten_read as R
from wing import digest
import pair_native as P

from pair_native import IDENTITY


def contact(b,mask,paste):
    def shapes(ref):
        f=b['fp'][ref]
        assert f['part']=='RevB:E920_CGA4' and f['l']==5
        for p in sorted([v for v in b['p'] if v['ref']==ref],key=lambda v:v['num']):
            x,y=f['xy']
            ang=f['angle']+(180 if p['num']=='1' else 0)
            def local(g):
                return aff.rotate(aff.translate(g,-x,-y),ang,origin=(0.,0.))
            yield [local(g) for g in (R.shape(p['poly']),R.flash(mask,p['xy']),R.flash(paste,p['xy']))]
    details=[]
    for master,trial in zip(shapes('C101'),shapes('C409'),strict=True):
        for g,h in zip(master,trial):
            assert g.symmetric_difference(h).area<1.e-7 and not h.interiors
            assert max(abs(i-j) for i,j in zip(h.bounds,(.50,-.575,1.35,.575)))<1.e-6
        cu,m,i=trial
        assert .9668<min(g.area for g in trial)<.968
        area=cu.intersection(m).intersection(i)
        d=(1.8,2.2,1.05,.20)
        margin=R.budget(area,.925,(.85,1.15),d)[0]-.175
        ratio=i.area/(.120*i.length)
        assert margin>0. and ratio>=.66 and min(R.sweep(area,d,.175))>.075
        details.append((round(margin,7),round(ratio,7)))
    assert len(details)==2
    return dict(gap=1.,length=.85,width=1.15,axial_margin_175_mm=min(m for m,r in details),
                ratio_120=min(r for m,r in details),mask='C101 equivalent')


def main(work):
    scratch(work)
    raw=json.loads((work/'evidence/board.json').read_bytes())
    w=json.loads((HERE/'pair-wing-HOLD.json').read_bytes())
    assert digest(w['fill'])=='2497596d63491a1717ede1687388d65c3a43080ee1765280be434f0151f83993'
    b=R.reference(raw,w)
    data=R.compact(b)
    assert sha256(data).hexdigest()==IDENTITY,sha256(data).hexdigest()
    R.proof(work,b,P)
    details=R.proximity(b,P)
    masks=R.films(work,b,'9',P)
    assert masks==R.films(work,b,'10',P)
    R.etch(raw,b)
    summary=dict(issued=PARENT,parent=GEO,geometry=IDENTITY,probe=details,film=masks,
                 codes={'part':T.PART,'fitted_in_trial':19,'C409':P.PART,'approved':False},
                 tools=['9.0.9','10.0.6'],ERC=0,DRC=0,parity=0,opens=0,nets=324,
                 etches=['as_drawn','foil80','extra75'],status='UNFITTED / HOLD')
    (work/'sorted.json').write_bytes(data)
    (work/'audit.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())

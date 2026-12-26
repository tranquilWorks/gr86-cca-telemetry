"""Read back the five Vishay lands and the one actual MPN substitution."""
from pathlib import Path
from hashlib import sha256
import json
import sys
from ten_stage import PARENT,scratch
import ten_read as R
import precision_native as Q


def lands(b,mask,paste):
    data={}
    for k in Q.ALL:
        f=b['fp'][k]
        pads=[p for p in b['p'] if p['ref']==k]
        assert len(pads)==2
        checks=[]
        for p in pads:
            x,y=f['xy']
            ang=f['angle']+(180 if p['num']=='1' else 0)
            def local(g):
                return R.aff.rotate(R.aff.translate(g,-x,-y),ang,origin=(0.,0.))
            cu,m,i=[local(g) for g in (R.shape(p['poly']),R.flash(mask,p['xy']),R.flash(paste,p['xy']))]
            for expected,g in zip((1.2606724,1.2587319,1.2615272),(cu,m,i)):
                assert abs(g.area-expected)<2.e-6 and not g.interiors
                assert max(abs(i-j) for i,j in zip(g.bounds,(.5,-.725,1.4,.725)))<1.e-6
            area=cu.intersection(m).intersection(i)
            d=(1.90,2.10,1.10,.20)
            margin=R.budget(area,.95,(.90,1.45),d)[0]-.175
            ratio=i.area/(.120*i.length)
            span=min(R.sweep(area,d,.175))
            assert min(margin,ratio-.66,span-.075)>0.
            checks.append((margin,ratio,span))
        data[k]=dict(gap=1.,length=.90,width=1.45,
            **{key:round(min(values),7) for key,values in zip(
                ('margin_175_mm','ratio_120','corner_span_mm'),zip(*checks))})
    return data


def preserve(raw):
    # Two known renderings of the unmodified inner source wing. Neither
    # is one of the measured nets in pair_paths.py or pair_run.py. Require
    # the original native signature on the whole plate before and after
    # the substitution, the standard fill gate and direct etched connectivity.
    b=R.reference(raw)
    before=sha256(R.compact(b)).hexdigest()
    if before==Q.IDENTITY:
        return b
    assert before=='e4a53e7f8743e52b4f41d4e81d2bd8ba44a002969d49de949cb52ac757b0717d',before
    k,=[z for z in b['z'] if z['name']=='E920_LOGIC_SOURCE_AUX']
    assert (k['n'],k['l'])==('3V3_SOURCE',2)
    assert R.digest(k['fill'])=='5b3cca51e9b8f69b330a17cb65d139fe038c05ffd0ce8d74d49f3c8c8c981f4b'
    v=json.loads((R.HERE/'precision-region-HOLD.json').read_bytes())
    assert R.digest(v['fill'])=='660e64891c0249473a6b1e913e5dd03a52fe89971b8a03407450a0913965de4e'
    assert {**k,'fill':v['fill']}==v
    left,right=R.shape(k['fill']),R.shape(v['fill'])
    area,distance=R.bound(left,right)
    assert area<4.e-7 and distance<8.e-7
    assert max(g.area for g in R.sh.get_parts(left.symmetric_difference(right)))<5.e-8
    for loss in (0.,.05,.075):
        a,c=(g.buffer(-loss) for g in (left,right))
        x0,y0,x1,y1=a.bounds
        R.sh.prepare(a)
        R.sh.prepare(c)
        for h,phase in ((.05,0.),(.04,.37),(.04,0.),(.05,.37),(.1,0.),(.1,.37),(.08,0.),(.115,0.)):
            x=h*(R.np.arange(R.math.floor(x0/h)-1,R.math.ceil(x1/h)+2)+phase)
            y=h*(R.np.arange(R.math.floor(y0/h)-1,R.math.ceil(y1/h)+2)+phase)
            assert R.np.array_equal(*[R.sh.intersects_xy(g,x[None,:],y[:,None]) for g in (a,c)])
    canonical=dict(b,z=[v if z is k else z for z in b['z']])
    nets=R.by_net(canonical)
    for case in ('as_drawn','foil80','extra75'):
        groups,stubs=R.check_net(nets[k['n']],R.CASES[case])
        assert len(groups)==1 and not stubs
    print('Unchanged 3V3_SOURCE',area,'mm²',distance,'mm, 24 grids agree')
    return canonical


def main(work):
    scratch(work)
    raw=json.loads((work/'evidence/board.json').read_bytes())
    b=preserve(raw)
    data=R.compact(b)
    assert sha256(data).hexdigest()==Q.IDENTITY,sha256(data).hexdigest()
    before,old,approved=R.extract(work/'parent.xml')
    pins,parts,codes=R.extract(work/'native.xml')
    assert len(pins)==1390 and pins==before and len(parts)==498 and set(parts)==set(old)
    assert codes==dict(approved,R415=Q.PART)
    assert {r for r,v in codes.items() if (v or '').startswith('TNPW0805')}==set(Q.ALL)
    for r in Q.ALL:
        f=b['fp'][r]
        assert f['part']==parts[r].findtext('footprint')=='RevB:'+Q.FOOT
        assert f['value']==parts[r].findtext('value')==('3R3 /0.5%' if r=='R415' else '1M /0.1%')
        assert f['models']==1 and f['l']==5 and not (f['dnp'] or f['exc'] or f['nopos'])
    assert {p['ref']+'.'+p['num']:p['n'] for p in b['p'] if p['n']}==pins
    for p in b['p']:
        if p['n']:
            assert pins[p['ref']+'.'+p['num']]==p['n']
    R.reports(work,b,[504,4993,903,1562,99])
    details=R.proximity(b,precision=Q)
    film=R.films(work,b,'9',precision=Q)
    assert film==R.films(work,b,'10',precision=Q)
    R.etch(raw,b)
    summary=dict(parent=PARENT,geometry=Q.IDENTITY,probe=details,film=film,
        codes={'R415':Q.PART,'LCSC':'C3956729','approved':False},tools=['9.0.9','10.0.6'],
        ERC=0,DRC=0,parity=0,opens=0,nets=324,etches=['as_drawn','foil80','extra75'],
        status='UNFITTED / HOLD')
    (work/'sorted.json').write_bytes(data)
    (work/'audit.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())

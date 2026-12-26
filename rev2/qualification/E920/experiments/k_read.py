"""Independent fitted-versus-15-site KEMET replay. Never a release project."""
from pathlib import Path
import json
from hashlib import sha256
import sys
import shapely.affinity as aff
import k_native as K
import ten_read as R
from ten_stage import PARENT, scratch


def master_land(folder,b,small=False):
    ref='C501' if small else 'C1409'
    f=b['fp'][ref]
    assert f['l']==5 and f['part']=='RevB:E920_KEMET_'+('0805' if small else '1210')
    mask,paste=(R.objects(folder,'b'+u) for u in ('s','p'))
    result={}
    for p in [q for q in b['p'] if q['ref']==ref]:
        x,y=f['xy']
        ang=f['angle']+(180 if p['num']=='1' else 0)
        def local(g):
            return aff.rotate(aff.translate(g,-x,-y),ang,origin=(0.,0.))
        result[p['num']]=[local(g) for g in (R.shape(p['poly']),R.flash(mask,p['xy']),R.flash(paste,p['xy']))]
    assert set(result)=={'1','2'}
    return result


def land(items,reference,small=False):
    region=(.325,-.725,1.475,.725) if small else (.925,-1.35,2.075,1.35)
    for layer,(g,h) in enumerate(zip(items,reference,strict=True)):
        assert not g.interiors
        if layer==1:
            # Mask is a plotted region. Check corner quantisation within
            # three nm as well as a separate one-square-um area bound.
            # Use the actual region for both ensuing clearance tests.
            assert g.hausdorff_distance(h)<3.e-6 and g.symmetric_difference(h).area<1.e-6
        else:
            assert g.symmetric_difference(h).area<1.e-7
        assert max(abs(i-j) for i,j in zip(g.bounds,region))<1.e-6
        assert (1.590 < g.area < 1.598) if small else (3.029 < g.area < 3.035)
    cu,m,i=items
    area=cu.intersection(m).intersection(i)
    dims=(1.7,2.3,1.05,.25) if small else (2.9,3.5,2.28,.25)
    delta=R.budget(area,.9 if small else 1.5,(1.15,1.45 if small else 2.7),dims)[0]
    ratio=i.area/(.120*i.length)
    assert ratio>=.66 and delta>.175
    assert min(R.sweep(area,dims,.175))>.075
    return delta,ratio


def main(work,trial=K):
    extras=getattr(trial,'CHANGES',{})
    scratch(work)
    raw=json.loads((work/'evidence/board.json').read_bytes())
    b=R.reference(raw)
    data=R.compact(b)
    assert sha256(data).hexdigest()==trial.IDENTITY
    R.proof(work,b,kemet=trial)
    details=R.proximity(b,kemet=trial)
    print('Native, pin and access checks complete',flush=True)
    masks=R.films(work,b,'9',kemet=trial)
    assert masks==R.films(work,b,'10',kemet=trial)
    assert sum(masks[side]['new_code'] for side in ('Top','Bottom'))==15+len(extras)
    print('Read back both sets of films',flush=True)
    R.etch(raw,b)
    summary=dict(parent=PARENT,geometry=trial.IDENTITY,probe=details,film=masks,
                 codes={'part':K.PART,'fitted_in_trial':15,'approved':False},
                 tools=['9.0.9','10.0.6'],ERC=0,DRC=0,parity=0,opens=0,nets=324,
                 etches=['as_drawn','foil80','extra75'],status='UNFITTED / HOLD')
    if extras:
        summary['additional_codes']={ref:list(spec) for ref,spec in extras.items()}
    (work/'sorted.json').write_bytes(data)
    (work/'audit.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')


if __name__=='__main__':
    import b_native
    import c_native
    import d_native
    assert sys.argv[2:] in ([],['balanced'],['spread'],['aged'])
    main(Path(sys.argv[1]).resolve(),K if len(sys.argv)==2 else
         b_native if sys.argv[2]=='balanced' else c_native if sys.argv[2]=='spread' else d_native)

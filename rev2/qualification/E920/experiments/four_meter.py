"""Check four-position alternatives in the actual simulated metrology program.

Do not substitute the candidate gain for the frozen acquisition constant.
Matching the firmware, overlap, active meter-choice and cross-channel
logic is independent of the amplifier/clamp and long-term error studies.
"""
import csv
from contextlib import redirect_stdout
from pathlib import Path
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'design'))
import metrology as m
import fit_budget as fit


def evaluate(case,v,model,device,folder):
    model.fitted_values=v
    model.components.__defaults__=(model.fitted_limits,v)
    assert model.components((0,0,0,0))==v
    model.target=folder/case
    model.target.mkdir()
    basic=model.station_runs(device)
    controls=m.read(model.target/'station-controls.csv')
    with redirect_stdout(sys.stderr):
        cells,(span,),critical=m.partition(model,device)
    assert (len(basic),len(controls),len(cells),len(critical),span['cells'])==(340,6,20,248,8717)
    assert all(x['off'] and x['pair']<=.006 and x['ratio']<=.00130 for x in critical)
    assert all(x['max_pair']<=.006 and x['ratio']<=.00130 for x in basic)
    assert span['with_1mV_droop_uV']>0
    results=[(v,fit.measure(model,device,model.cal,v)) for v in fit.registry()]
    assert len(results)==250
    pairs=[(spec,x) for spec,x in results if x['outcome']=='sweep']
    assert 0<len(pairs)<len(results)
    for spec,x in results:
        assert x['outputs_off']
        if x['outcome']=='sweep':
            assert x['ratio']<=.00130 and x['verify']==2
        else:
            assert x['outcome']=='installed fit ratio exceeds 0.00130' and not x['verify']
    for spec,x in results:
        yield dict(case=case,**dict(zip('ABCD',v)),coarse=max(w['ratio'] for w in basic),
                   coarse_pair=max(w['max_pair'] for w in basic),transition=max(w['ratio'] for w in critical),
                   transition_pair=max(w['pair'] for w in critical),span_uV=span['spare_uV'],
                   after_droop_uV=span['with_1mV_droop_uV'],accepted=len(pairs),
                   worst_accepted=max(r['ratio'] for _,r in pairs),
                   **dict(zip(('mode','V','uncertainty_uV','polarity','contact_sign','meter_sign','shift_uV'),spec)),
                   ratio=x['ratio'],verify=x['verify'],off=x['outputs_off'],result=x['outcome'])


def run():
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        model,device=m.prepare(root)
        assert model.fitted_values==(20000,499,16000,499)
        assert model.cal.GAIN==.8047847652 and model.installed_fit==.00130
        for case,legs in [('compact',(20000,499,16000,499)),('compact470',(20000,499,15000,470)),
                          ('extra_swing',(24900,499,20000,499)),
                          ('split_top',(20000,499,32000,1000)),
                          ('higher_abs',(16000,1000,12700,1000))]:
            yield from evaluate(case,legs,model,device,root)


if __name__=='__main__':
    assert __debug__
    writer=None
    for row in run():
        if writer is None:
            writer=csv.DictWriter(sys.stdout,fieldnames=list(row),lineterminator='\n')
            writer.writeheader()
        writer.writerow({k:f'{v:.12g}' if isinstance(v,float) else v for k,v in row.items()})

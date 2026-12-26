"""Limits on installed storage and the measured supply slew. No acceptance by model."""
import csv,io,sys
from pathlib import Path
from itertools import product

P=Path(__file__).resolve().parent
B=P.parents[1]/'E920'
def get(name):
    with name.open() as f:return list(csv.DictReader(f))

def inverse():
    bank=get(B/'experiments/bias-floor-HOLD.csv')
    # Ask what one 22 uF device would have to guarantee on each site
    # after bias and temperature but BEFORE tolerance and life loss.
    # Separate the independent non-bulk terms and leave them explicit.
    for age,k,s in product((.70,.85,.90,1.),(.4,.8,1.),(.6,.95)):
        group=[r for r in bank if r['local47']==r['remote47']=='0' and
               [float(r[t]) for t in ('age','k801','small')]==[age,k,s]]
        assert len(group)==42
        c801,={float(r['adjacent_uF']) for r in group}
        r=min(group,key=lambda r:float(r['typical22_uF']))
        sample=float(r['typical22_uF'])
        for node,limit,count,small,extra in (
                ('local',53,4,.1,0.),('remote',38,2,6.4,c801),('switched',12,1,.1,0.)):
            other=.80*.85*s*age*small+extra
            per=(limit-other)/count
            needed=per/(.90*age)
            observed=sample*.90*age*count+other
            if abs(observed-float(r[node+'_uF']))>1.e-5:raise ValueError(node)
            yield dict(rail=node,age=age,other_bias=s,C801_factor=k,C801_uF=c801,devices=count,
                other_uF=other,minimum_installed_each_uF=per,minimum_before_tolerance_and_age_uF=needed,
                maximum_initial_loss_at_sample_pct=100*(1-per/(sample*age)),degC=r['degC'],Hz=r['Hz'],
                sampled_each_uF=sample,bank_spare_uF=observed-limit,
                rising_gap_max_internal_slew_mV_us=(244-183.67)/limit if node=='switched' else '',
                status='LIMIT_ONLY')

def inlet():
    # An ideal constant-current recovery into the measured display
    # reservoir. The actual board has no such active limiter. Aggregate
    # headroom varies WITH time. Never add asynchronous crest values.
    reference=get(P/'inlet-HOLD.csv')
    for r in reference:
        n=lambda k:float(r[k])
        full=n('both_peak_A')
        crest=n('crest_main_A')
        disp=n('crest_display_A')
        assert abs(full-abs(crest+disp))<1e-8
        for tag in ('F101','F1101','both'):
            period=(4000+2*n('edge_us'))*1e-6
            assert abs(n(tag+'_A2s')/period-n(tag+'_rms_A')**2)<1e-8
        nominal=n('load_A')
        available=.890-nominal
        paired=1.790-crest-nominal
        assert available>0
        q=n('C_uF')*abs(n('transition_V')-12.6)
        # Raw excursion is a challenge, not necessarily seen in full
        # across the reservoir. The current bound is on the reservoir.
        yield {k:r[k] for k in tuple(r)[:8]}|dict(branch_free_mA=1000*available,
             at_aggregate_crest_free_mA=1000*min(available,paired),
             direct_full_step_uC=q,constant_load_branch_min_us=q/available,
             peak_branch_slew_V_ms=1000*available/n('C_uF'),
             measured_model_charge_uC=n('display_peak_charge_uC'),
             aggregate_spare_mA=1000*(1.790-full),
             main_individual_spare_mA=1000*(.790-n('F101_peak_A')),
             display_individual_spare_mA=1000*(.890-n('F1101_peak_A')),
             actual_crest_spare_mA=1000*(min(available,paired)-(disp-nominal)),
             status='VOLUME_ONLY')

def write(path,rows):
    buf=io.StringIO()
    w=csv.DictWriter(buf,list(rows[0]),lineterminator='\n')
    w.writeheader()
    for row in rows:
        w.writerow({k:format(x,'.10g') if type(x) is float else x for k,x in row.items()})
    if sys.argv[1:]:path.write_text(buf.getvalue())
    assert path.read_text()==buf.getvalue()

def challenge():
    q=list(inverse())
    s=[r for r in q if r['age']==.90 and r['other_bias']==.95 and r['C801_factor']==1]
    assert len(q)==72 and len(s)==3 and all(r['bank_spare_uF']<0 for r in s)
    print('22 uF needed per site after bias/temperature, before lot and age',
          [(r['rail'],round(r['minimum_before_tolerance_and_age_uF'],5)) for r in s])
    rows=list(inlet())
    assert len(rows)==58
    base=[r for r in rows if (r['C_uF'],r['load_A'],r['transition_V'])==('120','0.7','12.2')]
    for edge,n in (('20',9),('1000',9)):
        cases=[r for r in base if r['edge_us']==edge]
        assert len(cases)==n
        assert all((r['display_individual_spare_mA']<0)==(edge=='20') for r in cases)
        print(edge,'us display headroom',min(r['display_individual_spare_mA'] for r in cases))
    assert abs(base[0]['constant_load_branch_min_us']-48/.19)<1e-7
    write(P/'storage-limits-HOLD.csv',q)
    write(P/'inlet-limits-HOLD.csv',rows)
if __name__=='__main__':
    if not __debug__ or sys.argv[1:] not in ([],['--write']):raise SystemExit('assertions required')
    challenge()

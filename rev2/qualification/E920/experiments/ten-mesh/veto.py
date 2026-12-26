"""Partial U801 alternatives on the 18-port model with unresisted media."""
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
from collections import defaultdict
import csv,subprocess
import aperture as ap
from aperture import h

ADDED=('local_dV_mV_us start_dV_mV_us fee500_ns fee1000_ns fee2000_ns').split()
DRAWS=(.088,.18367,.244,.2457,.248)


def source():
    import opening
    code=ap.extend(opening.code())
    def patch(a,b):
        nonlocal code
        h.check(code.count(a)==1,a)
        code=code.replace(a,b)
    patch('{.088,.18367,.244,.248}', '{.088,.18367,.244,.2457,.248}')
    # Cross the prescribed servo load directly, then the interior
    # perturbation 245.7 mA to reach 30–31 mV/us at 8.16 uF.
    key="                out<<name<<','<<offset"
    patch(key,r'''                auto last=[&](double threshold){
                    double when=edge;
                    for(size_t j=1;j<margin.size();++j){
                        const double a=trace[j-1].t,b=trace[j].t;
                        if(a>=t298)break;
                        if(margin[j-1]<threshold){
                            if(margin[j]<=threshold)when=b;
                            else when=a+(threshold-margin[j-1])*(b-a)/(margin[j]-margin[j-1]);
                        }else if(margin[j]<threshold)when=b;
                    }
                    return 1000.*(t298-min(when,t298)) - 20.;
                };
                auto readSocket=[&](double tm){
                    auto j=upper_bound(trace.begin(),trace.end(),tm,
                                       [](double t,const Reading &r){return t<r.t;});
                    if(j==trace.begin() || j==trace.end())throw runtime_error("time witness");
                    auto p=j-1;
                    return p->card+(j->card-p->card)*(tm-p->t)/(j->t-p->t);
                };
                double slopeEdge=(readSocket(edge-.10)-readSocket(edge+.10))*5000.;
                double initial=taper+slew;
                double slopeStart=(readSocket(initial)-readSocket(initial+.20))*5000.;
''' +key)
    patch("<<guard(.820)<<'\\n';",r"""<<guard(.820)<<','<<slopeEdge<<','<<slopeStart
                   <<','<<last(.0005)<<','<<last(.001)<<','<<last(.002)<<'\n';""")
    return code


def tests():
    # First use the undamped and proposed split loads at an 8.16 uF
    # effective fixture. Challenge both sides of the 244 mA fall band.
    # Distinguish later larger effective banks and the true onboard limit.
    for cap,direct,channel,extra in (
            (8.16,.312,160.,0.),(8.16,.312,160.,330.),
            (8.16,3.432,160.,330.),(8.,.312,90.,330.),
            (8.,.312,200.,330.),(8.,3.432,200.,330.),
            (8.16,.312,90.,0.),(8.,3.432,90.,0.),
            (8.,.312,200.,0.),(8.16,.312,200.,0.),
            (8.,.312,160.,680.),(8.,3.432,200.,680.),
            (12.62458478208,.03468,160.,330.),
            (15.74458478208,3.15468,160.,330.),
            (34.788,3.588,160.,680.)):
        yield cap,direct,channel,extra,.005,2.,.25
    # Numerical and contact impedance controls.
    yield 8.,.312,200.,330.,.0025,2.,.25
    yield 8.,.312,200.,330.,.005,120.,5.


def evaluate(meta,rows,case):
    from opening import SLOTS
    h.check(len(rows)==len(SLOTS)*3*5*2*3,'cut partitions')
    lo=lambda k:min(r[k]for r in rows)
    hi=lambda k:max(r[k]for r in rows)
    key=lo('card_A')
    h.check(key==hi('card_A') and key in DRAWS,'constant post-opening load')
    lag=min(r['crossing_us']-r['taper_us'] for r in rows)
    fit=[r['local_dV_mV_us'] for r in rows]
    h.check(min(fit)>0.,'falling stimulus')
    out=dict(id=case,**meta,cases=len(rows),post_mA=1000.*key,
             ideal_slope_mV_us=meta['socket_uF']**-1*key*1.e3,
             min_local_slope_mV_us=min(fit),max_local_slope_mV_us=max(fit),
             immediate_slope_min=lo('start_dV_mV_us'),immediate_slope_max=hi('start_dV_mV_us'),
             cap_inferred_min_uF=key*1.e3/max(fit),cap_inferred_max_uF=key*1.e3/min(fit),
             min_lag_us=lag,max_open_mA=hi('before_A')*1000.,
             gap_before_mV=hi('pre_gap_V')*1000.,min_triggers=lo('triggers'),
             max_triggers=hi('triggers'),latest_298_ns=lo('to298_ns'),
             latest_300_ns=lo('to300_ns'),spare300_mV=lo('spare300_mV'),
             spare2700_mV=lo('spare2700_mV'),spare_R814_mV=lo('R814_spare_mV'),
             spare_U201_mV=lo('U201_spare_mV'),min_OD800=lo('OD800_mV'),
             err820_uV=lo('error820_uV'),trip_gap_mV=1000.*hi('trip_gap_V'),
             min_prehost_V=lo('host_min_V'),max_prehost_V=hi('host_max_V'),
             residual_A=hi('split_error_A'),peak_rebound_mV=hi('rebound_mV'))
    # With independent timing uncertainty charged, these are the latest
    # allowable total isolation times under larger adverse comparator offsets.
    for tag in (500,1000,2000):
        out[f'allow{tag}_ns']=lo(f'fee{tag}_ns')
    return out


def output(data,plans=tests,prefix="O"):
    import opening,mixed
    h.check(len(ADDED)==5,'veto fields')
    b=mixed.make(data,'minimum',temp=-55)
    kw=dict(opening.selected())['V11960']|dict(v=4.70)
    wire=ap.w.residual(17,b,kw)
    with TemporaryDirectory() as f:
        exe=mixed.m.s.build(f,source())
        for i,(cap,direct,channel,esr,dt,pinR,pinL)in enumerate(plans()):
            name=f'{prefix}{i:02d}'
            cmd,m=ap.setup(data,name,b,kw,cap,channel+wire,esr,direct,dt,pinR,pinL)
            root=Path(f)
            (root/'input').write_text(cmd+'\n')
            subprocess.run([exe,'input','result'],cwd=f,check=True,timeout=1800)
            groups=defaultdict(list)
            with (root/'result').open() as k:
                for row in csv.DictReader(k,fieldnames=opening.HEADER+ADDED):
                    h.check(row['id']==cmd.split()[0] and None not in row,'opened command')
                    y={k:(v if k in ('id','family') else float(v))for k,v in row.items()}
                    groups[y['card_A']].append(y)
            h.check(set(groups)==set(DRAWS),'open loads')
            for j,a in enumerate(DRAWS):
                yield evaluate(m,groups[a],name+'_'+str(j))

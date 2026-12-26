"""Extract differential, switched and clock controls for every bank placement."""
from profiles import m,panels,cases,crossed,bank,BASE,PAIR


CARD=('minimum7','minimum8','lat7','lat8','off7','off8')
BASE_METRICS=m.b_sweep.SW+('C201_low_mV','C204_low_mV','C801_low_mV')


def source():
    return m.instrument(m.s.pulsed())


def card_ok(row):
    return min(row[k]-(3.11605 if k.startswith("minimum") else 0.) for k in CARD)>0


def summary(test,rows,kind='screen'):
    card=[r for r in rows if r['SD_uF']>0]
    m.require(card,'armed cases')
    r=test.summary()|dict(kind=kind,steps=len(rows),misses=sum(not x['all_pads'] for x in rows),
                          cards=len(card),card_misses=sum(not card_ok(x) for x in card),
                          steps_sha256=m.b_sweep.digest(rows))
    for k in BASE_METRICS+CARD+('J801_low_mV','J801_high_mV'):
        data=card if k in CARD or k.startswith('J801') else rows
        low=min(data,key=lambda z:z[k])
        r[k]=low[k]
        r[k+'_id']=low['id']
    for t,name in ((-40,'cold'),(125,'hot')):
        sub=[x for x in rows if x['T_path_C']==t]
        m.require(sub,'both electronics temperatures')
        r[name+'_count']=len(sub)
        r[name+'_misses']=sum(not x['all_pads'] for x in sub)
        for k in ('low_mV','high_mV','upper_guard_mV','lower_guard_mV'):
            r[name+'_'+k]=min(x[k] for x in sub)
    return r


def suite(data):
    for t in sorted(panels(data),key=lambda t:(t.name.split("-")[0] not in ("mid","socket12"),t.rc!=(19100.,1800.), t.sites not in (BASE,PAIR))):
        yield t,'screen',cases(t)
    for sites in (BASE,PAIR):
        for name,opts in (('mid',{}),('aged',dict(age=.85,k801=.4,hz=50000))):
            t=bank(data,name,sites,**opts)
            yield t,'fine',cases(t,step=.005)
            yield t,'cross',cases(t,custom=crossed())


def solve(data,jobs):
    out=[]
    with m.TemporaryDirectory() as tmp,m.ProcessPoolExecutor(jobs) as pool:
        exe=m.s.build(tmp,source())
        for test,kind,deck in suite(data):
            rows=m.run_steps(pool,exe,deck)
            r=summary(test,rows,kind)
            print(f'{kind} {test.name} {r["misses"]}/{r["steps"]} {r["low_mV"]:.4g} {r["high_mV"]:.4g} guard {r["lower_guard_mV"]:.5g} {r["upper_guard_mV"]:.5g} card {r["card_misses"]} Jmin {r["J801_low_mV"]:.5g}',flush=True)
            out.append(r)
    return out


def check(records):
    m.require(len(records)==73 and sum(int(r['steps']) for r in records)==69*33+4*256,'switched set')
    p={(r["test"],r["kind"]):r for r in records}
    m.require(len(p)==len(records),'duplicate wave key')
    for r in records:
        m.require(int(r['cold_count'])+int(r['hot_count'])==int(r['steps']),'thermal coverage')
        m.require(int(r['cold_misses'])+int(r['hot_misses'])==int(r['misses']),'thermal misses')
        m.require(len(r["steps_sha256"])==64 and r['status']=='HOLD','wave seal')
    for key in ('mid-issued','mid-155-201','aged-issued','aged-155-201'):
        for k in ('screen','fine','cross'):
            m.require(int(p[key,k]['steps'])==(256 if k=='cross' else 33),'switched replication')
    m.require(float(p['aged-issued','screen']['low_mV'])<0 and
              float(p['mid-155-201','screen']['low_mV'])>0,'step polarity')

"""Check proposed output loading changes with the same release stimulus."""
from hashlib import sha256
from itertools import product
import csv
from handoff import TRADE,CONFIG
from run_monitor import evaluate,make,LOW
from run_line import contact
from report import HERE,require


def verify(emit,spice,write):
    # VCC=4.84 V minus the 1.5 V MAX811M VOH test headroom gives
    # 3.34 V. The independent 3.001 V load check is still mandatory.
    loads=contact(lambda *ignored:None,TRADE)
    static={tuple(r[k] for k in ('R159','R166','R167','R164')):r
            for r in loads if r['supply_V']==4.84}
    def runs():
        for parts,sign,age in product(TRADE,(-1,1),(.025,.05)):
            job=('full',(1,1,1,1),5.1,LOW,52.54,sign,1.,50.,2.,.0125,age)
            yield parts,job
    if spice:
        out=[]
        for parts,job in runs():
            point=static[parts]
            for case in evaluate(job,parts):
                out.append(dict(R159=parts[0],R166=parts[1],R167=parts[2],
                      demanded_3V001_uA=point['point_uA'],
                      demanded_3V340_uA=point['loaded_floor_uA'],
                      minimum_EN_V=point['minimum_EN_V'],minimum_GS_V=point['minimum_GS_V'],
                      source_spare_uA=point['source_spare_uA'],
                      full_3V340_spare_uA=800.-point['loaded_floor_uA'],
                      orphan_time_spare_us=50.-case['RUN300_us'],
                      rising_spare_ns=100.-1000.*case['rising_overlap_us'],
                      falling_spare_ns=100.-1000.*case['falling_overlap_us'],**case))
        emit('RUN-pull-trade',out)
    with (HERE/'RUN-pull-trade-HOLD.csv').open() as stream:
        rows=list(csv.DictReader(stream))
    require(len(rows)==len(TRADE)*8,'VOH alternative controls')
    for index,(parts,job) in enumerate(runs()):
        deck,cases=make(job,parts)
        for q,open_state in zip(rows[index*2:index*2+2],(False,True),strict=True):
            require(q['deck']==sha256(deck.encode()).hexdigest() and
                tuple(float(q[k]) for k in ('R159','R166','R167'))==parts[:3] and
                int(q['count'])==len(cases)//2 and q['open']==str(open_state) and
                abs(float(q['demanded_3V340_uA'])-static[parts]['loaded_floor_uA'])<1.e-5,
                'VOH control binding')
    def worst(parts,key):
        return min(float(r[key]) for r in rows if
            tuple(float(r[k]) for k in ('R159','R166','R167'))==parts[:3])
    limits=('source_spare_uA','orphan_time_spare_us','rising_spare_ns','falling_spare_ns','guard20_us')
    require(min(worst(CONFIG,k) for k in limits)>0. and worst(CONFIG,'full_3V340_spare_uA')<0.,
         'independent under-load measurement required')
    require(any(worst(p,'full_3V340_spare_uA')>0. and worst(p,'orphan_time_spare_us')<0. for p in TRADE)
        and any(worst(p,'falling_spare_ns')<0. for p in TRADE),'alternative divider controls')
    require(len(TRADE)==24 and not any(
          min(worst(p,k) for k in (*limits,'full_3V340_spare_uA'))>0. for p in TRADE),
          'reevaluate newly viable U154 alternative')
    print('U154.2 load at 3.001 and 3.34 in uA',static[CONFIG]['point_uA'],static[CONFIG]['loaded_floor_uA'])

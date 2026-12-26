"""Independent readback of charge overlaps with the two-supervisor DC allocation."""
import argparse
import csv
import lzma
from pathlib import Path

ROOT=Path(__file__).resolve().parent
COLUMNS=('shunt_A corrected_A winding_A off_us min_A cuts blocks floors shorts unmatched '
         'X_V Y_V band_V Ymax_V gnss_V sensor_V analog_V local_V recovered_V late_V done_V').split()


def evaluate(cuda=False):
    if cuda:
        import torch as lib
        def array(x):
            return lib.as_tensor(x,dtype=lib.float64,device='cuda')
    else:
        import numpy as lib
        def array(x):
            return lib.asarray(x,dtype=lib.float64)
    with (ROOT/'paired-rearm/cases-HOLD.csv').open() as f:
        cases=list(csv.DictReader(f))
    with (ROOT/'advance/energy-HOLD.csv').open() as f:
        loads=[r for r in csv.DictReader(f) if r['kind']=='tap' and r['EN_bottom']=='16000'
               and float(r['VDD'])>=4.65]
    with lzma.open(ROOT/'paired-rearm/events-HOLD.csv.xz','rt') as f:
        rd=csv.reader(f)
        fields=next(rd)
        indices=[fields.index(k) for k in COLUMNS]
        names,values=[],[]
        for row in rd:
            names.append(row[-1])
            values.append([float(row[i]) for i in indices])
    assert len(cases)==182 and len(values)==84448 and len(loads)==48
    assert names==[r['name'] for r in cases for _ in range(int(r['samples']))]
    a=array(values).T
    assert bool(lib.isfinite(a).all())
    peak=lib.maximum(a[0],a[1])
    ctl=(a[2]>1.25)|(a[3]<=0)|(a[4]<=0)|(a[5:10]!=0).any(0)
    rail=(a[10:] * array([1,1,1,-1,1,1,1,1,1,1,1])[:,None] -
          array([4.87,4.70,0,-5.10,4.83,4.68,4.65,2.72,4.62,4.62,4.62])[:,None])
    misses=(peak>.930,(rail<=0).any(0),ctl)
    assert [int(v.sum()) for v in misses]==[31987,457,0]
    groups=lib.stack(misses).T.tolist()
    i=0
    for case in cases:
        n=int(case['samples'])
        for k,p in enumerate(('current_miss','rail_miss','controller_miss')):
            assert sum(x[k] for x in groups[i:i+n])==int(case[p])
        i+=n
    # No credit for the removed divider or dynamic response. This is spare
    # allocation only. The physical current still requires the switched model.
    spare=930.-1000.*peak
    valid=~(misses[0]|misses[1]|misses[2])
    out=[]
    for mode in ('released','asserted'):
        burden=array([float(r['total_both_uA'])/1000 for r in loads if r['request']==mode])
        assert len(burden)==24
        room=spare[valid,None]-burden[None,:]
        counts=(room<0).sum(0)
        out.append((mode,len(room),round(float(burden.max()),8),int(counts.min()),int(counts.max()),
                    round(float(room.min()),8)))
    return out


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cuda',action='store_true')
    args=parser.parse_args()
    if not __debug__:
        parser.error('Enable assertions')
    result=evaluate(args.cuda)
    assert result==[('released',52423,.51655097,3597,3943,-.51653197),
                    ('asserted',52423,1.70178598,11550,12581,-1.70176698)]
    print('Overlap sensitivity, HOLD',result)

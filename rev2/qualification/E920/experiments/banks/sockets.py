"""Switched controls on the proposed 9 + 6 + 2 bank while keeping its old boundary tests."""
from dataclasses import replace
import tens
import wave
from profiles import m


def assignments(data):
    base=tens.bank(data,'TY620poor',.85,.40,unit=6.2)
    # Preserve disconnected cases in each deck. The socket is changed
    # only for profiles that actually had a positive connected load.
    for cap in (8.,12.,34.788,54.632):
        name=f'card{cap:g}'
        ctl=replace(base.t,name=name,cap=(*base.t.cap[:-1],cap))
        yield replace(base,name=name,t=ctl),tens.BASE
    for j in range(4):
        counts=tuple(2+int(i==j) for i in range(4))
        yield tens.bank(data,f'heavy{j}',.85,.4,unit=6.2,local=counts),tens.CROSS
    # Three signs held independently from the primary 50kHz sensitivity.
    for temp in (-55,-40,125):
        yield tens.bank(data,f'tail{temp}',.85,.4,temp=temp,hz=100000),tens.BASE
    yield tens.bank(data,'K620five',part=tens.KE,unit=6.2,remote=(3,2)),tens.BASE


def solve(data,jobs):
    result=[]
    with m.TemporaryDirectory() as tmp,m.ProcessPoolExecutor(jobs) as pool:
        exe=m.s.build(tmp,tens.dynamic_code(wave.source()))
        for b,loss in assignments(data):
            r=tens.run_step(data,pool,exe,b,loss,'hf','selected')
            print('card',b.name,r['misses'],r['card_misses'],flush=True)
            result.append(r)
    return result


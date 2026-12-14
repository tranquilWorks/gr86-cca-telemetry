"""Re-extract all branches used by the FA33 sensor model from six-layer geometry."""
import sys, csv, json, itertools, math, os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from rails import LOADS,solve,root

work=Path(sys.argv[1]).resolve()
base=root.parent/'reviews/ASC-R2D-B3-E6-engineering'
sys.path.insert(0,str(base/'power'))
os.chdir(base)
import port

def branch_values(board,hot):
    # Paths to the ceramic bank and C507 are separate measurements in
    # the original approximation. Only J704 is stepped, up to 75 mA total.
    keep=LOADS.copy()
    try:
        for name in list(LOADS):
            if name not in ('SENSOR_REG','OIL_EFUSE_OUT','OIL_5V'):del LOADS[name]
        LOADS['SENSOR_REG']=('U1401.8',{'U501.1':.075,'C1404.1':0,'C1405.1':0,'C1406.1':0})
        LOADS['OIL_5V']=('R507.2',{'J704.1':.075,'C507.1':0})
        return {r[2]:r[4]*.001 for r in solve(board,125 if hot else 100,hot)[0]}
    finally:
        LOADS.clear()
        LOADS.update(keep)

cases=list(itertools.product((.35,1),(.001,.25),(2500,10000,40000),(.5,1),(.8,1.2),(.02,.08),(.15,.075),(-1,1)))
with (work/'sensor.csv').open('w') as f,ThreadPoolExecutor(5) as pool:
    wr=csv.writer(f)
    wr.writerow('version minimum_copper ceramic_fraction efuse_ohm assumed_Hz damping polymer_fraction added_ESR_ohm step_us shift_sign lo_V hi_V in_window'.split())
    for label,fn in [('E7','original.json'),('E8','geometry.json')]:
        geo=json.loads((work/fn).read_text())
        for hot in (False,True):
            port.b=branch_values(geo,hot)
            data=list(pool.map(port.run,cases))
            print(label,hot,len(data),min(r[-3] for r in data),max(r[-2] for r in data),sum(not r[-1] for r in data),flush=True)
            wr.writerows([[label,int(hot),*r] for r in data])
            assert len(data)==384 and all(r[-1] for r in data)

# Use the existing switch-loss equation. Do not infer effective theta JA
# from via count or copper coverage. Solve for allowable ambient and
# current independently of the rating of the bench supply.
with (work/'heat.csv').open('w') as f:
    wr=csv.writer(f)
    wr.writerow('Vin_V assumed_theta_C_W ambient_C assumed_extra_W ripple_A HS_ohm LS_ohm max_external_A_125C max_external_A_150C at_990mA_C'.split())
    for vin,theta,ta,extra,rpp,(hs,ls) in itertools.product((8,12,16),(35,43.4,55,70),
                (25,60,70,85,105),(.1,.2),(.25,.65),((.45,.2),(.725,.33),(1.2,.6))):
        def temperature(load):
            current=load+.008
            duty=(5+ls*current)/(vin-(hs-ls)*current)
            assert 0<duty<1
            return ta+theta*((current**2+rpp**2/12)*(hs*duty+ls*(1-duty))+extra)
        def limit(target):
            lo,hi=0,.99
            for _ in range(48):
                m=(lo+hi)/2
                if temperature(m)<=target:lo=m
                else:hi=m
            return math.floor(lo*1000+1e-8)/1000
        wr.writerow((vin,theta,ta,extra,rpp,hs,ls,limit(125),limit(150),round(temperature(.99),5)))


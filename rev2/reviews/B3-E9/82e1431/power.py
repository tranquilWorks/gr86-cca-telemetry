"""Static sensitivity, referenced to the E9.5 electrical screen. All inputs are assumed upper or lower bounds."""
import csv, sys
from pathlib import Path
e=Path(sys.argv[1]).resolve()
def rows(name):
    with (e/'checks/234'/name).open() as f: return list(csv.DictReader(f))
profile=[x for x in rows('load.csv') if x['stack']=='E9' and x['local_V']=='8' and x['efficiency']=='0.8' and x['theta']=='43.4' and x['sd_mA']=='180' and x['esp_ble_mA']=='240']
assert len(profile)==6
for x in profile:
    ramp=float(x['ramp_uF'])
    amp=float(x['U121_mA'])
    cap=float(x['esp_limit_for_920_mA'])
    print(f'{ramp:g} uF (0 settled), U121 {amp:.3f} mA, after 10 mA allowance margin {920-amp:.3f} mA, break-even ESP+BLE {cap:.3f} mA')
    assert abs(amp+(cap-240)*3.46/(.8*4.55)-920)<1e-5
# Discharged GATE, reference temperature 25 C, KCL in kOhm, mA, volts.
# Stage one replicates the project's high cold threshold with common 20 mA and 10 mA fuse current.
# Stage two uses independent signs and temperature sensitivity. These are assumptions for screening.
def threshold(top,bottom,feedback):
    return (.5075+.032)*(1+top/bottom+top/feedback)+top*1e-5+.02*.10+.01*.12+.750
old=threshold(3300*1.001,169*.999,40000*1.01)
w=min(float(r['rise_margin_V']) for r in rows('restart.csv') if r['return_V']=='12')
assert abs(12-old-w)<1e-6
print(f'12 V restart with 0.750 V pre-release diode allowance, reference reserve {1000*(12-old):.3f} mV')
for temp in [-20,25,60,85]:
    k=abs(temp-25)
    top=3300*1.001*(1+25e-6*k)
    bottom=169*.999*(1-25e-6*k)
    feedback=40000*.99*(1-100e-6*k)
    minimum=threshold(top,bottom,feedback)
    print(f'{temp} C high-threshold sensitivity including TCR, minimum {minimum:.6f} V, reserve {1000*(12-minimum):.3f} mV')

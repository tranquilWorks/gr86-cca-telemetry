"""Explicit fit challenges. Error budgets are assumptions, never supplier limits."""
import math,json,sys
from pathlib import Path
E=Path(__file__).resolve().parents[1]
# X along Eaton pitch. A floating assembly can absorb half the pair span error
# per lead only with symmetric centering. Keep the straight section conservative.
def phv(yaw_deg,registration):
    a=math.radians(yaw_deg)
    worst_rod_radius=.52/2
    half_pitch=12.3/2
    sx=.25+.05+.025+half_pitch*(1-math.cos(a))
    sy=.05+.025+half_pitch*math.sin(a)
    flat=(1.85-.9)/2
    radius=.80/2-worst_rod_radius
    return dict(yaw_deg=yaw_deg,registration=registration,slot_major_min=1.85,
                slot_minor_max=.9,flat_spare=round(flat-sx,6),
                fit_spare=round(radius-math.hypot(max(0,sx-flat),sy),6),
                ring_spare=round((2.60-1.95)/2-registration-.005-.254,6),
                aspect_spare=round(1.85-2*.90,6))
def header(bore,od,registration,edge):
    return round((od-bore)/2-registration-edge-.254,6)
def main():
    if not __debug__:raise ValueError('Run with assertions')
    out=dict(C407=[phv(.5,.015),phv(1,.015),phv(.5,.075)],
             header_ring_spare=[header(1,1.55,.015,.005),header(1,1.55,.017,.005),header(1.07,1.70,.075,0)],
             header_diametral_spare=round(.98-.91-2*(.015+.015),6),
             criteria='Dimensions mm. Negative controls retain the tighter requirements. HOLD.')
    a,b,c=out['C407']
    assert min(a[k]for k in ('flat_spare','fit_spare','ring_spare','aspect_spare'))>0
    assert b['fit_spare']<0 and c['ring_spare']<0 and out['header_ring_spare']==[.001,-.001,-.014]
    assert out['header_diametral_spare']==.01
    s=json.dumps(out,indent=2,sort_keys=True)+'\n'
    f=E/'checks/fit-HOLD.json'
    if sys.argv[1:]==['--write']:f.write_text(s)
    else:assert f.read_text()==s
    print('Conditional fit reserve',a['fit_spare'],'mm. Alternate yaw, registration and header extremes refused.')
if __name__=='__main__':main()

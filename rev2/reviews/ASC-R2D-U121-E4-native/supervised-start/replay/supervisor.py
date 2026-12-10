"""TPS3700-Q1 undervoltage detector and LM5146 EN interface."""
from native import value


def elements(parts,profile,divider_corner=0,sense='sensed',supply='clock',enable='en',running=False,line=8):
    v=lambda key:value(parts,key)
    # TPS3700, electrical and timing characteristics, SLVSCI7C. The selected rising/falling
    # pairs span the published thresholds; the RC delay is a sensitivity around typical propagation.
    cold=profile=='cold';hot=profile=='hot'
    rise,fall=(.404,.400) if cold else (.396,.387) if hot else (.400,.3945)
    spread=.004125*divider_corner
    upper=v('R125')*(1+spread)
    lower=v('R126')*(1-spread)
    feedback=v('R176')*(1-spread)
    pullup=v('R177')*(1-spread)
    sink=v('R178')*(1+spread)
    bias=25e-9 if cold else -25e-9 if hot else 0
    # POR active-low while the clock rail powers up. In the operating-point clock fixture
    # the supervisor begins powered and qualified.
    release=0 if running else (450e-6 if cold else 5e-6 if hot else 225e-6)
    # With the output released, solve EN and sense simultaneously, including the LM5146 hysteresis source.
    g1=1/upper+1/lower+1/feedback
    g2=1/pullup+1/sink+1/feedback
    en0=(3.3/pullup+10e-6+(line/upper-bias)/(feedback*g1))/(g2-1/(feedback**2*g1))
    uv0=((line/upper-bias)+en0/feedback)/g1
    cap=v('C132')*(.946 if cold else 1.054 if hot else 1)+20e-12
    return f'''Cen {enable} 0 {cap} IC={en0 if running else 0}
Rtop {sense} uv_sense {upper}
Rbot uv_sense 0 {lower}
Rhys {enable} uv_sense {feedback}
Ibias uv_sense 0 {bias}
Rpu {supply} {enable} {pullup}
Rpd {enable} 0 {sink}
Cuv uv_sense 0 15p IC={uv0 if running else 0}
Ruvprop uv_sense uv_delay 1k
Cuvprop uv_delay 0 {60e-9 if cold else 3e-9 if hot else 20e-9} IC={uv0 if running else 0}
Vuvlogic uvlogic 0 1
Suv uvlogic uv_ok uv_delay 0 uvcomp
Ruvok uv_ok 0 10k
.model uvcomp SW(Ron=.01 Roff=1e10 Vt={(rise+fall)/2} Vh={(rise-fall)/2})
Bbad bad 0 V={{({1 if running else 0} < .5 && time<{release}) || v({supply})<1.8 || v(uv_ok)<.5}}
Ioff {enable} 0 {300e-9 if cold else 0}
Sclamp {enable} 0 bad 0 uvout
.model uvout SW(Ron={83 if cold else 15 if hot else 40} Roff=1e10 Vt=.5 Vh=.01)
'''

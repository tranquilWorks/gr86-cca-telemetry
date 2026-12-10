"""TPS389001-Q1 undervoltage detector and LM5146 EN interface."""
from native import value


def elements(parts,profile,divider_corner=0,sense='sensed',supply='clock',enable='en',running=False,line=8):
    v=lambda key:value(parts,key)
    # TPS3890-Q1, electrical and timing characteristics, SBVS303B. The selected rising/falling
    # pairs span the published thresholds; the RC delay is a sensitivity around typical propagation.
    cold=profile=='cold';hot=profile=='hot'
    rise,fall=(1.157*1.01,1.15*1.01) if cold else (1.157*.99,1.15*.99) if hot else (1.157,1.15)
    spread=.004125*divider_corner
    upper=v('R125')*(1+spread)
    lower=v('R126')*(1-spread)
    feedback=v('R176')*(1-spread)
    pullup=v('R177')*(1-spread)
    sink=v('R178')*(1+spread)
    bias=100e-9 if cold else -100e-9 if hot else 0
    # POR active-low while the clock rail powers up. In the operating-point clock fixture
    # the supervisor begins powered and qualified.
    release=650e-6 if cold else 100e-6 if hot else 325e-6
    # With the output released, solve EN and sense simultaneously, including the LM5146 hysteresis source.
    g1=1/upper+1/lower+1/feedback
    g2=1/pullup+1/sink+1/feedback
    en0=(3.3/pullup+10e-6+(line/upper-bias)/(feedback*g1))/(g2-1/(feedback**2*g1))
    uv0=((line/upper-bias)+en0/feedback)/g1
    # TI SBVS303B Table 7.6 at 3.3 V: 18 us falling and 25 us rising (typical).
    # Treat the outer delay profiles as sensitivities. Neither datasheet guarantees maxima here.
    assert_us, clear_us = (40, 50) if cold else (8, 15) if hot else (18, 25)
    fast_ns = 700 if cold else 100 if hot else 260
    return f'''Cen {enable} 0 {v('C132')+20e-12} IC={en0 if running else 0}
Rtop {sense} uv_sense {upper}
Rbot uv_sense 0 {lower}
Rhys {enable} uv_sense {feedback}
Ibias uv_sense 0 {bias}
Rpu {supply} {enable} {pullup}
Rpd {enable} 0 {sink}
Cuv uv_sense 0 15p IC={uv0 if running else 0}
Vuvlogic uvlogic 0 1
Suv uvlogic uv_raw uv_sense 0 uvcomp
Ruvok uv_raw 0 10k
.model uvcomp SW(Ron=.01 Roff=1e10 Vt={(rise+fall)/2} Vh={(rise-fall)/2})
Buvtime 0 uv_monitor_ok I={{(v(uv_raw)-v(uv_monitor_ok))*(v(uv_raw)>.5 ? {0.69314718/clear_us} : {0.69314718/assert_us})}}
Cuvtime uv_monitor_ok 0 1u IC={1 if running and uv0>rise else 0}
* Re-arm whenever the auxiliary rail drops below operating voltage.
Bauxready aux_ready 0 V={{v({supply})>=1.5}}
Rpor aux_ready uv_por 1k
Cpor uv_por 0 {release/693.14718} IC={1 if running else 0}
Spor uv_por 0 0 aux_ready porreset
.model porreset SW(Ron=.1 Roff=1e12 Vt=-.5 Vh=.01)
Bbad bad 0 V={{v({supply})>=.8 && (v({supply})<1.5 || v(uv_por)<.5 || v(uv_monitor_ok)<.5)}}
Ioff {enable} 0 {250e-9 if cold else 0}
* Fast cutoff compares the same input with a separate lower threshold.
* The buffered delay is a sensitivity to overdrive and propagation, not a guaranteed TI timing bound.
Rfastref uv_ref25 uv_fastref {v('R182')*(1-spread)}
Rfastg uv_fastref 0 {v('R183')*(1+spread)}
Sfastlogic uvlogic uv_fast_raw uv_fastref uv_sense fastsense
Rfastlogic uv_fast_raw 0 10k
.model fastsense SW(Ron=.01 Roff=1e10 Vt={-.002 if hot else .002 if cold else 0} Vh=.0005)
Efastbuf uv_fast_buf 0 uv_fast_raw 0 1
Rfastprop uv_fast_buf uv_fastd 1k
Cfastprop uv_fastd 0 {fast_ns*1e-12/.69314718} IC={int(running and uv0<1.075)}
Bfastpowered uv_fast_on 0 V={{v(uv_fastd)>.5 && v({supply})>=1.8}}
Sfast {enable} 0 uv_fast_on 0 fastcut
.model fastcut SW(Ron={75 if cold else 25} Roff=1e10 Vt=.5 Vh=.01)
Sclamp {enable} 0 bad 0 uvout
.model uvout SW(Ron={125 if cold else 25 if hot else 65} Roff=1e10 Vt=.5 Vh=.01)
'''

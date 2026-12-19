"""Input rectifier sensitivities. DS42835 (Rev. 3-2), pp. 2-3.
No vendor subcircuit or guarantee at 0.80 A. Fit the stated 3 A points
and demand an independent upper transfer limit on the assembled lot.
See rectifier.py for a separate model-free forward-drop screen.
"""
from math import expm1, log1p

# (junction C, pulsed VF at 3 A, differential series R, ideality, Cjo)
# Cjo endpoints explore lead and junction parasitics. These are not limits.
FITS={
    "nominal":(25.,.51,.030,1.15,.3e-9),
    "hot":(125.,.45,.015,1.15,5e-9),
    # Deliberately high drift relative to the two typical points.
    # Cold to -40 at 2 mV/K and 100 mV of lot / aging growth.
    "cold":(-40.,.51+.130+.100,.015,1.10,5e-9),
    "low":(125.,.45-.10,.015,1.20,.3e-9),
    "reject":(-40.,.85,.015,1.10,5e-9),
}
def fit(name):
    temp,v3,rs,n,cj=FITS[name]
    slope=n*8.617333262e-5*(273.15+temp)
    isat=3/expm1((v3-3*rs)/slope)
    return (slope,isat,rs,cj)

def vf(name,i):
    k,isat,r,_=fit(name)
    return k*log1p(i/isat)+r*i

def model(name):
    k,isat,r,cj=fit(name)
    # Correct emission coefficient to ngspice's nominal 27 C. Do not move
    # every unrelated junction or an unrelated timer to the diode temperature.
    t=k/(8.617333262e-5*300.15)
    return f".model d_input D(Is={isat:.12g} N={t:.12g} Rs={r:g} Cjo={cj:.8g} Tnom=27)"

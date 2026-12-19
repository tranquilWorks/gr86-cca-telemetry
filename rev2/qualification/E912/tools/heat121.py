"""Electrothermal sensitivity at U121. Load includes all local shunts and margin."""
from results import fitted,require
parts,_=fitted()
def numeric(ref,suffix):
    tag=parts[ref]["Value"].split()[0]
    require(tag.endswith(suffix),ref)
    return float(tag[:-len(suffix)])
ron=1000*numeric('R121','k')
inductance=1e-6*numeric('L121','u')
def temp_loss(vin,amps,ref):
    # Upper ripple at full local VIN for the entire on-time. Bound the
    # switching component at the complete 1 MHz frequency ceiling. Comparison
    # to measured losses remains mandatory, particularly in pulse limiting.
    pp=.65 if ref else max(.65,(vin-4.9)*ron*1.0092*1.15/(2.5e9*vin*inductance*.8))
    overhead=.20 if ref else max(.30, .20*34800/ron, .5*vin*amps*50e-9*1e6+vin*.00088+2.2e-9*1.4*25*1e6)
    return (amps**2+pp**2/12)*(.6+.6*(5+.6*amps)/(vin-.6*amps))+overhead,pp,overhead

def max_allowed(vin,theta,amb):
    lower,upper=0.,1.
    for _ in range(48):
        mid=(upper+lower)/2.
        loss,_,_=temp_loss(vin,mid,False)
        if amb+loss*theta<=125 and (mid*5.1+loss+.1)/vin+.010<=.80:
            lower=mid
        else:upper=mid
    return min(lower,.930)

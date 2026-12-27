"""TLV767 reverse-voltage challenge. V, A, us, uF. No internal diode credit."""
from itertools import product
import csv
import sys

def trial(dt,leak,threshold,cin):
    # Collapse PRE_BUS straight to 0. C1401 starts at the low local voltage.
    # Leakage is a stress bound held until the remaining voltage is below 0.1 V.
    h,s=6.5,5.05
    head=2.
    peak=0.
    for _ in range(int(30000/dt)):
        reg=max(0.,min(1.,(min(5.05,h-.12)-s)/.25))
        sh=max(0.,s-h-threshold)/1.
        h=max(0.,h+dt*(sh-reg-leak*min(1.,h/.1)-.0001)/cin)
        s=max(0.,s+dt*(reg-s/228.-sh)/42.)
        head=min(head,h-s)
        peak=max(peak,sh)
    return dict(dt_us=dt,leak_mA=1000*leak,diode_V=threshold if threshold<1 else 'absent',
                Cin_uF=cin,min_in_out=round(head,6),peak_bypass_mA=round(peak*1000,4))

if __name__=='__main__':
    cases=product((.5,.125),(.0005,.002,.010,.020),(.26,.29,10.),(6.8,13.6))
    a=[trial(*args) for args in cases]
    w=csv.DictWriter(sys.stdout,list(a[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(a)

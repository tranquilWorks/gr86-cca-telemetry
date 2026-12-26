"""Lower X draw can delay the detector. Keep matched burden comparisons."""
from dataclasses import dataclass,replace
from pathlib import Path
import sys
import veto

@dataclass(frozen=True)
class Balance(veto.Alternative):
    debit_uA:float=0.
    def node(self):
        n=super().node()
        n['added_uA']=self.debit_uA
        n['monitor_cap_uF']=.31355
        if self.diff_mV<0.:n.update(rat=0.,bias=99.)
        return n

stage=veto.stage

def jobs():
    p=Balance(label='x_only',model='E4080',ref=72,sign=-1,sel=3,tracking=1,
            offDelay=50.,restart=500.,age=14000.,maxdrop=1.,capacitor_nF=.050,scale=1.,
            ct='residual',xload=0.,load_uA=0.,valid_us=30.,pickup=0.,bleed_V=.25,
            od=.10,adverseDelay=70.,diff_mV=100.)
    for dx in (0.,-350.):
        a=replace(p,debit_uA=dx)
        # Retain 150 uA on Y even when no detector intervenes.
        yield replace(a,label='x_only',diff_mV=-1.)
        yield replace(a,label='far100',divider='far')
        yield replace(a,label='near100')
        yield replace(a,label='near50us',cop_delay=50.)
        # Change to 120 ohms as a separate check.
        yield replace(a,label='low120',diff_mV=-1.,model='E4080_120')
        yield replace(a,label='nom120',diff_mV=-1.,model='E4080_120',od=.05,ct='early_wet')

def worker(task):
    h,k,n=task
    for i,p in enumerate(jobs()):
        if i%n==k:stage(h/str(k),i,p)
if __name__=='__main__':
    worker((Path(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3])))


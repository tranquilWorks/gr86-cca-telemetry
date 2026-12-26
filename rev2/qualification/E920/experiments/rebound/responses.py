"""Routed small-signal stability at C162 corners on selected 256 witnesses."""
from itertools import product
from pathlib import Path
import shutil,sys
from tempfile import TemporaryDirectory
from retention import check,ROOT
sys.path.insert(0,str(ROOT/'buck'))
import gps_loop
import installed
import input_network as circuit
import loop


def cases():
    refs=tuple(gps_loop.probes('80'))
    check(len(refs)==4,'loop drivers')
    for (metric,index),esr,cap,g in product(
            refs,(.001,.02,.025,.03,.04,.05,.08,.12,.2),(210.56,376.,564.),(-.15,0.,.15)):
        yield metric,index,esr,cap,g


def records():
    with TemporaryDirectory() as tmp:
        path=Path(tmp)
        for k in ('native','terminals','returns'):
            shutil.copyfile(ROOT/'buck'/('pwm80-'+k+'-HOLD.csv'),path/('pwm-'+k+'-HOLD.csv'))
        p=circuit.Ports(path,'hot')
        old=loop.plant
        try:
            loop.plant=p.plant
            for metric,index,esr,cap,g in cases():
                tag,ff,bank,leg,_,fs,tau,gain,delay=circuit.grid()[index]
                b=list(bank)
                check(tag=='connected' and len(b)==24,'independent bank')
                # Force small local ceramics, heavy GPS input, and assign the
                # full polymer series resistance in addition to copper.
                b[3:6]=[6.65,cap,7.777]
                b[14]=7.7
                b[21]=esr
                b.extend([7.7,3.,.002])
                p.extra_gps=7.7,.002,2.
                args=(ff,tuple(b),leg,g,fs,tau,gain,delay)
                r=loop.measure(*args)
                r['RHP_at_plus6dB']=loop.contour(p.plant(*args),fs,scale=10**.3)[1]
                yield dict(source=metric,index=index,esr_mOhm=esr*1000,bulk_control_uF=cap,
                           incremental_S=g,fs_control_Hz=fs,gain_control=gain,within=installed.passes(r),**r)
        finally:
            loop.plant=old

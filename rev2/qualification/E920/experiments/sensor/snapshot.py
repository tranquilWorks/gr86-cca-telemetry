"""Lossless snapshots of runs on our own load. No third-party model included."""
import csv
from io import StringIO
import json
import lzma
from pathlib import Path
import sys

import numpy as np
from drive import HERE,E,LIB,Setup,asdict,deck,digest,validate

COLUMNS=('time_s','vin_V','enable_V','out_V','input_A','coil_A','l1_V','l2_V','clock_V')
NAMES=('time','v(fb)','v(l1)','v(l2)','i(lcoil)','v(out)','v(pin)','v(ven)',
       'i(vmon)','i(vsource)','v(xreg.clk)','v(xreg.fault)','v(xreg.ilimit)',
       'v(xreg.pg_n)','v(xreg.x_u5.clim_ramp)')
FULL=NAMES[:-1]+('v(xreg.vca)','v(xreg.vva)','v(xreg.x_u4.n134364)',NAMES[-1])
INDICES=(0,6,7,5,8,4,2,3,10)
BLOCK=70000


def binary(folder):
    path=folder/'sample.raw'
    with path.open('rb') as stream:
        lines=[]
        while (line:=stream.readline())!=b'Binary:\n':
            assert line and len(lines)<80
            lines.append(line.decode().strip())
        start=stream.tell()
    nr,=[int(s.split()[-1])for s in lines if s.startswith('No. Points:')]
    fields=tuple(row.split()[1] for row in lines[lines.index('Variables:')+1:])
    assert fields in (NAMES,FULL) and 'Flags: real' in lines and 'Plotname: Transient Analysis' in lines
    assert nr>100 and path.stat().st_size==start+len(fields)*nr*8
    return np.memmap(path,dtype='<f8',mode='r',offset=start,shape=(nr,len(fields)))


def data(folder,p):
    assert (folder/'input.cir').read_text()==deck(p)
    assert digest((folder/'vendor.lib').read_bytes())==LIB
    log=(folder/'g.log').read_text().lower()
    for token in ('error','warning','aborted','too small','nan reached','failed'):
        if token in log:
            raise ValueError((folder,token,log[-260:]))
    assert 'compatibility modes selected: ps a' in log and 'ngspice-39 done' in log
    assert (f'override trtol to {p.xtrtol} ' in log or p.xtrtol==1)
    z=binary(folder)
    assert z.shape[1]==len(FULL if p.inspect else NAMES)
    assert 0.<=z[0,0]<1.e-9 if p.uic else abs(z[0,0])<1.e-17
    assert abs(z[-1,0]*1.e6-p.end-p.lead)<1.e-6
    for j in range(0,len(z),BLOCK):
        a=z[max(j-1,0):j+BLOCK]
        d=np.diff(a[:,0])
        h=p.history_step if p.lead else p.tmax
        assert d.min()>0. and d.max()<h*1.00001e-9 and np.isfinite(a).all()
        if p.lead and np.any(a[:-1,0]>(p.lead+76.)*1.e-6):
            assert d[a[:-1,0]>(p.lead+76.)*1.e-6].max()<p.tmax*1.0001e-9
        if p.inlet=='fixed':
            assert np.max(np.abs(a[:,8]+a[:,9]))<1.e-7
    return z


def stream(name,z):
    for i,j in enumerate(range(0,len(z),BLOCK),1):
        body=StringIO()
        data=z[j:j+BLOCK,INDICES]
        np.savetxt(body,data,fmt='%.17g',delimiter=',',header=','.join(COLUMNS),comments='')
        payload=body.getvalue().encode()
        label=f'{name}-{i:03d}.csv.xz'
        yield label,payload


def save(run,name,target):
    assert target.is_dir() and not target.resolve().is_relative_to(E)
    p=Setup(**json.loads((run/'run.json').read_text()))
    z=data(run,p)
    print(name,len(z),digest(deck(p).encode()),flush=True)
    for label,payload in stream(name,z):
        out=target/label
        with out.open('xb') as file:
            file.write(lzma.compress(payload,preset=3))
        print(label,out.stat().st_size,digest(payload),flush=True)


if __name__=='__main__':
    assert __debug__ and len(sys.argv)==4
    validate()
    save(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3]))

"""Check a public RSE sibling as a static, matched 50-ohm comparison only.

No switch motion is present in these files. Neither state specifies the
duration, charge, capacitance or scattering of a switch during transfer.
Use an existing local copy of https://www.ti.com/lit/zip/SCDM218 verbatim.
"""
import argparse
import csv
from hashlib import sha256
import io
import os
from pathlib import Path
import sys
import zipfile

import numpy as np

HERE=Path(__file__).resolve().parent
REPORT=HERE/'clock-network-HOLD.csv'
SCDM218='e26e6a711210c4523049404d7869c23b513e5791e1637f0ea954b6f965524d13'
# Off to on and on to off are deliberately compared separately. Report
# the positive-channel paths with the opposite side terminated by the VNA.
TARGET=(20,100,250,480,900,1200,1500)
FIELDS=('select archive frequency_MHz nearest_MHz bins max_sigma nonpassive'
        ' through_dB leakage_dB reverse_dB largest_coupling_fF'
        ' phase_delay_ps closure_error status').split()


def calculate(state,raw):
    rows=raw.decode('ascii').splitlines()
    assert [s for s in rows if s.startswith('#')]==['# GHz S dB R 50']
    data=' '.join(r for s in rows if (r:=s.partition('!')[0].strip()) and r[0]!='#')
    x=np.fromstring(data,dtype=float,sep=' ').reshape(1601,73)
    f=x[:,0]*1000.
    assert np.isfinite(x).all() and np.isclose(f[0],.3) and f[-1]==1500.
    assert np.allclose(np.diff(f),(1500.-.3)/1600.)
    s=(10.**(x[:,1::2]/20)*np.exp(1j*np.radians(x[:,2::2]))).reshape(1601,6,6)
    # Rows of an N>2 Touchstone file are receiver-first. File indices
    # 1, 2, 5 correspond to package pins 8, 1, 3. Guard with the actual
    # through path, independently on the two polarities.
    assert state in ('H','L')
    on,off=(4,1) if state=='H' else (1,4)
    db=20*np.log10(abs(s))
    assert np.min(db[:100,0,on])>-.55 and np.max(db[:100,0,off])<-50.
    assert np.min(db[:100,2,on+1 if on==4 else 3])>-.55
    # With equal real normalizations every singular value must be <=1
    # for an exact passive network. Check the full matrix, not S21 alone.
    peak=np.linalg.svd(s,compute_uv=False)[:,0]
    n=int(np.count_nonzero(peak>1.))
    eye=np.eye(6)
    y=np.linalg.solve(eye+s,eye-s)/50.
    reconstructed=np.linalg.solve(eye+50.*y,eye-50.*y)
    err=float(np.max(abs(s-reconstructed)))
    assert err<1e-10
    delay=-np.unwrap(np.angle(s[:,0,on]))/(2*np.pi*f)*1e6
    for target in TARGET:
        k=int(np.argmin(abs(f-target)))
        # Purely an amplitude index in fF. Equate a displacement current
        # at incident wave amplitude driving a 50-ohm load to the largest
        # measured transfer magnitude. No circuit capacitance is inferred.
        ce=1e9*max(abs(s[k,0,off]),abs(s[k,off,0]))/(2*np.pi*f[k]*50.)
        assert abs(f[k]-target)<.469
        yield [state,SCDM218,target,'%.6f'%f[k],len(s),'%.6f'%peak.max(),n,
               *['%.6f'%db[k,i,j] for i,j in ((0,on),(0,off),(off,0))],
               '%.4f'%ce,'%.4f'%delay[k],'<1e-10','SIBLING / HOLD']


def report(path):
    binary=path.read_bytes()
    if sha256(binary).hexdigest()!=SCDM218:
        raise ValueError('Use TI SCDM218 archive without modifications')
    dst=io.StringIO()
    out=csv.writer(dst,lineterminator='\n')
    out.writerow(FIELDS)
    with zipfile.ZipFile(io.BytesIO(binary)) as z:
        for state in 'HL':
            raw=z.read('TS3USB221A_s6p_release_v1/221a_s'+state.lower()+'.s6p')
            out.writerows(calculate(state,raw))
    return dst.getvalue().encode()


def review():
    text=REPORT.read_text()
    data=list(csv.DictReader(io.StringIO(text)))
    assert len(data)==14 and list(data[0])==FIELDS
    for row,(state,mhz) in zip(data,[(s,f) for s in 'HL' for f in TARGET],strict=True):
        assert row['select']==state and row['archive']==SCDM218
        f=float(row['nearest_MHz'])
        assert int(row['frequency_MHz'])==mhz and abs(f-mhz)<.469
        assert row['bins']=='1601' and row['closure_error']=='<1e-10'
        n,s=(249,1.046779) if state=='H' else (1108,1.150171)
        assert int(row['nonpassive'])==n and float(row['max_sigma'])==s
        transfer=max(float(row[k]) for k in ('leakage_dB','reverse_dB'))
        coupling=1e9*10.**(transfer/20)/(2*np.pi*f*50.)
        assert abs(coupling-float(row['largest_coupling_fF']))<.0002
        assert 800.<float(row['phase_delay_ps'])<1100.
        assert transfer<float(row['through_dB'])<0.
        assert row['status']=='SIBLING / HOLD'
    return len(data)


if __name__=='__main__':
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('--zip',type=Path,default=os.environ.get('TS3USB221A_MODEL'))
    arg.add_argument('--emit',action='store_true')
    cfg=arg.parse_args()
    assert __debug__
    if cfg.emit:
        if not cfg.zip:
            arg.error('--emit requires --zip')
        sys.stdout.buffer.write(report(cfg.zip))
    else:
        if cfg.zip:
            assert report(cfg.zip)==REPORT.read_bytes()
        print('SCDM218','full sibling network' if cfg.zip else 'stored summary only',
              review(),'comparisons, no transition credit, HOLD')

"""Conditional damping sensitivity. Switch, sleeve and bulk charge remain independent."""
import window as w
from window import h,tr
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import subprocess,csv

CAPS=(8.16,12.62458478208,34.788)
DAMP=(0.,25.,50.,100.,150.,220.,330.)
LOOPS=(110.,170.,200.)


def adjust(src,n):
    # ESR in the shunt capacitor path only. No artificial gain in steady
    # switch loss or the actual J801 load. A matched pair gets twice the
    # specified aggregate series resistance per leg.
    anchor=('r[j]=es*((j==0 || j>=5)?1.2:1.);' if n==8 else 'r[j]=Rgroup[j];')
    test='(j==4)' if n==8 else '(j==4||j==16)'
    h.check(src.count(anchor)==1,'ceramic ESR injection')
    return src.replace(anchor,anchor+"""
            if("""+test+""")r[j]+=stod(name.substr(name.find('#')+1))*"""
                       +('.001' if n==8 else '.002')+';')


def scenarios(data,n):
    import mixed
    from opening import selected
    b=mixed.make(data,'minimum',temp=-55) if n==17 else None
    sd=CAPS
    for cap,loop in product(sd,LOOPS):
        for add in DAMP:
            yield b,loop,cap,add,0.
        for bulk in (10.,15.6):
            yield b,loop,cap,0.,bulk


def command(data,n,j,b,loop,cap,add,bulk):
    from opening import selected
    kw=dict(selected())['V11960']|dict(v=4.70,step=.005)
    wire=w.residual(n,b,kw)
    options=dict(case='C801' if bulk else 'damped',name='minimum',amp=1.01,
                  ohm=.001*(loop-wire),switch=cap,current=.18367*1.01)
    cmd,meta=tr.command(n,data,'V11960',kw,b,options,f'{n}d{j:04d}#{add}')
    a=cmd.split()
    was=float(a[31])
    if bulk:
        a[31]=str(bulk)
        meta['remote_uF']+=bulk-was
    cmd=' '.join(a)
    meta.update(source_V=kw['v'],dt_us=kw['step'],loop_mOhm=loop,wire_mOhm=wire,
                effective_C801_uF=bulk or was,damping_mOhm=add,
                stimulus=sha256(cmd.encode()).hexdigest())
    return cmd,meta


def output(n,data):
    import mixed
    with TemporaryDirectory() as folder:
        exe=mixed.m.s.build(folder,adjust(tr.code(n),n))
        for j,settings in enumerate(scenarios(data,n)):
            cmd,meta=command(data,n,j,*settings)
            (Path(folder)/'input').write_text(cmd+'\n')
            subprocess.run([exe,'input','result'],cwd=folder,check=True,timeout=90)
            with (Path(folder)/'result').open() as f:
                row,=csv.DictReader(f,fieldnames=tr.FIELDS)
            h.check(row['id']==cmd.split()[0] and row['samples']=='27','damping point')
            out={k:float(v)for k,v in row.items()if k!='id'}
            peak=max(-out['trough_mA'],out['peak_feed_mA'])
            add=meta['damping_mOhm']
            yield dict(id=row['id'],**meta,**out,margin244_mA=244.-peak,
                  margin50_mV=50.-out['max_abs_mV'],previous_guard_mV=50.-peak*.2065,
                  ESR248_mV=.248*add,ESRsign_mV=peak*.001*add,
                  charge_tau_us=add*.001*meta['socket_uF'])


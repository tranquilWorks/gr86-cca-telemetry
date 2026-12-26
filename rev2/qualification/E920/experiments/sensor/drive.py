"""Generate independent TPS63070 tests. Vendor bytes stay outside the repository."""
from dataclasses import dataclass,asdict,replace
from hashlib import sha256
from itertools import product
from pathlib import Path
import csv
import json
import math
import os
import re
import sys
import tempfile
import zipfile
from xml.etree import ElementTree
import numpy as np

HERE=Path(__file__).resolve().parent
E=HERE.parents[1]
LIB='251545a36d3a9d9295eb00a061f622ef492035feacaaef2a61bf33f606caddb8'
ZIP='235d1a8efd991f8340dafd2e5b7f2d72280a1e1ab129fcc26b6cabf6a0e1cb5f'
NG='9a3a7c79eb4b839f2ca69aa5c1d2c7499b584dc671c69213eb15203aab979bc8'
CM='ba5df23e1b01dbc3a90c583d9cc90d040cf208fdae963710939502c0bbdf440a'
MATRIX=E/'buck/sensor-line-matrix-HOLD.csv'
PINS=('U1401.12','C1408.1','C1402.1')


def digest(b):
    return sha256(b).hexdigest()


def validate():
    assert __debug__
    pins={n.get('ref')+'.'+n.get('pin'):net.get('name')
          for net in ElementTree.parse(E/'checks/native.xml').find('nets') for n in net}
    expect=['GND','unconnected-(U1401-PG-Pad2)','EXC_VAUX','GND','EXC_FB',
            'unconnected-(U1401-FB2-Pad6)','SENSOR_REG','SENSOR_REG','EXC_L2',
            'GND','EXC_L1','+5V','+5V','SENSOR_ENABLE','GND']
    assert all(pins['U1401.'+str(i)]==k for i,k in enumerate(expect,1))
    parts=json.loads((E/'parts.json').read_bytes())
    assert parts['U1401']['MPN']=='TPS63070RNMR'
    assert parts['L1401']['MPN']=='XFL4020-152MEC'
    assert parts['R1404']['MPN']=='RT0603WRB0714R3L'
    wires={'R1401':('4.99k','SENSOR_REG','EXC_DIV_TOP'),
           'R1402':('360R','EXC_DIV_TOP','EXC_FB'),
           'R1403':('1k','EXC_FB','EXC_DIV_BOT'),
           'R1404':('14.3R','EXC_DIV_BOT','GND'),
           'R1405':('180k','SENSOR_GOOD','SENSOR_ENABLE'),
           'R1406':('90.9k','SENSOR_ENABLE','GND'),
           'R204':('12k','+3V3','SENSOR_GOOD'),
           'C1409':('220n','SENSOR_REG','EXC_FB'),
           'C1412':('33p','SENSOR_ENABLE','GND'),
           'C1403':('100n','EXC_VAUX','GND')}
    for ref,top,value,a,b in (
            ('501','27.4k','10k','SENSOR_REG','OIL_UVLO'),
            ('503','36.5k','10k','SENSOR_REG','OIL_OVP'),
            ('531','27.4k','22.6k','SENSOR_REG','OIL_ON')):
        wires['R'+ref]=(top,a,b)
        wires['R'+str(int(ref)+1)]=(value,b,'OIL_EFUSE_RTN')
    wires['R1409']=('20R','SENSOR_REG','/Sensor_Supply/Sensor_Recovery/SENSOR_BLEED')
    for ref,value in zip(('C1402','C1408','C1404','C1405','C1406','C1407','C502'),
                         ('10u','10u','47u','47u','2.2u','4.7u','470n'),strict=True):
        wires[ref]=(value,'+5V' if ref in ('C1402','C1408') else 'SENSOR_REG','GND')
    for ref,(value,a,b) in wires.items():
        assert parts[ref]['Value'].split()[0]==value
        assert (pins[ref+'.1'],pins[ref+'.2'])==(a,b),ref
    assert digest(MATRIX.read_bytes())=='f7cccc8d6ec409764ec3c5638bb2ef2b383973438e0564a6f8383d56b15fe02e'


@dataclass(frozen=True)
class Setup:
    vin:float=5.
    L:float=1.50
    dcr:float=.03
    fb:float=220.
    top:float=5350.
    bottom:float=1014.3
    bulk:float=94.
    ceramic:float=7.37
    ESR:float=.035
    inlet:str='fixed'
    scale:float=1.
    far:float=3.5
    near:float=4.7
    die:float=0.
    start:float=0.
    initial_fb:float=0.
    launch:str='normal'
    tmax:float=12.
    xtrtol:int=7
    method:str='gear'
    tol:float=.001
    end:float=90.
    forced:bool=False
    lead:float=0.
    ramp:float=0.
    dump:float=0.
    uic:bool=False
    history_step:float=200.
    itl:int=128
    extra:float=0.
    order:int=2
    state:float|None=None
    inspect:bool=False
    cen:float=33.


def inputs(p):
    if p.inlet=='fixed':
        return ['Vtap supply pin 0']
    assert p.inlet in ('cold','hot','fine')
    with MATRIX.open() as f:
        q={(r['from_pin'],r['to_pin']):r for r in csv.DictReader(f) if r['case']==p.inlet}
    assert len(q)==9
    def array(name,scale,offset):
        a=np.array([[float(q[i,j][name]) for j in PINS] for i in PINS])
        b=.5*(a+a.T)*scale+offset
        assert np.linalg.eigvalsh(b).min()>0.
        return b
    # Same network convention as buck/sensor_line.py. A controlled
    # voltage source for each mutual R term. Every current is sensed in
    # its own branch. Native image L is not an installed loop measurement.
    R=array('mOhm',.001,.005)
    L=array('image_nH',p.scale,.5)
    ports=['pin','ncap','fcap']
    lines=[]
    for k,name in enumerate(ports):
        lines.append(f'Vtap{k} supply star{k} 0')
        n=f'star{k}'
        for j in range(3):
            w=f'leg{k}_{j}'
            lines.append(f'H{k}_{j} {n} {w} Vtap{j} {R[k,j]:.12g}')
            n=w
        lines.append(f'Lbranch{k} {n} {name} {L[k,k]:.12g}n')
        for j in range(k):
            mutual=L[k,j]/math.sqrt(L[k,k]*L[j,j])
            assert 0.<mutual<1.
            lines.append(f'K{k}_{j} Lbranch{k} Lbranch{j} {mutual:.14g}')
    for site,c in (('ncap',p.near),('fcap',p.far)):
        lines.extend([f'R{site} {site} {site}1 .012',f'L{site} {site}1 {site}2 .8n',
                      f'C{site} {site}2 0 {c}u'])
    if p.die:
        lines.append(f'Cterminal pin 0 {p.die}p')
    return lines


def deck(p):
    assert p.method in ('gear','trap') and p.launch in ('normal','light','fault','silent','dividers')
    # Drive the release at the upper end of R204, rather than leave a
    # logic input floating. Keep R1405, R1406, C1412 in the analog path.
    lines=['GR86 E9.20 U1401 pin-level check',
           '.include vendor.lib',f'Vsource supply 0 {p.vin}',*inputs(p),
           'Vmon pin vin 0','Venable high 0 pwl(0 0 5u 0 5.1u 3.3)',
           'R204 high good 12000','R1405 good ven 180k','R1406 ven 0 90.9k',
           f'C1412 ven 0 {p.cen:g}p',
           'Xreg ven fb fb2 0 l1 l2 pg 0 0 aux vin vin out out 0 TPS63070_TRANS',
           'C1403 aux 0 100n',f'Lcoil l1 lw {p.L}u',f'Rcoil lw l2 {p.dcr}',
           f'Rtop out fb {p.top}',f'Rbot fb 0 {p.bottom}',f'C1409 out fb {p.fb}n',
           f'Rpoly out poly {p.ESR}',f'Cpoly poly 0 {p.bulk}u',
           'Rmlcc out chip .02',f'Cmlcc chip 0 {p.ceramic}u']
    if p.state is not None:
        # Diagnostic initial condition on the internal integrator. This is
        # a counterfactual, not a modification of the TI library or a pad.
        lines.append(f'.ic v(xreg.x_u4.n134364)={p.state}')
    if p.start or p.initial_fb:
        lines.append(f'.ic v(out)={p.start} v(poly)={p.start} v(chip)={p.start} v(fb)={p.initial_fb}')
    # Start without a fictitious negative bias. Apply up to 2.07 mA
    # as output builds. Ramp aggregate standing load from 3.90 to 3.95 V.
    # The 85 mA sink here deliberately excludes divider current.
    sink='0'
    if p.launch=='fault':
        sink='.085*min(1,max(0,v(out)/.05))'
    elif p.launch in ('light','normal'):
        sink='.00207*min(1,max(0,v(out)/.05))'
        if p.launch=='normal':
            sink+='+.08293*min(1,max(0,(v(out)-3.90)/.05))'
    elif p.launch=='dividers':
        # Assume the U501 monitor return is at 0 V below enable. Add a pessimistic external load
        # only after the first 0.10 V. The oil eFuse has not qualified yet.
        lines.extend(['Ron out 0 50000','Ruv out 0 37400','Rov out 0 46500'])
        sink='.0017*min(1,max(0,(v(out)-.1)/.1))+.0829*min(1,max(0,(v(out)-3.90)/.05))'
    if p.extra:
        lines.append(f'Rextra out 0 {p.extra}')
    lines.extend([f'Bdemand out 0 i={sink}',
           f'.options method={p.method} maxord={p.order} itl4={p.itl} reltol={p.tol} vntol=1e-6 abstol=1e-10',
           '.control','set noaskquit',f'set xtrtol={p.xtrtol}',
           'save v(l1) v(l2) v(out) v(fb) v(xreg.clk) v(xreg.fault) v(xreg.pg_n) v(ven)',
           '+ i(Vsource) i(Vmon) i(Lcoil) v(pin) v(xreg.ilimit) v(xreg.x_u5.clim_ramp)',
           f'tran 10n {p.end}u 0 {p.tmax}n','set filetype=binary','write sample.raw',
           'quit','.endc','.end'])
    if p.inspect:
        slot=next(k for k,s in enumerate(lines) if s.startswith('tran '))
        lines.insert(slot,'+ v(xreg.x_u4.n134364) v(xreg.vva) v(xreg.vca)')
    if p.dump:
        # Independent low-frequency drain load. The two measured gate
        # thresholds remain separate. Start turning off at the leading
        # release, completely off 0.4 us later, ahead of the EN threshold.
        d=p.lead+5.
        lines[1:1]=[f'Vdump sink 0 PWL(0 1 {d}u 1 {d+.4}u 0)',
                    f'Bdump out 0 I=V(sink)*V(out)/{p.dump}']
    if p.lead:
        # A high slew rate in the last 12 us needs much closer spacing
        # than the disabled interval. Force solver stops on a separate
        # timing source driving no element. Save every accepted point.
        assert 0<=p.ramp<p.lead
        for k,line in enumerate(lines):
            if p.ramp and line.startswith('Vsource '):
                lines[k]=f'Vsource supply 0 pwl(0 0 {p.ramp}u {p.vin})'
            if line.startswith('Venable '):
                lines[k]=f'Venable high 0 pwl(0 0 {p.lead+5.}u 0 {p.lead+5.1}u 3.3)'
            if line.startswith('tran '):
                lines[k]=f'tran 10n {p.end+p.lead}u 0 {p.history_step}n'
        # A sparse voltage pulse train behaves as a physical time marker
        # for the last start only. No device is connected to its output.
        b=p.tmax
        lines[1:1]=[f'Vtick dummy 0 pulse(0 1 {p.lead+75.}u {b}n {b}n {b}n {4*b}n)']
    if p.uic:
        k=next(k for k,s in enumerate(lines) if s.startswith('tran '))
        lines[k]+=' uic'
    if p.forced:
        # Experimental PS/SYNC high. Hold all other circuit elements fixed.
        i=next(k for k,s in enumerate(lines) if s.startswith('Xreg '))
        lines[i]=lines[i].replace('pg 0 0 aux','pg 0 vin aux')
    return '\n'.join(lines)+'\n'


def prepare(folder,p,archive):
    assert not folder.resolve().is_relative_to(E)
    folder.mkdir()
    assert digest(archive.read_bytes())==ZIP
    with zipfile.ZipFile(archive) as z:
        lib=z.read('SLVMBP8/TPS63070_PSPICE_TRANS/TPS63070_TRANS.LIB')
    assert digest(lib)==LIB
    (folder/'vendor.lib').write_bytes(lib)
    spice=Path(os.environ['NGSPICE']).resolve()
    mod=Path(os.environ.get('NG_XTRADEV',spice.parents[1]/'lib/x86_64-linux-gnu/ngspice/xtradev.cm')).resolve()
    assert digest(spice.read_bytes())==NG and digest(mod.read_bytes())==CM
    (folder/'spinit').write_text(f'codemodel {mod}\nset ngbehavior=psa\n')
    (folder/'input.cir').write_text(deck(p))
    (folder/'run.json').write_text(json.dumps(asdict(p),sort_keys=True)+'\n')
    return spice

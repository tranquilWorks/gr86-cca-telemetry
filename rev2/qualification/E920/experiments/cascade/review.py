#!/usr/bin/env python3
"""Study only. Nonmutating by default. No fetch, no KiCad or target access."""
import argparse
import csv
import hashlib
import importlib.util
import io
import math
from pathlib import Path
import sys
sys.dont_write_bytecode=True
import channels
import energy
import intake
import logic
import reduced
import switch
import slew

HERE=Path(__file__).resolve().parent
FILES={
'cad/GR86_Rev1.kicad_pcb':'6336da91507fb06dad61b83387dd0f436b414441b2adaa2e6e4bb6bb765d7328',
'checks/native.xml':'e157e8c3c099a1b55ac147596af99218538d85633315900344127d980c3acb29',
'checks/placement-index-HOLD.csv':'7222ff03898b27491a4a9ee5e96b9746b6eb645e7e8756f2c8b237611ff2a0d0',
'parts.json':'ffa4449ad10b867866bce62a91e21b4ec12fcc7a5128c198ddee804553290c9f',
'thermal/additional-HOLD.csv':'ac52f5201f9232416ef800bb7cbac6394f8a3739ae59400250e47ec12567a035',
'thermal/supply-HOLD.csv':'a34fe49a6a3e73522dadd58069cf51db7cfaa00f506e66adf2d1c35bce767591',
'thermal/startup-HOLD.csv':'d62dc7bd8cf7b3038464a38152f9a033163dfc3d868eb291f1f16a227eb06bf1',
'buck/watch-oil-foil-HOLD.csv':'d4bdc5e59d3a3d649d1304a1218bbc48c989193058f5ecbdd5721b5ee3777285',
'buck/sensor-term-steps-HOLD.csv':'cea5f9babf4adc16b68c76bc066493ef0292b78ded403f3f9e651aff6d300aa3',
'buck/load-HOLD.csv':'b775aac277b2a186f4a89a5ac29477227a1ab165489b35f75ad814c00dd011d3',
'buck/sensor-oil-charge-HOLD.csv':'0d839843e946886b7939dbf1c3e3b91c640476dd5ea00d10ba7d0b757eb2e3ac',
'buck/watch-protected-HOLD.csv':'8c878cdb6764c1b69a01e837dbccbd189563f32d8549ed9c459c0b150ce812cd',
'buck/watch-ingress-HOLD.csv':'c48adce45b1246789a36042775cf794f907351478b9ad1e94e259e7c0e0387c7',
'buck/watch-bodies-HOLD.csv':'e29bbd890beb758b87e120038b9775de13d3e3d1cc4f2a35d3ebdc34089432c6',
'interlock/logic-demand-HOLD.csv':'88cdcb802e110a57889bd078a0af9445053bad9c62ab9b8a25439381eed62924',
'experiments/direct/layout.py':'3ded27b10d4e38efca4ab0d11918d6cd085b3cafe5cc722d31e9eb9f75a682da',
'factory/intake-20261226-HOLD.csv':'75630f3c35b4383080344e6b31f7b92557b75af640ee9b144aa0dd8e2ffc5106',
'factory/lots-HOLD.csv':'9518f1ba602247164077827547cc4d867210f5b0ef70714af4ce31aa73b87010',
'factory/public-20261226-HOLD.csv':'bcc7095f35c10f040209c43af2fab69f147742a5a2b9ce190337af3b069b9eec',
}
SNAPSHOT='31165d9ea20cdef4bce99e80ff39e65834afbb3b5061b8bf23fbaf0c0a1b7a91'


def inputs(root):
    for n,expected in FILES.items():
        p=root/n
        if not p.is_file() or p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest()!=expected:
            raise ValueError('Wrong 256 input '+n)
    if hashlib.sha256((HERE/'public-HOLD.csv').read_bytes()).hexdigest()!=SNAPSHOT:
        raise ValueError('Study public snapshot')
    spec=importlib.util.spec_from_file_location('direct_256',root/'experiments/direct/layout.py')
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def make(root,full):
    layout=inputs(root)
    def table(key):
        with (root/(key+'-HOLD.csv')).open(encoding='utf-8',newline='') as f:
            return list(csv.DictReader(f))
    st=table('buck/sensor-term-steps')
    launches=list(channels.launch())
    stages=energy.trajectories(launches[0]['mid_peak_mA']*.001,launches)
    lim=list(switch.sweep(stages,full))
    seq=list(logic.sequencing(full))
    paths=('5168','5165','5168 less C1405')
    lines={key:list(intake.edges(root,key)) for key in paths}
    small=list(reduced.demand(full))
    supply=table('thermal/supply')
    base=table('thermal/additional')
    load=table('buck/load')
    geometry=(root/'cad/GR86_Rev1.kicad_pcb').read_text(encoding='utf-8')
    positions=table('checks/placement-index')
    panels=dict(netlist=layout.wiring(root),
        port=channels.charge(table('buck/sensor-oil-charge')),reference=channels.voltage(st),
        launch=launches,bank=channels.output_bank(),linear=channels.linear_start(),
        permission_en=energy.command(),R128=energy.r128(load),reverse=energy.reverse(stages),
        partial=energy.highline(),SET=channels.release(),shape=channels.command_ramp(),coupled=slew.coupled(full),support=channels.aux(),
        smallpickup=energy.coupling(table('buck/watch-bodies'),reduced.primary(),reduced.scan),
        smallthermal=energy.heat(reduced.primary()[3][1],'5165'),
        legacy=channels.monitor(),depower=channels.depower(),permission=seq,
        discharge=logic.return_gate(seq),logic=logic.budget(table('interlock/logic-demand')),
        converter=lim,overload=switch.adverse(full),precharge=energy.precharge(launches),
        thermal=energy.heat(stages[3][1]),feed=energy.line(base,supply,load,full),
        coincidence=energy.coincidence(stages,lim),surge=energy.surge(table('buck/watch-protected')),
        inrush=energy.input_bank(table('thermal/startup')),
        pickup=energy.coupling(table('buck/watch-bodies'),stages),
        withdrawal=energy.falling(table('buck/watch-ingress'),stages),
        interruption=[d for X,t in [(False,stages),(True,reduced.primary())] for d in energy.interruption(table('buck/watch-ingress'),t,X)],
        intake=[d for key in paths for d in lines[key]],
        cost=[d for key in paths for d in intake.totals(lines[key],key)],
        fit=[d for key in paths for d in intake.fit(layout,geometry,positions,key)],
        smallsize=reduced.size(),smallstart=reduced.ramp(),smallload=small,
        smalllimit=reduced.peak(),smallcharge=reduced.charge(),
        smallinlet=energy.coincidence(reduced.primary(),small),
        smalloff=energy.falling(table('buck/watch-ingress'),reduced.primary()))
    return {name:list(rows) for name,rows in panels.items()}


def val(x):
    if isinstance(x,float):
        assert math.isfinite(x)
        return '0' if abs(x)<1.e-12 else format(x,'.11g')
    return str(x)


def render(rows):
    out=io.StringIO(newline='')
    assert rows
    fields=list(rows[0])
    w=csv.writer(out,lineterminator='\n')
    w.writerow(fields)
    for row in rows:
        assert list(row)==fields
        w.writerow([val(x) for x in row.values()])
    return out.getvalue().encode('utf-8')


DYNAMIC={
    'response.py':'4517e9efb6b29ff49f09a7490b1b706e17e5560afc4bafc1f139f9393108486b',
    'response.cpp':'99e298255a4c8362efaff5c9b8c03c35281389dccad5c7b54c9027090e38f650',
    'response-HOLD.csv':'6f3ec90ec280988b99b20ad42faceba399a0e0a98f5dcc91c6a774416d455252',
    'refinement-HOLD.csv':'b92b732882a27aa7d4592f3d89ea082d594729dc43507125f1d571afc1e61608',
}


def check(p):
    assert len(p)==42 and sum(map(len,p.values()))==4604
    assert len(p['converter'])==150 and len(p['feed'])==738
    assert len(p['smallload'])==135 and len(p['interruption'])==288
    def one(table,**wanted):
        row,=[q for q in p[table] if all(q[k]==v for k,v in wanted.items())]
        return row
    def between(x,a,b):
        assert a<x<b,(x,a,b)
    q=one('port',ohm=619,drift_ppm=4500)
    between(q['early_spare_uA'],14.44,14.46)
    between(q['absolute80_spare_mA'],1.19,1.21)
    assert one('port',ohm=130,drift_ppm=4500)['absolute80_spare_mA']<0.
    q=one('reference',path='dual 1511',age_ppm=4500,plane_mV=5)
    between(q['low_spare_mV'],17.49,17.51)
    between(q['high_spare_mV'],11.70,11.72)
    assert one('reference',path='dual 1511',age_ppm=10000,plane_mV=5)['high_spare_mV']<0
    between(p['launch'][0]['launch_ms'],9.88,9.90)
    assert p['launch'][2]['launch_ms']>16.
    q=one('smallsize',R_ISET=1150,part_pct=1.25,transfer_pct=15,option='2x10',regulator_mA=9.27)
    between(q['spare_mA'],.328,.330)
    between(q['fastest_from_prewarm_ms'],.402,.403)
    q=one('discharge',Rpull_k=169.,leak_uA=10.,initial_gate_V=.15)
    between(q['disable_spare_us'],.135,.145)
    assert q['dwell_spare_us']>120
    assert one('discharge',Rpull_k=169.,leak_uA=20.,initial_gate_V=.15)['dwell_spare_us']==''
    assert one('shape',form='5165',cset_nF=31.2,start_SET_V=0.,settle_mV=1.)['slope_spare_mV_us']<0
    between(one('shape',form='5165',cset_nF=425.,start_SET_V=0.,settle_mV=1.)['REF_spare_mA'],.006,.007)
    for idx,arm in enumerate(('5168','5165','5168 less C1405')):
        q=[d['outlet_spare_mV'] for d in p['coupled'] if d['arm']==arm and d['active'] and d['knee']==.3]
        expected=(-6.706,15.392,15.878)[idx]
        between(min(q),expected-.02,expected+.02)
        assert all(d['spare_mV']>0 for d in p['coupled'] if d['arm']==arm and not d['active'])
        assert all(q['pairs']==0 for q in p['fit'] if q['path']==arm and q['at_converter'].startswith('LM5168'))
        assert one('cost',path=arm,option='study',lots=1,basis='intake')['delta_per_PCB_USD']>16
    assert max(d['pairs'] for d in p['fit'] if d['at_converter'].startswith('LM5165'))==1467
    for table,cycle,win in [('converter',180.569,221.709),('smallload',122.318,156.942)]:
        rows=[q for q in p[table] if 8.8<=q['VIN']<=16 and q['circuit']=='primary' and
              q['load'] not in ('service low','precharge low')]
        assert all(not d['unregulated'] and d['minpp_mV']>20. and d['DEM']==0 for d in rows)
        between(max(d['primary_cycle_max_mA'] for d in rows),cycle-.01,cycle+.01)
        between(max(d['primary_micro_max_mA'] for d in rows),win-.01,win+.01)
    assert min(d['micro_spare_mA'] for d in p['overload'])<0
    assert min(d['worst_480_mA'] for d in p['smalllimit'])<0
    assert all(d['spare_V']>0 for d in p['surge'] if d['key']=='protected_peak')
    for chip,miss in (('5168',5),('5165',4)):
        y=[q for q in p['interruption'] if q['path']==chip and q['condition']=='100pct']
        assert len(y)==48 and sum(q['spare_for_SD_us']<0 for q in y)==miss
    c=one('feed',screen='credit',eff=.7,add_diode_V=.79,add_AC_mA=0,rho=0,
          F1_V=12.,drop_D101_V=.72,group='extra')
    between(c['RMS_spare_mA'],-.57,-.56)
    # Deep replay has its own generator. Bind the tested implementation and
    # results even on the Python-only path.
    for name,digest in DYNAMIC.items():
        path=HERE/name
        assert not path.is_symlink() and hashlib.sha256(path.read_bytes()).hexdigest()==digest,name


def main():
    if not __debug__:raise RuntimeError('assertions required')
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root',type=Path,default=HERE.parents[1])
    ap.add_argument('--write',action='store_true')
    ap.add_argument('--full',action='store_true')
    a=ap.parse_args()
    p=make(a.root,a.full)
    check(p)
    expected={HERE/(k+'-HOLD.csv'):render(rows) for k,rows in p.items()}
    assert not (set(HERE.glob('*-HOLD.csv'))-set(expected)-{HERE/'public-HOLD.csv', HERE/'response-HOLD.csv', HERE/'refinement-HOLD.csv'})
    for path,data in expected.items():
        if path.is_symlink():raise ValueError(path)
        if a.write:path.write_bytes(data)
        if path.read_bytes()!=data:raise ValueError('Study changed '+path.name)
    print(f'256 cascade HOLD. {len(p)} independent tables, {sum(map(len,p.values()))} rows. '
          f'{sum(x["tests"] for x in p["converter"]+p["smallload"])} switching trials. '
          'No physical or purchasing disposition.')


if __name__=='__main__':main()

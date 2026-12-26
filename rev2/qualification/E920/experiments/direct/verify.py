#!/usr/bin/env python3
"""E9.20 direct-input study. Reads the issued snapshot only, single process."""
import argparse
import csv
import hashlib
import io
import math
from pathlib import Path

import devices
import layout
import supply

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
}


def panels(root,full):
    for fname,expected in FILES.items():
        path=root/fname
        assert path.is_file() and not path.is_symlink(),path
        assert hashlib.sha256(path.read_bytes()).hexdigest()==expected,path
    def table(name):
        with (root/(name+'-HOLD.csv')).open(encoding='utf-8',newline='') as src:
            return list(csv.DictReader(src))
    foil=table('buck/watch-oil-foil')
    rows=devices.ports(foil,table('buck/sensor-term-steps'))
    windows=devices.windows(rows)
    raw=(root/'cad/GR86_Rev1.kicad_pcb').read_text(encoding='utf-8')
    result={
        'path':rows,
        'gain':devices.gain_bounds(windows),
        'linear':devices.alternatives(windows,table('buck/sensor-oil-charge')),
        'charge':devices.charge(),
        'slope':devices.ramp(),
        'switch':devices.switching(),
        'compact':devices.compact(),
        'packet':devices.ripple(),
        'uptake':devices.bcm(full),
        'alternative':devices.narrower(windows),
        'backfeed':devices.backfeed(),
        'bank':devices.installed_ripple(foil),
        'inlet':supply.line(table('thermal/additional'),table('thermal/supply'),table('buck/load'),full),
        'surge':supply.surge(table('buck/watch-protected')),
        'inrush':supply.additions(table('thermal/startup')),
        'coupling':supply.filter_rows(table('buck/watch-bodies')),
        'crank':supply.falling(table('buck/watch-ingress')),
        'heat':supply.heat(),
        'off':supply.shutdown(),
        'feed':devices.tracked_shutdown(),
        'enable':supply.sequencing(table('interlock/logic-demand')),
        'clock':supply.launch_overlap(),
        'pins':layout.wiring(root),
        'fit':layout.placement(raw,table('checks/placement-index'),full),
    }
    return {k:list(v) for k,v in result.items()}


def triangulate(d):
    # RK4 in rail and FB coordinates, independent of the closed form
    # which uses rail and capacitor voltage. Interrogate the predicted
    # extremum directly and ensure no lower sampled minimum.
    r,t,b,c,k=[d[s] for s in ('dump_ohm','top_R','bot_R','C_uF','feed_nF')]
    k/=1000
    def slopes(v,f):
        x=(.0001-v/r-f/b)/c
        return x,x+(v-f)/(t*k)-f/(b*k)
    v=d["V0"]
    f=v*b/(b+t)
    at=0
    floor=f
    for end in (d['at_us'],11000.):
        steps=max(1,math.ceil((end-at)/min(4.,.08*k*t*b/(b+t))))
        dt=(end-at)/steps
        for _ in range(steps):
            a,p=slopes(v,f)
            a1,p1=slopes(v+dt*a/2,f+dt*p/2)
            a2,p2=slopes(v+dt*a1/2,f+dt*p1/2)
            a3,p3=slopes(v+dt*a2,f+dt*p2)
            v+=dt*(a+2*(a1+a2)+a3)/6
            f+=dt*(p+2*(p1+p2)+p3)/6
            floor=min(floor,f)
        at=end
    assert max(abs(floor-d['min_FB']),abs(v-d['remaining_V']),
               abs(v-f-d['feed_remaining_V']))<1e-7,d


def checks(p,full):
    def get(which,**kw):
        rows=[r for r in p[which] if all(r[k]==v for k,v in kw.items())]
        assert len(rows)==1,(which,kw)
        return rows[0]
    worst=get('path',copper='thin',port='J704',U501_mOhm=250)
    assert 46.16<worst['DC_75_mV']<46.17
    for q in p['gain']:
        assert (q['max_top_R']>=q['at_10k_min_top_R'])==(q['spare_mV']>=0)
        if q['transfer'] in ('hot DC','256 dynamic cost'):assert q['spare_mV']<0
        if full:
            # Exhaust all independent endpoint signs at the analytic optimum.
            e=q['drift_ppm']*1e-6
            top=q['maximin_top_R']
            high={'PFM':1.246,'COT silent':1.241,'COT series':1.261}[q['mode']]
            states=[ref*(1+top*(1+i*e)/(1e4*(1+j*e)))+k*1e-9*q['bias_nA']*top*(1+i*e)
                    for ref in (1.205,high) for i in (-1,1) for j in (-1,1) for k in (-1,1)]
            assert abs(min(states)-q['min_outlet_V']-q['low_cost_mV']*.001)<1e-10
            assert abs(max(states)-q['max_outlet_V']+q['high_cost_mV']*.001)<1e-10
    if full:
        for d in p['feed']:triangulate(d)
    assert len(p['path'])==96 and len(p['gain'])==63 and len(p['feed'])==48
    assert get('feed',case='LM copy C1409',initial='pressure',C_uF=172.802,dump_ohm=22.5)['residual_guard_mV'] < -60
    assert get('feed',case='LM copy C1409',initial='regulated',C_uF=172.802,dump_ohm=22.5)['residual_guard_mV'] < -50
    assert get('surge',node='peak_U121',ceiling_V=45)['exceeded']==4
    assert get('enable',top_k=150,bot_k=160,EN_uA=.5,Ctotal_pF=18)['spare_to_4100_ns']>700
    assert get('linear',mode='tracker',transfer='256 dynamic cost',arm_ppm=850,ref_age_ppm=500)['spare_mV']>0
    assert get('linear',mode='TPS7B8250',transfer='256 dynamic cost',arm_ppm=0,ref_age_ppm=0)['spare_mV']<0
    for t in p['fit']:
        if 'TDK' in t['scenario']:assert not t['paired_offsets']
        if ' + LP' in t['scenario']:assert t['paired_offsets']>0


def encode(rows):
    def render(v):
        if isinstance(v,float):
            assert math.isfinite(v)
            return f'{v:.9g}' if abs(v)>1e-12 else '0'
        return str(v)
    buf=io.StringIO(newline='')
    out=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator='\n')
    out.writeheader()
    for r in rows:
        assert list(r)==out.fieldnames
        out.writerow({k:render(v) for k,v in r.items()})
    return buf.getvalue().encode()


def main():
    if not __debug__:raise SystemExit('Assertions required')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=HERE.parents[1],help='E920 issue 256 input tree')
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--quick',action='store_true',help='default byte comparison')
    mode.add_argument('--full',action='store_true')
    parser.add_argument('--jobs',type=int,default=1,help='accepted for orchestration, always serial')
    parser.add_argument('--write',action='store_true',help='regenerate these local output tables only')
    args=parser.parse_args()
    assert args.jobs>0
    p=panels(args.root.resolve(),args.full)
    checks(p,args.full)
    for name,rows in p.items():
        target=HERE/(name+'-HOLD.csv')
        data=encode(rows)
        assert not target.is_symlink()
        if args.write:target.write_bytes(data)
        assert target.read_bytes()==data,target
    print('Direct supply HOLD |',len(FILES),'issue 256 sources |',len(p),'tables |',
          sum(map(len,p.values())),'rows |', 'full' if args.full else 'quick')


if __name__=='__main__':main()

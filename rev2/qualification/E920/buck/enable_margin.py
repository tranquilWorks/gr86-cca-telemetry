"""Installed SENSOR_ENABLE estimate, physical shutdown and C1412 alternatives.

The IC and fixture capacitances are test inputs. TI specifies thresholds,
not an EN capacitance bound. The separate nonlinear shunt model represents
a gate-charge hypothesis, not measured MOSFET switching behavior.
"""
from itertools import product
from math import dist,log,sqrt,exp,pi
from pathlib import Path
import argparse
import csv
import hashlib
import io
import json
from inlet import require,HERE

E=HERE.parent


def table(name):
    with (HERE/('sensor-'+name+'-HOLD.csv')).open() as stream:
        return list(csv.DictReader(stream))


def compare(name,rows,write=False):
    path=HERE/('sensor-'+name+'-HOLD.csv')
    out=io.StringIO()
    data=list(rows)
    writer=csv.DictWriter(out,fieldnames=list(data[0]),lineterminator='\n')
    writer.writeheader()
    for row in data:
        writer.writerow({k:format(v,'.12g') if type(v)==float else v for k,v in row.items()})
    if write:path.write_text(out.getvalue())
    require(out.getvalue()==path.read_text(),'sensor '+name+' stale')


def native(geom):
    import sys
    sys.path.insert(0,str(E/'thermal'))
    import artwork
    artwork.toolcheck()
    b=json.loads(geom.read_text())
    with (E/'thermal/geometry-HOLD.csv').open() as f:
        source,=csv.DictReader(f)
    require(hashlib.sha256((E/'cad/GR86_Rev1.kicad_pcb').read_bytes()).hexdigest()==source['pcb_sha256'] and
        artwork.signature(b)==source['filled_K9_copper_sha256'],'sensor copper identity')
    tok='SENSOR_ENABLE'
    require(not any(v['n']==tok for v in b['v']),'new via')
    for o in b['p']:
        if o['n']==tok:
            require(o['l']==[0],'pad layer')
            x,y=o['xy'];w,h=o['size']
            yield dict(kind=o['ref']+'.'+str(o['num']),x=x,y=y,x2='',y2='',width=w,height=h)
    for t in b['t']:
        if t['n']==tok:
            require(t['l']==0,'track layer')
            x,y=t['a'];u,v=t['b']
            yield dict(kind='wire',x=x,y=y,x2=u,y2=v,width=t['w'],height='')


def copper(rows):
    # Lossless microstrip estimate at w+t, plus plate area of each pad.
    # Count overlapping fanout twice. Challenge positive etch, dielectric
    # variation and fringing. These factors are sensitivities only.
    line=[r for r in rows if r['kind']=='wire']
    pads=[r for r in rows if r['kind']!='wire']
    require(len(line)==11 and len(pads)==4 and {p['kind'] for p in pads}==
         {'R1405.2','R1406.1','U1401.14','C1412.1'},'EN route')
    for label,er,h,w,t,radial,ff in (
            ('estimate',4.4,.203,1.,.070,0.,1.),
            ('fringe',4.4,.203,1.,.070,0.,1.5),
            ('thick',4.6,.1827,1.20,.080,0.,1.5),
            ('land',4.6,.1827,1.20,.080,.025,1.5),
            ('compound',4.6,.1624,1.20,.085,.025,2.)):
        area=sum((float(p['width'])+2*radial)*(float(p['height'])+2*radial)for p in pads)
        plate=.00885419*er*area/h
        length=trace=0.
        for l in line:
            run=dist((float(l['x']),float(l['y'])),(float(l['x2']),float(l['y2'])))
            u=(float(l['width'])*w+t)/h
            ee=(er+1.)/2.+(er-1.)*.5/sqrt(1.+12./u)
            z=(60*log(8./u+u/4.) if u<=1 else 120*pi/(u+1.393+.667*log(u+1.444)))/sqrt(ee)
            length+=run
            trace+=run*sqrt(ee)/(.299792458*z)
        require(abs(length-10.8376049737)<1.e-7,'changed EN trace')
        yield dict(group=label,dielectric=er,gap_mm=h,width_scale=w,metal_mm=t,
               radial_pad_mm=radial,fringe=ff,length_mm=length,land_mm2=area,track_pF=trace,
               plate_pF=plate,PCB_pF=ff*(trace+plate))


def timed(cap,v0):
    # Upper bound for the positive leakage tail and the largest tau are
    # independent. Add a full microsecond and 400 ns reset flight.
    a=180.e3*.9875
    b=90.9e3*1.0125
    m=180.e3*1.0125
    tail=(.430+a*.5e-6)*b/(a+b)
    k=(m*b/(m+b))*1.e-6
    result=1.4+cap*k*log((v0-tail)/(.64-tail))
    initial=tail+(.64-tail)*exp(2.7/(k*cap))
    return result,initial


def high_level():
    pull=12.e3*.9875
    upper=180.e3*.9875
    lower=90.9e3*1.0125
    # Opposing DC errors include the 3.49 V rail, an additional
    # independent 30 mV at the EN receiver, and both leakage directions.
    hi=(3.49+pull*1.35e-6+(pull+upper)*.5e-6)*lower/(pull+upper+lower)+.030
    return hi


def delays():
    for cap in (33.,45.66,47.,50.):
        for name,peak in (("opposed", high_level()),("1.207 V",1.207),("fixture",1.30)):
            elapsed,limit=timed(cap,peak)
            yield dict(total_pF=cap,initial=name,peak_V=peak,stop_V=.64,
                       assertion_us=1.,flight_us=.400,RC_us=elapsed-1.4,
                       total_us=elapsed,guard_ns=(4.1-elapsed)*1.e3,
                       peak_at_limit_V=limit,within=elapsed<4.1)


def stack(layers):
    hi=high_level()
    for info in layers:
        for nominal,factor,pin,test in product((27.,30.,33.,36.),(1.01,1.02,1.06),
                    (3.,5.,8.,8.5,10.,12.,15.),(0.,.5,1.,2.,10.)):
            route=info['PCB_pF']
            installed=nominal*factor+route+pin+test
            fixed,initial=timed(installed,hi)
            bad,_=timed(installed,1.30)
            yield dict(group=info['group'],C1412_pF=nominal,factor=factor,pin_pF=pin,
                  probe_pF=test,PCB_pF=route,total_pF=installed,limit45p66_pF=45.66-installed,
                  limit47_pF=47.-installed,high_V=hi,static_us=fixed,precharged_us=bad,
                  static_margin_us=4.1-fixed,precharge_margin_us=4.1-bad,
                  initial_4p1_V=initial,extra_Q_pC=(1.30-hi)*nominal*.98)

def matrix():
    import input_shunt
    # Compare the same 65536 signed gate cases without adjusting the
    # transistor, delay or load tolerances. Keep 13.34 pF extra on the
    # high end across all capacitor values. The low end uses no extra C,
    # maximizing the risk of enabling U1401 before Q1402 turns off.
    for nominal in (27.,30.,33.,36.):
        anchors=[]
        fit=None
        for name,raw,args,buffer,dt,design in input_shunt.trial():
            if not design:continue
            batch=[(*r[:3],nominal*.94 if r[3]<40. else nominal*1.02+13.34,*r[4:]) for r in raw]
            summary,extrema=input_shunt.summarize(name,batch,args,buffer,dt,False)
            anchors.extend(extrema)
            fit=(args,buffer)
            for row in summary:
                yield dict(candidate_pF=nominal,**(row|dict(design=nominal==33.,nominal_EN_pF=nominal)))
        critical=list(dict.fromkeys(anchors))
        args,buffer=fit
        for dt in (.002,.001):
            summary,_=input_shunt.summarize(f'refine-{dt:g}',critical,args,buffer,dt,False)
            for row in summary:
                yield dict(candidate_pF=nominal,**(row|dict(design=nominal==33.,nominal_EN_pF=nominal)))


def checks(layout,source,alternatives):
    projections=list(copper(layout))
    require(len(source)==2100 and len(alternatives)==360,'sensor coverage')
    require(2.19<projections[1]['PCB_pF']<2.20 and projections[-1]['PCB_pF']>3.8,
            'EN wire estimates')
    for p in (27.,30.,33.,36.):
        old=[r for r in alternatives if float(r['candidate_pF'])==p]
        require(len(old)==90 and len([r for r in old if r['location']=='turn'])==10,
                'comparison matrix')
        require(all(float(r['nominal_EN_pF'])==p and (r['design']=='True')==(p==33.)
                    for r in old),'part identity')
        for a,b in zip(old[-18:-9],old[-9:],strict=True):
            require(a['location']==b['location'] and abs(float(a['worst'])-float(b['worst']))<.015,
                    'handoff step convergence')
        if p==33.:
            require(all(r['within']=='True' for r in old),'installed shunt')
            # Same extrema as the main 33 pF shunt study.
            with (HERE/'watch-shunt-HOLD.csv').open() as f:
                actual=[r for r in csv.DictReader(f) if r['design']=='True']
            require([(r['test'],r['location'])for r in old]==[(r['test'],r['location'])for r in actual]
                    and all(abs(float(a['margin'])-float(b['margin']))<1.e-6 for a,b in zip(old,actual)),
                    'main gate comparison')
    for r in source:
        f=lambda k:float(r[k])
        total=f('C1412_pF')*f('factor')+f('pin_pF')+f('probe_pF')+f('PCB_pF')
        require(abs(f('total_pF')-total)<1.e-7 and
             abs(f('static_us')-timed(total,f('high_V'))[0])<1.e-7 and
             abs(f('precharged_us')-timed(total,1.30)[0])<1.e-7,'EN burden')
    require(timed(50.,1.30)[0]>4.1 and timed(50.,1.207)[0]<3.85 and timed(47.,1.30)[0]<3.947,
            'precharge pressure')


def quick():
    compare('delay',delays())
    route=table('route')
    layers=list(copper(route))
    compare('line',layers)
    compare('burden',stack(layers))
    load=table('burden')
    alternatives=table('shunt')
    checks(route,load,alternatives)
    for key in ('pin_pF','probe_pF','total_pF','precharged_us'):
        bad=[dict(load[0],**{key:100.}),*load[1:]]
        try:checks(route,bad,alternatives)
        except ValueError:continue
        raise ValueError('EN corruption accepted')
    print('Sensor route, 2100 capacitance combinations and 4 gate alternatives. Physical check HOLD.')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--geometry',type=Path)
    parser.add_argument('--write',action='store_true')
    parser.add_argument('--matrix',action='store_true')
    ns=parser.parse_args()
    require(not ns.write or (ns.geometry and ns.matrix),'update requires native and full gate comparison')
    if ns.geometry:
        compare('delay',delays(),ns.write)
        compare('route',native(ns.geometry),ns.write)
        layers=list(copper(table('route')))
        compare('line',layers,ns.write)
        compare('burden',stack(layers),ns.write)
    if ns.matrix:compare('shunt',matrix(),ns.write)
    quick()


if __name__=='__main__':main()


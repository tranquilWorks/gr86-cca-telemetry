"""Native hot and nominal excitation paths, feedback and controller sensitivities."""
from collections import defaultdict
from itertools import product
from pathlib import Path
import json
import math
import os
import subprocess
import sys
from inlet import HERE,require,write
import input_tps
import input_board
import input_sensor_control as plant

# U1401 over both sides of U501 and independent local bleed. These
# probes never stand in for the X-to-U1401 upstream terminal test.
NETWORKS=(
 ('SENSOR_REG','U1401.8','U501.1 C1404.1 C1405.1 C1406.1 C1407.1 R1409.1 C502.1 R531.1 R1401.1',.05),
 ('OIL_EFUSE_OUT','U501.15','R507.1 C504.1 C532.1',.04),
 ('OIL_5V','R507.2','J704.1 C507.1 C503.1 J701.1 J702.1 J703.1 C534.1 C535.1 C536.1 C537.1',.05),
 ('/Sensor_Supply/Sensor_Recovery/SENSOR_BLEED','R1409.2','Q1402.3',.04),
 ('GND','U1401.1','Q1402.2 J704.2 C507.2 C1404.2 C1405.2 C1406.2 C1407.2 C502.2 C503.2 C504.2 J701.2 J702.2 J703.2 C534.2 C535.2 C536.2 C537.2',.12),
)


def routes(b,out,work):
    work.mkdir(parents=True,exist_ok=True)
    solver=work/'sensor'
    subprocess.run([os.environ.get('CXX','g++'),'-O3','-std=c++17','-ffp-contract=off',
            str(HERE.parent/'design'/'foil.cpp'),'-o',solver],check=True)
    results=[]
    paths={}
    for label,hot,offset,pitch,width in (
             ('nominal',False,0.,1.,.90),('thin',True,.25,1.,.80),('fine',True,.5,.80,.80)):
        voltage={}
        input_board.WIDTH=width
        for net,source,endpoints,h in NETWORKS:
            options=dict(clip=input_board.box(2.,-9.,95.,94.))if net=='GND'else {}
            pins=endpoints.split()
            q,info=input_board.resistance(solver,b,net,source,pins,h=round(h*pitch,6),
               temp=125. if hot else 100.,corner=hot,stack='7628B'if hot else'nominal',
               offset=offset,**options)
            print(label,net,q.diagonal().round(3),flush=True)
            for i,pin in enumerate(pins):
                voltage[pin]=float(q[i,i])*.001
                for j,node in enumerate(pins):
                    results.append(dict(case=label,net=net,source=source,pin=pin,other=node,
                            mesh_mm=round(h*pitch,6),edge=width,offset=offset,T_C=125 if hot else 100,
                            transfer_mOhm=float(q[i,j]),iterations=int(info[i,0]),err_A=float(info[i,1])))
        paths[label]=voltage
    write(out/'watch-oil-foil-HOLD.csv',results)
    return paths


def terminals(paths):
    # Include the actual upper adiabatic path to J704.1 plus the full
    # self-return to J704.2. Passive self-returns are a conservative
    # loss allocation and not a Maxwell matrix substitution.
    merged={False:dict(paths['nominal']),True:{k:max(paths[t][k]for t in ('thin','fine'))
                              for k in paths['thin']}}
    for b in merged.values():
        for ref in ('J701','J702','J703','J704','C503','C534','C535','C536','C537','C507','C1404','C1405','C1406','C1407'):
            b[ref+'.1']+=b[ref+'.2']
    return merged


def capacity():
    for f,k,t,p,x,ff in product((.20,.35,1.,1.1*1.15*1.02,1.47,1.56),
            (.20,.35,1.,1.1*1.15*1.02,1.47,1.56),(.512,.64,.80,1.20,1.44,1.2*1.1*1.3,1.2*1.35*1.3),
            (.64,.8,1.20,1.44,1.56),(0.,100.),(.2068,.2332,1.)):
        # 6.9 uF plus C502=470 nF. Count Cff at its full capacitance
        # for the upper limit, give it zero credit for the lower limit.
        reg=7.37*f+94*t
        out=18.71*k+100*p+x
        total=reg+ff+out
        rate=out*25.5*5.5/9.4/1000.
        low=6.9*f+94.*t
        high=470.-total
        used=max(f,k)<=1.1*1.15*1.02 and p<=1.44 and t<=1.2*1.1*1.3 and ff!=1.
        yield dict(primary=f,port=k,TCJ=t,SVT=p,external_uF=x,C1409_uF=ff,upper_reg_uF=reg+ff,
            lower_reg_uF=low,total_uF=total,guard_470_uF=high,guard_40_uF=low-40.,
            C501_ramp_mA=rate,extra_current_mA=rate+.55,
            design=used,within=high>=0 and low>=40. and .55+rate<5.)


def limits(out):
    rows=[]
    for trim,ppm,initial in ((14.,10,.001),(14.,25,.001),(14.3,10,.0005)):
      for K,age,pcb,ir in product((0,100,125),(False,True),(0,50),(None,400,40,5)):
        candidates=[plant.fb(s,ppm,K,age,pcb,ir,trim_R=trim,initial=initial)for s in product((-1,1),repeat=6)]
        for bound,fn in (('low',min),('high',max)):
            r=fn(candidates,key=lambda q:q['reg_V'])
            for ff in (.2068,.220,.2332):
                z=r['C1409_zero_Hz']/ff
                p=r['C1409_pole_Hz']/ff
                rows.append(dict(R1404=trim,initial=initial,ppm=ppm,K=K,life=age,surface_nA=pcb,IR_Mohm=ir or 'open',bound=bound,
                      C1409_uF=ff,Vout=r['reg_V'],zero_Hz=z,pole_Hz=p,leak_mV=r['IR_loss_mV'],
                      power_mW=max(q['top_mW']for q in candidates),design=ir!=5 and initial==.0005,
                      within=4.90<r['reg_V']<5.10 and max(q['top_mW']for q in candidates)<4.))
    write(out/'watch-oil-zero-HOLD.csv',rows)
    normal=[r['Vout']for r in rows if r['design']]
    return min(normal),max(normal)


FF=(.2068,.220,.2332,1.)


def frequency(res):
    rows=defaultdict(list)
    for fixed,pads in product((False,True),(False,True)):
        for q in plant.study(res,FF,fixed,pads):
            rows[(q['C1409_uF'],q['controller_Hz'],q['delay_cycles'],fixed,q['zeta'],pads)].append(q)
    for (ff,hz,delay,fix,zeta,pads),cases in sorted(rows.items()):
        gm=[r['gain_margin_dB']for r in cases if r['gain_margin_dB'] is not None]
        worst=min(cases,key=lambda x:x['phase_margin_deg'])
        yield dict(terminal_caps=pads,fixed=fix,controller_Hz=hz,zeta=zeta,delay_cycles=delay,C1409_uF=ff,
                trials=len(cases),below=sum(not r['meets_45deg_6dB']for r in cases),
                nonpositive=sum(r['negative_margin']for r in cases),
                over_Nyquist=sum(r['out_of_band']for r in cases),
                PM_deg=worst['phase_margin_deg'],GM_dB=min(gm)if gm else '',
                crossover_Hz=max(r['worst_cross_Hz']for r in cases),
                PM_reg=worst['reg'],PM_port=worst['port'],PM_bulk=worst['TCJ'],
                PM_ESR=worst['TCJ_esr'],PM_efuse=worst['U501_ohm'])


def step(res,limits,trim=14.3):
    for ff,te,k,ext,f,sign,damping in product(FF,(.02,.21),(.2,1.47),(0,100),
                                             (2500,8000,40000),(-1,1),(.5,1.)):
        params=.20,k,.64,ext,.25 if sign<0 else .001,f,damping,.096,.075,sign,True,1.,ff*1e3,.512,te
        for fixed in (.00055,.00085):
            yield plant.stage((*params,res,limits),trim,fixed)


def controls(res,picks=None):
    # The previous 14.3-ohm branch and life controls share the same
    # instantaneous load, sensor placement and regulator hypothesis.
    picks=picks or ((14.3,1,0.,0.),(14.0,1,.05,.05),
            (14.0,2,.05,.05),(14.0,3,.05,.05),(14.0,6,.05,.05),
            *((14.3,h,.05,.05,2,10,.0005) for h in (1,2,3,6)))
    for selection in picks:
        trim,n,spread,path=selection[:4]
        # The 14.3-ohm predecessor also used the earlier 5 ppm upper leg.
        top=selection[4] if len(selection)>4 else (5 if trim==14.3 else 2)
        ppm,initial=selection[5:] or (25,.001)
        fitted=(trim,top,ppm,initial)==(14.3,2,10,.0005)
        c=[plant.fb(z,ppm,125,True,50.,ir,trim,n,spread,r,top,initial) for z,ir,r in
            product(product((-1,1),repeat=6),(40,None),(0.,path))]
        lim=min(q['reg_V']for q in c),max(q['reg_V']for q in c)
        for ff,te,k,ext,sign in product(FF[:3],(.020,.210),(.20,1.47),(0,100),(-1,1)):
            p=(.20,k,.64,ext,.25 if sign<0 else .001,2500,.50,.096,.075,
               sign,True,1.,ff*1e3,.512,te,res,lim)
            for fixed,bulk in product((.00055,.00085),(100.,82.,68.)if n==2 and (trim==14.0 or fitted) else (100.,)):
                row=plant.stage((*p[:2],p[2]*bulk/100.,*p[3:]),trim,fixed)
                yield dict(R1404=trim,rt_ppm=ppm,initial=initial,top_ppm=top,drifts=n,additional_abs=spread,external_trace=path,
                  min_V=lim[0],max_V=lim[1],nominal_bank_uF=bulk,design=bulk==100. and fitted and n<=2,**row)


def run(out,work,board):
    input_board.artwork.toolcheck()
    b=json.loads(board.read_bytes())
    routes(b,out,work)
    evaluate(out)


def evaluate(out):
    # Use the signed nine-figure mesh witness for every following step
    # including the coupled replay. Half an ulp here is below 1 nV at 85 mA.
    import csv
    with (out/'watch-oil-foil-HOLD.csv').open()as f:
        rows=list(csv.DictReader(f))
    paths={k:{r['pin']:float(r['transfer_mOhm'])*.001 for r in rows
             if r['case']==k and r['pin']==r['other']}
           for k in ('nominal','thin','fine')}
    res=terminals(paths)
    dc=limits(out)
    for tag,data in [('cap',capacity()),('frequency',frequency(res)),('steps',step(res,dc)),('compare',controls(res))]:
        rows=list(data)
        write(out/('watch-oil-'+tag+'-HOLD.csv'),rows)
        if tag=='steps':
            for f in FF:
                s=[r for r in rows if r['C1409_nF']==f*1e3]
                print(f,'steps',len(s),sum(not r['with_5mV_reserve']for r in s),
                      min(r['raw_guard_mV']for r in s),flush=True)
        if tag=='frequency':print('AC',sum(r['trials']for r in rows),sum(r['below']for r in rows),flush=True)


if __name__=='__main__':run(*(Path(x)for x in sys.argv[1:4]))


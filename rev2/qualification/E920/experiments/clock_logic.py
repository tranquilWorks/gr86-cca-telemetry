"""Reject or retain an active clock gate using the routed receiver witnesses."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
from itertools import product
from io import StringIO
from functools import lru_cache
from math import log
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import clock_receiver as rx

HERE=Path(__file__).resolve().parent
IN=HERE.parent/'interlock'

# model, -40 ... high temperature, test CL, test RL, input cap (typ),
# dynamic capacitance (typ), permitted tpd, VIH or VT+ (3 V), VIL or VT-.
# 1G97 input thresholds are only stepped here at the published 3 V point.
GATES=(('SN74LVC1G08-Q1',85,15,1.e6,4.,26.,1.,4.5,2.,.8),
       ('SN74LVC1G08-Q1',125,50,500.,4.,26.,1.,6.5,2.,.8),
       ('SN74LVC1G97-Q1',125,50,500.,3.5,23.,1.5,7.3,2.2,.7))


def read(name):
    with (IN/(name+'-HOLD.csv')).open() as f:
        return list(csv.DictReader(f))


@lru_cache(None)
def permissive():
    r=[q for q in read('veto') if float(q['nominal_ohm'])==4530.
       and float(q['load_fraction'])==.0125]
    assert len(r)==54
    hi=min(1.2+float(q['on_SEL_spare_mV'])*1.e-3 for q in r)
    lo=max(.45-float(q['off_SEL_spare_mV'])*1.e-3 for q in r)
    rmin=min(float(q['admit_low_ohm']) for q in r)
    bits=[q for q in read('copper') if q['net']=='SD_BUS_ON']
    cap=min(float(q['wire_budget_pF']) for q in bits)
    # Fastest optimistic input. No load from the gate or other ICs.
    # The 0.8 to 2 V average already tests the slow-input issue.
    tau=rmin*cap*.001
    slope=tau*log((3.46-.8)/(3.46-2.))/(2.-.8)
    assert 1.95<hi<1.97 and lo<.11 and slope>10.
    return hi,lo,slope


@lru_cache(None)
def layout():
    return rx.driver.routes()


@lru_cache(None)
def loadpoint():
    route=layout()['SD_CLK']
    # Use the released board print, including stub and fixed line
    # capacitance separately from the receiver die and reference cap.
    assert route
    r,=[q for q in read('din-routes') if q['net']=='SD_CLK']
    return float(r['span_pF'])+float(r['shunt_pF'])+float(r['plate_pF'])+.6*(int(r['via_path'])+int(r['via_shunt']))


def deck(k,i,src,series,ohm,slew,step):
    model,temp,cl,rl,cin,*_=GATES[i]
    col,n,old,metric,prior,p,loads=rx.originals()[k]
    assert not p['heavy'] and n in (33,110)
    raw,base=rx.driver.deck(layout(),dict(p,step_ps=step))
    assert base==loads
    s=rx.isolated(raw)
    tol=p['R807']/47.
    io=p['Vlogic']-p['loss_V']
    def change(prefix,text):
        nonlocal s
        line,=[row for row in s.splitlines() if row.startswith(prefix)]
        s=s.replace(line+'\n',text+'\n')
    # Generate two independent copies of the SAME output. One drives
    # the test load. One drives the protected socket. Subtract the
    # test crossing once when transferring tpd to the route.
    change('Cclkin ',f'Cclkin clkc 0 {cin}p')
    change('R807 ',f'R807 clka clkar {max(.01,src*tol)}')
    change('Rclkmux ','\n'.join((
          f'Vtest gate 0 PWL(0 0 1n 0 {1.+slew}n {io})',
          f'Rtestgate gate testpin {ohm}',
          f'Rtest testpin 0 {rl}',
          f'Ctest testpin 0 {cl}p',
          f'Routgate gate edge {ohm}',
          f'Rseries edge clkmid {max(.01,series*tol)}',
          '.meas tran gate_in when v(clkc)=1.5 rise='+('last' if col=='setup' else '1'),
          '.meas tran gate_ref when v(testpin)=1.5 rise=last',
          '.meas tran gate_low min v(clksocket)',
          '.meas tran gate_peak max v(clksocket)',
          '.meas tran in_peak max v(clkc)')))
    change('Cclkout ','Cclkout clkd 0 1p')
    s=rx.ladder(s,step*4.).replace('method=trap','method=gear maxord=2')
    return s,loads['clk_media_pF'],io


def solve(k,i,src,series,ohm,slew,step):
    raw,card,v=deck(k,i,src,series,ohm,slew,step)
    with TemporaryDirectory() as folder:
        Path(folder,'input.cir').write_text(raw)
        job=subprocess.run([os.environ['NGSPICE'],'-n','-b','input.cir'],cwd=folder,
                stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=120)
    if job.returncode or re.search('abort|failed|error:',job.stdout,re.I):
        raise ValueError(job.stdout[-1200:])
    data={key:float(val) for key,val in re.findall(
            r'^((?:clk|gate|in)_[a-z]+)\s+=\s+([-+.0-9eE]+)',job.stdout,re.M)}
    assert all(a in data for a in ['clk_depart','clk_valid','clk_stable','gate_in',
                    'gate_ref','gate_low','gate_peak','in_peak']),data
    return data


def panel():
    for g,src,series,(ohm,slew),step in product(range(len(GATES)),(0,47),(0,22,47),
                                             ((10.,.75),(24.,1.5)),(2.5,1.25)):
        for k in (0,1):
            yield k,g,src,series,ohm,slew,step


def compare(item,answer):
    k,i,src,series,ohm,slew,step=item
    model,temp,cl,rl,cin,cpd,tmin,tmax,vih,vil=GATES[i]
    col,n,old,metric,prior,p,loads=rx.originals()[k]
    raw,card,v=deck(*item)
    data=answer
    hi,lo,slope=permissive()
    gate_in=data['gate_in']*1.e9-1.
    calibration=data['gate_ref']*1.e9-1.
    vsocket=data[metric.removesuffix('_ns')]*1.e9-1.
    move=vsocket-calibration
    td=tmax if col=='setup' else tmin
    revised=gate_in+td+move
    oldmargin=old[col+'_spare_ns']
    bound=prior+(oldmargin if col=='setup' else -oldmargin)
    margin=bound-revised if col=='setup' else revised-bound
    limit=bound-gate_in-move
    # Favorable fixed-load transfer, with an otherwise identical
    # 1 pF output package, board capacitance and 0.5 pF ESD.
    cout=loadpoint()+card+1.5
    avg=(cout+cpd)*v*20.1*.001
    return dict(model=model,max_C=temp,ref_pF=cl,ref_ohm=rl,source_ohm=src,series_ohm=series,
        driver_ohm=ohm,slew_ns=slew,step_ps=step,check=col,original=n,media_pF=card,
        socket_net_pF=cout,logic_current_mA_typ_model=avg,bus_hi_spare_mV=1000*(hi-vih),
        bus_low_spare_mV=1000*(vil-lo),bare_slew_ns_V=slope,
        input_Vmax=data['in_peak'],socket_Vmax=data['gate_peak'],socket_Vmin=data['gate_low'],
        input_cross_ns=gate_in,reference_ns=calibration,socket_ns=vsocket,
        transport_change_ns=move,table_ns=td,permissible_ns=limit,arrival_ns=revised,
        bound_ns=bound,spare_ns=margin,prior_spare_ns=oldmargin,deck=sha256(raw.encode()).hexdigest(),status='HOLD')


def output(results):
    f=StringIO()
    w=csv.DictWriter(f,list(results[0]),lineterminator='\n')
    w.writeheader()
    for row in results:
        w.writerow({k:format(a,'.13g') if isinstance(a,float) else a for k,a in row.items()})
    return f.getvalue().encode()


def screen(entries):
    tasks=list(panel())
    assert len(entries)==len(tasks)==144
    for n,(r,item) in enumerate(zip(entries,tasks,strict=True)):
        k,i,src,series,ohm,slew,step=item
        raw,card,v=deck(*item)
        assert sha256(raw.encode()).hexdigest()==r['deck']
        assert r['model']==GATES[i][0] and float(r['max_C'])==GATES[i][1]
        assert r['status']=='HOLD' and r['check']==('setup','hold')[k]
        q={j:float(x) for j,x in r.items() if j not in ('model','status','deck','check')}
        for col,value in (('original',(110,33)[k]),('step_ps',step),('ref_pF',GATES[i][2]),
                          ('source_ohm',src),('series_ohm',series),('driver_ohm',ohm),
                          ('slew_ns',slew),('table_ns',GATES[i][7 if not k else 6])):
            assert q[col]==value
        assert all(abs(val)<1.e7 for val in q.values())
        _,_,old,col,prior,_,_=rx.originals()[k]
        assert abs(q['prior_spare_ns']-old[('setup','hold')[k]+'_spare_ns'])<1.e-9
        expected=q['input_cross_ns']+q['table_ns']+q['socket_ns']-q['reference_ns']
        limit=prior+q['prior_spare_ns']*(1-2*k)
        assert abs(q['arrival_ns']-expected)<1.e-9 and abs(limit-q['bound_ns'])<1.e-9
        assert abs(q['spare_ns']-(limit-expected)*(1-2*k))<1.e-9
        assert abs(q['permissible_ns']+expected-limit-q['table_ns'])<1.e-9
        hi,lo,slope=permissive()
        assert abs(q['bus_hi_spare_mV']-1000*(hi-GATES[i][8]))<1.e-8
        assert abs(q['bus_low_spare_mV']-1000*(GATES[i][9]-lo))<1.e-8
        assert q['bus_hi_spare_mV']<0.<q['bus_low_spare_mV']
        assert q['bare_slew_ns_V']>10. and abs(q['bare_slew_ns_V']-slope)<1.e-9
        assert abs(q['logic_current_mA_typ_model']-(card+loadpoint()+1.5+GATES[i][5])*v*.0201)<1.e-9
        if k:
            assert q['spare_ns']>1.95
        else:
            assert q['spare_ns']<-.87
        if step==1.25:
            assert abs(q['spare_ns']-float(entries[n-2]['spare_ns']))<.00156


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--jobs',type=int,default=1)
    ap.add_argument('--simulate',action='store_true')
    opt=ap.parse_args()
    assert __debug__ and 1<=opt.jobs<=4
    path=HERE/'clock-active-HOLD.csv'
    with path.open() as f:
        ref=list(csv.DictReader(f))
    screen(ref)
    for col,v in (('table_ns','2.5'),('bus_hi_spare_mV','0'),('model','x'),
                  ('status','pass'),('spare_ns','10'),('deck',''),('bare_slew_ns_V','1'),
                  ('logic_current_mA_typ_model','nan'),('arrival_ns','0.5')):
        try:
            screen([dict(ref[0],**{col:v}),*ref[1:]])
        except (AssertionError,ValueError):
            continue
        raise ValueError('corruption accepted in '+col)
    if opt.simulate:
        tasks=list(panel())
        with ThreadPoolExecutor(max_workers=opt.jobs) as pool:
            results=pool.map(lambda a:solve(*a),tasks)
            fresh=[compare(item,r) for item,r in zip(tasks,results,strict=True)]
        assert output(fresh)==path.read_bytes()
    print('144 active gate timing witnesses, 9 corruptions refused. No gate substituted.')

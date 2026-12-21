"""Connect the electrical gate to the frozen logger's actual minimum wait states.

This harness represents elapsed electrical time and switched demand. Flash,
mount success, thread timing and durable data remain separate physical gates.
"""
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import os
from pathlib import Path
import subprocess
import sys
from inlet import HERE,require,write

SOURCE=HERE.parents[1]/'E9/firmware-source/firmware/rev1/cca_telemetry/src/recording/recorder.cpp'


def harness():
    # Refuse stale waits or the wrong firmware. The controller and plant
    # remain byte-for-byte identical apart from the scheduled test stimulus.
    require(hashlib.sha256(SOURCE.read_bytes()).hexdigest()=='66ca04526fdd2a986d2684c9a952cf64722447be152e497729c9fce705e99635','logger source')
    fw=SOURCE.read_text()
    for token in ('socketDischargeMs = 150;', 'mediaRetryBackoffMs = 500;',
                  'waitThrough(deadline(socketDischargeMs));','waitThrough(deadline(450));',
                  'contactStaysClosed(30)','digitalWrite(board::sdEnable, HIGH);',
                  'contactStaysClosed(20)','SD_MMC.begin','writeHeader(fd','writeSession(fd'):
        require(token in fw,('logger wait',token))
    s=(HERE/'switched.cpp').read_text()
    def edit(anchor,new):
        nonlocal s
        require(s.count(anchor)==1,('harness',anchor))
        s=s.replace(anchor,new)
    require(s.count('t<2900000')==2,'time loop')
    s=s.replace('t<2900000','t<5700000')
    edit('double sd=.0036;','double sd=.0036, edge_us=760.;')
    edit('>>c.sd))','>>c.sd>>c.edge_us))')
    edit('    long misses=0,qualified=0;', '''    long misses=0,qualified=0;
    // Earliest worker start is CPU release. No software-delay credit.
    double worker=-1;
    const int attempts=std::stoi(c.study.substr(0,1));
    const bool simultaneous=c.study.back()=='X';
    const double enables[3]={630000.,830000.,1380000.};
    int lastEnable=-1; bool wasActive=false;''')
    edit('        bool strict=rails && dwell>=20000;', '''        if(!cpu){worker=-1;lastEnable=-1;}
        if(cpu && worker<0)worker=t;
        double age=worker<0?-1:t-worker;
        int attempt=-1;
        for(int i=0;i<attempts;++i)if(age>=enables[i])attempt=i;
        double since=attempt>=0?age-enables[attempt]:-1;
        bool active=attempt>=0 && (attempt==attempts-1||since<20000.);
        if(attempt!=lastEnable && attempt>=0){event("SD_POWER",true,v);lastEnable=attempt;}
        if(!active && wasActive)event("SD_POWER",false,v);
        wasActive=active;
        // Use swept CT and 0.5x slew, 34.476uF, full-scale 3.46V.
        // Deliberate overlap fault adds 180mA during capacitor charging.
        double rush=active&&since<c.edge_us?34.476*3.46/c.edge_us+(simultaneous?.180:0.):0.;
        bool strict=rails && dwell>=20000 && active && since>=20000.
                    && attempt==attempts-1 && rush==0.;''')
    edit('            double prior=cpu?.068:digitalStart;', '''            double prior=cpu?.068:digitalStart;
            // Keep radio, auxiliary and external sensor demand throughout
            // socket charging. Apply the write load after successful access.
            if(active && since<20000.) {
                prior=(.240+.230+rush)*3.46/(.8*4.55);
                ix+=.085*5.10/(.80*4.65);
            }''')
    return s


def run(folder,dest):
    folder.mkdir(parents=True,exist_ok=True)
    path=folder/'test.cpp'
    path.write_text(harness())
    binary=folder/'recorder'
    subprocess.run([os.environ.get('CXX','g++'),'-std=c++17','-O3','-ffp-contract=off','-Wall','-Wextra','-Werror',
                    path,'-o',binary],check=True)
    with (HERE/'stimuli.csv').open() as f:
        cases={q['case']:q for q in csv.DictReader(f)}
    scenarios=[(name,attempts,stress,ct,tol) for name in ('service14','hot16','crank5','crankLate')
               for attempts in (1,2,3) for stress in (False,True)
               for ct,tol in ((2200,6),(2400,2),(2500,2))]
    scenarios.extend((name,1,True,ct,tol) for name in ('service14','hot16')
                  for ct,tol in ((1000,5),(2200,5),(2400,1),(2400,3),(2400,5),(2490,1),
                                 (2490,2),(2500,1),(2500,5),(2700,5)))

    def solve(job):
        name,attempts,stress,ct,tol=job
        edge=ct*.8*(1-tol*.01)
        slow=ct*7.6*(1+tol*.01)*.001
        label=str(attempts)+('X' if stress else 'N')
        inp=dict(cases[name],case=f'{name}_{label}_{ct}_{tol}',study=label,sd_edge=edge)
        d=folder/inp['case'];d.mkdir(exist_ok=True)
        write(d/'test.csv',[inp])
        subprocess.run([binary,d/'test.csv',d],check=True,timeout=150,stderr=subprocess.PIPE)
        def read(file):
            with (d/(file+'-HOLD.csv')).open() as f:
                return list(csv.DictReader(f))
        r=read('runs')[0]
        ph={x['phase']:x for x in read('phases')}
        events=read('transitions')
        def times(event):
            return [float(x['us'])*.001 for x in events if x['event']==event and x['state']=='1']
        applied=times('SD_POWER')
        cpus=times('CPU')
        traffic=times('TRAFFIC')
        require(len(applied)==attempts*len(cpus) and len(traffic)==len(cpus),'socket sequence')
        wait=min(a-b for a,b in zip(traffic,applied[attempts-1::attempts]))
        x=ph['charge'];w=ph['write']
        rmin=min(float(ph[k]['rail_spare_mV']) for k in ('charge','idle','step','write','release','reload'))
        screen=wait>=20-1e-6 and slow<=20 and float(r['peak_A'])<=1.25 and r['recording']=='eligible' and float(x['load_spare_mA'])>=0 and rmin>=0
        if not stress:
            require(screen and float(r['peak_A'])<=1.25 and int(r['limit_hits'])==0,('recorder',name,attempts,rmin,x['load_spare_mA'],r['peak_A']))
        return dict(case=name,attempts=attempts,immediate_card=stress,CT_pF=ct,tol_pct=tol,
                    rise_us=edge,slow_t90_ms=slow,t90_spare_ms=20-slow,CPU_ms=cpus[0],enable_ms=applied[0],
                    last_enable_ms=applied[attempts-1],minimum_socket_wait_ms=wait,traffic_ms=traffic[0],
                    write_start_ms=traffic[0]+7,remaining_ms=5000-traffic[0]-8,
                    local_post_crank_ms=r['traffic_after_return_ms'],request_us=r['write_us'],
                    qualified_us=r['write_valid_us'],HS=w['HS'],IL_high_A=r['peak_A'],no_cuts=int(r['limit_hits'])==0,
                    prewrite_peak_mA=x['load_peak_mA'],write_peak_mA=w['load_peak_mA'],minimum_guard_mV=rmin,
                    electrical_screen=screen)

    with ThreadPoolExecutor(max_workers=4) as p:
        rows=list(p.map(solve,scenarios))
    require(any(not r['electrical_screen'] for r in rows if r['immediate_card']),'overlap control')
    write(dest/'recorder-HOLD.csv',rows)


if __name__=='__main__':
    run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())

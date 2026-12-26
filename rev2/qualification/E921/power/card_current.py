"""SD feed charge audit using the frozen circuit, plus optimistic current control.

No fitted limiter. The trial applies only opposing series voltage and assumes
zero delay and unlimited gain. It cannot raise VS and cannot credit startup.
"""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from io import StringIO
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
OLD=HERE.parents[1]/'E920'
KIT=OLD.parents[1]/'reviews/B3-E9/1eaaa67'
sys.path.insert(0,str(KIT/'replay/probes'))
before=Path.cwd()
try:
    os.chdir(OLD)
    import u801_spacing as p
finally:
    os.chdir(before)


def cpp():
    with p.patch.dict(sys.modules,p.narrow):
        src=p.split_source(p.tr.code(8))
    def add(old,new):
        nonlocal src
        assert src.count(old)==1,old
        src=src.replace(old,new)
    add('string name;', 'string name;double ceiling=0;')
    add('if(!m.read(in))break;', '''if(!m.read(in))break;
        m.ceiling=.001*stod(m.name.substr(1));''')
    # Complementarity relaxation. Row 4 is the switch branch. Apply the
    # minimum series voltage that caps its derivative in all RK stages.
    key='for(int j=0;j<n;++j)for(int k=0;k<n;++k)z.i[j]+=inv[j][k]*w[k];'
    add(key,key+'''
        if(ceiling>0.){
            const double rate=(ceiling-x.i[4])/.025; // A/us; 25 ns boundary layer
            const double block=max(0.,(z.i[4]-rate)/inv[4][4]);
            for(int j=0;j<n;++j)z.i[j]-=inv[j][4]*block;
        }''')
    add('double quietG=', '''double qfeed=0.,qstore=0.,max_error=0.,max_slew=-99.;
        double t244=1e6, t50=1e6, qAtPeak=0., uAtPeak=0., t0=1e6;
        double quietG=''')
    add('double a0=t-first-hold, a1=a0+h;', '''double a0=t-first-hold, a1=a0+h;
                // Integrate the feed and the commanded load separately from
                // the integrator's capacitor state. Use the actual first
                // release edge. Do not shift steps to the observation grid.
                if(a0>=-edge-1.e-8 && a0<50.){
                    if(t0>1.e5)t0=a0;
                    const double demand=base[4]+delta[4]*(a+.5*da*h);
                    qfeed+=h*(.5*(x.i[4]+next.i[4])-demand);
                    qstore+=c[4]*(next.v[4]-x.v[4]);
                    max_error=max(max_error,abs(qstore-qfeed));
                    max_slew=max(max_slew,(next.v[4]-x.v[4])*1.e3/h);
                    if(next.i[4]>.244)t244=min(t244,a1+edge);
                    if(endv.u[3]-endv.u[4]>.050)t50=min(t50,a1+edge);
                    if(next.i[4]*1.e3>peak){qAtPeak=qfeed;uAtPeak=qstore;}
                }''')
    add("<<','<<ip<<",'''<<','<<ip<<','<<qfeed<<','<<qstore<<','<<max_error<<','<<max_slew
           <<','<<t244<<','<<t50<<','<<qAtPeak<<','<<uAtPeak<<','<<t0<<''')
    return src


def commands():
    values=[]
    def include(line,category,ref,limit=0,spacing=0,change=None):
        x=line.split()
        x[0]=f'b{limit}_{len(values)}#{spacing}_H'
        for i,v in (change or {}).items():
            x[i]=str(v)
        values.append((' '.join(x),dict(model=category,reference=ref,ideal_limit_mA=limit,
            gap_us=spacing,R_mohm=float(x[24])*1000,C_uF=float(x[32]),dt_ns=float(x[17])*1000,
            host_mA=1000*(float(x[45])+float(x[46])),edge_us=float(x[15]))))
    for i,r in enumerate(p.read(p.mesh/'transfer-service8-HOLD.csv')):
        if r['clears_cap_floors']!='True':
            continue
        line,meta=p.command(i,int(r['path_C']),float(r['source_V']),float(r['RON_mOhm'])/1000,
                            r['panel'].split('-')[0])
        assert meta['stimulus']==r['stimulus']
        include(line,'fitted',r['id'])
        include(line,'fast-limit',r['id'],234)
    line,_=p.command(0)
    # Could a lower resistance alone, or paired with ideal current control,
    # fix delivery? Check the highest storage at each limiter corner and
    # the service capacitance, including the no-limiter counterfactual.
    for cap in (15.40430629,34.788):
        for ron in (.02,.04):
            for lim in (0,218,240,244):
                include(line,'low-R','room',lim,change={17:.0025,24:ron,32:cap})
    for dt in (.01,.005,.0025):
        for cap in (8.16,15.40430629,34.788):
            for ron in (.0965,.2065):
                for lim in (0,244):
                    include(line,'cup' if cap<12 else 'storage','room',lim,change={17:dt,24:ron,32:cap})
    for extra in (0.,3.12):
        for phase in (.05,.25,.5,.75):
            s,_=p.command(0,shape='slow' if extra else 'middle',extra=extra,phase=phase)
            for gap in (-25,-15,15,25):
                include(s,'split','phase-'+str(phase),spacing=gap)
    # A discriminating load-motion envelope for the fixture, not a new
    # operating limit. Retain each load alone and the 100 ns combined step.
    for a,b in ((.23,0.),(0.,.22793),(.23,.22793)):
        for ron in (.0965,.2065):
            for edge in (.1,15,50,100):
                include(line,'load','room',change={15:edge,24:ron,45:a,46:b})
    # TPS2553-Q1 SLVSBD0B section 8.5.1. Even with zero ILIM error
    # external to the IC, maximizing the lower guaranteed DC ceiling
    # subject to the upper one gives <186 mA. Model faster than real
    # actuation, with the actual bypasses. No credit for this idealization.
    lower=(22980./244.)**(1./.94)
    upper=(25230./183.67)**(1./1.016)
    ceiling=25230./lower**1.016
    assert lower<upper and lower/.99>upper/1.01
    for cap in (15.40430629,34.788):
        for ron in (.0915,.1415):
            for dt in (.005,.0025):
                for limit in (0.,round(ceiling,6),244.):
                    include(line,'2553-bound','ideal-response',limit,change={17:dt,24:ron,32:cap})
    return values

def replay(work,jobs):
    trials=commands()
    exe=p.s.build(work,cpp())
    fields=p.tr.FIELDS+'net_uC stored_uC err_uC slew_mV_us crossing244_us crossing50_us peakQ_uC peakU_uC first_us'.split()
    def batch(n):
        group=trials[n::jobs]
        data=work/f'in{n}'
        dest=work/f'out{n}'
        data.write_text(''.join(cmd+'\n' for cmd,_ in group))
        subprocess.run([exe,data,dest],check=True)
        with dest.open() as f:
            result=list(csv.DictReader(f,fieldnames=fields))
        assert [r['id'] for r in result]==[x.split()[0] for x,_ in group]
        return result
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        out={r['id']:r for b in pool.map(batch,range(jobs)) for r in b}
    old={r['id']:r for r in p.read(p.mesh/'transfer-service8-HOLD.csv')}
    rows=[]
    for line,meta in trials:
        record=out[line.split()[0]]
        v={k:float(val) for k,val in record.items() if k!='id'}
        if meta['model']=='fitted':
            for key in ('peak_feed_mA','peak_drop_mV'):
                assert abs(v[key]-float(old[meta['reference']][key]))<.0001
        assert abs(v['first_us']+meta['edge_us'])<1.e-5 and v['err_uC']<.001
        peak=max(v['peak_feed_mA'],-v['trough_mA'])
        for k in ('crossing244_us','crossing50_us'):
            if v[k]==1e6:v[k]=''
        rows.append({**meta,**{k:v[k] for k in ('peak_feed_mA','trough_mA','peak_drop_mV','max_abs_mV',
            'card_min_V','host_min_V','net_uC','stored_uC','err_uC','slew_mV_us','crossing244_us',
            'crossing50_us','peakQ_uC','peakU_uC')},'headroom_mA':244-peak,'delivery_mV':50-v['peak_drop_mV'],
            'isolation_mV':300-v['max_abs_mV'],'allow_slew_mV_us':(244-183.67)/meta['C_uF']})
    return rows


def main():
    if not __debug__: raise SystemExit('Enable assertions')
    ps=argparse.ArgumentParser(description=__doc__)
    ps.add_argument('--write',action='store_true')
    ps.add_argument('--jobs',type=int,default=int(os.getenv('GR86_THREADS','4')))
    args=ps.parse_args()
    with TemporaryDirectory() as tmp:
        rows=replay(Path(tmp),args.jobs)
    buf=StringIO()
    writer=csv.DictWriter(buf,list(rows[0]),lineterminator='\n')
    writer.writeheader()
    for r in rows:
        writer.writerow({k:(format(v,'.10g') if isinstance(v,float) else v) for k,v in r.items()})
    dst=HERE/'socket-HOLD.csv'
    if args.write: dst.write_text(buf.getvalue())
    assert dst.read_text()==buf.getvalue()
    for group in dict.fromkeys(r['model'] for r in rows):
        tests=[r for r in rows if r['model']==group]
        print(group,len(tests),'misses',sum(min(r['headroom_mA'],r['delivery_mV'])<0 for r in tests),
            'mA / mV',*(round(min(r[k] for r in tests),4) for k in ('headroom_mA','delivery_mV')),
            'KCL nC',round(max(r['err_uC'] for r in tests)*1000,5))

if __name__=='__main__':main()

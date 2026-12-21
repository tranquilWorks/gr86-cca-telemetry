"""Independent ngspice matrix check and linearized Q121 drain coupling."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import os
from pathlib import Path
import subprocess
import sys
import numpy as np
from input_edges import PATHS,SWEEPS,DEMAND,network,impedance,coefficients,points,time_domain
from protection import follower
from inlet import require,write


WARN_RATIO=19.2
WARN_REF=7.846719


def deck(q,bank,kHz,n,mode,vin,amps):
    p=PATHS[q]; duty,_=points(vin,amps,kHz,True)
    # Source offsets approximate only DC feed drop. Save the true solved point.
    source=vin+amps*duty*(.44525+.038+.00800238*p.copper+p.shared_mOhm*.001)
    lines=['U121 input harmonic matrix',f'.param CAP_SCALE={bank}',
            '.func clip(x,a,b) {min(max(x,a),b)}',
            'Vlogic one 0 1',f'Vsource supply 0 {source:.15g}',
            f'Ihs vin5 pg DC {amps*duty:.15g} AC 1']
    links,shunts=network(q,bank)
    def series(id,a,b,r,l,c):
        def bare(node):
            return 'imon' if node=='sense' else node
        a=bare(a); b=bare(b)
        parts=[(k,v)for k,v in zip('RLC',(r,l,c),strict=True) if v>0]
        for j,(k,v) in enumerate(parts):
            end=b if j+1==len(parts) else f'm_{id}_{j}'
            lines.append(f'{k}{id} {a} {end} {v:.15g}')
            a=end
    for j,(a,b,r,l) in enumerate(links):
        series(f'link{j}',a,b,r,l,0)
    for j,(a,r,l,c) in enumerate(shunts):
        if mode and a in ('qvin','uvdiv'): continue
        series(f'load{j}',a,'supply' if a=='prot' and not c else '0',r,l,c)
    series('ground','pg','0',p.shared_mOhm*.001,p.shared_nH*1e-9,0)
    ports='v(vin5,pg) v(pg) v(tap) v(imon) v(qvin)'
    if mode:
        # Retain the same nonlinear, voltage-dependent junctions as the
        # independently varied enable study. Use small-signal AC about ON.
        scenario=((20,1.05,'junction',2.4,0.,.04,.010) if mode=='cold' else
                  (9.9,.95,'junction',.8,0.,.10,.003))
        f=follower(*scenario).replace('VIN5','qvin').replace('vin5','qvin')
        f=f.replace('R133 qvin','R133 uvdiv')
        f=f.replace('Ben EN 0 I={200n*clip(v(qvin)','Ben EN 0 I={200n*clip(v(VIN5)')
        lines.append(f)
        ports+=' v(en) v(release) v(sense) v(bias) v(active)'
    count=n//2-1
    lines.extend(['.options reltol=1e-7 abstol=1p vntol=1n','.control',
             'set numdgt=14','set wr_singlescale','op',f'wrdata bias.txt {ports}',
             f'ac lin {count} {kHz}k {kHz*count}k',
             f'wrdata matrix.txt {ports}','quit','.endc','.end',''])
    return '\n'.join(lines)


def run(folder,q,bank,kHz,n,mode,vin,amps):
    folder.mkdir(parents=True,exist_ok=True)
    op=folder/'bias.txt'; ac=folder/'matrix.txt'
    op.unlink(missing_ok=True); ac.unlink(missing_ok=True)
    (folder/'input.cir').write_text(deck(q,bank,kHz,n,mode,vin,amps))
    result=subprocess.run([os.environ.get('NGSPICE','ngspice'),'-n','-b','input.cir'],
        cwd=folder,capture_output=True,text=True,timeout=120)
    require(result.returncode==0 and op.exists() and ac.exists() and
            'aborted' not in result.stdout and 'Error:' not in result.stderr,result.stderr[-600:])
    raw=np.loadtxt(ac)
    bias=np.loadtxt(op)[1:]
    require(len(raw)==n//2-1 and np.isfinite(raw).all() and np.isfinite(bias).all(),'AC range')
    f=raw[:,0]
    require(np.max(abs(f-np.arange(1,n//2)*kHz*1000))<1e-3,'AC frequencies')
    H=raw[:,1::2]+1j*raw[:,2::2]
    if not mode:
        z=impedance(q,bank,2j*np.pi*f)
        errors=[np.max(abs(H[:,k]+z[key])) for k,key in ((0,'pvin'),(2,'tap'),(3,'sense'),(4,'qvin'))]
        row=dict(profile=q,bank=bank,kHz=kHz,n=n,points=len(f),pvin_ohm=errors[0],
                 tap_ohm=errors[1],sense_ohm=errors[2],Q121_ohm=errors[3])
        return [row]
    require(abs(bias[-1]-1)<.0001,'supervisor did not reach ON')
    rows=[]
    for edge in (3.,10.,30.,80.):
        duty,ripple=points(vin,amps,kHz,True)
        ih=coefficients(duty,ripple,amps,f,edge)
        pvin,pg,tap,mon,qvin,en,gate,ina,vdd,active=[
            bias[i]+time_domain(ih*H[:,i],n) for i in range(len(bias))]
        # Local AGND assumed on quiet reference. Also challenge movement
        # through the entire ground loop with EN remaining at quiet board.
        rec=min(np.min(en),np.min(pvin-en))
        moving=min(np.min(en-pg),np.min(pvin-en+pg))
        row=dict(profile=q,bank=bank,kHz=kHz,n=n,corner=mode,VIN=vin,load_A=amps,
                 edge_ns=edge,DC_pvin_V=bias[0],DC_EN_V=bias[5],EN_pp_mV=np.ptp(en)*1e3,
                 EN_operating_mV=rec*1e3,EN_absolute_mV=(rec+.3)*1e3,
                 EN_moving_mV=moving*1e3,EN_1V25_spare_mV=np.min(en-1.25)*1e3,
                 moving_1V25_spare_mV=np.min(en-pg-1.25)*1e3,
                 pvin_min_V=np.min(pvin),pvin_max_V=np.max(pvin),
                 AG_PG_rec_mV=100.-np.max(abs(pg))*1e3,
                 AG_PG_abs_mV=300.-np.max(abs(pg))*1e3,
                 Q121_VGS_abs_V=20-np.max(abs(gate-en)),
                 U123_sense_pp_mV=np.ptp(ina)*1e3,
                 U123_sense_over_413_mV=(np.min(ina)-.413)*1e3,
                 U123_supply_min_V=np.min(vdd),
                 warning_min_mV=(np.min(mon)*WARN_RATIO-WARN_REF)*1e3)
        rows.append(row)
    return rows


def produce(dest,scratch):
    exe=os.environ.get('NGSPICE','ngspice')
    require('ngspice-39 :' in subprocess.check_output([exe,'-v'],text=True),'ngspice version')
    jobs=[(q,bank,kHz,8192,'',10.,DEMAND) for q,bank,kHz in product(
        PATHS,(.35,1.56),(440,560))]
    jobs+=[(q,bank,kHz,8192,mode,vin,DEMAND) for q,bank,kHz,mode,vin in product(
        SWEEPS,(.35,1.56),(440,500),('cold','hot'),(8.,10.,15.713,16.))]
    jobs+=[(q,.35,440,16384,'cold',8.,.93)for q in SWEEPS]
    def worker(job):
        i,case=job
        return run(scratch/str(i),*case)
    passive=[]; linear=[]
    with ThreadPoolExecutor(max_workers=min(int(os.environ.get('SD_JOBS','2')),4))as pool:
        for response in pool.map(worker,enumerate(jobs)):
            target=linear if 'corner' in response[0] else passive
            target.extend(response)
    write(dest/'pwm-spice-HOLD.csv',passive)
    write(dest/'pwm-enable-HOLD.csv',linear)
    print('ngspice loads and enable',len(passive),len(linear))


if __name__=='__main__':
    require(np.__version__=='2.2.4' and sys.version_info[:3]==(3,13,5),'use pinned Python/NumPy')
    produce(Path(sys.argv[1]),Path(sys.argv[2]))

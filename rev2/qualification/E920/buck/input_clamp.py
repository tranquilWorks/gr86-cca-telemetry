"""Assess raw-clamp lead, gate shape and optional suppression using the same inlet."""
from pathlib import Path
from itertools import product
import os,sys,subprocess
import numpy as np
from inlet import write,require
from input_surge import deck

FETS={
 'archive':(3900.,30.,50.),
 'typical':(910.,30.,167.),
 'light':(500.,10.,50.),
 'high':(2000.,60.,300.)
}
CLAMPS={
 '110/min':(122.,177.,8.5),
 '110/max':(135.,177.,8.5),
 '90/max':(111.,146.,10.3),
 '60/max':(73.7,96.8,15.5),
 '48/max':(58.9,77.4,19.4)
}


def solve(folder,voltage,tag,lead,case,cap=0.,series=0.,snub=3.,z=.25,wire=10.,bank=1.56,
          delay=6.,pulse=20.,step=.025,operating=12.6,mode='normal',corner='archive',extra=0.,
          adjust=None,observe=None):
    cg,cm,co=FETS[tag]
    b,c,current=CLAMPS[case]
    s=deck(voltage,z,wire,bank,delay,pulse,mode,step,operating)
    def edit(a,d):
        nonlocal s
        require(s.count(a)==1,'raw lead '+a)
        s=s.replace(a,d)
    edit('CgsQ=3.9e-09 CgdQ=3e-11',f'CgsQ={cg}p CgdQ={cm}p')
    edit('Cqds qdrain qsrc 5e-11',f'Cqds qdrain qsrc {co}p')
    edit('L105 clamp105_wire clamp105_r 1e-07',f'L105 clamp105_wire clamp105_r {lead}n')
    edit('BD105 clamp105 0 I={max((v(clamp105)-122)/6.47059,0)}',
         f'BD105 clamp105 0 I={{max((v(clamp105)-{b})/{(c-b)/current:.10g},0)}}')
    edit('v(ov_bad)\nquit', 'v(ov_bad) v(clamp105) v(vcap) i(vsnub) v(protect_ctrl_vin) v(fused_12v) v(input_ov) v(input_uv)\nquit')
    # An absent snubber carries no charge. Retain the same current probe.
    added='Rsnub cs1 0 1e15\nRstub vcap 0 1e15'if not cap else f'''Lsnub cs1 cs2 {snub}n
Rsnub cs2 vcap {series+.05}
Csnub vcap 0 {cap}n'''
    edit('Rsignal VIN5 im_mid 100k',f'Rsignal VIN5 im_mid 100k\nVsnub REV_BLOCKED_12V cs1 0\n{added}')
    if extra:
        edit('R105lead clamp105_r clamp105 0.06',f'R105lead clamp105_r clamp105 {extra+.06}')
    if adjust is not None:s=adjust(s)
    folder.mkdir(exist_ok=True,parents=True)
    (folder/'clamp.cir').write_text(s)
    proc=subprocess.run([os.environ.get('NGSPICE','ngspice'),'-n','-b','clamp.cir'],cwd=folder,
                        capture_output=True,text=True,timeout=600)
    require(proc.returncode==0 and 'aborted'not in proc.stdout+proc.stderr,proc.stderr[-900:])
    wave=np.loadtxt(folder/'wave.txt',skiprows=1)
    t,raw,blocked,out,vin,vgs,bias,gate,sense,en,active,seriesA,avalanche,stage,fet,ov,tvs,vc,isnub,u101,node,ovpin,uvpin=wave.T
    require(t[-1]>=.9999*(120.1+pulse)*1.e-6 and np.isfinite(wave).all(),'truncated positive pulse')
    require(.7*operating<vin[0]<operating,'raw precondition')
    vds=blocked-out
    peak=np.argmax(vds)
    dz=np.maximum((tvs-b)/((c-b)/current),0.)
    power=np.maximum(vds*fet,0.)
    rh=isnub**2*series
    reverse=blocked-node
    threshold=lambda q:float(np.trapezoid(q*1.,t)*1e9)
    result=dict(source=voltage,Z=z,wire_uH=wire,Cscale=bank,delay_us=delay,pulse_us=pulse,step_us=step,
        pre_V=operating,mode=mode,corner=corner,fet=tag,Cgs_pF=cg,Cgd_pF=cm,Cds_pF=co,TVS=case,
        lead_nH=lead,extra_ohm=extra,damping_ohm=series,local_nF=cap,snubber_nH=snub,points=len(t),
        VDS_V=max(vds),VDS_spare=200.-max(vds),VDS_age_us=t[peak]*1.e6-20.,VDS_over_ns=threshold(vds>200.),
        VGS_abs=max(abs(vgs)),ID_A=max(fet),ID_at_peak=fet[peak],peak_W=power.max(),
        avalanche_mJ=1e3*np.trapezoid(np.where(vds>=200.,power,0.),t),
        Q101_mJ=1.e3*np.trapezoid(power,t),I_D105=max(dz),Ipp_spare=current-max(dz),
        D105_mJ=1.e3*np.trapezoid(tvs*dz,t),I_D103=max(avalanche),peak_U121=max(vin),
        F101_A2s=np.trapezoid(seriesA**2,t),peak_D101=max(seriesA),reverse_D101=max(reverse),
        EN_abs=min(.3+min(en),.3+min(vin-en)),INA_abs=min(.3+min(sense),6.5-max(sense)),
        snubber_A=max(abs(isnub)),snubber_V=max(abs(vc)),resistor_W=max(rh),
        resistor_mJ=1.e3*np.trapezoid(rh,t),resistor_V=max(abs(isnub))*series,
        U101_bias_V=max(u101),U101_OV_min=min(ovpin),U101_OV_max=max(ovpin),U101_UV_max=max(uvpin))
    if observe is not None:
        detail=observe(*wave.T)
        require(not set(detail)&set(result),'clamp result collision')
        result.update(detail)
    (folder/'wave.txt').unlink()
    return result


def trials(kind):
    if kind=='pilot':
        for voltage,fet,lead in product((36.,40.,60.,101.),('archive','typical','light'),(5.,20.,100.)):
            yield voltage,fet,lead,'110/max'
        for voltage,cap,R in product((60.,101.),(1.,4.7,22.,47.),(.1,1.,4.7)):
            yield voltage,'light',20.,'110/max',cap,R
        for voltage,model in product((60.,101.,177.),('90/max','60/max','48/max')):
            yield voltage,'light',20.,model
        return
    if kind=='damping':
        for source,fet,cap in product((40.,60.,101.),('archive','typical'),(4.7,22.,47.,100.)):
            yield source,fet,5.,'110/max',cap,1.
        for source,fet,lead in product((40.,60.,101.),('archive','typical'),(5.,30.)):
            yield source,fet,lead,'110/min'
        return
    raise ValueError('unknown clamp study')


def run(dest,folder,kind):
    rows=[]
    for i,args in enumerate(trials(kind)):
        row=solve(folder/str(i),*args)
        rows.append(row)
        print(i,args,round(row['VDS_V'],4),round(row['I_D105'],5),flush=True)
    write(dest/('watch-clamp-'+kind+'-HOLD.csv'),rows)


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])

"""Recover loss in the physical low-gate network from the two measured boundary voltages."""
import argparse,csv,hashlib,json,re,subprocess
from pathlib import Path
import numpy as np
from captured_gate_cycles import thin

def run(src,out,spice):
    with (src/'closed.dat').open() as f:
        names=next(f).split();a=np.loadtxt(f)
    raw=(src/'trial.cir').read_text();assert raw.count('Rrise lo padgate 33')==1 and 'Rgl padgate gl 4.0' in raw
    extra=raw[raw.index('Rrise lo padgate 33'):raw.index('.options ')]
    assert 'Lcap_land cap_trace cap_contact .6n' in extra and 'Drelease padgate diode_k dout' in extra
    c=list(csv.DictReader((src/'cycles.csv').open()));start=float(c[0]['start_us'])*1e-6;end=float(c[-1]['start_us'])*1e-6+float(c[-1]['period_ns'])*1e-9
    t=a[:,0].copy();u,ii,nn=np.unique(t,return_index=True,return_counts=True)
    assert min(np.diff(u))>.9e-12
    for i,n in zip(ii[nn>1],nn[nn>1]):t[i:i+n]+=np.linspace(-.45e-12,.45e-12,n)
    t0=t[0];t-=t0;assert np.all(np.diff(t)>0)
    out.mkdir(exist_ok=True,parents=True);srcs=[]
    for key,node,vec in [('Vcommand','lo','v(lo,ls)'),('Vintrinsic','gl','v(gl,ls)')]:
        v=a[:,names.index(vec)];ind=thin(t,v,.0005);pairs=[f'{t[i]:.15g} {v[i]:.11g}' for i in ind]
        srcs.extend([f'{key} {node} 0 PWL(',*['+ '+' '.join(pairs[i:i+5]) for i in range(0,len(ind),5)],'+ )'])
    header='Gate-load reconstruction using both boundaries from a feedback-connected run.\n'
    deck=header+'\n'.join(srcs)+'\n'+extra.replace(' ls ',' 0 ')+'Rgl padgate gl 4\n.options method=gear reltol=.0002\n'
    deck+=f'.tran .2n {t[-1]:.15g} 0 .2n\n.control\nset wr_singlescale\nset wr_vecnames\nrun\nwrdata load.dat v(lo) v(gl) v(padgate) i(vsense_diode) i(vcommand) i(lcap_land)\nquit\n.endc\n.end\n'
    (out/'load.cir').write_text(deck)
    with (out/'solver.log').open('wb') as f:rc=subprocess.run([spice,'-b','load.cir'],cwd=out,stdout=f,stderr=subprocess.STDOUT).returncode
    assert not rc and not re.search(rb'(?im)timestep too small|aborted|^Error:',(out/'solver.log').read_bytes())
    x=np.loadtxt(out/'load.dat',skiprows=1);assert x.shape[1]==7 and x[-1,0]>end-t0
    time,lo,gl,pad,idout,ineg,ic=x.T;w=time+t0
    use=(w>start)&(w<end);grid=np.r_[start,w[use],end];sample=lambda y:np.interp(grid,w,y)
    avg=lambda y:np.trapezoid(sample(y),grid)/(end-start)
    gate=(pad-gl)/4;rise=(lo-pad)/33
    result=dict(source_deck_sha256=hashlib.sha256(raw.encode()).hexdigest(),replay_sha256=hashlib.sha256(deck.encode()).hexdigest(),fitted_R_ohm=33,
        C_pF=2200,edge_compression_max_V=.0005,cycle_count=len(c),duration_us=(end-start)*1e6,
        internal_gate_W=avg(gate**2*4),external_resistor_W=avg(33*rise**2),gate_cap_ESR_W=avg(.12*ic**2),
        diode_W=avg((pad-lo)*idout),diode_forward_peak_A=sample(idout).max(),diode_peak_reverse_V=sample(lo-pad).max(),
        lower_driver_loss_typical_R_W=avg(ineg**2*np.where(ineg<0,1.5,.9)),external_gate_supply_charge_current_mA=1000*avg(np.maximum(-ineg,0)))
    assert min(result[k] for k in ('internal_gate_W','external_resistor_W','gate_cap_ESR_W','diode_W'))>=0
    (out/'losses.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('src','out'):p.add_argument(n,type=Path)
    p.add_argument('--spice',default='ngspice');run(**vars(p.parse_args()))

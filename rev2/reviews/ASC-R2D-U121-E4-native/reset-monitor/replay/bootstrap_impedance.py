"""Replay the routed bootstrap terminal current inferred from an accepted voltage history across alternative passive loops."""
import argparse,csv,hashlib,json,re,subprocess
from pathlib import Path
import numpy as np

def read_voltage(path,start,end):
    with path.open('rb') as f:
        header=b''
        while not header.endswith(b'Binary:\n'):
            line=f.readline()
            if not line:raise ValueError('missing binary raw header')
            header+=line
        cols=re.findall(rb'^\s*\d+\s+(\S+)\s+\w+',header.split(b'Variables:\n')[-1],re.M)
        offset=f.tell();count=(f.seek(0,2)-offset)//(8*len(cols))
    w=np.memmap(path,mode='r',dtype='d',offset=offset,shape=(count,len(cols)))
    t=w[:,0];assert t[-1]>=end
    i,j=np.searchsorted(t,[start,end])
    t=np.array(t[i-1:j+1]);v=w[i-1:j+1,cols.index(b'v(bst)')]-w[i-1:j+1,cols.index(b'v(sw)')]
    assert np.all(np.diff(t)>0)
    return t-t[0],v,t[0]

def run(a):
    deck=(a.source/'cold.cir').read_text();t,v,t0=read_voltage(a.source/'stream.raw',a.start,a.end)
    def fitted(pattern):return float(re.search(pattern,deck,re.M)[1])
    cap=fitted(r'^Cbootstrap bst_pad sw_pad (\S+)n');ind=fitted(r'^Lbst_loop bst_trace bst_pad (\S+)n')
    r=fitted(r'^Rbst_trace bst bst_trace (\S+)')+fitted(r'^Rsw_trace sw_pad sw (\S+)')
    assert 'Cbst_package bst sw 10p' in deck
    # One entry per accepted instant. Rise/fall edges retain their original nonuniform spacing.
    vs=[f'{x:.18g} {y:.15g}' for x,y in zip(t,v)]
    s=['Bootstrap terminal-current replay','Vforce driven 0 PWL(',*['+ '+' '.join(vs[i:i+5]) for i in range(0,len(vs),5)],'+ )']
    options=[('identity',ind,0,0),('shortloop',.6,0,0),('L2',2,0,0),('L4',4,0,0),('L6',6,0,0),('L8',8,0,0),('local4n7',ind,4.7,.12),('local22n',ind,22,.12),('rc4n7',ind,4.7,1),('rc22n',ind,22,1)]
    options=[(*row,.6,0) for row in options]
    if a.damping_grid:
        options=[('identity',ind,0,0,.6,0)]
        for extra in (.5,1,2.2,4.7,10,22,33):
            options.append((f'R{int(extra*10)}',ind,0,0,.6,extra))
        for local_L in (1.5,3.,5.):
            for local_R in (1,3.3):
                options.append((f'rc{int(local_L*10)}r{int(local_R*10)}',ind,4.7,local_R,local_L,0))
    def network(key,node,l,c,esr,local_l,extra):
        s.extend([f'Cpkg{key} {node} 0 10p IC={v[0]:.12g}',f'Rtrace{key} {node} r{key} {r+extra:.12g}',f'Lloop{key} r{key} p{key} {l:g}n',f'Cbulk{key} p{key} 0 {cap:g}n IC={v[0]:.12g}'])
        if c:s.extend([f'Rlocal{key} {node} m{key} {esr:g}',f'Llocal{key} m{key} h{key} {local_l:g}n',f'Clocal{key} h{key} 0 {c:g}n IC={v[0]:.12g}'])
    network('base','driven',ind,0,0,.6,0)
    for key,l,c,esr,ll,extra in options:
        s.append(f'Fdrive{key} 0 {key} Vforce -1')
        network(key,key,l,c,esr,ll,extra)
    col='v(driven) i(Vforce) '+' '.join(f'v({x[0]})' for x in options)
    s+=['.options method=gear maxord=2 reltol=.00005 abstol=1p vntol=1u',f'.tran .08n {t[-1]:.17g} 0 .08n uic','.control','set wr_singlescale','set wr_vecnames','run','wrdata wave.dat '+col,'quit','.endc','.end']
    a.out.mkdir(parents=True,exist_ok=True);p=a.out/'network.cir';p.write_text('\n'.join(s)+'\n')
    with (a.out/'solver.log').open('wb') as f:rc=subprocess.run([a.spice,'-b',p.name],cwd=a.out,stdout=f,stderr=subprocess.STDOUT).returncode
    assert not rc and not re.search(rb'(?im)aborted|timestep too small|^Error:',(a.out/'solver.log').read_bytes())
    with (a.out/'wave.dat').open() as f:names=next(f).lower().split();w=np.loadtxt(f)
    assert w[-1,0]>=t[-1]-1e-12
    keep=w[:,0]+t0>=a.score;w=w[keep];direct=w[:,1];identity_err=max(abs(direct-w[:,3]))
    if identity_err>.005:raise ValueError(('matched-network error',identity_err))
    result=[]
    for j,(key,l,c,esr,ll,extra) in enumerate(options):
        col=w[:,3+j];result.append(dict(option=key,loop_nH=l,local_C_nF=c,local_branch_ESR_ohm=esr,local_branch_nH=ll,main_added_series_R_ohm=extra,retained_s=w[0,0]+t0,ending_s=w[-1,0]+t0,minimum_V=col.min(),maximum_V=col.max(),identity_error_V=identity_err,inferred_source_abs_peak_A=max(abs(w[:,2])),deck_sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    with (a.out/'options.csv').open('w') as f:
        writer=csv.DictWriter(f,list(result[0]),lineterminator='\n');writer.writeheader();writer.writerows(result)
    print([(r['option'],r['minimum_V'],r['maximum_V']) for r in result])
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('out',type=Path)
    p.add_argument('--start',type=float,default=.001610);p.add_argument('--score',type=float,default=.001617);p.add_argument('--end',type=float,default=.001641)
    p.add_argument('--damping-grid',action='store_true');p.add_argument('--spice',required=True);run(p.parse_args())

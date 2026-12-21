"""Diode terminal loading and insulated thermal-interface experiments."""
from pathlib import Path
import json,math,struct,subprocess,sys,tempfile
import numpy as np
import grid
from common import require,compare
from loads import profiles


def diode_pad(board,n,model,ix):
    selected=[p for p in board['p'] if p['ref']=='D1111' and p['num']==n]
    require(len(selected)==1,'D1111 '+n)
    return grid.electrode(dict(board,p=selected),'D1111',model,ix)


def patches(b,m,ix,watts_per_K):
    # 10 mm square patch under each heat source. Parallel loss to ambient is
    # represented by a prescribed *net additional* sink, not a claim for
    # any particular chassis, gap pad or mounting interface.
    y=m['y'][:,None]
    x=m['x'][None,:]
    for ref in ('D1111','U121','U151'):
        a,c=b['fp'][ref]['xy']
        region=m['active']&(abs(x-a)<=5)&(abs(y-c)<=5)
        w=m['area'][region]
        require(w.sum()*m['pitch']**2>50,'sink patch')
        data=np.empty(len(w),dtype=grid.foil.EDGE)
        data['a']=ix[5][region];data['b']=-1
        data['g']=watts_per_K*w/w.sum()
        yield data


def assess(solver,b,m,film,additional):
    ix,edges=grid.thermal_mesh(m,film,'7628B','strip')
    if additional:
        edges=np.concatenate([edges,*patches(b,m,ix,additional)])
    shape=ix.max()+1
    p=dict(profiles())
    electrodes={k:grid.electrode(b,k,m,ix) for k in [*p['fitted'],'C407'] if k!='distributed'}
    dterm=[diode_pad(b,n,m,ix)for n in ('1','2')]
    # Solve for fitted and full service currents plus two independent
    # one-watt injections. Recombine by linearity, retaining terminal
    # asymmetry and direct coupling to the other components.
    q=np.zeros((4,shape),dtype='<f8')
    for line,label in zip(q[:2],('fitted','screen'),strict=True):
        for k,w in p[label].items():
            if k=='D1111':continue
            if k=='distributed':
                for l in (0,5):line[ix[l][m['active']]]+=w/(2*m['active'].sum())
            else:
                inds,weights=electrodes[k]
                line[inds]+=w*weights
        require(abs(line.sum()+p[label]['D1111']-sum(p[label].values()))<1e-9,'recomposition')
    for line,(inds,w) in zip(q[2:],dterm,strict=True):line[inds]=w
    encoded=struct.pack('<3i',shape,len(edges),len(q))+edges.tobytes()+q.tobytes()
    result=subprocess.run([solver],input=encoded,check=True,capture_output=True)
    data=np.frombuffer(result.stdout,dtype='<f8').reshape(4,shape+3)
    def peak(trace,k):
        return float(trace[electrodes[k][0]].max())
    a,b=dterm
    # Reciprocity also checks the mapping from cell heat to temperature.
    left=float((data[2,3:][b[0]]*b[1]).sum())
    right=float((data[3,3:][a[0]]*a[1]).sum())
    require(abs(left-right)<1.e-6,'reciprocity')
    for idx,label in enumerate(('fitted','screen')):
        ref=data[idx,3:]
        copper=p[label]['D1111']-.75*1.15
        for fraction in (0.,.25,.30,.50,.70,.75,1.):
            delta=data[2,3:]*fraction+data[3,3:]*(1-fraction)
            ii=electrodes['D1111'][0]
            power_allowed=float(((40.-ref[ii])/delta[ii]).min())
            for drop in (.60,.72,.80,.90,.985,1.,1.10,1.15):
                watts=copper+.75*drop
                heat=ref+delta*watts
                row=dict(profile=label,h_W_m2K=film,additional_W_K_each=additional,
                      cathode_fraction=fraction,display_A=.75,D1111_V=drop,
                      D1111_W=watts,total_W=q[idx].sum()+watts,
                      mutual_K_W=left,reciprocity_error_K_W=abs(left-right),
                      max_drop_at_60_V=(power_allowed-copper)/.75,
                      max_ambient_at_drop_C=100.-peak(heat,'D1111'),
                      lead_spare_K=40.-peak(heat,'D1111'),
                      junction_spare_typical_K=65.-peak(heat,'D1111')-10.*watts,
                      anode_max_C=60.+float(heat[b[0]].max()),
                      cathode_max_C=60.+float(heat[a[0]].max()),
                      max_board_C=60.+float(heat.max()))
                for k in ('F101','F1101','U121','U151','D101','C407','J801','U201'):
                    row[k+'_pad_peak_C']=60.+peak(heat,k)
                yield row


def run(b,write=False):
    with tempfile.TemporaryDirectory() as folder:
        solver=grid.compile_solver(Path(folder))
        m=grid.foil_map(b,.5)
        rows=[]
        for film in (10.,20.,35.,60.):
            for path in ((0.,.025,.050,.100)if film<=20 else (0.,.025)):
                print('sink',film,path,flush=True)
                rows.extend(assess(solver,b,m,film,path))
        compare('sinks-HOLD.csv',rows,write)


if __name__=='__main__':
    run(json.loads(Path(sys.argv[1]).read_bytes()),sys.argv[2:]==['--write'])

"""Apply the extracted 5 V copper to the fitted transient model at its physical terminals."""
import argparse
import csv
import hashlib
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from native import read, value, verify

def network(rows, names, reference, corner):
    labels=sorted(names)
    key=corner+'_mohm'
    pairs={(r['observation'],r['load']):float(r[key])*.001 for r in rows if r['source']==reference}
    z=np.array([[pairs[a,b] for b in labels] for a in labels])
    # Merge physically equivalent terminals before inverting the transfer matrix.
    selected=[];maps={}
    for i,label in enumerate(labels):
        equiv=next((j for j in selected if np.max(abs(z[i]-z[j]))<1e-9),None)
        if equiv is None:selected.append(i);equiv=i
        maps[label]='p'+labels[equiv].lower().replace('.','_')
    z=z[np.ix_(selected,selected)];y=np.linalg.inv(z)
    g=np.zeros_like(y);lines=[];ref='p'+reference.lower().replace('.','_')
    def put(a,b,w):
        if w < -.00001:raise ValueError(('nonpassive extraction',a,b,w))
        if w<=1e-7:return
        lines.append(f'Rpcb{reference.split(".")[0]}_{len(lines)} {a} {b} {1/w:.13g}')
    for i,ii in enumerate(selected):
        a=maps[labels[ii]];w=sum(y[i]);put(a,ref,w);g[i,i]+=max(0,w)
        for j in range(i):
            b=maps[labels[selected[j]]];w=-.5*(y[i,j]+y[j,i]);put(a,b,w);w=max(0,w)
            g[i,i]+=w;g[j,j]+=w;g[i,j]-=w;g[j,i]-=w
    if not np.allclose(np.linalg.inv(g),z,rtol=1e-6,atol=1e-9):raise ValueError('failed port-resistance replay')
    maps[reference]=ref
    return maps,lines

def fixture(original,parts,p,lines,assembly,load,bank_resistance=None):
    out=[];ceramics=('C127','C128','C149','C150');aux=('C1401','C1402','C1408')
    for line in original.splitlines():
        name=line.split(' ',1)[0]
        if name=='Ccer':
            total=float(line.split()[3]);scale=total/sum(value(parts,x) for x in ceramics)
            for x in ceramics:
                if x=='C127' and assembly=='open-cap-branches':continue
                pin=p.get(x+'.1','trial_c127')
                out.append(f'Cpcb{x} {pin} 0 {scale*value(parts,x)}')
            continue
        if name=='Caux':
            total=float(line.split()[3]);denom=sum(value(parts,x) for x in aux)
            for x in aux:
                f=value(parts,x)/denom
                out.extend([f'Rbranch{x} {p[x+".1"]} esr{x} {.10/f}',f'Cbranch{x} esr{x} 0 {total*f}'])
            continue
        if name=='Raux':continue
        if name in ('Rdamping','Rdamping2'):
            if assembly in ('open-cap-branches','C131-open') and name=='Rdamping':
                out.append('Rfloatbank polyfeed 0 1e12');continue
            line=line.replace('rail',p['R174.1' if name=='Rdamping' else 'R175.1'])
            if bank_resistance:
                fields=line.split()
                fields[3]=str(float(fields[3])+bank_resistance[name])
                line=' '.join(fields)
        if name in ('Bcurrent','Rmeasurement','Bim'):line=re.sub(r'\brail\b',p['R142.4'],line)
        if name in ('Rbypass','Cshunt','Cff'):line=line.replace('rail',p[{'Rbypass':'R129.1','Cshunt':'C130.1','Cff':'C138.1'}[name]])
        if name in ('Bshunt','Bmonitor','Bzt'):line=line.replace('rail',p['U122.4'])
        if name=='Rauxupper':
            effective=float(line.split()[3])
            # Preserve the issued equivalent resistance and the fitted branch conductance ratio.
            upper=value(parts,'R135')+value(parts,'R150');trim=value(parts,'R171')
            for ref,ratio in [('R150',1+upper/trim),('R171',1+trim/upper)]:
                out.append(f'Rupper{ref} {p[ref+".1"]} fb {effective*ratio}')
            continue
        if name in ('Bbank','Bpre'):line=line.replace('rail','bulk_input')
        if name=='Bload':line=line.replace('rail',p[load])
        if name=='Rgps':line=line.replace('rail',p['R401.1'])
        if name in ('.save','wrdata'):line=line.replace('v(rail,za)','v('+p['U122.4']+',za)').replace('v(rail)','v('+p['TP122.1']+')')+' v('+p['R142.4']+') v('+p[load]+')'
        if name=='.options':
            out.extend(lines)
            if assembly!='open-cap-branches' and 'C127.1' not in p:
                out.append('RtrialC127 '+p['R142.4']+' trial_c127 .005')
            out.extend(['Risolator '+p['R128.1']+' '+p['R128.2']+' .020','Rbulkisolator '+p['R151.1']+' bulk_input .020'])
        out.append(line)
    return '\n'.join(out)+'\n'

def trial(job):
    case,corner,assembly,load,deck,dest,spice=job
    tag=case+'-'+corner+'-'+assembly+'-'+load;path=dest/tag;path.mkdir(exist_ok=True)
    f=path/'board.cir';f.write_text(deck);stop=float(re.search(r'(?m)^\.tran \S+ (\S+)',deck)[1])
    j=dict(case=case,copper=corner,cap_branches=assembly,load_pad=load,deck_sha256=hashlib.sha256(f.read_bytes()).hexdigest(),solve='incomplete')
    with (path/'log.txt').open('wb') as log:rc=subprocess.run([spice,'-b',f.name],cwd=path,stdout=log,stderr=subprocess.STDOUT,timeout=300).returncode
    if not rc and not re.search(rb'aborted|timestep too small|^Error:',(path/'log.txt').read_bytes(),re.I|re.M):
        wave=np.loadtxt(path/'wave.dat',skiprows=1);win=wave[wave[:,0]>=.006]
        if wave[-1,0]>=stop-1e-6 and len(win):
            j.update(solve='measured',TP122_min_V=win[:,1].min(),TP122_whole_max_V=wave[:,1].max(),load_pad_min_V=win[:,-1].min(),shunt_output_min_V=win[:,-2].min(),winding_abs_max_A=max(abs(wave[:,7])),shunt_min_mA=1000*win[:,11].min())
    return j

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    for n in ('xml','contract','matrix','issued','out'):a.add_argument(n,type=Path)
    a.add_argument('--bank-copper',type=Path,help='Extracted two-terminal series resistance for each damper-to-capacitor trace')
    a.add_argument('--spice',default='ngspice');a.add_argument('--jobs',type=int,default=4);a=a.parse_args();a.out.mkdir(exist_ok=True,parents=True)
    parts=read(a.xml);verify(parts,json.loads(a.contract.read_text()))
    with a.matrix.open() as f:rows=list(csv.DictReader(f))
    with (a.issued/'issued.csv').open() as f:cases=[r for r in csv.DictReader(f) if (r['source'],r['source_row']) in [('main','1636'),('timing','14'),('timing','130')]]
    assert len(cases)==3
    jobs=[]
    for corner in ('nominal','hot'):
        p={};lines=[]
        bank_resistance={}
        if a.bank_copper:
            with a.bank_copper.open() as f:bank_rows={r['source']:r for r in csv.DictReader(f)}
            for item,source,target in [('Rdamping','R174.2','C131.1'),('Rdamping2','R175.2','C148.1')]:
                v=bank_rows[source]
                if v['observation']!=target or v['load']!=target:raise ValueError('incorrect damper-to-capacitor port')
                bank_resistance[item]=float(v[corner+'_mohm'])*.001
        for source,labels in [('R142.4',['C128.1','C130.1','C138.1','C149.1','C150.1','R128.1','R129.1','R150.1','R171.1','R174.1','R175.1','TP122.1','U122.4']),('R128.2',['C1401.1','C1402.1','C1408.1','U1401.12','R151.1','R401.1'])]:
            if source=='R142.4' and any(r['source']==source and r['observation']=='C127.1' for r in rows):labels.append('C127.1')
            ports,net=network(rows,labels,source,corner);p.update(ports);lines.extend(net)
        for r in cases:
            orig=(a.issued/r['deck_sha256']/'board.cir').read_text()
            assemblies=['open-cap-branches','joined-cap-branches']
            if 'C127.1' in p:assemblies.append('C131-open')
            for assembly in assemblies:
                for load in ('R151.1','U1401.12'):
                    deck=fixture(orig,parts,p,lines,assembly,load,bank_resistance)
                    jobs.append((r['source']+'-'+r['source_row'],corner,assembly,load,deck,a.out,a.spice))
    with ThreadPoolExecutor(a.jobs) as pool:res=list(pool.map(trial,jobs))
    with (a.out/'response.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in res for k in r)),lineterminator='\n');w.writeheader();w.writerows(res)

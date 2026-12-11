"""Connect the fitted regulator, output banks and two load sites to the extracted four-layer return network."""
import argparse,csv,hashlib,json,re,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from distributed_issued import copper_model
from extracted_output import fixture,network
from native import read,value,verify

REFERENCE='R131.2'
FIXED=['U121.6','TP123.1','U1401.10','U151.17','R123.2','R132.2','R136.2','R172.2','R173.2','R126.2','R178.2','C137.2','C162.2','C401.2']
CAPS=['C127','C128','C149','C150','C131','C148','C1401','C1402','C1408','C121','C122','C123','C129']

def ground_circuit(rows,corner):
    labels=FIXED+[v+'.2' for v in CAPS];ports,lines=network(rows,labels,REFERENCE,corner)
    zero=ports['U121.6'];ports={k:'0' if v==zero else v for k,v in ports.items()}
    return ports,[' '.join('0' if t==zero else t for t in l.split()) for l in lines]

def apply_ground(original,parts,g,lines,fraction,include_c122):
    dest=[];pwrg=g[REFERENCE];tp=g['TP123.1']
    returns={'Cpoly':'C131.2','Cpoly2':'C148.2','Cgps':'C401.2','Rbottom':'R123.2','Rbottom2':'R132.2','Css':'C137.2','Rbot':'R126.2','Rpd':'R178.2','Cbank':'C162.2','Rbleed':'C162.2'}
    returns.update({'Cpcb'+r:r+'.2' for r in CAPS[:4]})
    returns.update({'Cbranch'+r:r+'.2' for r in CAPS[6:9]})
    def differential(v,ref):return f'v({v},{ref})' if ref!='0' else f'v({v})'
    for l in original.splitlines():
        t=l.split();name=t[0] if t else ''
        if name=='Cin':
            total=float(t[3]);denom=sum(value(parts,r) for r in CAPS[-4:])
            for r in CAPS[-4:]:
                if r!='C122' or include_c122:dest.append(f'Cin{r} vin {g[r+".2"]} {total*value(parts,r)/denom:.14g}')
            continue
        if name=='Rauxlower':
            refs=('R136','R172','R173');conduct=sum(1/value(parts,r) for r in refs)
            dest.extend(f'Rlower{r} fb {g[r+".2"]} {float(t[3])*conduct*value(parts,r):.13g}' for r in refs);continue
        if name in returns:
            if t[2]!='0':raise ValueError(('unexpected original return',l))
            t[2]=g[returns[name]];l=' '.join(t)
        if name in ('Vsrc','Bin','Bsw'):
            if t[2]!='0':raise ValueError(l)
            t[2]=pwrg;l=' '.join(t)
            if name in ('Bsw','Bin'):l=l.replace('v(vin)',differential('vin',pwrg))
        if name=='Dfree':
            if t[1]!='0':raise ValueError(l)
            t[1]=pwrg;l=' '.join(t)
        if name=='Bbank':
            q=g['C162.2'];l=l.replace('v(bulk_input)',differential('bulk_input',q)).replace('v(bank)',differential('bank',q))
        if name=='Bpre':
            t[1]=g['C162.2'];l=' '.join(t)
        if name=='Bload':
            if t[1]!='pr151_1' or t[2]!='0':raise ValueError('unexpected issued load placement')
            for s,w,pin,gr in [('main',fraction,'pr151_1','U151.17'),('sensor',1-fraction,'pu1401_12','U1401.10')]:
                if w:
                    expr=l.partition('I={')[2].removesuffix('}').replace('v(pr151_1)',differential(pin,g[gr]))
                    dest.append(f'Bload{s} {pin} {g[gr]} I={{{w:.7g}*({expr})}}')
            continue
        if name=='.options':dest.extend(lines)
        if name in ('.save','wrdata'):
            l=l.replace('v(ptp122_1)',differential('ptp122_1',tp))
            l=l.replace('v(pr151_1)',differential('pr151_1',g['U151.17']))
            l=l.replace('v(pr142_4)',differential('pr142_4',pwrg))
            l+=' '+differential('pu1401_12',g['U1401.10'])+' v(ptp122_1) '+differential('ptp122_1',pwrg)
            if name=='.save':
                # ngspice records branch differences from individual node voltages.
                nodes=sorted(set(g.values())-{'0'});l+=' '+' '.join('v('+x+')' for x in nodes)
        dest.append(l)
    return '\n'.join(dest)+'\n'

def rows(p):
    with p.open() as f:return list(csv.DictReader(f))

def run(a):
    parts=read(a.xml);verify(parts,json.loads(a.contract.read_text()));tables=rows(a.matrix);bank=rows(a.bank);ground=rows(a.ground)
    input_rows=rows(a.input_matrix) if getattr(a,'input_matrix',None) else None
    issued=rows(a.issued/'issued.csv');ids={(r['source'],r['source_row']) for r in rows(a.limiting)}
    jobs=[];a.out.mkdir(exist_ok=True,parents=True)
    for corner in ('hot','nominal'):
        ports,pnet,rb=copper_model(tables,bank,corner);g,gnet=ground_circuit(ground,corner)
        for row in issued:
            if (row['source'],row['source_row']) not in ids:continue
            orig=(a.issued/row['deck_sha256']/'board.cir').read_bytes()
            if hashlib.sha256(orig).hexdigest()!=row['deck_sha256']:raise ValueError('issued deck changed')
            d=fixture(orig.decode(),parts,ports,pnet,'joined-cap-branches','R151.1',rb)
            for fraction in a.fractions:
                for fitted in a.input_cases:
                    deck=apply_ground(d,parts,g,gnet,fraction,fitted=='complete')
                    if input_rows:
                        from input_ports import connect
                        deck=connect(deck,input_rows,corner)
                    if getattr(a,'accepted',False):
                        assert deck.count('\nlinearize\n')==1
                        deck=deck.replace('\nlinearize\n','\n')
                    tag=f'{row["source"]}-{row["source_row"]}-{corner}-{fraction:g}-{fitted}'
                    jobs.append((tag,row,corner,fraction,fitted,deck))
    def solve(job):
        tag,row,corner,fraction,fitted,deck=job;path=a.out/tag;path.mkdir(exist_ok=True);p=path/'board.cir';p.write_text(deck)
        key=hashlib.sha256(p.read_bytes()).hexdigest();rec=dict(source=row['source'],source_row=row['source_row'],bank=row['bank'],copper=corner,main_fraction=fraction,input_branch=fitted,sha256=key,solve='incomplete')
        stop=float(re.search(r'(?m)^\.tran \S+ (\S+)',deck)[1]);measure=path/'results.json'
        if measure.exists() and json.loads(measure.read_text()).get('sha256')==key:return json.loads(measure.read_text())
        for method in ('gear','trap'):
            name=p.name
            if method=='trap':name='trap.cir';(path/name).write_text(deck.replace('method=gear','method=trap'))
            with (path/(method+'.log')).open('wb') as f:
                try:rc=subprocess.run([a.spice,'-b',name],stdout=f,stderr=subprocess.STDOUT,cwd=path,timeout=300).returncode
                except subprocess.TimeoutExpired:continue
            if rc or re.search(rb'aborted|timestep too small|^Error:',(path/(method+'.log')).read_bytes(),re.I|re.M):continue
            data=np.loadtxt(path/'wave.dat',skiprows=1)
            if data[-1,0]<stop-1e-6 or data.shape[1]!=17:raise ValueError((tag,'waveform shape or duration',data.shape,data[-1,0]))
            window=data[data[:,0]>=.006];on=data[:,3]>.5;starts=int(on[0])+int(np.sum(on[1:]&~on[:-1]));stops=int(np.sum(~on[1:]&on[:-1]));peak=float(np.max(abs(data[:,7])));shunt=float(1000*min(window[:,11]))
            rec.update(solve='measured',method=method,TP122_min_V=min(window[:,1]),TP122_peak_V=max(data[:,1]),main_input_min_V=min(window[:,13]),sensor_input_min_V=min(window[:,14]),TP122_to_AGND_min_V=min(window[:,15]),TP122_to_power_GND_min_V=min(window[:,16]),winding_peak_A=peak,shunt_min_mA=shunt,starts=starts,stops=stops)
            rec['voltage_current_enable_pass']=bool(rec['TP122_min_V']>=4.90 and rec['TP122_peak_V']<=5.10 and peak<3.7 and shunt>=.120 and starts==1 and stops==0);break
        measure.write_text(json.dumps(rec,indent=2)+'\n');return rec
    with ThreadPoolExecutor(a.jobs) as pool:res=list(pool.map(solve,jobs))
    with (a.out/'return-transients.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in res for k in r)),lineterminator='\n');w.writeheader();w.writerows(res)
    print('measured',sum(r['solve']=='measured' for r in res),'of',len(res))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('xml','contract','matrix','bank','ground','issued','limiting','out'):p.add_argument(key,type=Path)
    p.add_argument('--accepted',action='store_true');p.add_argument('--input-matrix',type=Path);p.add_argument('--input-cases',nargs='+',default=['complete','C122-open'],choices=['complete','C122-open']);p.add_argument('--fractions',type=float,nargs='+',default=[0,.25,.5,.75,1])
    p.add_argument('--jobs',type=int,default=4);p.add_argument('--spice',default='ngspice');run(p.parse_args())

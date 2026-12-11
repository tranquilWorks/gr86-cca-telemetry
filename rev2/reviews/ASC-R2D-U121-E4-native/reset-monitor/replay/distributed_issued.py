"""Replay the issued operating matrix with native 5 V copper and the two physical damper branches."""
import argparse
import csv
import hashlib
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from extracted_output import fixture, network
from issued import AWK, FIELDS
from native import read, verify

def sha(data):return hashlib.sha256(data).hexdigest()

def copper_model(matrix,bank,corner):
    ports={};lines=[]
    sections={'R142.4':'C127.1 C128.1 C130.1 C138.1 C149.1 C150.1 R128.1 R129.1 R150.1 R171.1 R174.1 R175.1 TP122.1 U122.4','R128.2':'C1401.1 C1402.1 C1408.1 U1401.12 R151.1 R401.1'}
    for source,terminals in sections.items():
        p,net=network(matrix,terminals.split(),source,corner);ports.update(p);lines.extend(net)
    rb={}
    for key,ref,load in [('Rdamping','R174.2','C131.1'),('Rdamping2','R175.2','C148.1')]:
        row,=[x for x in bank if (x['source'],x['observation'],x['load'])==(ref,load,load)];rb[key]=float(row[corner+'_mohm'])*.001
    return ports,lines,rb

def solve_job(task,args):
    name,deck=task;key=sha(deck.encode());dest=args.out/'decks'/key;dest.mkdir(exist_ok=True,parents=True)
    output=dest/'result.json'
    if output.is_file():
        record=json.loads(output.read_text())
        if record['deck_sha256']!=key or sha((dest/'board.cir').read_bytes())!=key:raise ValueError('cached fixture differs')
        return record
    (dest/'board.cir').write_text(deck);stop=float(re.search(r'(?m)^\.tran \S+ (\S+)',deck)[1])
    clock=float(re.search(r'\*([\d.]+)\)\}',next(l for l in deck.splitlines() if l.startswith('Bim ')))[1])
    record=dict(deck_sha256=key,solve='incomplete')
    for i,method in enumerate(('gear','trap')):
        filename='board.cir' if not i else 'retry.cir'
        if i:(dest/filename).write_text(deck.replace('method=gear','method=trap'))
        with (dest/(method+'.log')).open('wb') as f:
            try:rc=subprocess.run([args.spice,'-b',filename],stdout=f,stderr=subprocess.STDOUT,cwd=dest,timeout=300).returncode
            except subprocess.TimeoutExpired:continue
        log=(dest/(method+'.log')).read_bytes()
        if rc or b'Data Rows' not in log or re.search(rb'aborted|timestep too small|^Error:',log,re.I|re.M):continue
        values=subprocess.run(['awk','-v','OFMT=%.15g','-v',f'end={stop}','-v',f'clk={clock}',AWK,'wave.dat'],cwd=dest,capture_output=True,text=True)
        if values.returncode:continue
        m=[float(x) for x in values.stdout.split()];assert len(m)==len(FIELDS)
        record.update(zip(FIELDS,m));initial,lo,hi,whole,ineg,ipos,sh,vin,ns,ne,lim=m
        record.update(solve='measured',method=method,screen=bool(initial<=5.1 and lo>=4.9 and hi<=5.1 and whole<=5.1 and max(abs(ineg),abs(ipos))<3.7 and sh>=.120 and ns==1 and ne==0 and lim<128))
        break
    if (dest/'wave.dat').exists():(dest/'wave.dat').unlink()
    temp=dest/'result.tmp';temp.write_text(json.dumps(record,indent=2)+'\n');temp.replace(output)
    return record

def run(args):
    args.out.mkdir(exist_ok=True,parents=True);parts=read(args.xml);verify(parts,json.loads(args.contract.read_text()))
    def rows(path):
        with path.open() as f:return list(csv.DictReader(f))
    issued=rows(args.issued/'issued.csv');matrix=rows(args.matrix);bank=rows(args.bank)
    if len(issued)!=4784:raise ValueError('unexpected issued row count')
    if args.limiting:
        fine={(v['source'],v['source_row']) for v in rows(args.limiting)}
        issued=[v for v in issued if (v['source'],v['source_row']) in fine]
    for corner in args.copper:
        ports,lines,rb=copper_model(matrix,bank,corner)
        for load in args.loads:
            by_hash={};records=[]
            for row in sorted(issued,key=lambda v:(abs(float(v['reg_min_V'] or 4.9)-4.9) if v['bank']!='hard_connected' else 0)):
                records.append({n:row[n] for n in ('source','source_row','bank','deck_sha256')})
                if row['deck_sha256'] in by_hash:continue
                deck=(args.issued/row['deck_sha256']/'board.cir').read_text()
                if sha(deck.encode())!=row['deck_sha256']:raise ValueError('original source digest differs')
                by_hash[row['deck_sha256']]=fixture(deck,parts,ports,lines,'joined-cap-branches',load,rb)
            results={}
            with ThreadPoolExecutor(args.jobs) as pool:
                for (prior,_),r in zip(by_hash.items(),pool.map(lambda task:solve_job(task,args),by_hash.items())):results[prior]=r
            table=[]
            for orig in records:
                r=results[orig['deck_sha256']];table.append(dict(source=orig['source'],source_row=orig['source_row'],bank=orig['bank'],copper=corner,load=load,issued_deck=orig['deck_sha256'],**r,as_expected=r['solve']=='measured' and (r['screen']==(orig['bank']!='hard_connected'))))
            name=('limiting-' if args.limiting else '')+corner+'-'+load+'.csv'
            with (args.out/name).open('w') as f:
                writer=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in table for k in r)),lineterminator='\n');writer.writeheader();writer.writerows(table)
            print(name,len(table),sum(r['as_expected'] for r in table),'as expected',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('xml','contract','matrix','bank','issued','out'):p.add_argument(key,type=Path)
    p.add_argument('--limiting',type=Path);p.add_argument('--copper',nargs='+',default=['hot','nominal']);p.add_argument('--loads',nargs='+',default=['R151.1','U1401.12'])
    p.add_argument('--jobs',type=int,default=8);p.add_argument('--spice',default='ngspice');run(p.parse_args())

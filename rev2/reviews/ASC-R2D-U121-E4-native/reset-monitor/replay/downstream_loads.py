"""Replay settled load steps with the native load switch, receiver feeds, bank and active GPS."""
import argparse,csv,hashlib,json,re,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from native import read,verify,value
from distributed_issued import copper_model
from extracted_output import network,fixture
from return_replay import rows,FIXED,CAPS,REFERENCE,apply_ground
EXTRA=['C151.2','C152.2','C161.2','U152.5','U403.2','U401.3','U151.15','U151.16']
def run(a):
 p=read(a.cad/'candidate.xml');verify(p,json.loads((a.cad/'contract.json').read_text()));rail,bank,ground,down=map(rows,[a.rail,a.bank,a.ground,a.downstream]);a.out.mkdir(exist_ok=True,parents=True)
 input_rows=rows(a.input_matrix) if getattr(a,'input_matrix',None) else None
 jobs=[]
 for row in rows(a.issued/'issued.csv'):
  if (row['source'],row['source_row']) not in {('timing','14'),('timing','130'),('main','1636')}:continue
  original=(a.issued/row['deck_sha256']/'board.cir').read_bytes();assert hashlib.sha256(original).hexdigest()==row['deck_sha256']
  for corner in ['hot','nominal']:
   mapped,e,rb=copper_model(rail,bank,corner);ports,gl=network(ground,sorted(set(FIXED+EXTRA+[k+'.2' for k in CAPS])),REFERENCE,corner)
   zero=ports['U121.6'];g={k:'0' if v==zero else v for k,v in ports.items()};gl=[' '.join('0' if t==zero else t for t in l.split()) for l in gl]
   d=apply_ground(fixture(original.decode(),p,mapped,e,'joined-cap-branches','R151.1',rb),p,g,gl,.5,a.input_cap=='complete')
   if input_rows:
    from input_ports import connect
    d=connect(d,input_rows,corner)
   if re.search(r'(?m)^Cbank ',d):raise ValueError('This physical bank test requires source rows with the optional bank disabled.')
   pm={};branches=[]
   for src,labels in [('R151.2','C161.1 U152.1 U152.2'),('U152.9','C151.1 C152.1 C162.1 U151.12 U151.13 U152.10'),('R401.2','C401.1 U403.1')]:
    q,items=network(down,labels.split(),src,corner);pm.update(q);branches+=items
   cf=float(re.search(r'(?m)^Cgps \S+ \S+ (\S+)',d)[1])/value(p,'C401')
   for gps_mA in (34,64):
    for fraction in (0.,.5,1.):
     ron=.024 if corner=='hot' else .014
     rp=lambda r:pm[r]
     rg=lambda r:g[r]
     extra=branches+[f'Rmainjumper pr151_1 {rp("R151.2")} .020',f'Rgpsjumper pr401_1 {rp("R401.2")} .020',f'Cgpsin {rp("C401.1")} {rg("C401.2")} {value(p,"C401")*cf:.12g}']
     extra+=[f'Cinput{r} {rp(r+".1")} {rg(r+".2")} {value(p,r)*cf:.12g}' for r in ('C151','C152','C161')]
     extra+=[f'RbankESR {rp("C162.1")} polymer .040',f'Cbulk polymer {rg("C162.2")} {value(p,"C162")*.8:.12g}']
     # Parallel contacts share the specified combined switch resistance. The behavioural
     # stage slews from 8 ms, then carries forward current with zero regulated drop.
     extra+=[f'Rin{k} {rp("U152."+str(k))} iso_in {ron:g}' for k in (1,2)]
     extra+=[f'Rout{k} iso_out {rp("U152."+str(k))} {ron:g}' for k in (9,10)]
     extra+=['Bswitch iso_in iso_out I={max(0,min(v(iso_in,iso_out),max(0,(time-.008)/.02314)-v(iso_out,'+rg('U152.5')+')))/.0001}']
     gpsdiff='v('+rp('U403.1')+','+rg('U401.3')+')'
     extra+=['Bgps '+rp('U403.1')+' '+rg('U401.3')+' I={'+f'{gps_mA*.001:.9g}'+'*min(1,max(0,('+gpsdiff+'-3.0)/.68))}']
     for num,gn in [(12,15),(13,16)]:
      ra=rp('U151.'+str(num));gr=rg('U151.'+str(gn));extra.append('Bmain'+str(num)+' '+ra+' '+gr+' I={'+f'{fraction/2:g}'+'*v(target)*min(1,max(0,(v('+ra+','+gr+')-3.70)/.15))}')
     extra.append('Bsensor pu1401_12 '+rg('U1401.10')+' I={'+f'{1-fraction:g}'+'*v(target)*min(1,max(0,(v('+rp('U151.12')+','+rg('U151.15')+')-3.70)/.15))}')
     vectors=['v(ptp122_1,'+rg('TP123.1')+')','v('+rp('U151.12')+','+rg('U151.15')+')','v('+rp('U151.13')+','+rg('U151.16')+')','v(pu1401_12,'+rg('U1401.10')+')','v('+rp('U403.1')+','+rg('U403.2')+')','v(enabled)','v(zcurrent)','i(Lpower)','v(target)']
     new=[]
     for l in d.splitlines():
      toks=l.split();name=toks[0] if toks else ''
      if name in ('Rbulkisolator','Rgps','Cgps','Bloadmain','Bloadsensor'):continue
      if name=='Vtarget':
       # Preserve the issued initial and step currents and move the event past physical bank charge.
       nums=list(map(float,l.partition('PWL(')[2].rstrip(')').split()));lo,hi=nums[1],nums[5]
       l=f'Vtarget target 0 PWL(0 {lo} .135 {lo} .135000001 {hi} .137 {hi} .137000001 {lo})'
      if name=='.tran':l='.tran .5u .140 0 1.5u uic'
      if name=='.options':new+=extra
      if name=='.save':
       names=set(re.findall(r'[a-zA-Z][a-zA-Z0-9_]*',' '.join(vectors)))-{'v','i','Lpower'}
       l='.save '+' '.join('v('+n+')' for n in sorted(names))+' i(Lpower)'
      if name=='linearize' and getattr(a,'accepted',False):continue
      if name=='wrdata':l='wrdata wave.dat '+' '.join(vectors)
      new.append(l)
     jobs.append((row,corner,gps_mA,fraction,'\n'.join(new)+'\n'))
 def solve(item):
  row,corner,ma,frac,deck=item;tag=f'{row["source"]}-{row["source_row"]}-{corner}-{ma}-{frac:g}';path=a.out/tag;path.mkdir(exist_ok=True)
  key=hashlib.sha256(deck.encode()).hexdigest();dest=path/'result.json'
  if dest.exists() and json.loads(dest.read_text())['deck_sha256']==key:return json.loads(dest.read_text())
  record=dict(case=tag,issued_deck=row['deck_sha256'],deck_sha256=key,solve='incomplete',GPS_mA=ma,input_branch=a.input_cap,main_fraction=frac,copper=corner)
  for method in ('gear','trap'):
   f=path/(method+'.cir');f.write_text(deck if method=='gear' else deck.replace('method=gear','method=trap'));log=path/(method+'.log')
   with log.open('wb') as out:
    try:rc=subprocess.run([a.spice,'-b',f.name],cwd=path,stdout=out,stderr=subprocess.STDOUT,timeout=500).returncode
    except subprocess.TimeoutExpired:continue
   if rc or re.search(rb'aborted|timestep too small|^Error:',log.read_bytes(),re.I|re.M):continue
   vals=np.loadtxt(path/'wave.dat',skiprows=1);win=vals[vals[:,0]>=.133]
   if not len(win) or win[-1,0]<.14-1e-7 or win.shape[1]!=10:continue
   en=vals[:,6]>.5
   record.update(solve='measured',method=method,TP122_min_V=win[:,1].min(),TP122_max_V=win[:,1].max(),whole_TP122_peak_V=vals[:,1].max(),U151_VIN1_min_V=win[:,2].min(),U151_VIN2_min_V=win[:,3].min(),U1401_VIN_min_V=win[:,4].min(),U403_VIN_min_V=win[:,5].min(),shunt_min_mA=1000*win[:,7].min(),winding_peak_A=max(abs(vals[:,8])),starts=int(en[0])+int(np.sum(en[1:]&~en[:-1])),stops=int(np.sum(~en[1:]&en[:-1])))
   record['pass']=bool(record['TP122_min_V']>=4.90 and record['whole_TP122_peak_V']<=5.10 and min(record['U151_VIN1_min_V'],record['U151_VIN2_min_V'])>=3.8 and record['U1401_VIN_min_V']>=2 and record['U403_VIN_min_V']>=3.68 and record['shunt_min_mA']>=.12 and record['winding_peak_A']<3.7 and record['starts']==1 and not record['stops'])
   break
  dest.write_text(json.dumps(record,indent=2)+'\n');print(tag,record['solve'],record.get('pass'),flush=True);return record
 with ThreadPoolExecutor(a.jobs) as ex:result=list(ex.map(solve,jobs))
 with (a.out/'loads.csv').open('w') as f:
  writer=csv.DictWriter(f,list(dict.fromkeys(k for r in result for k in r)),lineterminator='\n');writer.writeheader();writer.writerows(result)
if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__)
 for arg in ('cad','rail','bank','ground','downstream','issued','out'):parser.add_argument(arg,type=Path)
 parser.add_argument('--accepted',action='store_true',help='Evaluate all accepted transient steps')
 parser.add_argument('--input-cap',choices=('C122-open','complete'),default='C122-open');parser.add_argument('--input-matrix',type=Path);parser.add_argument('--spice',default='ngspice');parser.add_argument('--jobs',type=int,default=4);run(parser.parse_args())
